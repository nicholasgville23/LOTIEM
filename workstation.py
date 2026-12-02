"""
The KLOT LOTIEM TEXT WORKSTATION v3 main window.

Layout (AWIPS II CAVE style):
    top bar      title | OPERATIONAL/TEST lamp | UTC clock (top right)
    tool bar     Compose & Dispatch | Edit | Format | Insert | Hazards |
                 Database Search (auto IEM/VTEC + Search Messages)
    left pane    Product / Event / Basics / Hazard Details / Calls to Action
    centre       KLOT - Text Editor (blue product text) with the AWIPS
                 header strip (AFOS Cmd, WMO TTAAii, CCCC, AWIPS ID, WarnGen)
    right pane   WarnGen Tools (KLOT polygon, storm motion, ETN, times)
    bottom       auto-wrap / lock text status, "There are N WarnGen events
                 in effect.", Live Voice Message controls
"""

import json
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from . import audio, events, product_text, products
from . import timeutil as tu
from . import ui
from .config import APP_TITLE, DATA, STATIONS, UGC_CODES, VERSION, save_settings
from .document import HeaderBlock, ProductDocument
from .engine import Alert


class TextWorkstation(tk.Toplevel):
    """Main workstation window (a Toplevel so the app shell can own Tk)."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.cfg = app.cfg
        self.engine = app.engine
        self.dispatch_log = []
        self.doc = self._new_document("SVR")
        self.operational = tk.BooleanVar(value=bool(self.cfg.get("operational", True)))
        self.wrap_on = tk.BooleanVar(value=bool(self.cfg.get("auto_wrap", True)))
        self.lock_on = tk.BooleanVar(value=bool(self.cfg.get("lock_text", False)))
        self.product_var = tk.StringVar(value=events.PRODUCT_LIST[3])
        self.action_var = tk.StringVar(value="NEW")
        self.etn_var = tk.StringVar(value="0008")
        self.duration_var = tk.StringVar(value="45")
        self.sid_var = tk.StringVar(value=self.cfg.get("station", "WXJ75"))
        self.live_wav = None
        self._recording = False
        self._search_job = None

        self.title(f"{APP_TITLE}   -   LOTWPS / LOTIEM   -   WFO LOT")
        ui.center(self, min(1500, self.winfo_screenwidth() - 40),
                  min(940, self.winfo_screenheight() - 80))
        self.minsize(1180, 760)
        self.configure(bg=ui.CAVE)
        self.protocol("WM_DELETE_WINDOW", self._close)

        self._build_top()
        self._build_toolbar()
        self._build_body()
        self._build_status()
        self._tick_clock()
        self._load_document_into_editor()
        self.refresh_alerts()

    # ── documents ───────────────────────────────────────────────────────
    def _new_document(self, category):
        header = HeaderBlock.from_category(
            category, bbb=self.cfg.get("bbb", "NOR"),
            version=self.cfg.get("bbb_version", "A"),
            wsfo=self.cfg.get("wfo", "CHI"),
            designator=self.cfg.get("product_designator", "LOT"),
            addressee=self.cfg.get("addressee", "ALL"))
        doc = ProductDocument(header=header, sid=self.cfg.get("station", "WXJ75"))
        doc.wrap_width = int(self.cfg.get("wrap", 69))
        doc.body = product_text.build_warning(
            category[:3], zones=doc.zones,
            duration=events.default_duration(category[:3]),
            etn=header.etn)
        return doc

    def _load_document_into_editor(self):
        self.header_strip.configure(state="normal")
        self.header_strip.delete("1.0", tk.END)
        self.header_strip.insert("1.0", self.doc.header_text)
        self.header_strip.configure(state="disabled")
        self.editor.configure(state="normal")
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", self.doc.body)
        self.editor.configure(state="disabled" if self.lock_on.get() else "normal")
        self._sync_header_fields()
        self.refresh_alerts()

    def _sync_header_fields(self):
        h = self.doc.header
        if not hasattr(self, "f_ttaaii"):
            self._make_header_vars()
        self.f_ttaaii.delete(0, tk.END)
        self.f_ttaaii.insert(0, h.ttaaii)
        self.f_cccc.delete(0, tk.END)
        self.f_cccc.insert(0, h.cccc)
        self.f_bbb.set(h.bbb)
        self.f_version.set(h.version)
        self.f_wsfo.delete(0, tk.END)
        self.f_wsfo.insert(0, h.wsfo)
        self.f_desig.delete(0, tk.END)
        self.f_desig.insert(0, h.designator)
        self.f_addr.delete(0, tk.END)
        self.f_addr.insert(0, h.addressee)
        self.afos_var.set(f"AFOS Cmd: {h.afos_cmd}")
        self.wmo_var.set(f"WMO TTAAii: {h.ttaaii}")
        self.cccc_var.set(f"CCCC: {h.cccc}")
        self.awips_var.set(f"AWIPS ID: {h.awips_id}")
        self.warngen_var.set("WarnGen: " + self.product_var.get().split()[0]
                             + "  (KLOT / LOT)")

    def _make_header_vars(self):
        """Header entry widgets are created with the AWIPS Header Block
        dialogue; keep hidden defaults so the editor can show the header."""
        self.f_ttaaii = tk.Entry(self)
        self.f_cccc = tk.Entry(self)
        self.f_wsfo = tk.Entry(self)
        self.f_desig = tk.Entry(self)
        self.f_addr = tk.Entry(self)
        self.f_bbb = tk.StringVar(value=self.cfg.get("bbb", "NOR"))
        self.f_version = tk.StringVar(value=self.cfg.get("bbb_version", "A"))

    def pull_editor(self):
        """Copy the editor back into the document (before any operation)."""
        if self.lock_on.get():
            return
        self.doc.body = self.editor.get("1.0", tk.END).rstrip("\n")
        self.doc.modified = tu.central_time()

    # ── top bar ─────────────────────────────────────────────────────────
    def _build_top(self):
        top = tk.Frame(self, bg=ui.NAVY, height=58)
        top.pack(side=tk.TOP, fill=tk.X)
        tk.Label(top, text="KLOT LOTIEM TEXT WORKSTATION", bg=ui.NAVY,
                 fg=ui.WHITE, font=(ui.FONT, 17, "bold")).pack(
            side=tk.LEFT, padx=(14, 6), pady=10)
        tk.Label(top, text=f"v{VERSION}   |   LOTWPS Distributing  ·  LOTIEM "
                           "Receiving   |   WFO LOT  Chicago/Romeoville, IL",
                 bg=ui.NAVY, fg="#9fb8cd", font=(ui.FONT, 9)).pack(
            side=tk.LEFT, pady=10)

        self.utc_clock = tk.Label(top, text="", bg=ui.NAVY, fg="#f7dc6f",
                                  font=(ui.MONO, 12, "bold"))
        self.utc_clock.pack(side=tk.RIGHT, padx=14)
        tk.Label(top, text="UTC", bg=ui.NAVY, fg="#9fb8cd",
                 font=(ui.FONT, 8)).pack(side=tk.RIGHT)

        lamp = tk.Frame(top, bg=ui.NAVY)
        lamp.pack(side=tk.RIGHT, padx=12)
        self.mode_lamp = tk.Label(lamp, text="OPERATIONAL", bg=ui.GREEN,
                                  fg=ui.WHITE, font=(ui.FONT, 9, "bold"),
                                  padx=10, pady=3)
        self.mode_lamp.pack(side=tk.LEFT)
        for text, val, col in (("OPERATIONAL", True, ui.GREEN),
                               ("TEST", False, ui.YELLOW)):
            tk.Radiobutton(lamp, text=text, value=val,
                           variable=self.operational, command=self._set_mode,
                           bg=ui.NAVY, fg=ui.WHITE, selectcolor=ui.STEEL,
                           activebackground=ui.NAVY, activeforeground=ui.WHITE,
                           font=(ui.FONT, 8, "bold")).pack(side=tk.LEFT, padx=2)
        self._set_mode()

    def _set_mode(self):
        op = self.operational.get()
        self.mode_lamp.configure(text="OPERATIONAL" if op else "TEST",
                                 bg=ui.GREEN if op else ui.YELLOW,
                                 fg=ui.WHITE if op else "#3b2f00")
        self.doc.operational = op
        self.cfg["operational"] = op

    def _tick_clock(self):
        self.utc_clock.configure(text=tu.utc_stamp())
        try:
            self.after(1000, self._tick_clock)
        except tk.TclError:
            pass

    # ── toolbar ─────────────────────────────────────────────────────────
    def _build_toolbar(self):
        bar = tk.Frame(self, bg=ui.STEEL)
        bar.pack(side=tk.TOP, fill=tk.X)

        def menu_button(text, items):
            mb = tk.Menubutton(bar, text=text + "  ▾", bg=ui.STEEL, fg=ui.WHITE,
                               activebackground=ui.DARK, activeforeground=ui.WHITE,
                               font=(ui.FONT, 9, "bold"), relief=tk.FLAT,
                               padx=10, pady=6, cursor="hand2")
            menu = tk.Menu(mb, tearoff=0, bg=ui.CAVE, fg=ui.TEXT,
                           activebackground=ui.BLUE, activeforeground=ui.WHITE,
                           font=(ui.FONT, 9))
            for item in items:
                if item == "-":
                    menu.add_separator()
                else:
                    label, cmd = item
                    menu.add_command(label=label, command=cmd)
            mb.configure(menu=menu)
            mb.pack(side=tk.LEFT, padx=2, pady=3)
            return mb

        menu_button("Compose & Dispatch", [
            ("New Text Message...", self.open_compose),
            ("New Live Voice Message...", self.open_live_voice),
            ("Dispatch to BMH / IEMBot / Outlets", self.dispatch),
            "-",
            ("Enter Editor Mode (AWIPS header block)", self.open_header_block),
            ("Save Product", self.save_product),
        ])
        menu_button("Edit", [
            ("Cut", lambda: self._event("<<Cut>>")),
            ("Copy", lambda: self._event("<<Copy>>")),
            ("Paste", lambda: self._event("<<Paste>>")),
            ("Clear", self.clear_text),
        ])
        menu_button("Format", [
            ("Wrap lines (automatic)", self.toggle_wrap),
            ("Reformat", self.reformat),
            ("Set wrap width...", self.set_wrap_width),
        ])
        menu_button("Insert", [
            ("IMPACT", lambda: self.insert_block("IMPACT")),
            ("CTAs", lambda: self.insert_block("CTAs")),
            ("TCV", lambda: self.insert_block("TCV")),
        ])
        menu_button("Hazards", [
            ("Hazard Services (HazServices)", self.open_hazards),
            ("WarnGen / WatchGen", self.app.open_warngen),
            ("AWIPS Active Alerts", self.app.open_alerts),
            ("KLOT Polygon Tool", self.app.open_polygon),
            ("Restore UI (AWIPS WarnGen Tools)", self.restore_ui),
        ])
        menu_button("Product", [
            ("Send to BMH", lambda: self.quick_send("bmh")),
            ("Send to IEMBot", lambda: self.quick_send("iembot")),
            ("Send to Websites & Outlets", lambda: self.quick_send("web")),
            ("Read with VoiceText Paul", self.read_product),
            "-",
            ("View Sent Alerts / Edit Sent Alerts", self.app.open_sent),
        ])

        # database search
        tk.Label(bar, text="  Database Search:", bg=ui.STEEL, fg=ui.WHITE,
                 font=(ui.FONT, 9, "bold")).pack(side=tk.LEFT, padx=(12, 4))
        self.search_var = tk.StringVar()
        ent = tk.Entry(bar, textvariable=self.search_var, width=26,
                       font=(ui.MONO, 9))
        ent.pack(side=tk.LEFT, pady=3)
        ent.bind("<Return>", lambda e: self.search_messages())
        self.search_var.trace_add("write", self._search_typed)
        tk.Label(bar, text="auto IEM/VTEC", bg=ui.STEEL, fg="#cfe3f5",
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=4)
        ui.button(bar, "Search Messages", self.search_messages, ui.BLUE).pack(
            side=tk.LEFT, padx=4)

        right = tk.Frame(bar, bg=ui.STEEL)
        right.pack(side=tk.RIGHT, padx=6)
        tk.Label(right, text="Station", bg=ui.STEEL, fg=ui.WHITE,
                 font=(ui.FONT, 9)).pack(side=tk.LEFT)
        ttk.Combobox(right, textvariable=self.sid_var, values=list(STATIONS),
                     width=7, state="readonly").pack(side=tk.LEFT, padx=4)
        tk.Label(right, text="Voice", bg=ui.STEEL, fg=ui.WHITE,
                 font=(ui.FONT, 9)).pack(side=tk.LEFT, padx=(8, 0))
        self.voice_var = tk.StringVar(value=self.cfg.get("voice", "Paul"))
        cb = ttk.Combobox(right, textvariable=self.voice_var, width=8,
                          values=["Paul", "David", "Zira"], state="readonly")
        cb.pack(side=tk.LEFT, padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.engine.set_voice(self.voice_var.get()))

    def _event(self, sequence):
        try:
            self.editor.event_generate(sequence)
        except tk.TclError:
            pass

    # ── body ────────────────────────────────────────────────────────────
    def _build_body(self):
        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

        self.left = tk.Frame(body, bg=ui.CAVE, width=270)
        self.left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        self.left.pack_propagate(False)
        self._build_left(self.left)

        self.right = tk.Frame(body, bg=ui.CAVE, width=300)
        self.right.pack(side=tk.RIGHT, fill=tk.Y, padx=(6, 0))
        self.right.pack_propagate(False)
        self._build_right(self.right)

        centre = tk.Frame(body, bg=ui.CAVE)
        centre.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._build_editor(centre)

    def _build_left(self, parent):
        sf = ui.ScrollFrame(parent, bg=ui.CAVE)
        sf.pack(fill=tk.BOTH, expand=True)
        f = sf.inner

        # Product
        box = ui.dark_frame(f, "Product")
        box.pack(fill=tk.X, padx=2, pady=4)
        self.product_cb = ttk.Combobox(box, textvariable=self.product_var,
                                       values=events.PRODUCT_LIST, width=30,
                                       state="readonly")
        self.product_cb.pack(fill=tk.X, padx=6, pady=4)
        self.product_cb.bind("<<ComboboxSelected>>", lambda e: self.product_changed())
        row = tk.Frame(box, bg=ui.CAVE)
        row.pack(fill=tk.X, padx=6, pady=(0, 6))
        tk.Label(row, text="Action:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        ttk.Combobox(row, textvariable=self.action_var, values=events.ACTIONS,
                     width=6, state="readonly").pack(side=tk.LEFT, padx=4)
        tk.Label(row, text="ETN:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=(8, 0))
        tk.Entry(row, textvariable=self.etn_var, width=6).pack(side=tk.LEFT, padx=4)

        # Event / Basics
        box = ui.dark_frame(f, "Event  ·  Basics")
        box.pack(fill=tk.X, padx=2, pady=4)
        self.loc_var = tk.StringVar(value=events.LOCATIONS[0])
        self.mot_var = tk.StringVar(value=events.MOTIONS[0])
        self.source_var = tk.StringVar(value="radar indicated")
        for label_text, var, values in (
                ("Loc", self.loc_var, events.LOCATIONS),
                ("Mot", self.mot_var, events.MOTIONS),
                ("Source", self.source_var,
                 ["radar indicated", "radar indicated rotation",
                  "observed", "spotter reports", "trained spotters"])):
            r = tk.Frame(box, bg=ui.CAVE)
            r.pack(fill=tk.X, padx=6, pady=2)
            tk.Label(r, text=label_text, bg=ui.CAVE, fg=ui.MUTED, width=7,
                     anchor="w", font=(ui.FONT, 8)).pack(side=tk.LEFT)
            ttk.Combobox(r, textvariable=var, values=values, width=28).pack(
                side=tk.LEFT)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(2, 6))
        tk.Label(r, text="UGC", bg=ui.CAVE, fg=ui.MUTED, width=7, anchor="w",
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.ugc_var = tk.StringVar(value="INZ001-INZ002")
        tk.Entry(r, textvariable=self.ugc_var, width=28).pack(side=tk.LEFT)

        # Hazard details
        box = ui.dark_frame(f, "Hazard Details")
        box.pack(fill=tk.X, padx=2, pady=4)
        self.hazard_details = tk.Text(box, height=5, width=32, wrap=tk.WORD,
                                      bg=ui.DARK, fg=ui.TEXT, insertbackground=ui.TEXT,
                                      font=(ui.MONO, 8), bd=0)
        self.hazard_details.pack(fill=tk.X, padx=6, pady=4)
        self.hazard_details.insert("1.0",
                                   "HAZARD...60 mph wind gusts and quarter size hail. "
                                   "SOURCE...Radar indicated. IMPACT...Expect damage "
                                   "to roofs, siding, and trees.")

        # Calls to action
        box = ui.dark_frame(f, "Calls to Action")
        box.pack(fill=tk.X, padx=2, pady=4)
        self.cta_text = tk.Text(box, height=5, width=32, wrap=tk.WORD,
                                bg=ui.DARK, fg=ui.TEXT, insertbackground=ui.TEXT,
                                font=(ui.MONO, 8), bd=0)
        self.cta_text.pack(fill=tk.X, padx=6, pady=4)
        self.cta_text.insert("1.0", events.HAZARDS["SVR"]["calls"][0])

        # Locations impacted / pathcast
        box = ui.dark_frame(f, "Locations Impacted  ·  Pathcast")
        box.pack(fill=tk.BOTH, expand=True, padx=2, pady=4)
        self.cities = tk.Listbox(box, height=5, bg=ui.DARK, fg=ui.TEXT,
                                 selectbackground=ui.BLUE, font=(ui.MONO, 8),
                                 bd=0, highlightthickness=0)
        self.cities.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        for c in events.CITIES["INZ001"]:
            self.cities.insert(tk.END, c)
        ui.button(box, "Generate WarnGen Text", self.generate_from_fields,
                  ui.GREEN).pack(fill=tk.X, padx=6, pady=(0, 6))

    def _build_editor(self, parent):
        head = tk.Frame(parent, bg=ui.PANEL)
        head.pack(fill=tk.X)
        tk.Label(head, text="KLOT  -  TEXT EDITOR", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 10, "bold")).pack(side=tk.LEFT, padx=8, pady=5)
        self.doc_title = tk.Label(head, text="New Text Message", bg=ui.PANEL,
                                  fg="#cfe3f5", font=(ui.FONT, 9))
        self.doc_title.pack(side=tk.LEFT, padx=6)
        for text, cmd, col in (("Send", self.dispatch, ui.GREEN),
                               ("Save", self.save_product, ui.STEEL),
                               ("Header", self.open_header_block, ui.BLUE),
                               ("Cancel", self.cancel, ui.RED)):
            ui.button(head, text, cmd, col, font=(ui.FONT, 8, "bold")).pack(
                side=tk.RIGHT, padx=3, pady=4)

        # AWIPS header strip
        strip = tk.Frame(parent, bg=ui.DARK)
        strip.pack(fill=tk.X)
        self.afos_var = tk.StringVar(value="AFOS Cmd: SVRLOT")
        self.wmo_var = tk.StringVar(value="WMO TTAAii: WUUS53")
        self.cccc_var = tk.StringVar(value="CCCC: KLOT")
        self.awips_var = tk.StringVar(value="AWIPS ID: SVRLOT")
        self.warngen_var = tk.StringVar(value="WarnGen: SVR")
        for var, col in ((self.afos_var, "#f7dc6f"), (self.wmo_var, "#8fd3ff"),
                         (self.cccc_var, "#a5e8b5"), (self.awips_var, "#f5b7d0"),
                         (self.warngen_var, "#ffd9a0")):
            tk.Label(strip, textvariable=var, bg=ui.DARK, fg=col,
                     font=(ui.MONO, 8, "bold")).pack(side=tk.LEFT, padx=8,
                                                     pady=2)
        tk.Label(strip, text="HazServices", bg=ui.DARK, fg=ui.MUTED,
                 font=(ui.MONO, 8)).pack(side=tk.RIGHT, padx=8)

        self.header_strip = tk.Text(parent, height=10, bg="#0b1622",
                                    fg="#9ec9ea", insertbackground=ui.TEXT,
                                    font=(ui.MONO, 9), bd=0, wrap=tk.NONE)
        self.header_strip.pack(fill=tk.X, padx=2, pady=(2, 0))

        wrapf = tk.Frame(parent, bg=ui.CAVE)
        wrapf.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.editor = ScrolledText(wrapf, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                                   insertbackground=ui.PRODUCT_BLUE,
                                   font=(ui.MONO, 10), wrap=tk.WORD,
                                   undo=True, bd=0, padx=6, pady=6)
        self.editor.pack(fill=tk.BOTH, expand=True)
        self.editor.bind("<Button-3>", self._editor_menu)
        self.editor.bind("<KeyRelease>", self._on_key)

        self._menu = tk.Menu(self, tearoff=0, bg=ui.CAVE, fg=ui.TEXT,
                             activebackground=ui.BLUE, activeforeground=ui.WHITE)
        for item in (("Cut", lambda: self._event("<<Cut>>")),
                     ("Copy", lambda: self._event("<<Copy>>")),
                     ("Paste", lambda: self._event("<<Paste>>")),
                     ("Clear", self.clear_text), "-",
                     ("Add Segment", self.add_segment),
                     ("Edit Segment", self.edit_segment),
                     ("Remove Segment", self.remove_segment),
                     ("Combine Segment", self.combine_segment), "-",
                     ("Add New Hazard Segment", self.add_hazard_segment),
                     ("Add Hazard to Existing Segment", self.add_to_segment)):
            if item == "-":
                self._menu.add_separator()
            else:
                label, cmd = item
                self._menu.add_command(label=label, command=cmd)

    def _editor_menu(self, event):
        try:
            self._menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._menu.grab_release()

    def _build_right(self, parent):
        tk.Label(parent, text="WARN GEN TOOLS", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 10, "bold"), pady=5).pack(fill=tk.X)
        box = ui.dark_frame(parent, "WFO LOT")
        box.pack(fill=tk.X, padx=2, pady=4)
        tk.Label(box, text="KLOT  ·  Chicago/Romeoville, IL\nNorthwest Indiana "
                           "county warning area", bg=ui.CAVE, fg="#8fd3ff",
                 justify=tk.LEFT, font=(ui.FONT, 8)).pack(anchor="w", padx=6,
                                                          pady=4)

        box = ui.dark_frame(parent, "Time  ·  Duration")
        box.pack(fill=tk.X, padx=2, pady=4)
        row = tk.Frame(box, bg=ui.CAVE)
        row.pack(fill=tk.X, padx=6, pady=3)
        tk.Label(row, text="Duration", bg=ui.CAVE, fg=ui.MUTED, width=9,
                 anchor="w", font=(ui.FONT, 8)).pack(side=tk.LEFT)
        ttk.Combobox(row, textvariable=self.duration_var, width=6,
                     values=["30", "45", "60", "90"]).pack(side=tk.LEFT)
        tk.Label(row, text="min", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=4)
        self.begins_var = tk.StringVar(value=tu.fmt_time())
        self.ends_var = tk.StringVar(value=tu.fmt_time(tu.add_minutes(tu.central_time(), 45)))
        for label_text, var in (("Begins", self.begins_var),
                                ("Ends", self.ends_var)):
            r = tk.Frame(box, bg=ui.CAVE)
            r.pack(fill=tk.X, padx=6, pady=2)
            tk.Label(r, text=label_text, bg=ui.CAVE, fg=ui.MUTED, width=9,
                     anchor="w", font=(ui.FONT, 8)).pack(side=tk.LEFT)
            tk.Entry(r, textvariable=var, width=18,
                     font=(ui.MONO, 8)).pack(side=tk.LEFT)

        box = ui.dark_frame(parent, "Create a Polygon")
        box.pack(fill=tk.X, padx=2, pady=4)
        ui.button(box, "Single Storm  (small circle)", self.poly_single,
                  ui.ORANGE).pack(fill=tk.X, padx=6, pady=2)
        ui.button(box, "Line of Storms  (small circles)", self.poly_line,
                  ui.ORANGE).pack(fill=tk.X, padx=6, pady=(0, 6))

        box = ui.dark_frame(parent, "Coordinates")
        box.pack(fill=tk.BOTH, expand=True, padx=2, pady=4)
        self.coords_text = tk.Text(box, height=6, bg=ui.DARK, fg="#a5e8b5",
                                   insertbackground=ui.TEXT, font=(ui.MONO, 8),
                                   bd=0)
        self.coords_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        self.coords_text.insert("1.0", "41.45 -87.20\n41.35 -87.20\n"
                                       "41.35 -87.05\n41.45 -87.05")
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        ui.button(r, "Paste to LAT...LON", self.paste_coords, ui.STEEL).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ui.button(r, "Restore UI", self.restore_ui, ui.GREY).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=2)

        box = ui.dark_frame(parent, "WarnGen Events")
        box.pack(fill=tk.X, padx=2, pady=(4, 8))
        self.event_count = tk.StringVar(value="There are 0 WarnGen events in effect.")
        tk.Label(box, textvariable=self.event_count, bg=ui.CAVE,
                 fg="#f7dc6f", font=(ui.FONT, 9, "bold"), wraplength=280,
                 justify=tk.LEFT).pack(anchor="w", padx=6, pady=6)
        ui.button(box, "WarnGen  /  WatchGen", self.app.open_warngen,
                  ui.RED).pack(fill=tk.X, padx=6, pady=(0, 6))

    def _build_status(self):
        bar = tk.Frame(self, bg=ui.PANEL, height=64)
        bar.pack(side=tk.BOTTOM, fill=tk.X)
        bar.pack_propagate(False)
        left = tk.Frame(bar, bg=ui.PANEL)
        left.pack(side=tk.LEFT, padx=8, pady=4)
        tk.Checkbutton(left, text="Auto-wrap", variable=self.wrap_on,
                       command=self.toggle_wrap, bg=ui.PANEL, fg=ui.TEXT,
                       selectcolor=ui.STEEL, activebackground=ui.PANEL,
                       activeforeground=ui.WHITE, font=(ui.FONT, 8)).pack(
            side=tk.LEFT)
        tk.Checkbutton(left, text="Lock text", variable=self.lock_on,
                       command=self.toggle_lock, bg=ui.PANEL, fg=ui.TEXT,
                       selectcolor=ui.STEEL, activebackground=ui.PANEL,
                       activeforeground=ui.WHITE, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=6)
        tk.Label(left, text="Wrap width", bg=ui.PANEL, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=(8, 2))
        self.wrap_width_var = tk.IntVar(value=int(self.cfg.get("wrap", 69)))
        tk.Spinbox(left, from_=40, to=100, width=4, textvariable=self.wrap_width_var,
                   command=self._wrap_width_changed).pack(side=tk.LEFT)
        self.status_var = tk.StringVar(value="Ready.")
        tk.Label(bar, textvariable=self.status_var, bg=ui.PANEL, fg="#a5e8b5",
                 font=(ui.MONO, 8)).pack(side=tk.LEFT, padx=12)

        right = tk.Frame(bar, bg=ui.PANEL)
        right.pack(side=tk.RIGHT, padx=8, pady=4)
        tk.Label(right, text="Live Voice Message:", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 9, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        ui.button(right, "WAV...", self.choose_live_wav, ui.STEEL).pack(side=tk.LEFT, padx=2)
        ui.button(right, "Record (TONOR USB)", self.record_live, ui.ORANGE).pack(
            side=tk.LEFT, padx=2)
        ui.button(right, "EAS: SAME x3 ▸ 1050 Hz ▸ Voice ▸ EOM x3",
                  self.send_live_eas, ui.RED, font=(ui.FONT, 8, "bold")).pack(
            side=tk.LEFT, padx=2)
        ui.button(right, "CUT", self.engine.cut, ui.GREY).pack(side=tk.LEFT, padx=2)
        self.live_var = tk.StringVar(value="no WAV selected")
        tk.Label(bar, textvariable=self.live_var, bg=ui.PANEL, fg="#f7dc6f",
                 font=(ui.MONO, 8)).pack(side=tk.RIGHT, padx=8)

    # ── editor operations ───────────────────────────────────────────────
    def _on_key(self, _e=None):
        if self.wrap_on.get() and not self.lock_on.get():
            self.after(1, self.auto_wrap)

    def auto_wrap(self):
        if self.lock_on.get():
            return
        width = int(self.wrap_width_var.get() or 69)
        raw = self.editor.get("1.0", "end-1c")
        lines = []
        changed = False
        for para in raw.split("\n"):
            if len(para) > width and para.strip():
                lines.extend(_wrap_para(para, width))
                changed = True
            else:
                lines.append(para)
        if changed:
            pos = self.editor.index(tk.INSERT)
            self.editor.delete("1.0", tk.END)
            self.editor.insert("1.0", "\n".join(lines))
            try:
                self.editor.mark_set(tk.INSERT, pos)
            except tk.TclError:
                pass

    def toggle_wrap(self):
        self.cfg["auto_wrap"] = self.wrap_on.get()
        if self.wrap_on.get():
            self.auto_wrap()
        self.status(f"Auto-wrap {'ON' if self.wrap_on.get() else 'OFF'}")

    def toggle_lock(self):
        self.cfg["lock_text"] = self.lock_on.get()
        self.editor.configure(state="disabled" if self.lock_on.get() else "normal")
        self.status(f"Text {'LOCKED' if self.lock_on.get() else 'UNLOCKED'}")

    def _wrap_width_changed(self):
        self.doc.wrap_width = int(self.wrap_width_var.get())
        self.cfg["wrap"] = self.doc.wrap_width
        self.auto_wrap()

    def set_wrap_width(self):
        from tkinter import simpledialog
        v = simpledialog.askinteger("Wrap width", "Characters per line:",
                                    initialvalue=self.wrap_width_var.get(),
                                    minvalue=40, maxvalue=100, parent=self)
        if v:
            self.wrap_width_var.set(v)
            self._wrap_width_changed()

    def reformat(self):
        self.pull_editor()
        self.doc.reformat(self.wrap_width_var.get())
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", self.doc.body)
        self.status("Text reformatted.")

    def clear_text(self):
        if self.lock_on.get():
            return
        self.editor.delete("1.0", tk.END)
        self.status("Editor cleared.")

    def insert_block(self, kind):
        if self.lock_on.get():
            self.status("Text is locked - unlock it first.")
            return
        self.pull_editor()
        block = self.doc.insert_block(kind)
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", self.doc.body)
        self.editor.see(tk.END)
        self.status(f"Inserted {kind}.")

    # ── segments ────────────────────────────────────────────────────────
    def _selected_text(self):
        try:
            return self.editor.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            return ""

    def add_segment(self):
        text = self._selected_text() or ""
        if not text:
            text = f"Segment {len(self.doc.segments) + 1}: "
        self.doc.add_segment(text)
        self.status(f"Segment added ({len(self.doc.segments)} total).")
        self.show_segments()

    def edit_segment(self):
        if not self.doc.segments:
            self.status("No segments to edit.")
            return
        self.show_segments(edit=True)

    def remove_segment(self):
        if not self.doc.segments:
            self.status("No segments.")
            return
        self.show_segments(remove=True)

    def combine_segment(self):
        if len(self.doc.segments) < 2:
            self.status("Need at least two segments to combine.")
            return
        merged = self.doc.combine_segments()
        self.status("Segments combined into one hazard segment.")
        self.editor.insert(tk.END, "\n\n" + merged)

    def add_hazard_segment(self):
        self.add_hazard(dialog=True)

    def add_to_segment(self):
        self.add_hazard(dialog=False)

    def add_hazard(self, dialog=True):
        win = tk.Toplevel(self)
        win.title("Build Hazard Segment  -  Weather Generator")
        ui.center(win, 560, 460)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text="BUILD HAZARD SEGMENT", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        frm = tk.Frame(win, bg=ui.CAVE)
        frm.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        tk.Label(frm, text="Hazard", bg=ui.CAVE, fg=ui.MUTED).pack(anchor="w")
        haz_var = tk.StringVar(value=events.PRODUCT_LIST[3])
        ttk.Combobox(frm, textvariable=haz_var, values=events.PRODUCT_LIST,
                     state="readonly").pack(fill=tk.X, pady=(0, 6))
        tk.Label(frm, text="Generator", bg=ui.CAVE, fg=ui.MUTED).pack(anchor="w")
        gen_var = tk.StringVar(value="WarnGen (Warning Generator)")
        ttk.Combobox(frm, textvariable=gen_var, state="readonly",
                     values=["WarnGen (Warning Generator)",
                             "WatchGen (Watch Generator)",
                             "Hazard Services (HazServices)"]).pack(
            fill=tk.X, pady=(0, 6))
        tk.Label(frm, text="Zones (UGC)", bg=ui.CAVE, fg=ui.MUTED).pack(anchor="w")
        zone_var = tk.StringVar(value=self.ugc_var.get())
        tk.Entry(frm, textvariable=zone_var).pack(fill=tk.X, pady=(0, 6))
        tk.Label(frm, text="Extra wording", bg=ui.CAVE, fg=ui.MUTED).pack(anchor="w")
        extra = tk.Text(frm, height=6, bg=ui.DARK, fg=ui.TEXT, bd=0,
                        insertbackground=ui.TEXT, font=(ui.MONO, 9))
        extra.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        def build():
            code = haz_var.get().split()[0]
            zones = [z for z in zone_var.get().replace(",", "-").split("-") if z]
            if "Watch" in gen_var.get():
                text = product_text.build_watch(code, zones)
            else:
                text = product_text.build_warning(
                    code, zones, duration=int(self.duration_var.get() or 45),
                    etn=int(self.etn_var.get() or 8), loc=self.loc_var.get(),
                    motion=self.mot_var.get())
            tail = extra.get("1.0", tk.END).strip()
            if tail:
                text = text + "\n\n" + tail
            if dialog:
                self.doc.add_segment(text)
            else:
                if self.doc.segments:
                    self.doc.edit_segment(len(self.doc.segments) - 1,
                                          self.doc.segments[-1] + "\n\n" + text)
                else:
                    self.doc.add_segment(text)
            self.editor.insert(tk.END, "\n\n" + text)
            self.status(f"Hazard segment built from {gen_var.get().split()[0]}.")
            win.destroy()
            self.refresh_alerts()

        ui.button(frm, "Build Segment", build, ui.GREEN).pack(fill=tk.X, pady=4)
        ui.button(frm, "Cancel", win.destroy, ui.RED).pack(fill=tk.X)

    def show_segments(self, edit=False, remove=False):
        win = tk.Toplevel(self)
        win.title("Hazard Segments")
        ui.center(win, 640, 420)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text="HAZARD SEGMENTS", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        lst = tk.Listbox(win, bg=ui.DARK, fg=ui.TEXT, font=(ui.MONO, 9),
                         selectbackground=ui.BLUE)
        lst.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        for i, s in enumerate(self.doc.segments, 1):
            lst.insert(tk.END, f"{i}. {s.splitlines()[0][:90]}")

        def act():
            sel = lst.curselection()
            if not sel:
                return
            i = sel[0]
            if remove:
                self.doc.remove_segment(i)
                win.destroy()
                self.status("Segment removed.")
            else:
                txt = tk.Text(win, height=8, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                              font=(ui.MONO, 9))
                txt.pack(fill=tk.BOTH, expand=True, padx=12)
                txt.insert("1.0", self.doc.segments[i])

                def save_seg():
                    self.doc.edit_segment(i, txt.get("1.0", tk.END).strip())
                    win.destroy()
                    self.status("Segment updated.")
                ui.button(win, "Save Segment", save_seg, ui.GREEN).pack(pady=6)
        ui.button(win, "Remove" if remove else "Edit",
                  act, ui.RED if remove else ui.BLUE).pack(pady=6)
        ui.button(win, "Close", win.destroy, ui.GREY).pack(pady=(0, 8))

    # ── product generation ──────────────────────────────────────────────
    def product_changed(self):
        code = self.product_var.get().split()[0]
        self.duration_var.set(str(events.default_duration(code)))
        self.doc.header = HeaderBlock.from_category(
            code, bbb=self.cfg.get("bbb", "NOR"),
            version=self.cfg.get("bbb_version", "A"),
            wsfo=self.cfg.get("wfo", "CHI"),
            designator=self.cfg.get("product_designator", "LOT"),
            addressee=self.cfg.get("addressee", "ALL"),
            etn=int(self.etn_var.get() or 8))
        self._sync_header_fields()
        self.status(f"Product set to {events.event_name(code)}.")

    def generate_from_fields(self):
        self.pull_editor()
        code = self.product_var.get().split()[0]
        zones = [z for z in self.ugc_var.get().replace(",", "-").split("-") if z]
        self.doc.zones = zones or self.doc.zones
        self.doc.header.category = code
        self.doc.header.action = self.action_var.get()
        try:
            self.doc.header.etn = int(self.etn_var.get())
        except ValueError:
            pass
        text = product_text.build_warning(
            code, zones, duration=int(self.duration_var.get() or 45),
            action=self.action_var.get(), etn=self.doc.header.etn,
            loc=self.loc_var.get(), motion=self.mot_var.get(),
            source=self.source_var.get(),
            cities=list(self.cities.get(0, tk.END)),
            calls_to_action=self.cta_text.get("1.0", tk.END).strip(),
            hazard_details=self.hazard_details.get("1.0", tk.END).strip())
        self.doc.body = text
        self._load_document_into_editor()
        self.refresh_alerts()
        self.status("WarnGen text generated into the editor.")

    def refresh_alerts(self):
        try:
            alerts = self.engine.station(self.sid_var.get()).active_alerts()
        except Exception:
            alerts = []
        self.event_count.set(products.alert_count_text(alerts))

    # ── hazard dialogs ──────────────────────────────────────────────────
    def open_hazards(self):
        self.app.open_hazards()

    def open_header_block(self):
        win = tk.Toplevel(self)
        win.title("AWIPS Header Block")
        ui.center(win, 460, 420)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text="AWIPS HEADER BLOCK", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        f = tk.Frame(win, bg=ui.CAVE)
        f.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)
        h = self.doc.header
        self.f_ttaaii = tk.Entry(f)
        self.f_cccc = tk.Entry(f)
        self.f_bbb = tk.StringVar(value=h.bbb)
        self.f_version = tk.StringVar(value=h.version)
        self.f_wsfo = tk.Entry(f)
        self.f_desig = tk.Entry(f)
        self.f_addr = tk.Entry(f)
        rows = [("WMO TTAAii", self.f_ttaaii, "WUUS53"),
                ("CCCC", self.f_cccc, "KLOT"),
                ("BBB", None, "NOR"),
                ("BBB Version", None, "A"),
                ("WSFO ID (Optional)", self.f_wsfo, "CHI"),
                ("Product Designator", self.f_desig, "LOT"),
                ("Addressee", self.f_addr, "ALL")]
        for label_text, widget, default in rows:
            r = tk.Frame(f, bg=ui.CAVE)
            r.pack(fill=tk.X, pady=3)
            tk.Label(r, text=label_text, bg=ui.CAVE, fg=ui.MUTED, width=20,
                     anchor="w").pack(side=tk.LEFT)
            if widget is not None:
                widget.configure(width=22)
                widget.pack(side=tk.LEFT)
            elif label_text == "BBB":
                ttk.Combobox(r, textvariable=self.f_bbb, width=20,
                             values=["NOR", "AAA", "RRR", "COR"]).pack(side=tk.LEFT)
            elif label_text == "BBB Version":
                ttk.Combobox(r, textvariable=self.f_version, width=20,
                             values=["A", "B", "C"]).pack(side=tk.LEFT)
        r = tk.Frame(f, bg=ui.CAVE)
        r.pack(fill=tk.X, pady=3)
        tk.Label(r, text="Product Category", bg=ui.CAVE, fg=ui.MUTED, width=20,
                 anchor="w").pack(side=tk.LEFT)
        cat = ttk.Combobox(r, values=events.PRODUCT_LIST, width=20,
                           state="readonly")
        cat.set(self.product_var.get())
        cat.pack(side=tk.LEFT)
        r = tk.Frame(f, bg=ui.CAVE)
        r.pack(fill=tk.X, pady=3)
        tk.Label(r, text="Action", bg=ui.CAVE, fg=ui.MUTED, width=20,
                 anchor="w").pack(side=tk.LEFT)
        act = ttk.Combobox(r, values=events.ACTIONS, width=20, state="readonly")
        act.set(self.action_var.get())
        act.pack(side=tk.LEFT)

        def enter():
            code = cat.get().split()[0]
            self.product_var.set(cat.get())
            self.action_var.set(act.get())
            self.doc.header = HeaderBlock(
                ttaaii=self.f_ttaaii.get().strip() or "WUUS53",
                cccc=self.f_cccc.get().strip() or "KLOT",
                bbb=self.f_bbb.get(), version=self.f_version.get(),
                wsfo=self.f_wsfo.get().strip() or "CHI",
                category=code, designator=self.f_desig.get().strip() or "LOT",
                addressee=self.f_addr.get().strip() or "ALL",
                action=act.get(), etn=int(self.etn_var.get() or 8))
            self.cfg.update(bbb=self.f_bbb.get(), bbb_version=self.f_version.get(),
                            wfo=self.f_wsfo.get().strip() or "CHI",
                            product_designator=self.f_desig.get().strip() or "LOT",
                            addressee=self.f_addr.get().strip() or "ALL")
            self._load_document_into_editor()
            win.destroy()
            self.status("AWIPS header applied - editor opened.")

        bar = tk.Frame(win, bg=ui.CAVE)
        bar.pack(fill=tk.X, padx=12, pady=8)
        ui.button(bar, "Enter  (open Text Editor)", enter, ui.GREEN).pack(
            side=tk.LEFT, padx=2)
        ui.button(bar, "Cancel", win.destroy, ui.RED).pack(side=tk.LEFT, padx=2)
        ui.button(bar, "Reset", lambda: (self.f_bbb.set("NOR"),
                                         self.f_version.set("A")),
                  ui.GREY).pack(side=tk.LEFT, padx=2)
        ui.button(bar, "Close", win.destroy, ui.GREY).pack(side=tk.RIGHT, padx=2)

    # ── polygons ────────────────────────────────────────────────────────
    def poly_single(self):
        self.app.open_polygon(mode="single")
        self.status("KLOT Polygon Tool - single storm (small circle) selected.")

    def poly_line(self):
        self.app.open_polygon(mode="line")
        self.status("KLOT Polygon Tool - line of storms selected.")

    def paste_coords(self):
        raw = self.coords_text.get("1.0", tk.END).strip()
        pts = []
        for line in raw.splitlines():
            parts = line.replace(",", " ").split()
            if len(parts) >= 2:
                try:
                    pts.append((float(parts[0]), float(parts[1])))
                except ValueError:
                    continue
        if not pts:
            self.status("No coordinates to paste.")
            return
        line = product_text.lat_lon_line(pts)
        self.pull_editor()
        body = self.doc.body
        if "LAT...LON" in body:
            import re
            body = re.sub(r"LAT\.\.\.LON[^\n]*", line, body)
        else:
            body = body + "\n\n" + line
        self.doc.body = body
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", body)
        self.status("Coordinates pasted into LAT...LON.")

    def restore_ui(self):
        for w in (self.left, self.right):
            if not w.winfo_ismapped():
                w.pack(side=tk.LEFT if w is self.left else tk.RIGHT,
                       fill=tk.Y, padx=(0, 6) if w is self.left else (6, 0),
                       before=None)
        self.status("UI restored - AWIPS WarnGen Tools shown on the right.")

    # ── database search ─────────────────────────────────────────────────
    def _search_typed(self, *_):
        if self._search_job:
            try:
                self.after_cancel(self._search_job)
            except Exception:
                pass
        self._search_job = self.after(450, self.auto_search)

    def auto_search(self):
        q = self.search_var.get().strip()
        if len(q) < 2:
            return
        hit = self._match_event(q)
        if hit:
            label = next((p for p in events.PRODUCT_LIST
                          if p.startswith(hit)), None)
            if label:
                self.product_var.set(label)
                self.product_changed()
                self.status(f"IEM/VTEC match: {hit} {events.event_name(hit)} "
                            f"({self.etn_var.get()})")

    def _match_event(self, q):
        q = q.upper()
        for code in events.EVENTS:
            if q == code or f"{code}LOT" in q or f"{code}-" in q:
                return code
        for code, name in events.EAS_EVENTS.items():
            if name.upper() in q:
                return code
        return None

    def search_messages(self):
        q = self.search_var.get().strip()
        win = tk.Toplevel(self)
        win.title("Database Search  -  IEM / VTEC Messages")
        ui.center(win, 940, 560)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text=f"DATABASE SEARCH   ·   query: {q or '(all)'}",
                 bg=ui.PANEL, fg=ui.WHITE, font=(ui.FONT, 10, "bold"),
                 pady=6).pack(fill=tk.X)
        cols = [("time", "Time (CST/CDT)", 140), ("product", "AWIPS", 90),
                ("title", "Message", 300), ("action", "Action", 70),
                ("vtec", "VTEC", 260)]
        tree, bar = ui.tree(win, cols, height=14)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0), pady=8)
        bar.pack(side=tk.LEFT, fill=tk.Y, pady=8)
        rows = self.app.search_messages(q)
        for r in rows:
            tree.insert("", tk.END, values=(r["time"], r["product"], r["title"],
                                            r["action"], r["vtec"]))
        bottom = tk.Frame(win, bg=ui.CAVE)
        bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=6)
        ui.button(bottom, "Load into Editor", lambda: self._load_search(tree),
                  ui.GREEN).pack(side=tk.LEFT, padx=2)
        ui.button(bottom, "Close", win.destroy, ui.RED).pack(side=tk.RIGHT, padx=2)
        tk.Label(bottom, text=f"{len(rows)} message(s) from the LOTWPS / LOTIEM "
                             "database", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=10)

    def _load_search(self, tree):
        sel = tree.selection()
        if not sel:
            return
        vals = tree.item(sel[0], "values")
        msg = next((m for m in self.app.message_db
                    if m["product"] == vals[1] and m["title"] == vals[2]), None)
        if not msg:
            return
        self.doc.body = msg.get("body", "")
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", self.doc.body)
        self.status(f"Loaded {vals[1]} from the database.")

    # ── dispatch ────────────────────────────────────────────────────────
    def dispatch(self):
        self.pull_editor()
        self.doc.body = self.editor.get("1.0", tk.END).rstrip("\n")
        self.doc.sid = self.sid_var.get()
        self.doc.zones = [z for z in self.ugc_var.get().replace(",", "-").split("-")
                          if z] or self.doc.zones
        opts = self.app.ask_dispatch_options(self)
        if opts is None:
            return
        rec = self.app.dispatcher.dispatch(self.doc, **opts)
        self.app.after_dispatch(rec)
        self.status(f"Dispatched {rec['product']} -> "
                    f"{', '.join(rec['targets']) or 'nowhere'}")
        self.refresh_alerts()

    def quick_send(self, target):
        self.pull_editor()
        kw = dict(to_bmh=target == "bmh", to_email=False,
                  to_iembot=target == "iembot",
                  to_websites=target == "web",
                  stations=[self.sid_var.get()])
        rec = self.app.dispatcher.dispatch(self.doc, **kw)
        self.app.after_dispatch(rec)
        self.status(f"Sent {rec['product']} to {', '.join(rec['targets'])}")

    def save_product(self):
        self.pull_editor()
        txt, js = self.doc.save()
        self.status(f"Saved {txt.name}")
        messagebox.showinfo("Saved", f"Product saved:\n{txt}\n{js}", parent=self)

    def cancel(self):
        if messagebox.askyesno("Cancel", "Discard the current text and start "
                                          "a new product?", parent=self):
            self.doc = self._new_document(self.product_var.get().split()[0])
            self._load_document_into_editor()
            self.status("Document discarded.")

    def read_product(self):
        self.pull_editor()
        text = self.editor.get("1.0", tk.END).strip()
        if text:
            self.app.say_async(text)
            self.status("Reading with VoiceText Paul...")

    # ── live voice ──────────────────────────────────────────────────────
    def choose_live_wav(self):
        p = filedialog.askopenfilename(
            title="Live voice WAV", initialdir=str(DATA),
            filetypes=[("WAV audio", "*.wav"), ("All files", "*.*")])
        if p:
            self.live_wav = p
            info = audio.wav_info(p)
            self.live_var.set(f"{Path(p).name}  {info['seconds']:.1f}s")
            self.status(f"Live WAV loaded: {Path(p).name}")

    def record_live(self):
        from tkinter import simpledialog
        secs = simpledialog.askinteger(
            "Record Live Voice", "Seconds to record (TONOR USB Microphone):",
            initialvalue=20, minvalue=2, maxvalue=300, parent=self)
        if not secs:
            return
        self.status("Recording...")
        self.live_var.set("recording...")

        def run():
            try:
                path = self.engine.record_live(secs)
                self.after(0, lambda: self._recorded(path))
            except Exception as exc:
                self.after(0, lambda: self._record_failed(exc))
        threading.Thread(target=run, daemon=True).start()

    def _recorded(self, path):
        self.live_wav = str(path)
        info = audio.wav_info(path)
        self.live_var.set(f"{Path(path).name}  {info['seconds']:.1f}s")
        self.status(f"Recorded {info['seconds']:.1f}s to {Path(path).name}")

    def _record_failed(self, exc):
        self.live_var.set("recording failed")
        messagebox.showerror("Record", str(exc), parent=self)

    def send_live_eas(self):
        code = self.product_var.get().split()[0]
        zones = [z for z in self.ugc_var.get().replace(",", "-").split("-") if z]
        alert = Alert(code, zones or ["INZ001"], action=self.action_var.get(),
                      duration=int(self.duration_var.get() or 45),
                      sid=self.sid_var.get(), etn=int(self.etn_var.get() or 8))
        self.status("EAS sequence: SAME x3 -> 1050 Hz -> voice -> EOM x3")
        threading.Thread(target=self.app.transmit, args=(self.sid_var.get(),
                                                         alert, self.live_wav),
                         daemon=True).start()
        self.refresh_alerts()

    def open_compose(self):
        self.app.open_compose()

    def open_live_voice(self):
        self.app.open_live_voice()

    # ── misc ────────────────────────────────────────────────────────────
    def status(self, msg):
        self.status_var.set(f"{tu.fmt_time()}  {msg}")
        self.app.log(msg)

    def _close(self):
        self.cfg.update(station=self.sid_var.get(), voice=self.voice_var.get(),
                        operational=self.operational.get(),
                        auto_wrap=self.wrap_on.get(),
                        lock_text=self.lock_on.get(),
                        wrap=int(self.wrap_width_var.get()))
        try:
            save_settings(self.cfg)
        except Exception:
            pass
        self.destroy()


def _wrap_para(para, width):
    out, line = [], ""
    for word in para.split(" "):
        if len(line) + len(word) + 1 > width and line:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        out.append(line)
    return out
