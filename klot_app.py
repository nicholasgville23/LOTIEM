"""
KLOT LOTIEM TEXT WORKSTATION v3  -  application shell.

    python klot_app.py

Owns the Tk root, the broadcast engine, the dispatcher and every window
(LOTIEM text workstation, BMH, WarnGen, CAVE, HazServices ...).
"""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from klot import audio, bmh, events, hazards, product_text, products, warngen
from klot import timeutil as tu
from klot import ui, windows
from klot.config import (APP_TITLE, DATA, STATIONS, UGC_CODES, VERSION,
                         load_settings, save_settings)
from klot.document import Dispatcher
from klot.engine import Alert, BroadcastEngine
from klot.workstation import TextWorkstation


class LotiemApp:
    def __init__(self, root):
        self.root = root
        self.cfg = load_settings()
        self.engine = BroadcastEngine(logger=self.log)
        self.engine.set_voice(self.cfg.get("voice", "Paul"))
        self.engine.on_state = self._engine_state
        self.dispatcher = Dispatcher(self.engine, logger=self.log)
        self.ui_queue = queue.Queue()
        self.workstation = None
        self.windows = {}
        self.ticker_text = ("NOAA Weather Radio WXJ75 Val paraiso and KBB58 Gary "
                            "- National Weather Service Chicago/Romeoville IL")
        self.message_db = []
        self._build_message_db()

        ui.apply_theme(root)
        root.title(APP_TITLE)
        root.configure(bg=ui.CAVE)
        self._build()
        self._pump()
        root.protocol("WM_DELETE_WINDOW", self.quit)

    # ── shell ───────────────────────────────────────────────────────────
    def _build(self):
        top = tk.Frame(self.root, bg=ui.NAVY)
        top.pack(fill=tk.X)
        tk.Label(top, text="KLOT  LOTIEM / LOTWPS", bg=ui.NAVY, fg=ui.WHITE,
                 font=(ui.FONT, 14, "bold")).pack(side=tk.LEFT, padx=12, pady=8)
        tk.Label(top, text="LOTWPS  Distributing   ·   LOTIEM  Receiving   ·   "
                           "BMH   ·   WFO LOT Chicago/Romeoville, IL",
                 bg=ui.NAVY, fg="#9fb8cd", font=(ui.FONT, 9)).pack(side=tk.LEFT)
        self.utc = tk.Label(top, text="", bg=ui.NAVY, fg="#f7dc6f",
                            font=(ui.MONO, 11, "bold"))
        self.utc.pack(side=tk.RIGHT, padx=12)
        self._clock()

        bar = tk.Frame(self.root, bg=ui.STEEL)
        bar.pack(fill=tk.X)
        for text, cmd, col in (
                ("LOTIEM Text Workstation", self.open_text_editor, ui.NAVY),
                ("BMH Network", self.open_bmh, ui.PURPLE),
                ("WarnGen", self.open_warngen, ui.RED),
                ("WatchGen", self.open_watchgen, ui.ORANGE),
                ("CAVE D2D", self.open_cave, ui.BLUE),
                ("HazServices", self.open_hazards, ui.DGREEN),
                ("Broadcast Cycle", self.open_cycle_editor, ui.STEEL),
                ("Sent Alerts", self.open_sent, ui.GREY),
                ("Settings", self.open_settings, ui.GREY)):
            ui.button(bar, text, cmd, col).pack(side=tk.LEFT, padx=2, pady=3)

        # start / stop of the continuous program loop
        right = tk.Frame(bar, bg=ui.STEEL)
        right.pack(side=tk.RIGHT, padx=6)
        ui.button(right, "▶ START BROADCAST", self.start_loop, ui.GREEN).pack(
            side=tk.LEFT, padx=2)
        ui.button(right, "■ STOP", self.stop_loop, ui.RED).pack(side=tk.LEFT, padx=2)
        ui.button(right, "CUT AUDIO", self.stop_audio, ui.GREY).pack(
            side=tk.LEFT, padx=2)

        body = tk.Frame(self.root, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True)

        # transmitter cards
        cards = tk.Frame(body, bg=ui.CAVE)
        cards.pack(fill=tk.X, padx=8, pady=8)
        self.cards = {}
        for sid, meta in STATIONS.items():
            card = tk.Frame(cards, bg=ui.PANEL, bd=0, highlightthickness=1,
                            highlightbackground=ui.LINE)
            card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6)
            head = tk.Frame(card, bg=ui.PANEL)
            head.pack(fill=tk.X)
            tk.Label(head, text=f"{sid}", bg=ui.PANEL, fg=ui.WHITE,
                     font=(ui.FONT, 12, "bold")).pack(side=tk.LEFT, padx=8, pady=4)
            lamp = tk.Label(head, text="ONLINE", bg=ui.GREEN, fg=ui.WHITE,
                            font=(ui.FONT, 8, "bold"), padx=8)
            lamp.pack(side=tk.RIGHT, padx=8)
            tk.Label(card, text=f"{meta['name']}   ·   {meta['freq']} MHz   ·   "
                                f"{meta['ip']}   ·   Channel {meta['channel']}",
                     bg=ui.PANEL, fg="#9fb8cd", font=(ui.FONT, 8)).pack(
                anchor="w", padx=8)
            mode = tk.Label(card, text="Mode: General", bg=ui.PANEL, fg="#f7dc6f",
                            font=(ui.MONO, 8))
            mode.pack(anchor="w", padx=8)
            now = tk.Label(card, text="Now playing: -", bg=ui.PANEL, fg="#a5e8b5",
                           font=(ui.MONO, 8), anchor="w", wraplength=520,
                           justify=tk.LEFT)
            now.pack(anchor="w", padx=8, pady=(0, 2))
            alerts = tk.Label(card, text="Active alerts: 0", bg=ui.PANEL,
                              fg="#ffb4b4", font=(ui.MONO, 8))
            alerts.pack(anchor="w", padx=8)
            btn = tk.Frame(card, bg=ui.PANEL)
            btn.pack(fill=tk.X, padx=8, pady=6)
            ui.button(btn, "Station Controller", lambda s=sid: self.open_station(s),
                      ui.PURPLE, font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=2)
            ui.button(btn, "Read Now", lambda s=sid: self.read_next(s),
                      ui.GREEN, font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=2)
            ui.button(btn, "Test Alert (RWT)", lambda s=sid: self.test_alert(s),
                      ui.ORANGE, font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=2)
            self.cards[sid] = {"lamp": lamp, "mode": mode, "now": now,
                               "alerts": alerts}

        # ticker + log
        self.ticker = tk.Label(body, text=self.ticker_text, bg=ui.DARK,
                               fg="#f7dc6f", font=(ui.MONO, 9), anchor="w",
                               padx=8, pady=4)
        self.ticker.pack(fill=tk.X, padx=8)
        self._tick_scroll = 0
        self._ticker_tick()

        logframe = ui.dark_frame(body, "System Log  ·  LOTWPS → LOTIEM → BMH")
        logframe.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        self.log_text = tk.Text(logframe, bg=ui.DARK, fg="#a5e8b5",
                                font=(ui.MONO, 8), bd=0, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.status = tk.StringVar(value="Ready.")
        tk.Label(self.root, textvariable=self.status, bg=ui.PANEL, fg="#8fd3ff",
                 font=(ui.MONO, 8), anchor="w", padx=8).pack(fill=tk.X)

        self.log(f"{APP_TITLE} v{VERSION} started")
        self.log(f"VoiceText Paul: {self.engine.voice.voice_label('Paul')} "
                 f"({'found' if self.engine.voice.available('Paul') else 'missing'})")
        self.log(f"SAPI voices: {', '.join(self.engine.voice.sapi_installed()) or 'none'}")
        self.log(f"Audio backend: audioop={audio.AUDIOOP}")

    def _clock(self):
        self.utc.configure(text=tu.utc_stamp())
        try:
            self.root.after(1000, self._clock)
        except tk.TclError:
            pass

    def _ticker_tick(self):
        text = self.ticker_text + "     ·     "
        self._tick_scroll = (self._tick_scroll + 1) % max(1, len(text))
        self.ticker.configure(text=text[self._tick_scroll:] + text[:self._tick_scroll])
        try:
            self.root.after(300, self._ticker_tick)
        except tk.TclError:
            pass

    # ── logging / thread marshalling ────────────────────────────────────
    def log(self, msg):
        line = f"{tu.fmt_time()}  {msg}"
        try:
            self.log_text.insert(tk.END, line + "\n")
            self.log_text.see(tk.END)
        except Exception:
            pass

    def _engine_state(self, kind, what):
        self.ui_queue.put(("state", kind, what))

    def _pump(self):
        try:
            while True:
                item = self.ui_queue.get_nowait()
                if item[0] == "state":
                    _, kind, what = item
                    self.status.set(f"{kind}: {what}")
                    if kind in ("reading", "alert_step", "alert_done", "resume"):
                        self._refresh_cards()
                elif item[0] == "call":
                    item[1]()
        except queue.Empty:
            pass
        try:
            self.root.after(120, self._pump)
        except tk.TclError:
            pass

    def _refresh_cards(self):
        for sid, tx in self.engine.transmitters.items():
            card = self.cards.get(sid)
            if not card:
                continue
            card["mode"].configure(text=f"Mode: {tx.mode}")
            card["now"].configure(text=f"Now playing: {tx.now_playing}")
            card["alerts"].configure(
                text=f"Active alerts: {len(tx.active_alerts())}")
            card["lamp"].configure(bg=ui.GREEN if tx.online else ui.RED,
                                   text="ONLINE" if tx.online else "OFFLINE")

    # ── audio helpers ───────────────────────────────────────────────────
    def say(self, text, voice=None):
        return self.engine.voice.speak(text, voice=voice, wait=True)

    def say_async(self, text, voice=None):
        threading.Thread(target=self.say, args=(text, voice), daemon=True).start()

    def play(self, path):
        audio.play_wav(path, wait=False)

    def stop_audio(self):
        self.engine.cut("CUT")
        self.log("Audio cut")

    def start_loop(self, sid=None):
        if self.engine.start_loop(sid):
            self.log(f"Broadcast loop started ({sid or 'all transmitters'})")

    def stop_loop(self):
        self.engine.stop_loop()
        self.log("Broadcast loop stopped")

    def read_next(self, sid):
        tx = self.engine.station(sid)
        entry = tx.next_entry()
        tx.now_playing = entry
        self.say_async(tx.render(entry))
        self.log(f"{sid}: reading {entry}")

    def transmit(self, sid, alert, live_wav=None, attention=9.0):
        self.log(f"{sid}: EAS SAME x3 -> 1050 Hz -> voice -> EOM x3")
        try:
            wav, steps = self.engine.transmit(sid, alert, live_wav,
                                              attention=attention)
            self.log(f"{sid}: transmitted {alert.same} -> {Path(wav).name}")
        except Exception as exc:
            self.log(f"{sid}: transmit failed: {exc}")
        self.ui_queue.put(("call", self._refresh_cards))

    def test_alert(self, sid):
        alert = Alert("RWT", self.engine.station(sid).meta["ugc"], sid=sid,
                      duration=15, etn=90)
        alert.text = (f"This is a test of the Required Weekly Test for "
                      f"{self.engine.station(sid).meta['county']}. This is only "
                      "a test.")
        self.engine.station(sid).add_alert(alert)
        threading.Thread(target=self.transmit, args=(sid, alert), daemon=True).start()

    # ── windows ─────────────────────────────────────────────────────────
    def open_text_editor(self):
        if self.workstation is not None and self.workstation.winfo_exists():
            self.workstation.deiconify()
            self.workstation.lift()
            return self.workstation
        self.workstation = TextWorkstation(self.root, self)
        return self.workstation

    def _window(self, key, factory):
        win = self.windows.get(key)
        if win is not None and win.winfo_exists():
            win.deiconify()
            win.lift()
            return win
        win = factory()
        self.windows[key] = win
        return win

    def open_bmh(self):
        return self._window("bmh", lambda: bmh.BMHNetwork(self.root, self))

    def open_station(self, sid):
        return self._window(f"station_{sid}",
                            lambda: bmh.BMHStation(self.root, self, sid))

    def open_warngen(self):
        return self._window("warngen", lambda: warngen.WarnGen(self.root, self))

    def open_watchgen(self):
        return self._window("watchgen",
                            lambda: warngen.WarnGen(self.root, self, watch=True))

    def open_polygon(self, mode="single"):
        win = self._window("polygon", lambda: warngen.PolygonTool(self.root, self,
                                                                  mode))
        return win

    def open_cave(self):
        return self._window("cave", lambda: warngen.CAVEMap(self.root, self))

    def open_hazards(self):
        return self._window("hazards", lambda: hazards.HazServices(self.root, self))

    def open_compose(self):
        return windows.ComposeWindow(self.root, self)

    def open_live_voice(self):
        return windows.LiveVoiceWindow(self.root, self)

    def open_cycle_editor(self):
        return self._window("cycle", lambda: windows.CycleEditor(self.root, self))

    def open_sent(self):
        return windows.SentAlerts(self.root, self)

    def open_settings(self):
        return windows.SettingsWindow(self.root, self)

    def open_maintenance(self):
        return windows.Maintenance(self.root, self)

    def open_alerts(self):
        ws = self.open_text_editor()
        return ws

    def show_about(self):
        from tkinter import messagebox
        messagebox.showinfo(
            "About", f"{APP_TITLE} v{VERSION}\n\nLOTWPS (Distributing) — "
            "text workstation, WarnGen, BMH\nLOTIEM (Receiving) — IEMBot, "
            "weather.gov, BMH feeds\n\nWFO LOT Chicago/Romeoville, IL\n"
            "WXJ75 Val paraiso 162.4 0 0 Megahertz · KBB58 Gary 162.4 2 5 Megahertz\n\n"
            "Built for Python 3.13 / Windows 11.", parent=self.root)

    # ── dispatch ────────────────────────────────────────────────────────
    def ask_dispatch_options(self, parent):
        win = tk.Toplevel(parent)
        win.title("Dispatch Product")
        ui.center(win, 420, 340)
        win.configure(bg=ui.CAVE)
        tk.Label(win, text="DISPATCH PRODUCT", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 10, "bold"), pady=6).pack(fill=tk.X)
        body = tk.Frame(win, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=8)
        opts = {}
        for label, key, default in (("Send to BMH", "to_bmh", True),
                                    ("Send to Email", "to_email", False),
                                    ("Send to IEMBOT", "to_iembot", True),
                                    ("Send to Websites & Outlets", "to_websites", True),
                                    ("Interrupt the program now (EAS)", "interrupt", False)):
            v = tk.BooleanVar(value=default)
            opts[key] = v
            tk.Checkbutton(body, text=label, variable=v, bg=ui.CAVE, fg=ui.TEXT,
                           selectcolor=ui.STEEL, activebackground=ui.CAVE,
                           activeforeground=ui.WHITE).pack(anchor="w")
        result = {}

        def ok():
            result.update({k: v.get() for k, v in opts.items()})
            result["stations"] = [s for s, on in
                                  self.cfg.get("transmitter_group",
                                               {"WXJ75": True, "KBB58": True}).items()
                                  if on]
            win.destroy()

        bar = tk.Frame(body, bg=ui.CAVE)
        bar.pack(fill=tk.X, pady=8)
        ui.button(bar, "Dispatch", ok, ui.GREEN).pack(side=tk.LEFT, padx=2)
        ui.button(bar, "Cancel", win.destroy, ui.GREY).pack(side=tk.RIGHT)
        win.wait_window()
        return result or None

    def after_dispatch(self, rec):
        self.log(f"DISPATCH {rec['product']} {rec['action']} -> "
                 f"{', '.join(rec['targets']) or 'nowhere'}")
        self.message_db.insert(0, {
            "time": rec["time"], "product": rec["product"],
            "title": rec["title"], "action": rec["action"],
            "vtec": f"/O.{rec['action']}/.{rec['category']}/.0000/"
                    f"{rec['time'][:10].replace('/', '')}/KLOT/",
            "body": Path(rec["file"]).read_text(encoding="utf-8")
            if Path(rec["file"]).exists() else "",
        })
        self._refresh_cards()

    # ── database ────────────────────────────────────────────────────────
    def _build_message_db(self):
        for i, code in enumerate(["SVR", "TOR", "FFW", "SPS", "SMW", "SVS"]):
            dt = tu.add_minutes(tu.central_time(), -15 * i)
            self.message_db.append({
                "time": tu.fmt_stamp(dt),
                "product": f"{code}LOT",
                "title": f"{events.event_name(code)} — KLOT",
                "action": "NEW",
                "vtec": f"/O.NEW.KLOT.{code}.00{10 + i}/"
                        f"{dt.astimezone(tu.UTC):%y%m%dT%H%M}Z-"
                        f"{tu.add_minutes(dt, 45).astimezone(tu.UTC):%y%m%dT%H%M}Z/",
                "body": product_text.build_warning(code, ["INZ001", "INZ002"],
                                                   dt=dt),
            })
        for rec in self.dispatcher.sent:
            self.message_db.insert(0, {
                "time": rec["time"], "product": rec["product"],
                "title": rec["title"], "action": rec["action"],
                "vtec": "-", "body": ""})

    def search_messages(self, q):
        q = (q or "").strip().upper()
        if not q:
            return self.message_db
        out = []
        for m in self.message_db:
            hay = " ".join(str(v) for v in m.values()).upper()
            if q in hay or all(part in hay for part in q.split()):
                out.append(m)
        return out

    # ── lifecycle ───────────────────────────────────────────────────────
    def quit(self):
        try:
            self.engine.stop_loop()
            self.engine.cut("exit")
            save_settings(self.cfg)
        except Exception:
            pass
        self.root.destroy()


def main():
    root = tk.Tk()
    app = LotiemApp(root)
    app.open_text_editor()
    root.mainloop()


if __name__ == "__main__":
    main()
