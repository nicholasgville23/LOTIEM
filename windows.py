"""
Compose & Dispatch windows: New Text Message, New Live Voice Message,
Broadcast Cycle editor, Live Queue, Static Messages, Sent Alerts and the
Settings page (Text_Workstation_Settings JSON).
"""

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import audio, events, products
from . import timeutil as tu
from . import ui
from .config import DATA, STATIONS, save_settings
from .document import HeaderBlock, ProductDocument
from .engine import Alert


class ComposeWindow(tk.Toplevel):
    """Compose and Dispatch: New Text Message (read by VoiceText Paul)."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.title("Compose and Dispatch  -  New Text Message  -  KLOT LOTWPS")
        ui.center(self, 980, 700)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="NEW TEXT MESSAGE   ·   KLOT - TEXT EDITOR",
                 bg=ui.PANEL, fg=ui.WHITE, font=(ui.FONT, 11, "bold"),
                 pady=8).pack(fill=tk.X)

        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # message options
        box = ui.dark_frame(body, "Message Options")
        box.pack(fill=tk.X)
        self.opts = {}
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=4)
        for label, key, default in (("Send to BMH", "send_bmh", True),
                                    ("Send to Email", "send_email", False),
                                    ("Send to IEMBOT", "send_iembot", True),
                                    ("Send to Websites & Outlets", "send_websites", True),
                                    ("Wrap chat edits (character)", "wrap_chars", True)):
            v = tk.BooleanVar(value=self.app.cfg.get(key, default))
            self.opts[key] = v
            tk.Checkbutton(r, text=label, variable=v, bg=ui.CAVE, fg=ui.TEXT,
                           selectcolor=ui.STEEL, activebackground=ui.CAVE,
                           activeforeground=ui.WHITE,
                           font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=6)

        # header block
        box = ui.dark_frame(body, "AWIPS Header Block  (Editor Mode)")
        box.pack(fill=tk.X, pady=4)
        self.h = HeaderBlock.from_category("SVR", bbb=self.app.cfg.get("bbb", "NOR"))
        grid = tk.Frame(box, bg=ui.CAVE)
        grid.pack(fill=tk.X, padx=8, pady=4)
        self.fields = {}
        specs = [("TTAAii", "ttaaii", self.h.ttaaii, 10),
                 ("CCCC", "cccc", self.h.cccc, 6),
                 ("BBB", "bbb", self.h.bbb, 5),
                 ("Version", "version", self.h.version, 3),
                 ("WSFO ID", "wsfo", self.h.wsfo, 5),
                 ("Designator", "designator", self.h.designator, 5),
                 ("Addressee", "addressee", self.h.addressee, 6)]
        for i, (label, key, val, width) in enumerate(specs):
            tk.Label(grid, text=label, bg=ui.CAVE, fg=ui.MUTED,
                     font=(ui.FONT, 8)).grid(row=0, column=i * 2, padx=(6, 2),
                                             sticky="e")
            var = tk.StringVar(value=val)
            self.fields[key] = var
            tk.Entry(grid, textvariable=var, width=width).grid(row=0, column=i * 2 + 1)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=(0, 6))
        tk.Label(r, text="Product Category", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.category = tk.StringVar(value="SVR  Severe Thunderstorm Warning")
        ttk.Combobox(r, textvariable=self.category, values=events.PRODUCT_LIST,
                     width=32, state="readonly").pack(side=tk.LEFT, padx=4)
        ui.button(r, "Enter  (build header)", self.enter_mode, ui.GREEN).pack(
            side=tk.LEFT, padx=6)
        tk.Label(r, text="Addressee: ALL", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=6)

        # editor
        self.editor = tk.Text(body, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                              insertbackground=ui.PRODUCT_BLUE,
                              font=(ui.MONO, 10), wrap=tk.WORD, undo=True,
                              bd=0, padx=6, pady=6)
        self.editor.pack(fill=tk.BOTH, expand=True, pady=4)
        self.enter_mode()

        bar = tk.Frame(body, bg=ui.CAVE)
        bar.pack(fill=tk.X, pady=4)
        for text, cmd, col in (("Read (VoiceText Paul)", self.read, ui.BLUE),
                               ("Wrap lines", self.wrap, ui.STEEL),
                               ("Save", self.save, ui.STEEL),
                               ("Dispatch", self.dispatch, ui.GREEN),
                               ("Cancel", self.destroy, ui.RED)):
            ui.button(bar, text, cmd, col).pack(side=tk.LEFT, padx=2)

    def header(self):
        code = self.category.get().split()[0]
        return HeaderBlock(
            ttaaii=self.fields["ttaaii"].get(), cccc=self.fields["cccc"].get(),
            bbb=self.fields["bbb"].get(), version=self.fields["version"].get(),
            wsfo=self.fields["wsfo"].get(), category=code,
            designator=self.fields["designator"].get(),
            addressee=self.fields["addressee"].get(), etn=8)

    def enter_mode(self):
        h = self.header()
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", "\n".join(h.lines()) + "\n" + "-" * 25 + "\n\n")

    def wrap(self):
        raw = self.editor.get("1.0", "end-1c")
        import textwrap
        out = "\n".join(textwrap.fill(p, 69) if p.strip() else p
                        for p in raw.split("\n"))
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", out)

    def read(self):
        text = self.editor.get("1.0", tk.END).strip()
        if text:
            self.app.say_async(text)

    def save(self):
        doc = ProductDocument(header=self.header(),
                              body=self.editor.get("1.0", tk.END))
        txt, js = doc.save()
        self.app.log(f"Saved {txt.name}")

    def dispatch(self):
        h = self.header()
        doc = ProductDocument(header=h, body=self.editor.get("1.0", tk.END))
        rec = self.app.dispatcher.dispatch(
            doc, to_bmh=self.opts["send_bmh"].get(),
            to_email=self.opts["send_email"].get(),
            to_iembot=self.opts["send_iembot"].get(),
            to_websites=self.opts["send_websites"].get())
        self.app.after_dispatch(rec)
        self.destroy()


class LiveVoiceWindow(tk.Toplevel):
    """New Live Voice Message: record or attach a WAV and cut it in."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.wav = None
        self.title("New Live Voice Message  -  KLOT LOTWPS")
        ui.center(self, 760, 560)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="NEW LIVE VOICE MESSAGE", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        tk.Label(body, text="Script (read by VoiceText Paul):", bg=ui.CAVE,
                 fg=ui.MUTED, font=(ui.FONT, 8)).pack(anchor="w")
        self.script = tk.Text(body, height=8, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                              font=(ui.MONO, 9), wrap=tk.WORD)
        self.script.pack(fill=tk.BOTH, expand=True, pady=4)
        self.script.insert("1.0", "You are listening to NOAA Weather Radio, "
                                  "W X J 75, serving Porter Township, "
                                  "Val paraiso, Chesterton, and Portage.")

        tk.Label(body, text="WAV audio file:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(anchor="w", pady=(6, 0))
        r = tk.Frame(body, bg=ui.CAVE)
        r.pack(fill=tk.X, pady=2)
        self.path_var = tk.StringVar(value="(none)")
        tk.Entry(r, textvariable=self.path_var, font=(ui.MONO, 8)).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ui.button(r, "Browse", self.browse, ui.STEEL).pack(side=tk.LEFT, padx=2)
        ui.button(r, "Record 20s", self.record, ui.ORANGE).pack(side=tk.LEFT, padx=2)

        r = tk.Frame(body, bg=ui.CAVE)
        r.pack(fill=tk.X, pady=(6, 2))
        tk.Label(r, text="Station", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.sid = tk.StringVar(value="WXJ75")
        ttk.Combobox(r, textvariable=self.sid, values=list(STATIONS), width=8,
                     state="readonly").pack(side=tk.LEFT, padx=4)
        tk.Label(r, text="Product", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=(10, 2))
        self.product = tk.StringVar(value="SPS  Special Weather Statement")
        ttk.Combobox(r, textvariable=self.product, values=events.PRODUCT_LIST,
                     width=30, state="readonly").pack(side=tk.LEFT)

        bar = tk.Frame(body, bg=ui.CAVE)
        bar.pack(fill=tk.X, pady=6)
        for text, cmd, col in (("Speak Script", self.speak, ui.BLUE),
                               ("Play WAV", self.play, ui.STEEL),
                               ("EAS: SAME x3 ▸ 1050 Hz ▸ Voice/WAV ▸ EOM x3",
                                self.interrupt, ui.RED),
                               ("CUT", self.app.stop_audio, ui.GREY),
                               ("Close", self.destroy, ui.GREY)):
            ui.button(bar, text, cmd, col, font=(ui.FONT, 8, "bold")).pack(
                side=tk.LEFT, padx=2)
        self.status = tk.StringVar(value="Ready.")
        tk.Label(body, textvariable=self.status, bg=ui.CAVE, fg="#a5e8b5",
                 font=(ui.MONO, 8)).pack(anchor="w")

    def browse(self):
        p = filedialog.askopenfilename(initialdir=str(DATA / "recordings"),
                                       filetypes=[("WAV audio", "*.wav")])
        if p:
            self.wav = p
            info = audio.wav_info(p)
            self.path_var.set(f"{p}  ({info['seconds']:.1f}s)")

    def record(self):
        self.status.set("Recording 20 seconds from the TONOR USB microphone...")

        def run():
            try:
                path = self.engine.record_live(20)
                self.wav = str(path)
                info = audio.wav_info(path)
                self.after(0, lambda: self.status.set(
                    f"Recorded {info['seconds']:.1f}s -> {Path(path).name}"))
                self.after(0, lambda: self.path_var.set(
                    f"{path}  ({info['seconds']:.1f}s)"))
            except Exception as exc:
                self.after(0, lambda: self.status.set(f"Recording failed: {exc}"))
        threading.Thread(target=run, daemon=True).start()

    def speak(self):
        self.app.say_async(self.script.get("1.0", tk.END).strip())

    def play(self):
        if self.wav:
            self.app.play(self.wav)

    def interrupt(self):
        code = self.product.get().split()[0]
        zones = self.engine.station(self.sid.get()).meta["ugc"]
        alert = Alert(code, zones, sid=self.sid.get(), etn=8,
                      text=self.script.get("1.0", tk.END).strip())
        self.app.transmit(self.sid.get(), alert, self.wav)


class CycleEditor(tk.Toplevel):
    """Broadcast Cycles: mode, entries, static messages and the live queue."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.title("BMH Broadcast Cycles  -  KLOT LOTIEM TEXT WORKSTATION")
        ui.center(self, 1160, 780)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="BROADCAST CYCLES", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)

        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)
        left = tk.Frame(body, bg=ui.CAVE, width=460)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)
        right = tk.Frame(body, bg=ui.CAVE)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))

        # mode
        box = ui.dark_frame(left, "Broadcast Mode")
        box.pack(fill=tk.X, pady=3)
        self.sid = tk.StringVar(value="WXJ75")
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=4)
        tk.Label(r, text="Station", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        cb = ttk.Combobox(r, textvariable=self.sid, values=list(STATIONS),
                          width=8, state="readonly")
        cb.pack(side=tk.LEFT, padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        self.mode = tk.StringVar(value="General")
        mcb = ttk.Combobox(box, textvariable=self.mode,
                           values=products.BROADCAST_MODES, state="readonly")
        mcb.pack(fill=tk.X, padx=6, pady=4)
        mcb.bind("<<ComboboxSelected>>", lambda e: self.set_mode())
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        ui.button(r, "NEW MODE", self.new_mode, ui.BLUE, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "DELETE MODE", self.delete_mode, ui.RED, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "RESET MODE", self.reset_mode, ui.GREY, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)

        # available entries
        box = ui.dark_frame(left, "Available Entries  --- SPECIAL ---")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        self.available = tk.Listbox(box, height=10, bg=ui.DARK, fg=ui.TEXT,
                                    font=(ui.MONO, 8), selectbackground=ui.BLUE,
                                    bd=0)
        self.available.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        for item in (products.SPECIAL_ENTRIES + products.STATIC_IDS +
                     [f"@PRODUCT:{p}" for p in products.PRODUCT_IDS]):
            self.available.insert(tk.END, item)
        self.available.bind("<Double-1>", lambda e: self.add_entry())
        ui.button(box, "Add to Cycle ▶", self.add_entry, ui.GREEN).pack(
            fill=tk.X, padx=6, pady=(0, 6))

        # cycle order
        box = ui.dark_frame(left, "Cycle Order")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        self.order = tk.Listbox(box, height=10, bg=ui.DARK, fg=ui.TEXT,
                                font=(ui.MONO, 8), selectbackground=ui.BLUE,
                                bd=0)
        self.order.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        ui.button(r, "◀ Remove", self.remove_entry, ui.RED, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "▲", lambda: self.move(-1), ui.STEEL, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "▼", lambda: self.move(1), ui.STEEL, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "Read", self.read_selected, ui.GREEN, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)

        # static messages
        box = ui.dark_frame(right, "Static Messages")
        box.pack(fill=tk.X, pady=3)
        self.static = tk.StringVar(value=products.STATIC_IDS[5])
        cb = ttk.Combobox(box, textvariable=self.static,
                          values=products.STATIC_IDS, state="readonly")
        cb.pack(fill=tk.X, padx=6, pady=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.preview_static())
        self.static_text = tk.Text(box, height=6, bg=ui.DARK, fg="#a5e8b5",
                                   font=(ui.MONO, 8), wrap=tk.WORD, bd=0)
        self.static_text.pack(fill=tk.X, padx=6, pady=(0, 6))
        self.preview_static()

        # live queue
        box = ui.dark_frame(right, "Live Queue")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        self.queue = tk.Listbox(box, height=10, bg=ui.DARK, fg=ui.TEXT,
                                font=(ui.MONO, 8), selectbackground=ui.BLUE,
                                bd=0)
        self.queue.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        for item in (products.STATIC_IDS + ["FORECAST", "OBSERVATIONS"]):
            self.queue.insert(tk.END, item)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        self.queue_len = tk.StringVar(value="Queue Length: 0")
        tk.Label(r, textvariable=self.queue_len, bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.MONO, 8)).pack(side=tk.LEFT)
        for text, cmd, col in (("REFRESH NOW", self.refresh, ui.STEEL),
                               ("READ SELECTED NOW", self.read_queue, ui.GREEN),
                               ("LOOP SELECTED", self.loop_selected, ui.BLUE),
                               ("STOP LOOP", self.stop_loop, ui.RED)):
            ui.button(r, text, cmd, col, font=(ui.FONT, 8)).pack(side=tk.RIGHT,
                                                                padx=1)
        self.looping = False
        self.refresh()

    # -- cycle editing ---------------------------------------------------
    def tx(self):
        return self.engine.station(self.sid.get())

    def refresh(self):
        tx = self.tx()
        self.mode.set(tx.mode)
        self.order.delete(0, tk.END)
        for i, entry in enumerate(tx.entry_list(), 1):
            self.order.insert(tk.END, f"{i}. {entry}")
        self.queue_len.set(f"Queue Length: {len(tx.queue)}")

    def set_mode(self):
        self.tx().set_mode(self.mode.get())
        self.refresh()

    def add_entry(self):
        sel = self.available.curselection()
        if not sel:
            return
        entry = self.available.get(sel[0])
        tx = self.tx()
        tx.modes.setdefault(tx.mode, []).append(entry)
        tx.entries = list(tx.modes[tx.mode])
        self.refresh()

    def remove_entry(self):
        sel = self.order.curselection()
        if not sel:
            return
        tx = self.tx()
        entries = tx.modes.get(tx.mode, [])
        if 0 <= sel[0] < len(entries):
            entries.pop(sel[0])
        tx.entries = list(entries)
        self.refresh()

    def move(self, delta):
        sel = self.order.curselection()
        if not sel:
            return
        i = sel[0]
        tx = self.tx()
        entries = tx.modes.get(tx.mode, [])
        j = i + delta
        if 0 <= j < len(entries):
            entries[i], entries[j] = entries[j], entries[i]
        tx.entries = list(entries)
        self.refresh()
        self.order.selection_set(j)

    def new_mode(self):
        from tkinter import simpledialog
        name = simpledialog.askstring("New Mode", "Mode name:", parent=self)
        if name:
            self.tx().modes[name] = ["@AUTO_ID", "STATION_ID"]
            self.mode.set(name)
            self.tx().set_mode(name)
            self.refresh()

    def delete_mode(self):
        tx = self.tx()
        if self.mode.get() in tx.modes and len(tx.modes) > 1:
            tx.modes.pop(self.mode.get())
            tx.set_mode(next(iter(tx.modes)))
            self.refresh()

    def reset_mode(self):
        tx = self.tx()
        tx.modes[tx.mode] = list(products.MODE_SCRIPTS.get(tx.mode, ["@AUTO_ID"]))
        tx.entries = list(tx.modes[tx.mode])
        self.refresh()

    def preview_static(self):
        text = products.static_message(self.static.get(), self.sid.get())
        self.static_text.delete("1.0", tk.END)
        self.static_text.insert("1.0", text)

    def read_selected(self):
        sel = self.order.curselection()
        if not sel:
            return
        entry = self.tx().entry_list()[sel[0]]
        self.app.say_async(self.tx().render(entry))

    def read_queue(self):
        sel = self.queue.curselection()
        if not sel:
            return
        name = self.queue.get(sel[0])
        if name == "FORECAST":
            text = products.product_text("ZFPLOT", self.sid.get())
        elif name == "OBSERVATIONS":
            text = products.product_text("OBS", self.sid.get())
        else:
            text = products.static_message(name, self.sid.get())
        self.app.say_async(text)

    def loop_selected(self):
        sel = self.queue.curselection()
        if not sel:
            return
        name = self.queue.get(sel[0])
        self.looping = True

        def run():
            while self.looping:
                if name in ("FORECAST", "OBSERVATIONS"):
                    text = products.product_text(
                        "ZFPLOT" if name == "FORECAST" else "OBS",
                        self.sid.get())
                else:
                    text = products.static_message(name, self.sid.get())
                self.app.say(text)
        threading.Thread(target=run, daemon=True).start()

    def stop_loop(self):
        self.looping = False
        self.app.stop_audio()


class SentAlerts(tk.Toplevel):
    """View Sent Alerts / Edit Sent Alerts."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.title("View Sent Alerts  -  KLOT LOTIEM / LOTWPS")
        ui.center(self, 1040, 560)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="SENT ALERTS  ·  LOTWPS → LOTIEM → BMH",
                 bg=ui.PANEL, fg=ui.WHITE, font=(ui.FONT, 11, "bold"),
                 pady=8).pack(fill=tk.X)
        cols = [("time", "Time", 150), ("product", "AWIPS", 100),
                ("title", "Title", 260), ("action", "Action", 70),
                ("targets", "Sent To", 220), ("stations", "Stations", 120)]
        self.tree, bar = ui.tree(self, cols, height=16)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)
        bar.pack(side=tk.LEFT, fill=tk.Y, pady=8)
        self.tree.bind("<Double-1>", lambda e: self.open_file())
        bottom = tk.Frame(self, bg=ui.CAVE)
        bottom.pack(fill=tk.X, padx=8, pady=6)
        ui.button(bottom, "Open Product Text", self.open_file, ui.BLUE).pack(
            side=tk.LEFT, padx=2)
        ui.button(bottom, "Load into Editor", self.load_editor, ui.GREEN).pack(
            side=tk.LEFT, padx=2)
        ui.button(bottom, "Close", self.destroy, ui.GREY).pack(side=tk.RIGHT)
        self.refresh()

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for rec in self.app.dispatcher.sent_alerts():
            self.tree.insert("", tk.END, values=(
                rec["time"], rec["product"], rec["title"], rec["action"],
                ", ".join(rec["targets"]), ", ".join(rec["stations"])))

    def _sel(self):
        sel = self.tree.selection()
        if not sel:
            return None
        vals = self.tree.item(sel[0], "values")
        return next((r for r in self.app.dispatcher.sent_alerts()
                     if r["product"] == vals[1] and r["time"] == vals[0]), None)

    def open_file(self):
        rec = self._sel()
        if not rec:
            return
        win = tk.Toplevel(self)
        win.title(rec["product"])
        ui.center(win, 820, 620)
        win.configure(bg=ui.CAVE)
        txt = tk.Text(win, bg=ui.WHITE, fg=ui.PRODUCT_BLUE, font=(ui.MONO, 9),
                      wrap=tk.WORD)
        txt.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        try:
            txt.insert("1.0", Path(rec["file"]).read_text(encoding="utf-8"))
        except Exception as exc:
            txt.insert("1.0", str(exc))

    def load_editor(self):
        rec = self._sel()
        if not rec:
            return
        try:
            text = Path(rec["file"]).read_text(encoding="utf-8")
        except Exception:
            return
        self.app.open_text_editor()
        ws = self.app.workstation
        if ws:
            ws.doc.body = text
            ws._load_document_into_editor()


