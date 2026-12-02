"""
Broadcast engine: the transmitter, the broadcast cycle (MODE_SCRIPTS), the
regular program loop and the EAS interrupt sequence.

Alert sequence (authentic NWR):
    SAME AFSK header burst x3  (ZCZC, 11 kHz, mode NWS)
    1050 Hz attention tone      (9 seconds)
    voice message               (VoiceText Paul, or a recorded live WAV)
    EOM burst x3                (NNNN, 11 kHz, mode NWS)
    resume the regular program  (the station's broadcast mode)
"""

import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import audio, events, product_text, products
from . import timeutil as tu
from .config import DATA, STATIONS
from .voice import VoiceEngine

AUDIO_DIR = DATA / "audio"
PRODUCT_DIR = DATA / "products"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
PRODUCT_DIR.mkdir(parents=True, exist_ok=True)


# ── Alerts ──────────────────────────────────────────────────────────────
class Alert:
    """One active warning / watch / statement for a transmitter."""

    _seq = 0

    def __init__(self, code, zones, etn=None, action="NEW", duration=None,
                 product=None, sid="WXJ75", name=None, text=None,
                 same=None, created=None):
        Alert._seq += 1
        self.uid = uuid.uuid4().hex[:8]
        self.code = code
        self.name = name or events.event_name(code)
        self.zones = list(zones)
        self.action = action
        self.duration = int(duration or events.default_duration(code))
        self.product = product or code
        self.sid = sid
        self.etn = int(etn if etn is not None else (8 if code != "SPS" else 0))
        self.created = created or tu.central_time()
        self.expires = tu.add_minutes(self.created, self.duration)
        self.priority = events.priority(code)
        self.text = text or ""
        self.same = same or ""
        self.play_count = 0
        self.last_played = None
        self.mrd = self.created
        self.alert = "ALERT" if self.priority <= 2 else "INFO"
        self.status = "Active"

    @property
    def expires_spoken(self):
        return tu.fmt_time(self.expires)

    @property
    def expired(self):
        return tu.central_time() >= self.expires

    def as_row(self):
        return (self.uid, f"{self.code}{self.etn:04d}", self.name,
                self.action, tu.fmt_time(self.expires),
                tu.fmt_time_utc(self.expires), self.same or "-",
                self.play_count)

    def __repr__(self):
        return f"<Alert {self.code} {self.action} {self.zones} {self.expires:%H:%M}>"


# ── Transmitter ─────────────────────────────────────────────────────────
class Transmitter:
    """One simulated NWR station: WXJ75 or KBB58."""

    def __init__(self, sid, engine):
        self.sid = sid
        self.meta = STATIONS[sid]
        self.engine = engine
        self.online = True
        self.tx = False
        self.mode = "General"
        self.alerts = []
        self.entries = list(products.MODE_SCRIPTS["General"])
        self.modes = {m: list(v) for m, v in products.MODE_SCRIPTS.items()}
        self.cycle_index = 0
        self.now_playing = "-"
        self.queue = []
        self.log = []
        self.dac = "up"
        self.port = 1 if sid == "WXJ75" else 2
        self.ip = self.meta["ip"]
        self.cycle_seconds = 11 * 60 + 5
        self.playing = False

    # -- state ---------------------------------------------------------
    def note(self, msg):
        self.log.append(f"{tu.fmt_stamp()}  {msg}")
        del self.log[:-500]
        return msg

    def active_alerts(self):
        return [a for a in self.alerts if a.action not in ("CAN", "EXP")
                and not a.expired]

    def mode_color(self):
        return {
            "General": "#1e8e3e", "Severe Weather": "#c0392b",
            "Winter Weather": "#2e86c1", "Severe Winter Weather": "#7d3c98",
            "Flooding": "#17a589", "Severe Weather Possible": "#d68910",
            "Off the Air": "#566573", "Station ID Only": "#2c3e50",
            "Current Time Only": "#2c3e50", "Zone Forecast": "#1e6f43",
            "Severe Weather and Alert Summary": "#922b21",
        }.get(self.mode, "#2c3e50")

    def entry_list(self):
        return self.modes.get(self.mode, self.entries)

    def set_mode(self, mode):
        if mode in self.modes:
            self.mode = mode
            self.entries = list(self.modes[mode])
            self.cycle_index = 0
            self.note(f"Broadcast mode changed to {mode}")
        return self.mode

    # -- rendering -----------------------------------------------------
    def render(self, entry):
        return products.render_entry(entry, self.sid, self.mode,
                                     self.active_alerts())

    def next_entry(self):
        entries = self.entry_list() or ["@AUTO_ID"]
        entry = entries[self.cycle_index % len(entries)]
        self.cycle_index = (self.cycle_index + 1) % len(entries)
        return entry

    def speak_entry(self, entry, stop_event=None):
        """Read one cycle entry (render -> Paul -> play)."""
        text = self.render(entry)
        self.now_playing = entry
        wav = self.engine.render(text)
        if wav:
            self.engine.play(wav, wait=True, stop_event=stop_event)
        self.now_playing = "-"
        return text

    def read_text(self, text, stop_event=None):
        wav = self.engine.render(text)
        if wav:
            self.engine.play(wav, wait=True, stop_event=stop_event)
        return bool(wav)

    # -- EAS -----------------------------------------------------------
    def alert_same_header(self, alert):
        return product_text.same_header_for(alert.code, alert.zones,
                                            alert.duration, alert.action)

    def build_alert_audio(self, alert, message_pcm=None, attention=9.0,
                          eom=True):
        hdr = alert.same or self.alert_same_header(alert)
        return audio.assemble_alert(hdr, message_pcm=message_pcm,
                                    attention_seconds=attention, eom=eom)

    def voice_for_alert(self, alert, live_wav=None):
        if live_wav and Path(live_wav).exists():
            pcm, rate, _ = audio.read_wav(live_wav)
            return pcm
        text = alert.text or products.spoken_alert(
            self.sid, alert.name, alert.zones, tu.fmt_time(alert.expires),
            events.HAZARDS.get(alert.code, {}).get("calls", [None])[0])
        wav = self.engine.render(text)
        if not wav:
            return None
        pcm, rate, _ = audio.read_wav(wav)
        return audio.resample(pcm, rate, audio.NWR_RATE)

    def transmit_alert(self, alert, live_wav=None, attention=9.0,
                       stop_event=None, on_step=None):
        """Full EAS activation for one alert; returns the WAV path."""
        on_step = on_step or (lambda *a: None)
        hdr = alert.same or self.alert_same_header(alert)
        on_step("SAME header burst x3", hdr)
        voice = self.voice_for_alert(alert, live_wav)
        pcm = self.build_alert_audio(alert, voice, attention)
        out = AUDIO_DIR / f"alert_{self.sid}_{alert.code}_{alert.etn:04d}_{alert.uid}.wav"
        audio.write_wav(out, pcm, audio.NWR_RATE)
        alert.same = hdr
        alert.play_count += 1
        alert.last_played = tu.central_time()
        alert.mrd = alert.last_played
        self.note(f"EAS transmitted: {hdr}")
        on_step("1050 Hz tone", "9 seconds")
        on_step("voice message", self.engine.voice_label(self.engine.voice))
        on_step("EOM burst x3", audio.build_eom())
        return out

    def add_alert(self, alert):
        self.alerts.append(alert)
        self.note(f"{alert.code}{alert.etn:04d} {alert.action} added")
        return alert


