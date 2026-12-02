"""
Severe weather generators and the CAVE map tools.

WarnGen      short-fused warnings (TOR, SVR, FFW, EWW, SPS, SMW, SQW)
WatchGen     watches (SVA, WSA, WS ...)
Polygon      KLOT polygon tool: single storm / line of storms as small
             circles on a CONUS map, exported as LAT...LON
CAVE         AWIPS II CAVE D2D style map with the two transmitters
"""

import math
import tkinter as tk
from tkinter import ttk

from . import events, product_text
from . import timeutil as tu
from . import ui
from .config import STATIONS, UGC_CODES
from .engine import Alert

# Rough CONUS outline for the D2D background (lon, lat)
CONUS = [(-124.7, 48.4), (-123.0, 46.2), (-124.2, 43.0), (-124.4, 40.4),
         (-122.4, 37.8), (-120.6, 34.6), (-117.1, 32.5), (-114.7, 32.7),
         (-111.0, 31.3), (-108.2, 31.3), (-106.5, 31.8), (-103.1, 29.0),
         (-99.1, 26.4), (-97.1, 25.9), (-97.4, 27.9), (-94.0, 29.7),
         (-89.2, 29.2), (-88.0, 30.4), (-85.4, 29.7), (-83.0, 28.9),
         (-80.1, 25.2), (-80.5, 28.5), (-81.4, 31.4), (-79.0, 33.5),
         (-75.5, 35.2), (-76.0, 37.0), (-74.0, 39.7), (-70.7, 41.6),
         (-67.0, 44.8), (-69.0, 47.3), (-71.5, 45.0), (-75.4, 44.9),
         (-79.2, 43.3), (-82.4, 41.7), (-83.1, 42.3), (-82.5, 45.3),
         (-84.4, 46.5), (-88.0, 48.2), (-92.1, 46.7), (-95.2, 49.0),
         (-104.0, 49.0), (-111.0, 49.0), (-122.8, 49.0), (-124.7, 48.4)]

RADAR_SITES = {"KLOT": (41.6044, -88.0846), "KIWX": (41.3586, -85.7000)}


