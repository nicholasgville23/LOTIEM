"""
BMH - Broadcast Message Handler.

BMH Network window (both transmitters) and the per-station BMH Station
Controller windows, laid out like the NWS BMH client:

    DAC / transmitter status, process status, comms manager
    transmitter group, selected transmitter, monitor / microphone
    message text (VoiceText Paul VTML), message details, cycle controls
    transmit time (actual / predicted / interrupt), broadcast cycle table
"""

import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from . import audio, events, products
from . import timeutil as tu
from . import ui
from .config import DATA, STATIONS, save_settings
from .engine import Alert

MODES = products.BROADCAST_MODES


class BMHNetwork(tk.Toplevel):
    """BMH Menu - 2/2 online: both stations and the network status."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.title("BMH Menu  -  2/2 Online  -  KLOT Broadcast Message Handler")
        ui.center(self, 1180, 760)
        self.configure(bg=ui.CAVE)
        self.selected = tk.StringVar(value=self.app.cfg.get("station", "WXJ75"))

        tk.Label(self, text="BMH MENU   ·   2 / 2 ONLINE", bg=ui.PANEL,
                 fg=ui.WHITE, font=(ui.FONT, 13, "bold"), pady=8).pack(fill=tk.X)
        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        left = tk.Frame(body, bg=ui.CAVE)
        left.pack(side=tk.LEFT, fill=tk.Y)
        right = tk.Frame(body, bg=ui.CAVE)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))

        # DAC / Transmitter status
        box = ui.dark_frame(left, "DAC / Transmitter Status")
        box.pack(fill=tk.X, pady=3)
        self.dac_var = tk.StringVar(value="dac1 down")
        tk.Label(box, textvariable=self.dac_var, bg=ui.CAVE, fg="#f7dc6f",
                 font=(ui.MONO, 9, "bold")).pack(anchor="w", padx=8, pady=4)
        self.port_labels = {}
        for sid in STATIONS:
            tx = self.engine.station(sid)
            r = tk.Frame(box, bg=ui.CAVE)
            r.pack(fill=tk.X, padx=8, pady=1)
            tk.Label(r, text=f"{sid}  -  Port {tx.port}", bg=ui.CAVE,
                     fg=ui.TEXT, font=(ui.MONO, 9)).pack(side=tk.LEFT)
            v = tk.StringVar(value="up")
            self.port_labels[sid] = v
            tk.Label(r, textvariable=v, bg=ui.CAVE, fg="#a5e8b5",
                     font=(ui.MONO, 9, "bold")).pack(side=tk.RIGHT)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=(4, 6))
        ui.button(r, "▼ down", self.dac_down, ui.RED, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "▲ up", self.dac_up, ui.GREEN, font=(ui.FONT, 8)).pack(
            side=tk.LEFT, padx=2)

        # Process status
        box = ui.dark_frame(left, "Process Status")
        box.pack(fill=tk.X, pady=3)
        tk.Label(box, text="Host: 99.99.99.99", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.MONO, 9)).pack(anchor="w", padx=8, pady=2)
        self.process = {}
        for name in ("BMH EDEX", "Comms Mgr"):
            r = tk.Frame(box, bg=ui.CAVE)
            r.pack(fill=tk.X, padx=8, pady=1)
            tk.Label(r, text=f"{name}:", bg=ui.CAVE, fg=ui.TEXT,
                     font=(ui.MONO, 9)).pack(side=tk.LEFT)
            v = tk.StringVar(value="Connected")
            dot = ui.status_dot(r)
            dot.set_color(ui.GREEN)
            dot.pack(side=tk.RIGHT, padx=2)
            tk.Label(r, textvariable=v, bg=ui.CAVE, fg="#a5e8b5",
                     font=(ui.MONO, 9)).pack(side=tk.RIGHT)
            self.process[name] = (v, dot)

            def toggle(n=name):
                v, dot = self.process[n]
                if v.get() == "Connected":
                    v.set("Disconnected")
                    dot.set_color(ui.RED)
                else:
                    v.set("Connected")
                    dot.set_color(ui.GREEN)
            tk.Button(r, text="toggle", command=toggle, bg=ui.GREY, fg=ui.WHITE,
                      font=(ui.FONT, 7), relief=tk.FLAT).pack(side=tk.RIGHT,
                                                              padx=4)

        # Xmit / Group
        box = ui.dark_frame(left, "Xmit / Group")
        box.pack(fill=tk.X, pady=3)
        for sid in STATIONS:
            tx = self.engine.station(sid)
            tk.Label(box, text=f"{sid}  ·  {tx.meta['name']}  ·  "
                               f"{tx.meta['freq']} MHz", bg=ui.CAVE, fg=ui.TEXT,
                     font=(ui.MONO, 8)).pack(anchor="w", padx=8)

        # Transmitter group / selected transmitter
        box = ui.dark_frame(left, "Transmitter Group")
        box.pack(fill=tk.X, pady=3)
        self.group_vars = {}
        for sid in STATIONS:
            v = tk.BooleanVar(value=self.app.cfg.get("transmitter_group", {}).get(sid, True))
            self.group_vars[sid] = v
            tk.Checkbutton(box, text=f"{sid}", variable=v, command=self._group_changed,
                           bg=ui.CAVE, fg=ui.TEXT, selectcolor=ui.STEEL,
                           activebackground=ui.CAVE, activeforeground=ui.WHITE,
                           font=(ui.MONO, 9)).pack(anchor="w", padx=8)
        box = ui.dark_frame(left, "Selected Transmitter")
        box.pack(fill=tk.X, pady=3)
        for sid in STATIONS:
            tk.Radiobutton(box, text=f"Transmitter {sid}", value=sid,
                           variable=self.selected, bg=ui.CAVE, fg=ui.TEXT,
                           selectcolor=ui.STEEL, activebackground=ui.CAVE,
                           activeforeground=ui.WHITE,
                           font=(ui.MONO, 9)).pack(anchor="w", padx=8)

        # Monitor / microphone
        box = ui.dark_frame(left, "Monitor  ·  Microphone")
        box.pack(fill=tk.X, pady=3)
        self.monitor = tk.BooleanVar(value=bool(self.app.cfg.get("monitor_voice", True)))
        self.mic = tk.BooleanVar(value=False)
        tk.Checkbutton(box, text="Monitor in-line (listen to Paul)", variable=self.monitor,
                       bg=ui.CAVE, fg=ui.TEXT, selectcolor=ui.STEEL,
                       activebackground=ui.CAVE, activeforeground=ui.WHITE,
                       font=(ui.MONO, 8)).pack(anchor="w", padx=8)
        tk.Checkbutton(box, text="Microphone (TONOR USB) record", variable=self.mic,
                       bg=ui.CAVE, fg=ui.TEXT, selectcolor=ui.STEEL,
                       activebackground=ui.CAVE, activeforeground=ui.WHITE,
                       font=(ui.MONO, 8)).pack(anchor="w", padx=8)

        # Menu strip
        strip = tk.Frame(right, bg=ui.STEEL)
        strip.pack(fill=tk.X)
        for text, cmd in (("Transmitters ▼", lambda: self.app.open_station(self.selected.get())),
                          ("Programs ▼", self.app.open_cycle_editor),
                          ("Messages ▼", self.app.open_sent),
                          ("System ▼", self.app.open_settings),
                          ("Maintenance ▼", self.app.open_maintenance),
                          ("Broadcast Cycle ▼", self.open_cycle),
                          ("File ▼", self.open_cycle),
                          ("Help ▼", self.app.show_about)):
            tk.Button(strip, text=text, command=cmd, bg=ui.STEEL, fg=ui.WHITE,
                      font=(ui.FONT, 8, "bold"), relief=tk.FLAT, padx=8,
                      pady=5, cursor="hand2").pack(side=tk.LEFT, padx=1)

        # Global network controls
        box = ui.dark_frame(right, "Global Network Controls")
        box.pack(fill=tk.X, pady=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(r, text="Broadcast Action:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.action_var = tk.StringVar(value="Update Periodic Scroll")
        ttk.Combobox(r, textvariable=self.action_var, width=26,
                     values=["Update Periodic Scroll", "Interrupt with Alert",
                             "Return to Regular Program", "Station ID Only",
                             "Silence All Transmitters"]).pack(side=tk.LEFT, padx=4)
        ui.button(r, "EXECUTE", self.execute_action, ui.BLUE).pack(side=tk.LEFT, padx=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(r, text="Hazard:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.hazard_var = tk.StringVar(value="Severe Thunderstorm Warning")
        ttk.Combobox(r, textvariable=self.hazard_var, width=30, state="readonly",
                     values=["Severe Thunderstorm Warning", "Tornado Warning",
                             "Flash Flood Warning", "Special Weather Statement",
                             "Extreme Wind Warning", "Required Weekly Test",
                             "Required Monthly Test"]).pack(side=tk.LEFT, padx=4)
        ui.button(r, "Send Hazard to Group", self.send_hazard, ui.RED).pack(
            side=tk.LEFT, padx=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=4)
        tk.Label(r, text="Ticker Text:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.ticker_var = tk.StringVar(value=self.app.ticker_text)
        tk.Entry(r, textvariable=self.ticker_var).pack(side=tk.LEFT, fill=tk.X,
                                                       expand=True, padx=4)
        ui.button(r, "Update Ticker", self.update_ticker, ui.STEEL).pack(
            side=tk.LEFT, padx=2)
        ui.button(r, "TRANSMIT", self.transmit_now, ui.RED,
                  font=(ui.FONT, 9, "bold")).pack(side=tk.LEFT, padx=6)

        # Active transmitters
        box = ui.dark_frame(right, "Active Transmitters")
        box.pack(fill=tk.BOTH, expand=True, pady=4)
        cols = [("sid", "Station", 70), ("loc", "Location", 150),
                ("freq", "Freq", 70), ("ip", "IP Address", 120),
                ("net", "Network", 110), ("mode", "Mode", 170),
                ("tx", "TX", 60)]
        self.tree, bar = ui.tree(box, cols, height=4)
        self.tree.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6, pady=6)
        bar.pack(side=tk.LEFT, fill=tk.Y, pady=6)
        self.tree.bind("<Double-1>", self._double_click)
        tk.Label(box, text="Double-click a station for the BMH Station Controller",
                 bg=ui.CAVE, fg=ui.MUTED, font=(ui.FONT, 8)).pack(
            anchor="w", padx=8, pady=(0, 4))

        bottom = tk.Frame(right, bg=ui.CAVE)
        bottom.pack(fill=tk.X, pady=4)
        ui.button(bottom, "Network Status Check", self.network_check, ui.STEEL).pack(
            side=tk.LEFT, padx=2)
        self.net_status = tk.Label(bottom, text="NETWORK ONLINE (2)",
                                   bg=ui.GREEN, fg=ui.WHITE,
                                   font=(ui.FONT, 9, "bold"), padx=10, pady=3)
        self.net_status.pack(side=tk.LEFT, padx=8)
        # slide switch: press and hold toggles
        self.slide = tk.Canvas(bottom, width=110, height=26, bg=ui.DARK,
                               highlightthickness=0)
        self.slide.pack(side=tk.LEFT, padx=8)
        self.slide.create_rectangle(2, 2, 108, 24, outline=ui.MUTED)
        self.slide.create_oval(3, 3, 25, 23, fill=ui.GREEN, tags="knob")
        self.slide.bind("<ButtonPress-1>", lambda e: self.slide_press(True))
        self.slide.bind("<ButtonRelease-1>", lambda e: self.slide_press(False))
        tk.Label(bottom, text="Slide On / Off (press and hold)", bg=ui.CAVE,
                 fg=ui.MUTED, font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=4)
        self.network_tick()

    # ── network state ───────────────────────────────────────────────────
    def _group_changed(self):
        self.app.cfg["transmitter_group"] = {k: v.get() for k, v in self.group_vars.items()}
        save_settings(self.app.cfg)

    def _double_click(self, _e=None):
        sel = self.tree.selection()
        if sel:
            sid = self.tree.item(sel[0], "values")[0]
            self.selected.set(sid)
            self.app.open_station(sid)

    def dac_down(self):
        self.dac_var.set("dac1 down")
        self.app.log("BMH: DAC down")

    def dac_up(self):
        self.dac_var.set("dac1 up")
        self.app.log("BMH: DAC up")

    def network_check(self):
        online = sum(1 for t in self.engine.transmitters.values() if t.online)
        self.net_status.configure(
            text=f"NETWORK {'ONLINE' if online else 'OFFLINE'} ({online})",
            bg=ui.GREEN if online else ui.RED)
        self.app.log(f"Network status check: {online} online")

    def slide_press(self, down):
        if down:
            self.slide.coords("knob", 85, 3, 107, 23)
            self.slide.itemconfigure("knob", fill=ui.RED)
            for t in self.engine.transmitters.values():
                t.online = False
            self.net_status.configure(text="NETWORK OFFLINE (0)", bg=ui.RED)
        else:
            self.slide.coords("knob", 3, 3, 25, 23)
            self.slide.itemconfigure("knob", fill=ui.GREEN)
            for t in self.engine.transmitters.values():
                t.online = True
            self.net_status.configure(text="NETWORK ONLINE (2)", bg=ui.GREEN)

    def execute_action(self):
        action = self.action_var.get()
        self.app.log(f"BMH action: {action}")
        if action == "Silence All Transmitters":
            self.engine.cut("BMH silence all")
        elif action == "Return to Regular Program":
            for sid, v in self.group_vars.items():
                if v.get():
                    tx = self.engine.station(sid)
                    tx.set_mode("General")
        elif action == "Station ID Only":
            for sid, v in self.group_vars.items():
                if v.get():
                    self.engine.station(sid).set_mode("Station ID Only")

    def send_hazard(self):
        name = self.hazard_var.get()
        code = next((c for c, n in events.EAS_EVENTS.items() if n == name), "SVR")
        for sid, v in self.group_vars.items():
            if not v.get():
                continue
            tx = self.engine.station(sid)
            alert = Alert(code, tx.meta["ugc"], sid=sid, etn=8)
            tx.add_alert(alert)
        self.app.log(f"BMH hazard '{name}' added to the selected group")
        self.refresh()

    def update_ticker(self):
        self.app.ticker_text = self.ticker_var.get()
        self.app.log("Ticker updated")

    def transmit_now(self):
        sid = self.selected.get()
        tx = self.engine.station(sid)
        alerts = tx.active_alerts()
        if not alerts:
            messagebox.showinfo("BMH", "No active alerts to transmit.", parent=self)
            return
        alert = sorted(alerts, key=lambda a: a.priority)[0]
        self.app.transmit(sid, alert)

    def refresh(self):
        if not self.winfo_exists():
            return
        self.tree.delete(*self.tree.get_children())
        for sid, tx in self.engine.transmitters.items():
            self.tree.insert("", tk.END, values=(
                sid, tx.meta["name"], tx.meta["freq"], tx.ip,
                "ONLINE (1)" if tx.online else "OFFLINE (0)", tx.mode,
                "ON AIR" if tx.tx else "-"))

    def network_tick(self):
        try:
            self.refresh()
            self.after(2000, self.network_tick)
        except tk.TclError:
            pass

    # ── broadcast cycle ─────────────────────────────────────────────────
    def open_cycle(self):
        BMHCycle(self, self.app)


class BMHCycle(tk.Toplevel):
    """Broadcast Cycle: what each transmitter is cycling through right now."""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.title("BMH Broadcast Cycle")
        ui.center(self, 1080, 520)
        self.configure(bg=ui.CAVE)
        tk.Label(self, text="BMH BROADCAST CYCLE", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold"), pady=8).pack(fill=tk.X)
        cols = [("tx", "Transmit Time", 130), ("sid", "Station", 70),
                ("mid", "Message ID", 120), ("title", "Message Title", 190),
                ("msg", "Message", 240), ("mrd", "MRD", 90),
                ("exp", "Expiration (UTC)", 110), ("alert", "Alert", 60),
                ("same", "SAME", 70), ("play", "Play Count", 70)]
        self.tree, bar = ui.tree(self, cols, height=16)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=8)
        bar.pack(side=tk.LEFT, fill=tk.Y, pady=8)
        self.tick()

    def tick(self):
        try:
            self.tree.delete(*self.tree.get_children())
            for sid, tx in self.engine_items():
                for entry in tx.entry_list()[:12]:
                    text = tx.render(entry).replace("\n", " ")
                    self.tree.insert("", tk.END, values=(
                        tu.fmt_time(), sid, entry, entry.replace("@", ""),
                        text[:110], tu.fmt_time(), tu.fmt_time_utc(),
                        "ALERT" if tx.active_alerts() else "INFO",
                        "Yes" if tx.active_alerts() else "-", tx.cycle_index))
            self.after(5000, self.tick)
        except tk.TclError:
            pass

    def engine_items(self):
        return self.app.engine.transmitters.items()


class BMHStation(tk.Toplevel):
    """BMH Station Controller for one transmitter (WXJ75 or KBB58)."""

    def __init__(self, master, app, sid):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.tx = self.engine.station(sid)
        self.sid = sid
        self.title(f"BMH Station Controller  -  {sid}  ({self.tx.meta['name']})")
        ui.center(self, 1240, 820)
        self.configure(bg=ui.CAVE)
        self.looping = False
        self.mode_var = tk.StringVar(value=self.tx.mode)
        self.status_var = tk.StringVar(value="STATION ONLINE")

        head = tk.Frame(self, bg=ui.PANEL)
        head.pack(fill=tk.X)
        tk.Label(head, text=f"STATION: {sid}", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 13, "bold")).pack(side=tk.LEFT, padx=10, pady=8)
        tk.Label(head, text=f"{self.tx.meta['name']}  ·  {self.tx.meta['freq']} MHz"
                            f"  ·  {self.tx.ip}", bg=ui.PANEL, fg="#9fb8cd",
                 font=(ui.FONT, 9)).pack(side=tk.LEFT)
        self.status_lamp = tk.Label(head, textvariable=self.status_var,
                                    bg=ui.GREEN, fg=ui.WHITE,
                                    font=(ui.FONT, 9, "bold"), padx=10, pady=3)
        self.status_lamp.pack(side=tk.RIGHT, padx=10)

        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)
        left = tk.Frame(body, bg=ui.CAVE, width=390)
        left.pack(side=tk.LEFT, fill=tk.Y)
        left.pack_propagate(False)
        right = tk.Frame(body, bg=ui.CAVE)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))

        self._left(left)
        self._right(right)
        self.tick()

    # ── left column: message, monitor, controls ─────────────────────────
    def _left(self, parent):
        box = ui.dark_frame(parent, "Weather Message")
        box.pack(fill=tk.X, pady=3)
        self.hazard_var = tk.StringVar(value="Severe Thunderstorm Warning")
        ttk.Combobox(box, textvariable=self.hazard_var, state="readonly",
                     values=["Severe Thunderstorm Warning",
                             "Severe Thunderstorm Watch (SPC)",
                             "Tornado Warning", "Tornado Watch (SPC)",
                             "Flash Flood Warning", "Flash Flood Watch (SPC)",
                             "Special Weather Statement",
                             "Severe Weather Statement",
                             "Snow Squall Warning", "Winter Storm Watch",
                             "Winter Storm Warning", "Blizzard Warning",
                             "Extreme Wind Warning",
                             "High Wind Watch/Warning",
                             "RMT Required Monthly Test",
                             "RWT Required Weekly Test"]).pack(
            fill=tk.X, padx=6, pady=4)
        ui.button(box, "Add Hazard", self.add_hazard, ui.BLUE).pack(
            fill=tk.X, padx=6, pady=(0, 6))

        box = ui.dark_frame(parent, "Warning Message / Call to Action Text")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        self.msg_text = tk.Text(box, height=7, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                                font=(ui.MONO, 9), wrap=tk.WORD, bd=0)
        self.msg_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)
        self.msg_text.insert("1.0", events.HAZARDS["SVR"]["calls"][0])
        ui.button(box, "Update Periodic Scroll", self.update_scroll,
                  ui.STEEL).pack(fill=tk.X, padx=6, pady=(0, 6))

        box = ui.dark_frame(parent, "SAME / EAS Builder")
        box.pack(fill=tk.X, pady=3)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=3)
        tk.Label(r, text="UGC", bg=ui.CAVE, fg=ui.MUTED, width=6,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.ugc_var = tk.StringVar(value="-".join(self.tx.meta["ugc"]))
        tk.Entry(r, textvariable=self.ugc_var, font=(ui.MONO, 9)).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=3)
        tk.Label(r, text="Custom", bg=ui.CAVE, fg=ui.MUTED, width=6,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.custom_var = tk.StringVar(value="This is a test.")
        tk.Entry(r, textvariable=self.custom_var, font=(ui.MONO, 9)).pack(
            side=tk.LEFT, fill=tk.X, expand=True)
        ui.button(box, "SEND SAME ALERT", self.send_same, ui.RED,
                  font=(ui.FONT, 9, "bold")).pack(fill=tk.X, padx=6, pady=(2, 6))

        box = ui.dark_frame(parent, "Transmitter Control")
        box.pack(fill=tk.X, pady=3)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=3)
        for text, cmd, col in (("START TX", self.start_tx, ui.GREEN),
                               ("STOP TX", self.stop_tx, ui.RED),
                               ("NEXT PRODUCT", self.next_product, ui.BLUE),
                               ("RESTART SERVICE", self.restart, ui.GREY)):
            ui.button(r, text, cmd, col, font=(ui.FONT, 8)).pack(
                side=tk.LEFT, expand=True, fill=tk.X, padx=1)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(2, 6))
        tk.Label(r, text="Mode:", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        cb = ttk.Combobox(r, textvariable=self.mode_var, values=MODES,
                          width=24, state="readonly")
        cb.pack(side=tk.LEFT, padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self.set_mode(self.mode_var.get()))
        ui.button(r, "Apply", lambda: self.set_mode(self.mode_var.get()),
                  ui.STEEL, font=(ui.FONT, 8)).pack(side=tk.LEFT)

    # ── right column: details, alerts, cycle ────────────────────────────
    def _right(self, parent):
        box = ui.dark_frame(parent, "Message Details")
        box.pack(fill=tk.X, pady=3)
        self.detail_var = tk.StringVar(value="Message text from VoiceText Paul (VTML)")
        tk.Label(box, textvariable=self.detail_var, bg=ui.CAVE, fg="#8fd3ff",
                 font=(ui.MONO, 8), justify=tk.LEFT, wraplength=760,
                 anchor="w").pack(fill=tk.X, padx=8, pady=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=8, pady=(0, 6))
        for text, cmd in (("Message Details", self.message_details),
                          ("Periodic Messages", self.periodic_messages),
                          ("Expire/Delete", self.expire_delete),
                          ("Cycle Controls ▼", self.open_cycle_controls),
                          ("Change Suite", self.change_suite)):
            ui.button(r, text, cmd, ui.STEEL, font=(ui.FONT, 8)).pack(
                side=tk.LEFT, padx=2)
        self.cycle_var = tk.StringVar(value="Cycle Duration: 11:05")
        tk.Label(r, textvariable=self.cycle_var, bg=ui.CAVE, fg="#f7dc6f",
                 font=(ui.MONO, 8)).pack(side=tk.RIGHT, padx=6)

        box = ui.dark_frame(parent, "Active Alerts")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        cols = [("id", "ID", 70), ("summary", "Summary", 220),
                ("action", "Action", 70), ("expires", "Expires", 140),
                ("play", "Plays", 60)]
        self.alerts_tree, bar = ui.tree(box, cols, height=6)
        self.alerts_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                              padx=6, pady=4)
        bar.pack(side=tk.LEFT, fill=tk.Y, pady=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        for text, cmd, col in (("REFRESH LIST", self.refresh_alerts, ui.STEEL),
                               ("EDIT SELECTED", self.edit_alert, ui.BLUE),
                               ("SAME RETONE", self.retone, ui.ORANGE),
                               ("1050 Hz", self.play_tone, ui.GOLD if False else ui.GREY),
                               ("SILENT INTERRUPT", self.silent_interrupt, ui.PURPLE),
                               ("@Active_Alerts", self.read_active_alerts, ui.GREEN)):
            ui.button(r, text, cmd, col, font=(ui.FONT, 8)).pack(
                side=tk.LEFT, padx=1, expand=True, fill=tk.X)

        box = ui.dark_frame(parent, "Live Queue  ·  Broadcast Cycle")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        cols = [("n", "#", 30), ("entry", "Entry", 130),
                ("text", "Message / Product", 420)]
        self.cycle_tree, bar = ui.tree(box, cols, height=7)
        self.cycle_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                             padx=6, pady=4)
        bar.pack(side=tk.LEFT, fill=tk.Y, pady=4)
        self.cycle_tree.bind("<Double-1>", lambda e: self.read_selected())
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        self.queue_var = tk.StringVar(value="Queue Length: 0")
        tk.Label(r, textvariable=self.queue_var, bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.MONO, 8)).pack(side=tk.LEFT)
        for text, cmd, col in (("REFRESH NOW", self.refresh_cycle, ui.STEEL),
                               ("READ SELECTED NOW", self.read_selected, ui.GREEN),
                               ("LOOP SELECTED", self.loop_selected, ui.BLUE),
                               ("STOP LOOP", self.stop_loop, ui.RED)):
            ui.button(r, text, cmd, col, font=(ui.FONT, 8)).pack(side=tk.RIGHT,
                                                                padx=1)

        foot = tk.Frame(parent, bg=ui.CAVE)
        foot.pack(fill=tk.X, pady=4)
        self.tx_var = tk.StringVar(value="Transmit Time:  Actual (Green)")
        tk.Label(foot, textvariable=self.tx_var, bg=ui.GREEN, fg=ui.WHITE,
                 font=(ui.FONT, 9, "bold"), padx=10, pady=3).pack(side=tk.LEFT)
        for name, col in (("Actual", ui.GREEN), ("Predicted", ui.YELLOW),
                          ("Interrupt", ui.RED)):
            tk.Label(foot, text=name, bg=col, fg=ui.WHITE if col != ui.YELLOW else "#3b2f00",
                     font=(ui.FONT, 8, "bold"), padx=8).pack(side=tk.LEFT, padx=2)
        ui.button(foot, "Exit Station", self.destroy, ui.GREY).pack(side=tk.RIGHT)
        ui.button(foot, "Settings", self.app.open_settings, ui.STEEL).pack(
            side=tk.RIGHT, padx=4)
        self.refresh_alerts()
        self.refresh_cycle()

    # ── actions ─────────────────────────────────────────────────────────
    def add_hazard(self):
        name = self.hazard_var.get()
        code = next((c for c, n in events.EAS_EVENTS.items()
                     if name.startswith(n) or n.startswith(name.split(" (")[0])),
                    "SVR")
        self.tx.add_alert(Alert(code, self.tx.meta["ugc"], sid=self.sid, etn=8))
        self.refresh_alerts()
        self.app.log(f"{self.sid}: hazard {name} added")

    def update_scroll(self):
        self.tx.scroll_text = self.msg_text.get("1.0", tk.END).strip()
        self.app.log(f"{self.sid}: periodic scroll updated")

    def send_same(self):
        code = next((c for c, n in events.EAS_EVENTS.items()
                     if n in self.hazard_var.get()), "SVR")
        zones = [z for z in self.ugc_var.get().replace(",", "-").split("-") if z]
        alert = Alert(code, zones or self.tx.meta["ugc"], sid=self.sid, etn=8,
                      text=self.custom_var.get())
        self.tx.add_alert(alert)
        self.app.transmit(self.sid, alert)
        self.refresh_alerts()

    def start_tx(self):
        self.status_var.set("TRANSMITTING")
        self.status_lamp.configure(bg=ui.RED)
        self.app.start_loop(self.sid)
        self.app.log(f"{self.sid}: START TX")

    def stop_tx(self):
        self.status_var.set("STATION ONLINE")
        self.status_lamp.configure(bg=ui.GREEN)
        self.app.stop_loop()
        self.app.log(f"{self.sid}: STOP TX")

    def next_product(self):
        entry = self.tx.next_entry()
        self.tx.now_playing = entry
        self.app.say_async(self.tx.render(entry))
        self.app.log(f"{self.sid}: NEXT PRODUCT {entry}")

    def restart(self):
        self.app.log(f"{self.sid}: service restarted")

    def set_mode(self, mode):
        self.tx.set_mode(mode)
        self.mode_var.set(self.tx.mode)
        self.app.log(f"{self.sid}: mode {self.tx.mode}")

    def message_details(self):
        self.detail_var.set(
            f"{self.sid} · mode {self.tx.mode} · next: {self.tx.next_entry()} · "
            f"{products.alert_count_text(self.tx.active_alerts())}")

    def periodic_messages(self):
        text = self.tx.render("@AUTO_ID")
        self.detail_var.set(text[:400])

    def expire_delete(self):
        self.tx.alerts = [a for a in self.tx.alerts if not a.expired]
        self.refresh_alerts()

    def open_cycle_controls(self):
        self.app.open_cycle_editor()

    def change_suite(self):
        win = tk.Toplevel(self)
        win.title("Change Suite")
        ui.center(win, 340, 260)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text="CHANGE SUITE", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 10, "bold"), pady=6).pack(fill=tk.X)
        for mode in ("GENERAL", "SEVERE WEATHER", "WINTER WEATHER",
                     "SEVERE WINTER WEATHER"):
            ui.button(win, mode.title(), lambda m=mode: (self.set_mode(m.title()),
                                                         win.destroy()),
                      ui.STEEL).pack(fill=tk.X, padx=12, pady=3)
        ui.button(win, "Cancel", win.destroy, ui.GREY).pack(fill=tk.X, padx=12,
                                                           pady=8)

    # ── alert table ─────────────────────────────────────────────────────
    def refresh_alerts(self):
        try:
            self.alerts_tree.delete(*self.alerts_tree.get_children())
            for a in self.tx.alerts:
                self.alerts_tree.insert("", tk.END, iid=a.uid, values=(
                    f"{a.code}{a.etn:04d}", a.name, a.action,
                    tu.fmt_time(a.expires), a.play_count))
        except tk.TclError:
            pass

    def _selected_alert(self):
        sel = self.alerts_tree.selection()
        if not sel:
            return None
        return next((a for a in self.tx.alerts if a.uid == sel[0]), None)

    def edit_alert(self):
        a = self._selected_alert()
        if not a:
            return
        win = tk.Toplevel(self)
        win.title(f"Edit {a.code}{a.etn:04d}")
        ui.center(win, 560, 380)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text=f"{a.name.upper()}", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 10, "bold"), pady=6).pack(fill=tk.X)
        txt = tk.Text(win, bg=ui.WHITE, fg=ui.PRODUCT_BLUE, font=(ui.MONO, 9),
                      wrap=tk.WORD)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)
        txt.insert("1.0", a.text or products.spoken_alert(
            self.sid, a.name, a.zones, tu.fmt_time(a.expires)))
        r = tk.Frame(win, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=10, pady=6)
        for action in ("NEW", "CON", "EXP", "CAN"):
            ui.button(r, action, lambda act=action: (setattr(a, "action", act),
                                                     self.refresh_alerts()),
                      ui.BLUE, font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=2)

        def save():
            a.text = txt.get("1.0", tk.END).strip()
            a.same = self.tx.alert_same_header(a)
            self.refresh_alerts()
            win.destroy()
        ui.button(r, "Save", save, ui.GREEN).pack(side=tk.RIGHT, padx=2)

    def retone(self):
        a = self._selected_alert()
        if a:
            self.app.transmit(self.sid, a)
            self.refresh_alerts()

    def play_tone(self):
        path = DATA / "audio" / "tone1050.wav"
        audio.write_wav(path, audio.attention_tone(9.0))
        self.app.play(path)
        self.app.log(f"{self.sid}: 1050 Hz tone")

    def silent_interrupt(self):
        a = self._selected_alert()
        self.engine.silent_interrupt(self.sid, a)
        if a:
            self.app.transmit(self.sid, a, attention=0.0)

    def read_active_alerts(self):
        self.app.say_async(self.tx.render("@ACTIVE_ALERTS"))

    # ── cycle table ─────────────────────────────────────────────────────
    def refresh_cycle(self):
        try:
            self.cycle_tree.delete(*self.cycle_tree.get_children())
            for i, entry in enumerate(self.tx.entry_list(), 1):
                text = self.tx.render(entry).replace("\n", " ")
                self.cycle_tree.insert("", tk.END, values=(i, entry, text[:160]))
            self.queue_var.set(f"Queue Length: {len(self.tx.queue)}")
        except tk.TclError:
            pass

    def read_selected(self):
        sel = self.cycle_tree.selection()
        if not sel:
            return
        entry = self.cycle_tree.item(sel[0], "values")[1]
        self.app.say_async(self.tx.render(entry))

    def loop_selected(self):
        sel = self.cycle_tree.selection()
        if not sel:
            return
        entry = self.cycle_tree.item(sel[0], "values")[1]
        self.looping = True

        def run():
            while self.looping:
                self.app.say(self.tx.render(entry))
        threading.Thread(target=run, daemon=True).start()

    def stop_loop(self):
        self.looping = False
        self.app.stop_audio()

    def tick(self):
        try:
            self.tx_var.set(f"Transmit Time:  Actual  {tu.fmt_time()}  "
                            f"·  {self.tx.now_playing}")
            self.status_var.set("STATION ONLINE" if self.tx.online else "OFFLINE")
            self.after(2000, self.tick)
        except tk.TclError:
            pass