class SettingsWindow(tk.Toplevel):
    """Text_Workstation_Settings: IP address, port and the app options."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.title("Text Workstation Settings  -  KLOT")
        ui.center(self, 620, 620)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="TEXT WORKSTATION SETTINGS", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        self.vars = {}
        cfg = app.cfg
        rows = [("App", "app", cfg["app"]),
                ("Version", "version", cfg["version"]),
                ("IP Address", "ip_address", cfg["ip_address"]),
                ("IP Port", "ip_port", cfg["ip_port"]),
                ("Station", "station", cfg["station"]),
                ("Mode", "mode", cfg["mode"]),
                ("Voice", "voice", cfg["voice"]),
                ("Wrap width", "wrap", cfg["wrap"]),
                ("WSFO ID", "wfo", cfg["wfo"]),
                ("Product Designator", "product_designator",
                 cfg["product_designator"]),
                ("Addressee", "addressee", cfg["addressee"]),
                ("BBB", "bbb", cfg["bbb"]),
                ("BBB Version", "bbb_version", cfg["bbb_version"]),
                ("AFSK sample rate", "afsk_rate", cfg["afsk_rate"]),
                ("Attention tone (s)", "attention_seconds",
                 cfg["attention_seconds"]),
                ("Record device", "record_device", cfg["record_device"])]
        for label, key, val in rows:
            r = tk.Frame(body, bg=ui.CAVE)
            r.pack(fill=tk.X, pady=2)
            tk.Label(r, text=label, bg=ui.CAVE, fg=ui.MUTED, width=20,
                     anchor="w", font=(ui.FONT, 9)).pack(side=tk.LEFT)
            v = tk.StringVar(value=str(val))
            self.vars[key] = v
            tk.Entry(r, textvariable=v, width=30).pack(side=tk.LEFT)
        bar = tk.Frame(body, bg=ui.CAVE)
        bar.pack(fill=tk.X, pady=10)
        ui.button(bar, "Save", self.save, ui.GREEN).pack(side=tk.LEFT, padx=2)
        ui.button(bar, "Save & Close", lambda: (self.save(), self.destroy()),
                  ui.BLUE).pack(side=tk.LEFT, padx=2)
        ui.button(bar, "Close", self.destroy, ui.GREY).pack(side=tk.RIGHT, padx=2)
        tk.Label(body, text="Saved to text_workstation_settings.json",
                 bg=ui.CAVE, fg=ui.MUTED, font=(ui.FONT, 8)).pack(anchor="w")

    def save(self):
        cfg = self.app.cfg
        for key, var in self.vars.items():
            val = var.get()
            if key in ("ip_port", "wrap", "afsk_rate"):
                try:
                    val = int(val)
                except ValueError:
                    continue
            elif key == "attention_seconds":
                try:
                    val = float(val)
                except ValueError:
                    continue
            cfg[key] = val
        save_settings(cfg)
        self.app.log("Settings saved")


class Maintenance(tk.Toplevel):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.title("BMH Maintenance")
        ui.center(self, 620, 420)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="MAINTENANCE", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        info = [
            f"Python          {__import__('sys').version.split()[0]}",
            f"Tk              {self.tk.call('info', 'patchlevel')}",
            f"audioop         {audio.AUDIOOP}",
            f"VoiceText Paul  {'found' if __import__('klot.config', fromlist=['x']).VOICETEXT_PAUL.exists() else 'missing'}",
            f"SAPI voices     {', '.join(self.app.engine.voice.sapi_installed()) or 'none'}",
            f"Audio folder    {DATA / 'audio'}",
            f"Products        {DATA / 'products'}",
            f"Recordings      {DATA / 'recordings'}",
        ]
        for line in info:
            tk.Label(body, text=line, bg=ui.CAVE, fg="#a5e8b5",
                     font=(ui.MONO, 9), anchor="w").pack(fill=tk.X)
        bar = tk.Frame(body, bg=ui.CAVE)
        bar.pack(fill=tk.X, pady=10)
        ui.button(bar, "Test SAME encoder", self.test_same, ui.GREEN).pack(
            side=tk.LEFT, padx=2)
        ui.button(bar, "Open audio folder", lambda: self._open(DATA / "audio"),
                  ui.STEEL).pack(side=tk.LEFT, padx=2)
        ui.button(bar, "Close", self.destroy, ui.GREY).pack(side=tk.RIGHT)

    def _open(self, path):
        import os
        try:
            os.startfile(str(path))
        except Exception:
            pass

    def test_same(self):
        hdr = audio.build_same_header("RWT", ["018127"], purge_minutes=15)
        res = audio.same_verify(hdr)
        ok = res["ok"]
        messagebox.showinfo(
            "SAME self-test",
            f"{hdr}\n\n" + "\n".join(
                f"copy {c['copy']}: {c['text']!r}  bit errors {c['bit_errors']}"
                for c in res["copies"]) + f"\n\n{'DECODES CLEAN' if ok else 'FAILED'}",
            parent=self)