class MapCanvas(tk.Canvas):
    """Mercator-ish CONUS map that can zoom to the KLOT county area."""

    def __init__(self, parent, app, **kw):
        super().__init__(parent, bg="#0b1a26", highlightthickness=0, **kw)
        self.app = app
        self.zoom = 1.0
        self.center = (-88.5, 40.8)
        self.polygons = []
        self.bind("<Button-1>", self._click)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Configure>", lambda e: self.redraw())
        self.click_points = []

    # -- projection -----------------------------------------------------
    def _project(self, lon, lat):
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        span_lon = 62 / self.zoom
        span_lat = span_lon * h / w * 1.15
        x = (lon - (self.center[0] - span_lon / 2)) / span_lon * w
        y = ((self.center[1] + span_lat / 2) - lat) / span_lat * h
        return x, y

    def _unproject(self, x, y):
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        span_lon = 62 / self.zoom
        span_lat = span_lon * h / w * 1.15
        lon = self.center[0] - span_lon / 2 + x / w * span_lon
        lat = self.center[1] + span_lat / 2 - y / h * span_lat
        return lon, lat

    # -- interaction ----------------------------------------------------
    def _wheel(self, event):
        self.zoom = max(1.0, min(12.0, self.zoom * (1.2 if event.delta > 0 else 0.83)))
        self.redraw()

    def _click(self, event):
        lon, lat = self._unproject(event.x, event.y)
        self.click_points.append((lat, lon))
        self.redraw()

    def zoom_to(self, lat, lon, zoom=7.0):
        self.center = (lon, lat)
        self.zoom = zoom
        self.redraw()

    # -- drawing --------------------------------------------------------
    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        # grid
        for lon in range(-130, -60, 5):
            x0, _ = self._project(lon, 50)
            x1, _ = self._project(lon, 24)
            self.create_line(x0, 0, x0, h, fill="#16303f")
        for lat in range(24, 52, 5):
            _, y0 = self._project(-130, lat)
            self.create_line(0, y0, w, y0, fill="#16303f")
        # CONUS
        pts = []
        for lon, lat in CONUS:
            pts.extend(self._project(lon, lat))
        if len(pts) >= 4:
            self.create_polygon(pts, fill="#15303d", outline="#2f6b86", width=2)
        # radar sites
        for name, (lat, lon) in RADAR_SITES.items():
            x, y = self._project(lon, lat)
            self.create_oval(x - 4, y - 4, x + 4, y + 4, outline="#6ff2a8")
            self.create_text(x + 8, y, text=name, fill="#6ff2a8",
                             font=(ui.MONO, 7), anchor="w")
        # transmitters
        for sid, meta in STATIONS.items():
            lat, lon = (41.47, -87.06) if sid == "WXJ75" else (41.59, -87.34)
            x, y = self._project(lon, lat)
            self.create_rectangle(x - 4, y - 4, x + 4, y + 4, fill="#f7dc6f",
                                  outline="")
            self.create_text(x + 8, y, text=sid, fill="#f7dc6f",
                             font=(ui.MONO, 7, "bold"), anchor="w")
        # polygons (small circles)
        for poly in self.polygons:
            pts = []
            for lat, lon in poly:
                pts.extend(self._project(lon, lat))
            if len(pts) >= 4:
                self.create_polygon(pts, outline="#ff6b6b", fill="",
                                    width=2, dash=(4, 2))
                for i in range(0, len(pts), 2):
                    self.create_oval(pts[i] - 6, pts[i + 1] - 6,
                                     pts[i] + 6, pts[i + 1] + 6,
                                     outline="#ff6b6b", width=2)
        # click points
        for lat, lon in self.click_points:
            x, y = self._project(lon, lat)
            self.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#8fd3ff", outline="")
        self.create_text(8, 8, anchor="nw", fill="#5d7f95", font=(ui.MONO, 7),
                         text=f"ZOOM {self.zoom:.1f}x   CENTER "
                              f"{self.center[1]:.2f} {self.center[0]:.2f}")


