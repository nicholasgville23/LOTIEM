"""Open the app, show one window, screenshot the desktop, close."""
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tkinter as tk  # noqa: E402

import klot_app  # noqa: E402

OUT = Path(__file__).resolve().parent / "screens"
OUT.mkdir(exist_ok=True)


def pump(root, n=40, delay=0.02):
    for _ in range(n):
        root.update_idletasks()
        root.update()
        time.sleep(delay)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "workstation"
    root = tk.Tk()
    app = klot_app.LotiemApp(root)
    pump(root)
    if which == "workstation":
        win = app.open_text_editor()
    elif which == "bmh":
        win = app.open_bmh()
    elif which == "station":
        win = app.open_station("WXJ75")
    elif which == "warngen":
        win = app.open_warngen()
    elif which == "cave":
        win = app.open_cave()
    elif which == "hazards":
        win = app.open_hazards()
    elif which == "compose":
        win = app.open_compose()
    elif which == "cycle":
        win = app.open_cycle_editor()
    else:
        win = app.open_text_editor()
    pump(root, 80)
    try:
        win.lift()
        win.focus_force()
    except Exception:
        pass
    pump(root, 40)
    out = str(OUT / f"{which}.png")
    from klot.config import POWERSHELL
    subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass",
                    "-File", str(Path(__file__).resolve().parent / "_shot.ps1"),
                    "-Out", out], timeout=60)
    print("saved", out, Path(out).exists(), Path(out).stat().st_size if Path(out).exists() else 0)
    root.destroy()


if __name__ == "__main__":
    main()
