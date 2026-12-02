"""Headless smoke test: build every window, pump the event loop, screenshot."""
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import klot_app  # noqa: E402

OUT = Path(__file__).resolve().parent / "screens"
OUT.mkdir(exist_ok=True)


def pump(root, n=25):
    for _ in range(n):
        root.update_idletasks()
        root.update()


def shot(root, name):
    try:
        from PIL import ImageGrab
        x = root.winfo_rootx()
        y = root.winfo_rooty()
        w = root.winfo_width()
        h = root.winfo_height()
        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(OUT / f"{name}.png")
        return True
    except Exception as exc:
        print("screenshot failed:", exc)
        return False


def main():
    root = tk.Tk()
    app = klot_app.LotiemApp(root)
    pump(root)
    ws = app.open_text_editor()
    pump(root, 40)
    print("workstation up:", ws.winfo_exists())
    print("editor text sample:", ws.editor.get("1.0", "end")[:120].replace("\n", " | "))
    app.open_bmh()
    pump(root)
    app.open_station("WXJ75")
    pump(root)
    app.open_warngen()
    pump(root)
    app.open_polygon()
    pump(root)
    app.open_cave()
    pump(root)
    app.open_hazards()
    pump(root)
    app.open_compose()
    pump(root)
    app.open_live_voice()
    pump(root)
    app.open_cycle_editor()
    pump(root)
    app.open_sent()
    pump(root)
    app.open_settings()
    pump(root)
    app.open_maintenance()
    pump(root)
    print("all windows built")
    # exercise editor operations
    ws.generate_from_fields()
    ws.reformat()
    ws.insert_block("IMPACT")
    ws.add_segment()
    ws.combine_segment()
    ws.refresh_alerts()
    print("editor ops ok")
    print("alerts text:", ws.event_count.get())
    print("search:", len(app.search_messages("SVR")))
    rec = app.dispatcher.dispatch(ws.doc, to_bmh=False, to_iembot=True,
                                  to_websites=True, stations=["WXJ75"])
    print("dispatch:", rec["product"], rec["targets"])
    shot(root, "shell")
    root.destroy()
    print("done")


if __name__ == "__main__":
    main()