class WarnGen(tk.Toplevel):
    """WarnGen / WatchGen - the warning and watch generator."""

    def __init__(self, master, app, watch=False):
        super().__init__(master)
        self.app = app
        self.engine = app.engine
        self.watch = watch
        self.title(("WatchGen  -  Watch Generator" if watch else
                    "WarnGen  -  Warning Generator") + "   ·   WFO LOT")
        ui.center(self, 1180, 780)
        self.configure(bg=ui.CAVE)

        tk.Label(self, text=("WATCHGEN  ·  WATCH GENERATOR" if watch else
                             "WARNGEN  ·  WARNING GENERATOR") +
                            "    ·    KLOT    ·    Chicago/Romeoville, IL",
                 bg=ui.PANEL, fg=ui.WHITE, font=(ui.FONT, 12, "bold"),
                 pady=8).pack(fill=tk.X)

        body = tk.Frame(self, bg=ui.CAVE)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)
        form = tk.Frame(body, bg=ui.CAVE, width=420)
        form.pack(side=tk.LEFT, fill=tk.Y)
        form.pack_propagate(False)
        out = tk.Frame(body, bg=ui.CAVE)
        out.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 0))

        # Event
        box = ui.dark_frame(form, "Product")
        box.pack(fill=tk.X, pady=3)
        self.product = tk.StringVar(
            value="SVA  Severe Thunderstorm Watch" if watch else
            "SVR  Severe Thunderstorm Warning")
        ttk.Combobox(box, textvariable=self.product,
                     values=[p for p in events.PRODUCT_LIST
                             if not watch or "Watch" in p],
                     state="readonly").pack(fill=tk.X, padx=6, pady=4)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(0, 6))
        tk.Label(r, text="ETN", bg=ui.CAVE, fg=ui.MUTED, font=(ui.FONT, 8)).pack(
            side=tk.LEFT)
        self.etn = tk.StringVar(value="0008")
        tk.Entry(r, textvariable=self.etn, width=7).pack(side=tk.LEFT, padx=4)
        tk.Label(r, text="Duration", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=(8, 2))
        self.duration = tk.StringVar(value="45")
        tk.Entry(r, textvariable=self.duration, width=5).pack(side=tk.LEFT)
        tk.Label(r, text="min", bg=ui.CAVE, fg=ui.MUTED,
                 font=(ui.FONT, 8)).pack(side=tk.LEFT, padx=2)

        # Basics
        box = ui.dark_frame(form, "Basics")
        box.pack(fill=tk.X, pady=3)
        self.loc = tk.StringVar(value=events.LOCATIONS[0])
        self.mot = tk.StringVar(value=events.MOTIONS[0])
        self.source = tk.StringVar(value="radar indicated")
        for label, var, values in (("Loc", self.loc, events.LOCATIONS),
                                   ("Mot", self.mot, events.MOTIONS),
                                   ("Source", self.source,
                                    ["radar indicated", "radar indicated rotation",
                                     "observed", "trained spotters"])):
            r = tk.Frame(box, bg=ui.CAVE)
            r.pack(fill=tk.X, padx=6, pady=2)
            tk.Label(r, text=label, bg=ui.CAVE, fg=ui.MUTED, width=7, anchor="w",
                     font=(ui.FONT, 8)).pack(side=tk.LEFT)
            ttk.Combobox(r, textvariable=var, values=values).pack(
                side=tk.LEFT, fill=tk.X, expand=True)
        r = tk.Frame(box, bg=ui.CAVE)
        r.pack(fill=tk.X, padx=6, pady=(2, 6))
        tk.Label(r, text="UGC", bg=ui.CAVE, fg=ui.MUTED, width=7, anchor="w",
                 font=(ui.FONT, 8)).pack(side=tk.LEFT)
        self.ugc = tk.StringVar(value="INZ001-INZ002")
        tk.Entry(r, textvariable=self.ugc).pack(side=tk.LEFT, fill=tk.X,
                                                expand=True)

        # Hazard details / CTAs
        box = ui.dark_frame(form, "Hazard Details  ·  Calls to Action")
        box.pack(fill=tk.BOTH, expand=True, pady=3)
        self.details = tk.Text(box, height=5, bg=ui.DARK, fg=ui.TEXT,
                               insertbackground=ui.TEXT, font=(ui.MONO, 8), bd=0)
        self.details.pack(fill=tk.X, padx=6, pady=3)
        self.details.insert("1.0", events.HAZARDS["SVR"]["basics"].format(
            time=tu.fmt_time(), loc=self.loc.get(), mot=self.mot.get()))
        self.cta = tk.Text(box, height=5, bg=ui.DARK, fg=ui.TEXT,
                           insertbackground=ui.TEXT, font=(ui.MONO, 8), bd=0)
        self.cta.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.cta.insert("1.0", events.HAZARDS["SVR"]["calls"][0])

        # Pathcast
        box = ui.dark_frame(form, "Pathcast  ·  Locations Impacted")
        box.pack(fill=tk.X, pady=3)
        self.cities = tk.Text(box, height=3, bg=ui.DARK, fg=ui.TEXT,
                              insertbackground=ui.TEXT, font=(ui.MONO, 8), bd=0)
        self.cities.pack(fill=tk.X, padx=6, pady=(3, 6))
        self.cities.insert("1.0", ", ".join(events.CITIES["INZ001"]))

        # Output
        bar = tk.Frame(out, bg=ui.CAVE)
        bar.pack(fill=tk.X)
        for text, cmd, col in (("Generate", self.generate, ui.GREEN),
                               ("Send to BMH", self.send, ui.RED),
                               ("To Text Editor", self.to_editor, ui.BLUE),
                               ("SAME Header", self.show_same, ui.STEEL)):
            ui.button(bar, text, cmd, col).pack(side=tk.LEFT, padx=2, pady=2)
        self.product_text = tk.Text(out, bg=ui.WHITE, fg=ui.PRODUCT_BLUE,
                                    font=(ui.MONO, 9), wrap=tk.WORD, bd=0)
        self.product_text.pack(fill=tk.BOTH, expand=True, pady=(4, 0))
        self.generate()

    # -- helpers --------------------------------------------------------
    def zones(self):
        return [z for z in self.ugc.get().replace(",", "-").split("-") if z]

    def code(self):
        return self.product.get().split()[0]

    def generate(self):
        code = self.code()
        try:
            duration = int(self.duration.get())
            etn = int(self.etn.get())
        except ValueError:
            duration, etn = 45, 8
        if self.watch:
            text = product_text.build_watch(code, self.zones(), duration=duration,
                                            etn=etn)
        else:
            text = product_text.build_warning(
                code, self.zones(), duration=duration, etn=etn,
                loc=self.loc.get(), motion=self.mot.get(),
                source=self.source.get(),
                cities=[c.strip() for c in self.cities.get("1.0", tk.END).split(",") if c.strip()],
                calls_to_action=self.cta.get("1.0", tk.END).strip(),
                hazard_details=self.details.get("1.0", tk.END).strip())
        self.product_text.delete("1.0", tk.END)
        self.product_text.insert("1.0", text)
        return text

    def _alert(self):
        return Alert(self.code(), self.zones(), sid="WXJ75",
                     duration=int(self.duration.get() or 45),
                     etn=int(self.etn.get() or 8),
                     text=self.cta.get("1.0", tk.END).strip())

    def send(self):
        for sid in STATIONS:
            alert = self._alert()
            alert.sid = sid
            self.engine.station(sid).add_alert(alert)
            self.app.transmit(sid, alert)
        self.app.log(f"WarnGen sent {self.code()} to WXJ75 and KBB58")

    def to_editor(self):
        self.app.open_text_editor()
        ws = self.app.workstation
        if ws:
            ws.product_var.set(self.product.get())
            ws.product_changed()
            ws.doc.body = self.generate()
            ws._load_document_into_editor()

    def show_same(self):
        hdr = product_text.same_header_for(self.code(), self.zones(),
                                           int(self.duration.get() or 45))
        self.product_text.insert("1.0", f"{hdr}\n\n")


