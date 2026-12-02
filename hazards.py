"""
Hazard Services (HazServices): the unified hazard dialogue for the KLOT
county warning area.  Lists what is in effect, builds a new hazard from the
event catalogue and sends it to WarnGen / BMH.
"""

import tkinter as tk
from tkinter import ttk

from . import events, product_text
from . import timeutil as tu
from . import ui
from .config import UGC_CODES
from .engine import Alert


class HazServices(tk.Toplevel):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.title("Hazard Services  -  HazServices  -  WFO LOT")
        ui.center(self, 1120, 700)
        self.configure(bg=ui.CAVE)

        tk.Label(self, text="HAZARD SERVICES (HazServices)   ·   KLOT   ·   "
                            "Chicago/Romeoville, IL   ·   Northwest Indiana",
                 bg=ui.PANEL, fg=ui.WHITE, font=(ui.FONT, 11, "bold"),
                 pady=8).pack(fill=tk.X)
        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        # hazard catalogue
        left = ui.dark_frame(body, "Hazard Catalogue")
        left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        self.haz_var = tk.StringVar(value=events.PRODUCT_LIST[3])
        lb = tk.Listbox(left, height=22, width=34, bg=ui.DARK, fg=ui.TEXT,
                        selectbackground=ui.BLUE, font=(ui.MONO, 9), bd=0)
        lb.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        for item in events.PRODUCT_LIST:
            lb.insert(tk.END, item)
        lb.bind("<<ListboxSelect>>", lambda e: self.haz_var.set(
            lb.get(lb.curselection()[0])))

        mid = ui.dark_frame(body, "Hazard Details")
        mid.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 8))
        r = tk.Frame(mid, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(r, text="Event", bg=ui.CAVE, fg=ui.MUTED, width=12,
                 anchor="w").pack(side=tk.LEFT)
        ttk.Combobox(r, textvariable=self.haz_var, values=events.PRODUCT_LIST,
                     state="readonly", width=32).pack(side=tk.LEFT)
        self.zone_vars = {}
        zf = tk.Frame(mid, bg=ui.CAVE)
        zf.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(zf, text="Zones", bg=ui.CAVE, fg=ui.MUTED).pack(anchor="w")
        grid = tk.Frame(zf, bg=ui.CAVE)
        grid.pack(anchor="w")
        for i, z in enumerate(UGC_CODES):
            v = tk.BooleanVar(value=z in ("INZ001", "INZ002"))
            self.zone_vars[z] = v
            tk.Checkbutton(grid, text=z, variable=v, bg=ui.CAVE, fg=ui.TEXT,
                           selectcolor=ui.STEEL, activebackground=ui.CAVE,
                           activeforeground=ui.WHITE,
                           font=(ui.MONO, 8)).grid(row=i // 3, column=i % 3,
                                                   sticky="w", padx=2)
        r = tk.Frame(mid, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(r, text="ETN", bg=ui.CAVE, fg=ui.MUTED, width=12,
                 anchor="w").pack(side=tk.LEFT)
        self.etn = tk.StringVar(value="0008")
        tk.Entry(r, textvariable=self.etn, width=8).pack(side=tk.LEFT)
        tk.Label(r, text="Duration", bg=ui.CAVE, fg=ui.MUTED).pack(
            side=tk.LEFT, padx=(12, 2))
        self.duration = tk.StringVar(value="45")
        tk.Entry(r, textvariable=self.duration, width=6).pack(side=tk.LEFT)
        tk.Label(r, text="min", bg=ui.CAVE, fg=ui.MUTED).pack(side=tk.LEFT, padx=2)
        tk.Label(mid, text="Description", bg=ui.CAVE, fg=ui.MUTED).pack(
            anchor="w", padx=8)
        self.desc = tk.Text(mid, height=12, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                            font=(ui.MONO, 9), wrap=tk.WORD)
        self.desc.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))
        self.desc.insert("1.0", events.HAZARDS["SVR"]["calls"][0])
        bar = tk.Frame(mid, bg=ui.CAVE)
        bar.pack(fill=tk.X, padx=8, pady=(0, 8))
        ui.button(bar, "Preview Product", self.preview, ui.STEEL).pack(
            side=tk.LEFT, padx=2)
        ui.button(bar, "Issue to WarnGen + BMH", self.issue, ui.RED).pack(
            side=tk.LEFT, padx=2)
        ui.button(bar, "Send to Text Editor", self.to_editor, ui.BLUE).pack(
            side=tk.LEFT, padx=2)

        # active hazards
        right = ui.dark_frame(body, "Active Hazards")
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        cols = [("sid", "Station", 60), ("id", "ID", 70), ("name", "Hazard", 180),
                ("action", "Action", 60), ("exp", "Expires", 120)]
        self.tree, sb = ui.tree(right, cols, height=16)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=6)
        sb.pack(side=tk.LEFT, fill=tk.Y, pady=6)
        ui.button(right, "Refresh", self.refresh, ui.STEEL).pack(
            fill=tk.X, padx=6, pady=(0, 6))
        self.preview_win = None
        self.refresh()

    def zones(self):
        return [z for z, v in self.zone_vars.items() if v.get()]

    def code(self):
        return self.haz_var.get().split()[0]

    def preview(self):
        code = self.code()
        text = product_text.build_warning(
            code, self.zones(), duration=int(self.duration.get() or 45),
            etn=int(self.etn.get() or 8),
            calls_to_action=self.desc.get("1.0", tk.END).strip())
        if self.preview_win and self.preview_win.winfo_exists():
            self.preview_win.destroy()
        self.preview_win = tk.Toplevel(self)
        self.preview_win.title(f"Preview  -  {code}")
        ui.center(self.preview_win, 760, 560)
        self.preview_win.configure(bg=ui.CAVE)
        txt = tk.Text(self.preview_win, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                      font=(ui.MONO, 9), wrap=tk.WORD)
        txt.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        txt.insert("1.0", text)

    def issue(self):
        code = self.code()
        zones = self.zones() or ["INZ001"]
        for sid in self.app.cfg.get("transmitter_group", {"WXJ75": True,
                                                          "KBB58": True}):
            if not self.app.cfg.get("transmitter_group", {}).get(sid, True):
                continue
            tx = self.engine.station(sid)
            alert = Alert(code, zones, sid=sid,
                          duration=int(self.duration.get() or 45),
                          etn=int(self.etn.get() or 8),
                          text=self.desc.get("1.0", tk.END).strip())
            tx.add_alert(alert)
            self.app.transmit(sid, alert)
        self.refresh()
        self.app.log(f"HazServices issued {code} for {', '.join(zones)}")

    def to_editor(self):
        self.app.open_text_editor()
        ws = self.app.workstation
        if ws:
            ws.doc.body = product_text.build_warning(
                self.code(), self.zones(),
                duration=int(self.duration.get() or 45),
                etn=int(self.etn.get() or 8),
                calls_to_action=self.desc.get("1.0", tk.END).strip())
            ws._load_document_into_editor()

    def refresh(self):
        try:
            self.tree.delete(*self.tree.get_children())
            for sid, tx in self.engine.transmitters.items():
                for a in tx.alerts:
                    self.tree.insert("", tk.END, values=(
                        sid, f"{a.code}{a.etn:04d}", a.name, a.action,
                        tu.fmt_time(a.expires)))
            self.after(5000, self.refresh)
        except tk.TclError:
            pass
