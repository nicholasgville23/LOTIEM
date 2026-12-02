"""
Voice engine: VoiceText Paul (the authentic NWR voice) with Microsoft
David and Zira (SAPI 5) as the other two voices.

VoiceText Paul ignores argv and stdin: it always reads ./input1.txt beside
voicetext_paul.exe and writes ./output.wav there, so it is driven by
writing that file and running the exe with its folder as the cwd.

David and Zira are rendered through System.Speech (PowerShell) to a WAV,
which keeps all three voices on the same path: render -> resample -> play.
"""

import subprocess
import threading
import uuid
from pathlib import Path

from . import audio
from .config import (DATA, PAUL_WORKDIR, POWERSHELL, SAPI_VOICES,
                     VOICETEXT_PAUL)

AUDIO_DIR = DATA / "audio"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class VoiceEngine:
    def __init__(self, logger=None):
        self.log = logger or (lambda msg: None)
        self.voice = "Paul"
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._playing = False
        self._last_wav = None

    # ── availability ────────────────────────────────────────────────────
    def available(self, voice=None):
        voice = voice or self.voice
        if voice == "Paul":
            return VOICETEXT_PAUL.exists()
        return True

    def sapi_installed(self):
        return self._sapi_voices()

    def _sapi_voices(self):
        ps = ("Add-Type -AssemblyName System.Speech;"
              "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
              ".GetInstalledVoices()|ForEach-Object{$_.VoiceInfo.Name}")
        try:
            out = subprocess.run([POWERSHELL, "-NoProfile", "-Command", ps],
                                 capture_output=True, text=True, timeout=25)
            return [l.strip() for l in out.stdout.splitlines() if l.strip()]
        except Exception:
            return []

    def voice_label(self, voice):
        return {"Paul": "VoiceText Paul",
                "David": "Microsoft David",
                "Zira": "Microsoft Zira"}.get(voice, voice)

    # ── rendering ───────────────────────────────────────────────────────
    def render(self, text, voice=None, out_path=None):
        """Render `text` to a WAV. Returns the Path or None."""
        text = (text or "").strip()
        if not text:
            return None
        voice = voice or self.voice
        out_path = Path(out_path) if out_path else (
            AUDIO_DIR / f"tts_{uuid.uuid4().hex[:8]}.wav")
        if voice == "Paul":
            if self._render_paul(text, out_path):
                return out_path
            self.log("[voice] VoiceText Paul not available, falling back to Zira")
            voice = "Zira"
        if self._render_sapi(text, voice, out_path):
            return out_path
        return None

    def _render_paul(self, text, out_path):
        exe = PAUL_WORKDIR / "voicetext_paul.exe"
        if not exe.exists():
            exe = VOICETEXT_PAUL
        if not exe.exists():
            return False
        folder = PAUL_WORKDIR if (PAUL_WORKDIR / "voicetext_paul.exe").exists() \
            else exe.parent
        txt = folder / "input1.txt"
        wav = folder / "output.wav"
        with self._lock:
            try:
                txt.write_text(text + "\n", encoding="utf-8")
                if wav.exists():
                    try:
                        wav.unlink()
                    except OSError:
                        pass
                subprocess.run([str(exe)], cwd=str(folder),
                               capture_output=True, timeout=180,
                               creationflags=getattr(subprocess,
                                                     "CREATE_NO_WINDOW", 0))
                if not wav.exists() or wav.stat().st_size < 100:
                    self.log("[voice] Paul produced no audio")
                    return False
                pcm, rate, _ = audio.read_wav(wav)
                audio.write_wav(out_path, audio.resample(pcm, rate, audio.NWR_RATE),
                                audio.NWR_RATE)
                return True
            except Exception as exc:
                self.log(f"[voice Paul] {exc}")
                return False

    def _render_sapi(self, text, voice, out_path):
        safe = (text.replace('"', "'").replace("`", "'")
                .replace("\r", " ").replace("\n", " "))
        path = str(out_path).replace("\\", "\\\\")
        tmp = str(Path(out_path).with_suffix(".sapi.wav")).replace("\\", "\\\\")
        ps = (
            "Add-Type -AssemblyName System.Speech;"
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
            f"$s.SetOutputToWaveFile(\"{tmp}\");"
            f"$names = @(\"{voice}\");"
            "if (\"$voice\" -eq \"David\") {$names = @(\"Microsoft David Desktop\",\"Microsoft David\")};"
            "if (\"$voice\" -eq \"Zira\") {$names = @(\"Microsoft Zira Desktop\",\"Microsoft Zira\")};"
            "foreach($n in $names){ try { $s.SelectVoice($n); break } catch {} };"
            f"$s.Rate = 0; $s.Volume = 100;"
            f"$s.Speak(\"{safe}\"); $s.Dispose();"
        )
        try:
            subprocess.run([POWERSHELL, "-NoProfile", "-Command", ps],
                           capture_output=True, timeout=180,
                           creationflags=getattr(subprocess,
                                                 "CREATE_NO_WINDOW", 0))
            sapi = Path(out_path).with_suffix(".sapi.wav")
            if not sapi.exists() or sapi.stat().st_size < 100:
                self.log(f"[voice {voice}] no audio produced")
                return False
            pcm, rate, _ = audio.read_wav(sapi)
            audio.write_wav(out_path, audio.resample(pcm, rate, audio.NWR_RATE),
                            audio.NWR_RATE)
            try:
                sapi.unlink()
            except OSError:
                pass
            return True
        except Exception as exc:
            self.log(f"[voice {voice}] {exc}")
            return False

    # ── playback ────────────────────────────────────────────────────────
    def speak(self, text, voice=None, wait=False, stop_event=None):
        wav = self.render(text, voice)
        if not wav:
            return False
        return self.play(wav, wait=wait, stop_event=stop_event)

    def play(self, wav, wait=False, stop_event=None):
        self._last_wav = str(wav)
        self._playing = True
        ev = stop_event or self._stop
        try:
            return audio.play_wav(wav, stop_event=ev, wait=wait)
        finally:
            self._playing = False

    def stop(self):
        self._stop.set()
        audio.stop_audio()
        try:
            self._stop = threading.Event()
        except Exception:
            pass
        return True

    def preview(self, voice, sample=None):
        sample = sample or (
            "This is NOAA Weather Radio, W X J 75, broadcasting weather "
            "information for Porter County, Indiana.")
        return self.speak(sample, voice=voice)