class PolygonTool(tk.Toplevel):
    """KLOT Polygon Tool: draw single storm / line of storms small circles."""

    def __init__(self, master, app, mode="single"):
        super().__init__(master)
        self.app = app
        self.mode = mode
        self.title("KLOT Polygon Tool  -  AWIPS CAVE  ·  WFO LOT")
        ui.center(self, 1150, 760)
        self.configure(bg=ui.CAVE)
        bar = tk.Frame(self, bg=ui.PANEL)
        bar.pack(fill=tk.X)
        tk.Label(bar, text="KLOT POLYGON TOOL", bg=ui.PANEL, fg=ui.WHITE,
                 font=(ui.FONT, 11, "bold")).pack(side=tk.LEFT, padx=8, pady=6)
        self.mode_var = tk.StringVar(value=mode)
        for text, val in (("Single Storm", "single"), ("Line of Storms", "line")):
            tk.Radiobutton(bar, text=text, value=val, variable=self.mode_var,
                           command=self.redraw, bg=ui.PANEL, fg=ui.WHITE,
                           selectcolor=ui.STEEL, activebackground=ui.PANEL,
                           activeforeground=ui.WHITE,
                           font=(ui.FONT, 9)).pack(side=tk.LEFT, padx=6)
        ui.button(bar, "Zoom to KLOT", lambda: self.map.zoom_to(41.0, -87.3, 9),
                  ui.BLUE).pack(side=tk.LEFT, padx=4)
        ui.button(bar, "Zoom out", lambda: self.map.zoom_to(40.8, -88.5, 1),
                  ui.GREY).pack(side=tk.LEFT, padx=4)
        ui.button(bar, "Clear", self.clear, ui.STEEL).pack(side=tk.LEFT, padx=4)
        ui.button(bar, "Send LAT...LON to Editor", self.send_coords,
                  ui.GREEN).pack(side=tk.RIGHT, padx=6)

        self.map = MapCanvas(self, app)
        self.map.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.info = tk.StringVar(value="Click the map to drop storm points.")
        tk.Label(self, textvariable=self.info, bg=ui.CAVE, fg="#8fd3ff",
                 font=(ui.MONO, 8)).pack(fill=tk.X, padx=8, pady=(0, 6))
        self.map.bind("<ButtonRelease-1>", lambda e: self.redraw())

    def redraw(self):
        pts = self.map.click_points
        self.map.polygons = []
        if len(pts) >= 2:
            if self.mode_var.get() == "single":
                lat = sum(p[0] for p in pts) / len(pts)
                lon = sum(p[1] for p in pts) / len(pts)
                r = 0.05
                circle = [(lat + r * math.cos(a * math.pi / 6),
                           lon + r * math.sin(a * math.pi / 6) * 1.3)
                          for a in range(12)]
                self.map.polygons.append(circle)
            else:
                for i in range(len(pts) - 1):
                    (lat0, lon0), (lat1, lon1) = pts[i], pts[i + 1]
                    steps = 4
                    band = []
                    for s in range(steps + 1):
                        band.append((lat0 + (lat1 - lat0) * s / steps,
                                     lon0 + (lon1 - lon0) * s / steps))
                    self.map.polygons.append(band)
        self.map.redraw()
        self.info.set(f"{len(pts)} storm point(s) · "
                      f"{self.mode_var.get()} polygon · "
                      f"LAT...LON " + " ".join(f"{abs(a)*100:.0f} {abs(b)*100:.0f}"
                                               for a, b in pts[-8:]))

    def clear(self):
        self.map.click_points = []
        self.redraw()

    def send_coords(self):
        pts = self.map.click_points
        if not pts:
            return
        self.app.open_text_editor()
        ws = self.app.workstation
        if ws:
            ws.coords_text.delete("1.0", tk.END)
            ws.coords_text.insert("1.0", "\n".join(f"{a:.2f} {b:.2f}"
                                                   for a, b in pts))
            ws.paste_coords()


