"""
Shared look and feel: colours, fonts and a handful of small widgets used by
every KLOT window (the AWIPS II CAVE inspired flat dark chrome).
"""

import tkinter as tk
from tkinter import ttk

# ── Palette ─────────────────────────────────────────────────────────────
NAVY = "#0d1b2a"
CAVE = "#10202f"
STEEL = "#1b3a55"
PANEL = "#16324a"
LINE = "#2c4a63"
TEXT = "#e8f0f7"
MUTED = "#8fa9bf"
LIGHT = "#eef2f5"
WHITE = "#ffffff"

GREEN = "#1e8e3e"          # OPERATIONAL
YELLOW = "#e8b90c"
GOLD = "#a67c00"         # TEST / predicted
RED = "#b3202a"            # interrupt / disconnected
BLUE = "#1f5fa8"
ORANGE = "#c96a12"
PURPLE = "#5b2c6f"
DGREEN = "#14532d"         # periodic (dark green)
BGREEN = "#1f7a44"
GREY = "#4a5a68"
DARK = "#0a1420"

PRODUCT_BLUE = "#1a5276"   # the product text colour in the editor

FONT = "Segoe UI"
MONO = "Consolas"


def apply_theme(root):
    """ttk styling for the whole application."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", font=(FONT, 9), background=LIGHT, foreground="#12263a")
    style.configure("TNotebook", background=LIGHT, borderwidth=0)
    style.configure("TNotebook.Tab", padding=(12, 5), font=(FONT, 9, "bold"),
                    background="#cfd8e0", foreground="#12263a")
    style.map("TNotebook.Tab",
              background=[("selected", STEEL)], foreground=[("selected", WHITE)])
    style.configure("TFrame", background=LIGHT)
    style.configure("TLabelframe", background=LIGHT, bordercolor="#b9c5cf")
    style.configure("TLabelframe.Label", background=LIGHT,
                    font=(FONT, 9, "bold"), foreground=STEEL)
    style.configure("TLabel", background=LIGHT)
    style.configure("TCheckbutton", background=LIGHT)
    style.configure("TRadiobutton", background=LIGHT)
    style.configure("Treeview", rowheight=21, font=(MONO, 9),
                    fieldbackground=WHITE)
    style.configure("Treeview.Heading", font=(FONT, 9, "bold"),
                    background="#d6dee5")
    style.configure("TCombobox", padding=2)
    style.configure("TButton", padding=(8, 4), font=(FONT, 9, "bold"))
    style.configure("TEntry", padding=2)
    style.configure("TLabelframe.Dark", background=CAVE)
    return style


def button(parent, text, command, color=STEEL, fg=WHITE, width=None,
           font=(FONT, 9, "bold"), **kw):
    """Flat AWIPS style button."""
    b = tk.Button(parent, text=text, command=command, bg=color, fg=fg,
                  activebackground=DARK, activeforeground=WHITE,
                  font=font, relief=tk.FLAT, padx=10, pady=5,
                  cursor="hand2", bd=0, highlightthickness=0, **kw)
    if width:
        b.configure(width=width)
    return b


def label(parent, text, color=TEXT, bg=CAVE, font=(FONT, 9), **kw):
    return tk.Label(parent, text=text, bg=bg, fg=color, font=font, **kw)


def status_dot(parent, bg=CAVE, size=12):
    c = tk.Canvas(parent, width=size, height=size, bg=bg,
                  highlightthickness=0, bd=0)
    dot = c.create_oval(1, 1, size - 1, size - 1, fill=RED, outline="")
    c.set_color = lambda color: c.itemconfigure(dot, fill=color)
    return c


def separator(parent, color=LINE):
    return tk.Frame(parent, bg=color, height=1)


class ScrollFrame(tk.Frame):
    """A vertically scrollable frame (mouse wheel aware)."""

    def __init__(self, parent, bg=CAVE, **kw):
        super().__init__(parent, bg=bg, **kw)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.bar = ttk.Scrollbar(self, orient="vertical",
                                 command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.window = self.canvas.create_window((0, 0), window=self.inner,
                                                anchor="nw")
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.bar.pack(side=tk.RIGHT, fill=tk.Y)
        self.inner.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind_all("<MouseWheel>", self._on_wheel, add="+")

    def _on_configure(self, _e=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self.window, width=event.width)

    def _on_wheel(self, event):
        try:
            if self.winfo_containing(event.x_root, event.y_root) is None:
                return
            self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except Exception:
            pass


def dark_frame(parent, title=None, **kw):
    if title:
        f = tk.LabelFrame(parent, text=f" {title} ", bg=CAVE, fg=MUTED,
                          font=(FONT, 8, "bold"), bd=1, relief=tk.GROOVE,
                          labelanchor="nw", **kw)
    else:
        f = tk.Frame(parent, bg=CAVE, **kw)
    return f


def tree(parent, columns, height=8, show="headings", widths=None):
    t = ttk.Treeview(parent, columns=[c[0] for c in columns], show=show,
                     height=height)
    for i, (key, head, w) in enumerate(columns):
        t.heading(key, text=head)
        t.column(key, width=widths[i] if widths else w, anchor="w",
                 stretch=True)
    bar = ttk.Scrollbar(parent, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=bar.set)
    return t, bar


def center(win, width, height):
    win.update_idletasks()
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    width = min(width, sw - 40)
    height = min(height, sh - 80)
    x = max(0, (sw - width) // 2)
    y = max(0, (sh - height) // 3)
    win.geometry(f"{width}x{height}+{x}+{y}")
