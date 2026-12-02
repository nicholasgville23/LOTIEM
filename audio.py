"""
Audio primitives: PCM tones, WAV files, resampling, SAME AFSK bursts and
playback through winmm (MCI) or winsound.

audioop was removed from the standard library in Python 3.13, so every
conversion here is done with struct + array; audioop / audioop-lts is used
when it happens to be installed (ratecv / mul / max) but is never required.
"""

import array
import math
import struct
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

from .config import POWERSHELL

try:                                    # optional on 3.13 (audioop-lts)
    import audioop                      # noqa: F401
    AUDIOOP = "audioop"
except ImportError:                     # pragma: no cover
    try:
        import audioop_lts as audioop   # type: ignore
        AUDIOOP = "audioop_lts"
    except ImportError:
        audioop = None
        AUDIOOP = "builtin"

IS_WINDOWS = sys.platform.startswith("win")

SAME_RATE = 22050        # rate the SAME burst is rendered at
NWR_RATE = 11025         # NWR / EAS alert audio is resampled to 11 kHz
SAME_AMP = 0.8


# ── PCM helpers ─────────────────────────────────────────────────────────
def pcm_from_samples(samples):
    """[-1.0..1.0] floats -> 16 bit little endian mono PCM bytes."""
    buf = array.array("h", (max(-32767, min(32767, int(s * 32767))) for s in samples))
    if sys.byteorder == "big":
        buf.byteswap()
    return buf.tobytes()


def samples_from_pcm(pcm):
    n = len(pcm) // 2
    buf = array.array("h")
    buf.frombytes(pcm[:n * 2])
    if sys.byteorder == "big":
        buf.byteswap()
    return buf


def pcm_duration(pcm, rate):
    return len(pcm) / 2.0 / rate


def silence(seconds, rate=NWR_RATE):
    return b"\x00\x00" * int(rate * seconds)


def tone(freq, seconds, rate=NWR_RATE, amp=0.75):
    """Sine tone (1050 Hz attention tone, preamble tones, alert tones)."""
    n = int(rate * seconds)
    step = 2 * math.pi * freq / rate
    return pcm_from_samples(amp * math.sin(step * i) for i in range(n))


def two_tone(f1, f2, seconds_each, rate=NWR_RATE, amp=0.75):
    return tone(f1, seconds_each, rate, amp) + tone(f2, seconds_each, rate, amp)