class CAVEMap(tk.Toplevel):
    """D2D: the CAVE map window with the CONUS view and zoom."""

    def __init__(self, master, app):
        super().__init__(master)
        self.title("AWIPS II CAVE  -  D2D  -  KLOT/LOT  -  Weather Radar")
        ui.center(self, 1180, 780)
        self.configure(bg=ui.CAVE)
        bar = tk.Frame(self, bg=ui.PANEL)
        bar.pack(fill=tk.X)
        tk.Label(bar, text="CAVE  D2D   ·   KLOT  LOT   ·   CONUS RADAR",
                 bg=ui.PANEL, fg=ui.WHITE, font=(ui.FONT, 11, "bold")).pack(
            side=tk.LEFT, padx=8, pady=6)
        for text, cmd, col in (("CONUS", lambda: self.map.zoom_to(40.8, -88.5, 1), ui.STEEL),
                               ("Zoom to LOT", lambda: self.map.zoom_to(41.2, -87.5, 8), ui.BLUE),
                               ("BMH Menu", app.open_bmh, ui.PURPLE),
                               ("WarnGen", app.open_warngen, ui.RED),
                               ("Polygon", app.open_polygon, ui.ORANGE)):
            ui.button(bar, text, cmd, col).pack(side=tk.LEFT, padx=3, pady=3)
        self.map = MapCanvas(self, app)
        self.map.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.map.zoom_to(41.2, -87.5, 8)
        self.after(500, lambda: self.map.zoom_to(41.2, -87.5, 8))