# ── Engine / broadcast loop ─────────────────────────────────────────────
class BroadcastEngine:
    """Owns both transmitters, the voice engine and the program loop."""

    def __init__(self, logger=None):
        self.log = logger or (lambda m: None)
        self.voice = VoiceEngine(logger=self.log)
        self.transmitters = {sid: Transmitter(sid, self.voice)
                             for sid in STATIONS}
        self.looping = False
        self._stop = threading.Event()
        self._thread = None
        self.on_state = lambda *a, **k: None
        self.interval = 1.5
        self.monitor_station = "WXJ75"

    # -- helpers -------------------------------------------------------
    def station(self, sid):
        return self.transmitters[sid]

    def all_alerts(self):
        out = []
        for t in self.transmitters.values():
            out.extend(t.alerts)
        return out

    def set_voice(self, voice):
        self.voice.voice = voice
        return voice

    def cut(self, reason="operator cut"):
        self.voice.stop()
        self.on_state("cut", reason)
        return reason

    # -- regular program loop -------------------------------------------
    def start_loop(self, sid=None):
        if self.looping:
            return False
        self.looping = True
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(sid,),
                                        daemon=True)
        self._thread.start()
        self.on_state("running", sid or "all")
        return True

    def stop_loop(self):
        self._stop.set()
        self.voice.stop()
        self.looping = False
        self.on_state("stopped", "")
        return True

    def _loop(self, sid=None):
        while not self._stop.is_set():
            targets = ([sid] if sid else list(self.transmitters))
            for s in targets:
                if self._stop.is_set():
                    break
                tx = self.transmitters[s]
                if not tx.online or tx.mode == "Off the Air":
                    continue
                entry = tx.next_entry()
                tx.tx = True
                try:
                    self.on_state("reading", f"{s}  {entry}")
                    tx.speak_entry(entry, stop_event=self._stop)
                except Exception as exc:
                    self.log(f"[loop {s}] {exc}")
                finally:
                    tx.tx = False
            self._stop.wait(self.interval)
        self.looping = False
        self.on_state("stopped", "")

    # -- EAS -----------------------------------------------------------
    def transmit(self, sid, alert, live_wav=None, attention=9.0,
                 monitor=True):
        """Interrupt the program, run the EAS sequence, resume."""
        tx = self.transmitters[sid]
        was_looping = self.looping
        if was_looping:
            self._stop.set()
            time.sleep(0.2)
        self.voice.stop()
        steps = []

        def on_step(kind, what):
            steps.append((kind, what))
            self.on_state("alert_step", f"{sid}: {what}")

        wav = tx.transmit_alert(alert, live_wav, attention, on_step=on_step)
        if monitor:
            self.voice.play(wav, wait=True)
        tx.alerts_audio = getattr(tx, "alerts_audio", [])
        tx.alerts_audio.append(wav)
        self.on_state("alert_done", f"{sid} {alert.code}{alert.etn:04d}")
        if was_looping:
            self.looping = False
            self.start_loop(sid)
        self.on_state("resume", tx.mode)
        return wav, steps

    def retone(self, sid, alert, attention=9.0):
        return self.transmit(sid, alert, attention=attention)

    def silent_interrupt(self, sid, alert):
        """Take the station silent (no tone) - quiet cut-in for a message."""
        tx = self.transmitters[sid]
        self.voice.stop()
        tx.note(f"Silent interrupt {alert.code if alert else ''}")
        self.on_state("silent", sid)
        return True

    def record_live(self, seconds=20.0, out=None, stop_event=None):
        out = out or DATA / "recordings" / f"live_{tu.utc_time():%Y%m%d_%H%M%S}.wav"
        return audio.record_wav(out, seconds, stop_event=stop_event)

    def preview_voice(self, voice):
        return self.voice.preview(voice)