def mix(*pcm_chunks):
    """Sum several PCM chunks of the same rate (shorter ones are padded)."""
    length = max((len(c) for c in pcm_chunks), default=0)
    out = array.array("i", [0] * (length // 2))
    for chunk in pcm_chunks:
        arr = samples_from_pcm(chunk)
        for i, v in enumerate(arr):
            out[i] += v
    return pcm_from_samples(v / 32767 for v in out)


def scale(pcm, gain):
    if gain == 1.0:
        return pcm
    arr = samples_from_pcm(pcm)
    return pcm_from_samples(v / 32767 * gain for v in arr)


# ── WAV I/O and resampling ──────────────────────────────────────────────
def read_wav(path):
    """Read a WAV file -> (pcm bytes, rate, channels). 8/16/24/32 bit."""
    with wave.open(str(path), "rb") as wf:
        ch, width, rate, frames = (wf.getnchannels(), wf.getsampwidth(),
                                   wf.getframerate(), wf.getnframes())
        raw = wf.readframes(frames)
    if width == 2:
        pcm = raw
    elif width == 1:
        pcm = pcm_from_samples((b - 128) / 128 for b in raw)
    elif width == 3:
        pcm = pcm_from_samples(
            int.from_bytes(raw[i:i + 3], "little", signed=True) / 8388608
            for i in range(0, len(raw) - 2, 3))
    elif width == 4:
        vals = struct.unpack("<%di" % (len(raw) // 4), raw[:len(raw) // 4 * 4])
        pcm = pcm_from_samples(v / 2147483648 for v in vals)
    else:
        raise ValueError(f"unsupported WAV width {width}")
    if ch > 1:
        pcm = to_mono(pcm, ch)
    return pcm, rate, ch


def to_mono(pcm, channels):
    arr = samples_from_pcm(pcm)
    frames = len(arr) // channels
    mono = array.array("h", [0] * frames)
    for c in range(channels):
        for i in range(frames):
            mono[i] += arr[i * channels + c] // channels
    return mono.tobytes()


def resample(pcm, src_rate, dst_rate):
    """Resample 16 bit mono PCM. audioop.ratecv when present, else linear."""
    if src_rate == dst_rate or not pcm:
        return pcm
    if audioop is not None:
        try:
            out, _ = audioop.ratecv(pcm, 2, 1, src_rate, dst_rate, None)
            return out
        except Exception:
            pass
    arr = samples_from_pcm(pcm)
    n_src = len(arr)
    n_dst = int(round(n_src * dst_rate / src_rate))
    if n_dst <= 0:
        return b""
    ratio = src_rate / dst_rate
    out = array.array("h", [0] * n_dst)
    for i in range(n_dst):
        pos = i * ratio
        i0 = int(pos)
        i1 = min(i0 + 1, n_src - 1)
        frac = pos - i0
        out[i] = int(arr[i0] * (1 - frac) + arr[i1] * frac)
    return out.tobytes()


def write_wav(path, pcm, rate=NWR_RATE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return path


def wav_info(path):
    try:
        with wave.open(str(path), "rb") as wf:
            return {"rate": wf.getframerate(), "channels": wf.getnchannels(),
                    "seconds": wf.getnframes() / float(wf.getframerate())}
    except Exception:
        return {"rate": 0, "channels": 0, "seconds": 0.0}


def trim_silence(pcm, rate=NWR_RATE, threshold=220):
    """Strip leading/trailing near-silence from recorded audio."""
    arr = samples_from_pcm(pcm)
    start, end = 0, len(arr)
    while start < end and abs(arr[start]) < threshold:
        start += 1
    while end > start and abs(arr[end - 1]) < threshold:
        end -= 1
    if end <= start:
        return b""
    return arr[start:end].tobytes()


# ── SAME AFSK ───────────────────────────────────────────────────────────
def _same_module():
    try:
        from . import same_afsk
        return same_afsk
    except Exception:                                    # pragma: no cover
        import importlib.util
        from .config import RSRC
        spec = importlib.util.spec_from_file_location("same_afsk",
                                                      RSRC / "same_afsk.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def same_burst(header, rate=SAME_RATE, amp=SAME_AMP):
    """Decodable SAME burst: 0xAB preamble + ZCZC/NNNN header, repeated 3x."""
    return _same_module().same_burst(header, rate=rate, amp=amp)


def same_verify(header):
    return _same_module().verify_burst(header)


def build_same_header(event, locations, org="WXR", purge_minutes=60,
                      station="KLOT/NWS-", now=None):
    """ZCZC-ORG-EEE-PSSCCC+TTTT-JJJHHMM-LLLLLLLL-

    TTTT is a duration in hours/minutes (15 minute steps), not a clock time.
    """
    from .timeutil import central_time, utc_time
    now = central_time() if now is None else now
    total = max(0, int(purge_minutes))
    total -= total % 15
    hours, minutes = divmod(total, 60)
    locs = "-".join(locations) if isinstance(locations, (list, tuple)) else locations
    stamp = utc_time().strftime("%j%H%M")
    return (f"ZCZC-{org}-{event}-{locs}+{hours:02d}{minutes:02d}-{stamp}-"
            f"{(station + ' ' * 8)[:8]}-")


def build_eom(station="KLOT/NWS-"):
    from .timeutil import utc_time
    return "NNNN-"


def build_eom_header(station="KLOT/NWS-"):
    """NNNN end of message burst (kept for older callers)."""
    from .timeutil import utc_time
    stamp = utc_time().strftime("%j%H%M")
    return f"NNNN-"


# ── Alert audio assembly ────────────────────────────────────────────────
def attention_tone(seconds=9.0, rate=NWR_RATE):
    """1050 Hz NWR attention signal (9 seconds)."""
    return tone(1050, seconds, rate)


def nwr_eas_header_audio(header, rate=NWR_RATE):
    """SAME header burst x3, resampled to the NWR alert rate (11 kHz)."""
    pcm = same_burst(header, rate=SAME_RATE)
    return resample(pcm, SAME_RATE, rate)


def nwr_eom_audio(rate=NWR_RATE):
    return nwr_eas_header_audio(build_eom(), rate=rate)


def assemble_alert(header, message_pcm=None, rate=NWR_RATE,
                   attention_seconds=9.0, eom=True, preamble_pause=0.5):
    """SAME x3 -> 1050 Hz tone -> voice message -> EOM x3."""
    parts = [nwr_eas_header_audio(header, rate)]
    if attention_seconds:
        parts.append(attention_tone(attention_seconds, rate))
        parts.append(silence(0.25, rate))
    if message_pcm:
        parts.append(resample(message_pcm, rate, rate))
        parts.append(silence(0.35, rate))
    if eom:
        parts.append(nwr_eom_audio(rate))
    return b"".join(parts)


# ── Playback ────────────────────────────────────────────────────────────
_ALIAS = "klot_play"
_MCI_LOCK = threading.Lock()
_ACTIVE = {"path": None, "stop": None}


def _mci(cmd):
    try:
        import ctypes
        return ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None)
    except Exception:
        return -1


def _mci_status():
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(64)
        if ctypes.windll.winmm.mciSendStringW(f"status {_ALIAS} mode",
                                              buf, 64, None) == 0:
            return buf.value.lower()
    except Exception:
        pass
    return ""


def play_wav(path, stop_event=None, wait=False, gain=1.0):
    """Play a WAV. winmm MCI on Windows (pollable, stoppable), winsound else."""
    path = str(path)
    if not Path(path).exists():
        return False
    if not IS_WINDOWS:
        return _play_winsound(path, stop_event, wait)
    with _MCI_LOCK:
        _mci(f"close {_ALIAS}")
        if _mci(f'open "{path}" type waveaudio alias {_ALIAS}') != 0:
            return _play_winsound(path, stop_event, wait)
        _mci(f"set {_ALIAS} time format milliseconds")
        if gain != 1.0:
            vol = max(0, min(1000, int(gain * 1000)))
            _mci(f"setaudio {_ALIAS} volume to {vol}")
        if _mci(f"play {_ALIAS}") != 0:
            _mci(f"close {_ALIAS}")
            return False
        if not wait:
            # fire and forget on a worker so the UI stays live
            threading.Thread(target=_poll_until_done,
                             args=(stop_event,), daemon=True).start()
            return True
        return _poll_until_done(stop_event)


def _poll_until_done(stop_event=None):
    try:
        while True:
            if stop_event is not None and stop_event.is_set():
                _mci(f"stop {_ALIAS}")
                return False
            mode = _mci_status()
            if mode in ("", "stopped", "paused"):
                return True
            time.sleep(0.05)
    finally:
        _mci(f"close {_ALIAS}")


def _play_winsound(path, stop_event=None, wait=False):
    try:
        import winsound
    except ImportError:
        return False

    def run():
        flags = winsound.SND_FILENAME
        try:
            winsound.PlaySound(path, flags)
        except Exception:
            pass
    if wait:
        run()
        return True
    threading.Thread(target=run, daemon=True).start()
    return True


def stop_audio():
    """Silence everything immediately."""
    _mci(f"stop {_ALIAS}")
    _mci(f"close {_ALIAS}")
    try:
        import winsound
        winsound.PlaySound(None, 0)
    except Exception:
        pass
    return True


# ── Recording (WAV) ─────────────────────────────────────────────────────
def list_input_devices():
    """Names of capture devices, via PowerShell (no extra package needed)."""
    if not IS_WINDOWS:
        return []
    ps = ("Get-CimInstance Win32_SoundDevice | "
          "Where-Object {$_.Status -eq 'OK'} | "
          "ForEach-Object {$_.Name}")
    try:
        out = subprocess.run([POWERSHELL, "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=20)
        return [l.strip() for l in out.stdout.splitlines() if l.strip()]
    except Exception:
        return []


class RecordingError(RuntimeError):
    pass


def record_wav(out_path, seconds=20.0, device_hint=None, stop_event=None):
    """Record from the default Windows capture device (USB mic) to a WAV.

    Uses the PowerShell audio helpers already present on Windows 11; no
    third-party Python package is needed.  Blocks for `seconds` unless a
    stop_event is set.
    """
    if not IS_WINDOWS:
        raise RecordingError("Live recording is Windows only.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # winmm mciSendString cannot capture, so use the .NET waveIn shim.
    ps_script = r'''
param([string]$Path, [int]$Seconds)
Add-Type -Language CSharp @"
using System;
using System.Runtime.InteropServices;
public class Rec {
  [DllImport("winmm.dll")] public static extern int mciSendString(string c, System.Text.StringBuilder b, int l, IntPtr h);
  public static int Go(string cmd){ return mciSendString(cmd, null, 0, IntPtr.Zero); }
}
"@
[Rec]::Go("close rec") | Out-Null
[Rec]::Go("open new type waveaudio alias rec") | Out-Null
[Rec]::Go("set rec bitspersample 16 channels 1 samplespersec 22050") | Out-Null
[Rec]::Go("record rec") | Out-Null
Start-Sleep -Seconds $Seconds
[Rec]::Go("stop rec") | Out-Null
$r = [Rec]::Go("save rec `"$Path`"")
[Rec]::Go("close rec") | Out-Null
exit $r
'''
    script_path = out_path.with_suffix(".ps1")
    script_path.write_text(ps_script, encoding="utf-8")
    try:
        proc = subprocess.Popen(
            [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(script_path), "-Path", str(out_path),
             "-Seconds", str(int(max(1, seconds)))],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.time() + seconds + 20
        while proc.poll() is None:
            if stop_event is not None and stop_event.is_set():
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                               capture_output=True)
                break
            if time.time() > deadline:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                               capture_output=True)
                break
            time.sleep(0.2)
    finally:
        try:
            script_path.unlink()
        except Exception:
            pass
    if not out_path.exists() or out_path.stat().st_size < 1000:
        raise RecordingError(
            "No audio was captured. Check that a microphone is plugged in and "
            "allowed for apps in Windows Privacy settings.")
    pcm, rate, _ = read_wav(out_path)
    pcm = trim_silence(pcm, rate)
    if not pcm:
        raise RecordingError("The recording was silent.")
    write_wav(out_path, pcm, rate)
    return out_path
