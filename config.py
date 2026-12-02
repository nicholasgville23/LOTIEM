"""
Paths, stations and the saved settings file (Text_Workstation_Settings JSON).
"""

import json
import os
import sys
from pathlib import Path

APP_TITLE = "KLOT LOTIEM TEXT WORKSTATION v3"
VERSION = "3.0"
WFO = "LOT"
WFO_CITY = "Chicago / Romeoville, IL"
WFO_NAME = "National Weather Service Chicago/Romeoville IL"

BASE = Path(__file__).resolve().parent.parent
RSRC = BASE / "rsrc"
DATA = BASE / "data"
for _d in (DATA, DATA / "audio", DATA / "products", DATA / "recordings"):
    _d.mkdir(parents=True, exist_ok=True)

SETTINGS_FILE = BASE / "text_workstation_settings.json"

# ── Third-party binaries the workstation drives ─────────────────────────
# VoiceText Paul only renders inside its own install folder, so the copies
# in Downloads come first and the one beside this program is the fallback.
_PAUL_CANDIDATES = [
    Path(r"C:\Users\nicho\Downloads\nws-paul\voicetext_paul.exe"),
    Path(r"C:\Users\nicho\Downloads\nws-paul\nws-paul\bin\voicetext_paul.exe"),
    Path(r"C:\Users\nicho\Downloads\nws-paul\nws-paul\voicetext_paul.exe"),
    Path(r"C:\Users\nicho\Downloads\weather-radio-suite-main\binary\voicetext_paul.exe"),
    BASE / "voicetext_paul.exe",
]
# VoiceText writes input1.txt -> output.wav in the folder it is started in.
# The Downloads\nws-paul\nws-paul\bin copy is where this machine has always
# produced output.wav, so it is tried first even though it is nested.
_PAUL_WORKDIRS = [
    Path(r"C:\Users\nicho\Downloads\nws-paul\nws-paul\bin"),
    Path(r"C:\Users\nicho\Downloads\nws-paul\nws-paul"),
    Path(r"C:\Users\nicho\Downloads\nws-paul"),
    Path(r"C:\Users\nicho\Downloads\weather-radio-suite-main\binary"),
    BASE,
]
VOICETEXT_PAUL = next((p for p in _PAUL_CANDIDATES if p.exists()),
                      _PAUL_CANDIDATES[0])
PAUL_WORKDIR = next((d for d in _PAUL_WORKDIRS
                     if (d / "voicetext_paul.exe").exists()),
                    VOICETEXT_PAUL.parent)

_PWSH = Path(r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe")
# the absolute path always works, even when PATH is minimal
POWERSHELL = str(_PWSH) if _PWSH.exists() else "powershell"

WEATHER_SUITE_BIN = Path(r"C:\Users\nicho\Downloads\weather-radio-suite-main\binary")
SOX = WEATHER_SUITE_BIN / "sox.exe"
NSH2_WAV = RSRC / "nsh2.wav"

SAPI_VOICES = ["Paul", "David", "Zira"]

# ── Stations ────────────────────────────────────────────────────────────
STATIONS = {
    "WXJ75": {
        "name": "Val paraiso, Indiana",
        "freq": "162.4 0 0 Megahertz",
        "freq_spoken": "one sixty two point four zero zero megahertz",
        "county": "Porter County",
        "township": "Porter Township",
        "ip": "10.0.0.117:3000",
        "wfo": "LOT",
        "channel": 1,
        "ugc": ["INZ001", "INZ002"],
        "fips": ["018127"],
    },
    "KBB58": {
        "name": "Gary, Indiana",
        "freq": "162.4 2 5 Megahertz",
        "freq_spoken": "one sixty two point four two five megahertz",
        "county": "Lake County",
        "township": "Lake Township",
        "ip": "10.0.0.117:3000",
        "wfo": "LOT",
        "channel": 2,
        "ugc": ["INZ001", "INZ002", "INZ003"],
        "fips": ["018089", "018127"],
    },
}
STATION_IDS = ["WXJ75", "KBB58"]

# ── Listening area (Northeast Illinois / Northwest Indiana) ─────────────
UGC_CODES = [
    "ILZ013", "ILZ014", "ILZ015", "ILZ104", "ILZ105", "ILZ106",
    "INZ001", "INZ002", "INZ003",
]
FIPS_CODES = ["017197", "018089", "018127"]
COUNTIES = ("Northeast Illinois and Northwest Indiana")

DEFAULT_SETTINGS = {
    "app": APP_TITLE,
    "version": VERSION,
    "ip_address": "10.0.0.117",
    "ip_port": 3000,
    "station": "WXJ75",
    "mode": "General",
    "voice": "Paul",
    "wrap": 69,
    "auto_wrap": True,
    "lock_text": False,
    "send_bmh": True,
    "send_email": False,
    "send_iembot": True,
    "send_websites": True,
    "wfo": "CHI",
    "product_designator": "LOT",
    "addressee": "ALL",
    "bbb_version": "A",
    "bbb": "NOR",
    "operational": True,
    "volume": 1.0,
    "record_device": "TONOR USB Microphone",
    "monitor_voice": True,
    "listen_filter": True,
    "allow_uncoded": True,
    "afsk_rate": 11025,
    "attention_seconds": 9.0,
    "transmitter_group": {"WXJ75": True, "KBB58": True},
    "operational_color": "#1e8e3e",
    "test_color": "#f1c40f",
}


def load_settings():
    cfg = dict(DEFAULT_SETTINGS)
    try:
        cfg.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def save_settings(cfg):
    keep = {k: cfg.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
    SETTINGS_FILE.write_text(json.dumps(keep, indent=2), encoding="utf-8")
    return SETTINGS_FILE
