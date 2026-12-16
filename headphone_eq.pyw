"""
Headphone EQ - a free, open-source system-wide equalizer for Windows 10/11.

A good-looking front-end for Equalizer APO: rotary Bass / Mid / Clarity / Treble knobs,
a draggable 10-band curve, ready-made profiles and per-device settings.
Equalizer APO does the actual audio processing; this app writes its config.txt,
which APO applies instantly - no restart needed.

Pure Python standard library (tkinter) - no extra packages.
"""
import cmath
import ctypes
import json
import math
import os
import shutil
import sys
import time
import tkinter as tk
import winreg
from tkinter import messagebox, simpledialog

__version__ = "2.0.0"

APO_DIR = r"C:\Program Files\EqualizerAPO"
APO_CONFIG = os.path.join(APO_DIR, "config", "config.txt")
APO_BACKUP = APO_CONFIG + ".bak-before-headphone-eq"
APO_CLSID = "{EACD2258-FCAC-4FF4-B36D-419E924A6D79}".lower()
RENDER_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render"
PROP_CONNECTOR = "{a45c254e-df1c-4efd-8020-67d146a850e0},2"
PROP_IFACE = "{b3f8fa53-0004-438e-9003-51a46e139bfc},6"
USER_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "HeadphoneEQ")
USER_FILE = os.path.join(USER_DIR, "settings.json")

BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
LABELS = ["31", "62", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"]
MAX_DB = 12
FS = 48000.0

# Tone knobs -> real filters that Equalizer APO runs.
#   key: (label, APO type, freq Hz, Q, min, max, colour, hint)
TONES = {
    "bass":    ("BASS",    "LSC", 105,  0.71, -12, 12, "#ff5f7e", "thump & rumble"),
    "mid":     ("MID",     "PK",  900,  0.70, -12, 12, "#ffb547", "body of vocals"),
    "clarity": ("CLARITY", "PK",  3200, 1.00, -12, 12, "#3ee0b0", "detail & presence"),
    "treble":  ("TREBLE",  "HSC", 7000, 0.71, -12, 12, "#4ea8ff", "sparkle & air"),
}
VOL_RANGE = (-12, 12)

#                         31  62 125 250 500  1k  2k  4k  8k 16k
PRESETS = {
    "Flat":               [0,  0,  0,  0,  0,  0,  0,  0,  0,  0],
    "Headphone Fix":      [6,  5,  4,  2,  0, -1,  0,  2,  2,  1],
    "Bass Boost":         [6,  6,  5,  3,  1,  0,  0,  0,  0,  0],
    "Bass Monster":       [10, 9,  7,  4,  1,  0,  0,  0,  0,  0],
    "V-Shape (Fun)":      [6,  5,  3,  0, -2, -2,  0,  2,  4,  4],
    "Warm & Smooth":      [4,  4,  3,  2,  1,  0, -1, -2, -2, -1],
    "Clarity":            [2,  1,  0, -1,  0,  1,  2,  3,  3,  2],
    "Vocals / Podcast":   [-4, -3, -1, 1,  2,  3,  3,  2,  0, -2],
    "Gaming (Footsteps)": [-2, -1, 0,  0,  0,  1,  3,  4,  3,  1],
    "Movies":             [5,  4,  2,  0,  0,  1,  2,  1,  1,  0],
    "Hip-Hop / EDM":      [8,  7,  5,  1, -1, -1,  0,  1,  2,  2],
    "Rock":               [4,  3,  1, -1, -1,  0,  2,  3,  3,  2],
    "Late Night":         [6,  5,  3,  1,  0,  0,  0,  1,  3,  3],
    # Tiny laptop drivers can't move air below ~150 Hz: boosting there only causes rattle.
    # Cut the unreachable sub-bass, lift upper-bass (where "bass" is actually heard), add clarity.
    "Laptop Speakers":    [-8, -5, 2,  4,  2,  0,  1,  2,  2,  1],
}

# ---------------------------------------------------------------- theme
BG, CARD, CARD2, BORDER = "#0d0f13", "#15181f", "#1b1f28", "#252a35"
FG, DIM, FAINT = "#eef0f5", "#7d8495", "#3a404d"
ACCENT, ACCENT2, CUT = "#5b8cff", "#a06bff", "#ff6b8b"
OK_C, WARN_C, ERR_C = "#4fe0a0", "#ffb547", "#ff7a6b"
FONT = "Segoe UI"


def blend(c1, c2, t):
    """Mix two #rrggbb colours (t=0 -> c1, t=1 -> c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


# ---------------------------------------------------------------- filter maths
def biquad_db(kind, f0, q, gain, f):
    """Magnitude (dB) of an RBJ-cookbook biquad at frequency f - same maths APO uses."""
    if gain == 0:
        return 0.0
    A = 10 ** (gain / 40)
    w0 = 2 * math.pi * f0 / FS
    c, s = math.cos(w0), math.sin(w0)
    al = s / (2 * q)
    sa = 2 * math.sqrt(A) * al
    if kind == "PK":
        b = (1 + al * A, -2 * c, 1 - al * A)
        a = (1 + al / A, -2 * c, 1 - al / A)
    elif kind == "LSC":
        b = (A * ((A + 1) - (A - 1) * c + sa), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - sa))
        a = ((A + 1) + (A - 1) * c + sa, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - sa)
    else:  # HSC
        b = (A * ((A + 1) + (A - 1) * c + sa), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - sa))
        a = ((A + 1) - (A - 1) * c + sa, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - sa)
    z = cmath.exp(-1j * 2 * math.pi * f / FS)
    h = (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    return 20 * math.log10(max(abs(h), 1e-9))


def graphic_db(gains, f):
    """Smooth interpolation of band gains in log-frequency (close to APO's GraphicEQ)."""
    lf = math.log10(f)
    pts = [math.log10(b) for b in BANDS]
    if lf <= pts[0]:
        return gains[0]
    if lf >= pts[-1]:
        return gains[-1]
    for i in range(len(pts) - 1):
        if pts[i] <= lf <= pts[i + 1]:
            t = (lf - pts[i]) / (pts[i + 1] - pts[i])
            t = (1 - math.cos(t * math.pi)) / 2
            return gains[i] + (gains[i + 1] - gains[i]) * t


FREQS = [10 ** (math.log10(20) + (math.log10(20000) - math.log10(20)) * i / 160) for i in range(161)]


def response_db(state, f):
    g = graphic_db(state["gains"], f)
    for key, (_l, kind, f0, q, *_r) in TONES.items():
        g += biquad_db(kind, f0, q, state["tones"].get(key, 0), f)
    return g


def safe_preamp(state):
    """How much to turn the signal down so the loudest boosted frequency can't clip."""
    peak = max(response_db(state, f) for f in FREQS)
    return -math.ceil(peak * 2) / 2 if peak > 0 else 0.0


# ---------------------------------------------------------------- devices
def apo_devices():
    """Playback devices that have Equalizer APO installed: [{guid, name, pattern, active, speaker}]."""
    out = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, RENDER_KEY)
    except OSError:
        return out
    i = 0
    while True:
        try:
            guid = winreg.EnumKey(root, i)
        except OSError:
            break
        i += 1
        try:
            with winreg.OpenKey(root, guid) as k:
                state = winreg.QueryValueEx(k, "DeviceState")[0]
            if state & 0x4 or state & 0x2:  # not present / disabled
                continue
            has_apo = False
            with winreg.OpenKey(root, guid + r"\FxProperties") as fx:
                j = 0
                while True:
                    try:
                        _n, v, _t = winreg.EnumValue(fx, j)
                    except OSError:
                        break
                    j += 1
                    if APO_CLSID in str(v).lower():
                        has_apo = True
                        break
            if not has_apo:
                continue
            with winreg.OpenKey(root, guid + r"\Properties") as p:
                conn = winreg.QueryValueEx(p, PROP_CONNECTOR)[0]
                iface = winreg.QueryValueEx(p, PROP_IFACE)[0]
            out.append({"guid": guid.lower(), "name": f"{conn} ({iface})", "pattern": f"{iface} {conn}",
                        "active": state == 1, "speaker": conn.lower().startswith("speaker")})
        except OSError:
            continue
    out.sort(key=lambda d: (not d["active"], d["name"]))
    return out


def launch_device_selector():
    """Open APO's Device Selector as admin (it needs its Qt plugin path set to start)."""
    params = ('/c set "QT_PLUGIN_PATH={0}\\qt" && set "QT_QPA_PLATFORM_PLUGIN_PATH={0}\\qt\\platforms" '
              '&& start "" "{0}\\DeviceSelector.exe"').format(APO_DIR)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", params, None, 0)


# ---------------------------------------------------------------- settings
def new_state(name="Headphone Fix"):
    return {"gains": list(PRESETS[name]), "tones": {k: 0 for k in TONES}, "volume": 0,
            "enabled": True, "last": name}


def load_settings():
    s = {"custom": {}, "devices": {}, "current_device": None}
    try:
        with open(USER_FILE, "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    if "gains" in s:  # v1 stored one global setup - keep it as the template for headphones
        s["template"] = {"gains": s.pop("gains"), "tones": s.pop("tones", {}), "volume": s.pop("volume", 0),
                         "enabled": s.pop("enabled", True), "last": s.pop("last", "Custom")}
    s["custom"] = {n: (p if isinstance(p, dict) else {"bands": p, "tones": {}}) for n, p in s["custom"].items()}
    for st in s["devices"].values():
        st["tones"] = {k: st.get("tones", {}).get(k, 0) for k in TONES}
    return s


def save_settings(data):
    os.makedirs(USER_DIR, exist_ok=True)
    with open(USER_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ---------------------------------------------------------------- widgets
class Knob(tk.Canvas):
    """Rotary knob with detents. Drag in a circle to turn it, scroll to step, double-click to reset."""

    def __init__(self, parent, label, hint, lo, hi, value, color, on_change, size=124, step=1):
        super().__init__(parent, width=size, height=size + 50, bg=CARD, highlightthickness=0, cursor="hand2")
        self.label, self.hint, self.lo, self.hi, self.step = label, hint, lo, hi, step
        self.color, self.on_change, self.size = color, on_change, size
        self.value = float(value)
        self.cx = self.cy = size / 2
        self.R = size / 2
        self.r_body = self.R - 17
        self.r_cap = self.r_body - 8
        self._last_ang = None
        self._acc = 0.0
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_last_ang", None))
        self.bind("<MouseWheel>", lambda e: self.set(self.value + (self.step if e.delta > 0 else -self.step), True))
        self.bind("<Double-Button-1>", lambda e: self.set(0, True))
        self._draw_static()
        self.draw()

    # --- interaction: relative rotation, so grabbing the knob never makes it jump
    def _angle(self, e):
        return math.degrees(math.atan2(self.cy - e.y, e.x - self.cx))

    def _press(self, e):
        self._last_ang, self._acc = self._angle(e), 0.0

    def _motion(self, e):
        if self._last_ang is None:
            return
        a = self._angle(e)
        d = (a - self._last_ang + 180) % 360 - 180  # shortest way round
        self._last_ang = a
        self._acc += -d / 270 * (self.hi - self.lo)  # clockwise = up
        steps = int(self._acc / self.step)
        if steps:
            self._acc -= steps * self.step
            self.set(self.value + steps * self.step, True)

    def set(self, v, notify=False):
        v = round(max(self.lo, min(self.hi, v)) / self.step) * self.step
        if v == self.value and notify:
            return
        self.value = float(v)
        self.draw()
        if notify:
            self.on_change()

    # --- drawing
    def _t(self, v):
        return (v - self.lo) / (self.hi - self.lo)

    def _pt(self, ang_deg, r):
        a = math.radians(ang_deg)
        return self.cx + math.cos(a) * r, self.cy - math.sin(a) * r

    def _draw_static(self):
        cx, cy, rb, rc = self.cx, self.cy, self.r_body, self.r_cap
        # soft drop shadow
        for i in range(6, 0, -1):
            r = rb + i
            self.create_oval(cx - r + 1, cy - r + 4, cx + r + 1, cy + r + 4, outline="",
                             fill=blend(CARD, "#000000", 0.12 * (7 - i)))
        # knurled body
        self.create_oval(cx - rb, cy - rb, cx + rb, cy + rb, fill="#1a1d24", outline="#30343f", width=1)
        # brushed-metal cap: stacked circles drifting toward the light (top-left)
        n = 26
        for i in range(n):
            t = i / (n - 1)
            r = rc * (1 - 0.78 * t)
            ox, oy = -rc * 0.22 * t, -rc * 0.26 * t
            col = blend("#23262e", "#666c7a", t ** 1.4)
            self.create_oval(cx + ox - r, cy + oy - r, cx + ox + r, cy + oy + r, fill=col, outline="", tags="cap")
        self.create_oval(cx - rc, cy - rc, cx + rc, cy + rc, outline="#0d0f13", width=2, tags="cap")
        self.create_arc(cx - rc + 2, cy - rc + 2, cx + rc - 2, cy + rc - 2, start=60, extent=110,
                        style="arc", outline="#8a90a0", width=1, tags="cap")

    def draw(self):
        self.delete("dyn")
        cx, cy, R = self.cx, self.cy, self.R
        t, t0 = self._t(self.value), self._t(0)
        ang = 225 - 270 * t
        n = int(round((self.hi - self.lo) / self.step))
        lo_t, hi_t = min(t, t0), max(t, t0)
        # detent ticks around the knob
        for i in range(n + 1):
            ti = i / n
            v = self.lo + i * self.step
            a = 225 - 270 * ti
            major = v % 6 == 0
            on = self.value != 0 and lo_t - 1e-9 <= ti <= hi_t + 1e-9
            col = self.color if on else ("#565c6a" if major else FAINT)
            x1, y1 = self._pt(a, R - 2)
            x2, y2 = self._pt(a, R - (10 if major else 7))
            self.create_line(x1, y1, x2, y2, fill=col, width=3 if major else 2, capstyle="round", tags="dyn")
        # knurled grip that turns with the knob
        for k in range(40):
            a = ang + k * 9
            x1, y1 = self._pt(a, self.r_body - 1)
            x2, y2 = self._pt(a, self.r_body - 7)
            self.create_line(x1, y1, x2, y2, fill="#2e333d" if k % 2 else "#101217", width=2, tags=("dyn", "grip"))
        self.tag_lower("grip", "cap")
        # glowing indicator dot
        x, y = self._pt(ang, self.r_cap - 10)
        for r, tt in ((9, 0.82), (6.5, 0.6), (4.5, 0.0)):
            self.create_oval(x - r, y - r, x + r, y + r, fill=blend(self.color, "#3a3e48", tt), outline="", tags="dyn")
        self.create_oval(x - 1.6, y - 2.2, x + 0.8, y - 0.2, fill="#ffffff", outline="", tags="dyn")
        # readouts
        txt = f"{self.value:+.0f} dB" if self.value else "0 dB"
        self.create_text(cx, self.size + 4, text=txt, fill=FG if self.value else DIM,
                         font=(FONT + " Semibold", 11), tags="dyn")
        self.create_text(cx, self.size + 23, text=self.label, fill=self.color, font=(FONT, 10, "bold"), tags="dyn")
        self.create_text(cx, self.size + 39, text=self.hint, fill=DIM, font=(FONT, 8), tags="dyn")


class Switch(tk.Canvas):
    """iOS-style on/off switch."""

    def __init__(self, parent, on_toggle):
        super().__init__(parent, width=58, height=30, bg=BG, highlightthickness=0, cursor="hand2")
        self.on = True
        self.bind("<Button-1>", lambda e: on_toggle())

    def set(self, on):
        self.on = on
        self.delete("all")
        col = ACCENT if on else "#2a2f3a"
        self.create_oval(2, 2, 28, 28, fill=col, outline="")
        self.create_oval(30, 2, 56, 28, fill=col, outline="")
        self.create_rectangle(15, 2, 43, 28, fill=col, outline="")
        x = 43 if on else 15
        self.create_oval(x - 11, 4, x + 11, 26, fill="#ffffff", outline="")


def rounded(canvas, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


# ---------------------------------------------------------------- app
class App(tk.Tk):
    GW, GH = 720, 230              # graph size
    GL, GR, GT, GB = 38, 14, 16, 26  # graph padding
    GRANGE = 18

    def __init__(self):
        super().__init__()
        self.title("Headphone EQ")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.settings = load_settings()
        self.devices = apo_devices()
        self.device = None
        self.gains_ = [0.0] * len(BANDS)
        self._pending = None
        self._loading = False
        self._last_scan = time.time()
        self._drag_band = None
        self._hover_band = None

        self._build_ui()
        self._refresh_profiles()
        self._refresh_device_menu()
        want = self.settings.get("current_device")
        guids = [d["guid"] for d in self.devices]
        self.select_device(want if want in guids else (guids[0] if guids else None))
        self.bind("<FocusIn>", self._maybe_rescan)
        self.after(10, self._dark_titlebar)

    def _dark_titlebar(self):
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
            r, g, b = (int(BG[i:i + 2], 16) for i in (1, 3, 5))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ctypes.c_int(b << 16 | g << 8 | r)), 4)
        except Exception:
            pass

    # ---------------- UI ----------------
    def _card(self, parent, **pack):
        f = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        f.pack(**pack)
        return f

    def _btn(self, parent, text, cmd, primary=False, bg=None):
        base = ACCENT if primary else CARD2
        b = tk.Label(parent, text=text, bg=base, fg="white" if primary else FG, padx=12, pady=5,
                     font=(FONT + " Semibold", 9), cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.config(bg=blend(base, "#ffffff", 0.12)))
        b.bind("<Leave>", lambda e: b.config(bg=base))
        return b

    def _logo(self, parent):
        c = tk.Canvas(parent, width=34, height=34, bg=BG, highlightthickness=0)
        rounded(c, 1, 1, 33, 33, 9, fill=CARD2, outline="")
        for i, h in enumerate((8, 16, 22, 12, 18)):
            x = 8 + i * 4.6
            col = blend(ACCENT, ACCENT2, i / 4)
            c.create_line(x, 17 - h / 2, x, 17 + h / 2, fill=col, width=3, capstyle="round")
        return c

    def _build_ui(self):
        # header
        top = self.topbar = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=20, pady=(16, 10))
        self._logo(top).pack(side="left")
        tt = tk.Frame(top, bg=BG)
        tt.pack(side="left", padx=10)
        tk.Label(tt, text="Headphone EQ", bg=BG, fg=FG, font=(FONT + " Semibold", 16)).pack(anchor="w")
        self.status = tk.Label(tt, text="", bg=BG, fg=DIM, font=(FONT, 9))
        self.status.pack(anchor="w")

        self.power = Switch(top, self.toggle)
        self.power.pack(side="right")
        self.power_lbl = tk.Label(top, text="", bg=BG, fg=DIM, font=(FONT + " Semibold", 9))
        self.power_lbl.pack(side="right", padx=8)

        dev = tk.Frame(top, bg=BG)
        dev.pack(side="right", padx=24)
        tk.Label(dev, text="OUTPUT DEVICE", bg=BG, fg=DIM, font=(FONT, 7, "bold")).pack(anchor="w")
        row = tk.Frame(dev, bg=BG)
        row.pack()
        self.dev_var = tk.StringVar()
        self.dev_menu = tk.OptionMenu(row, self.dev_var, "")
        self.dev_menu.config(bg=CARD2, fg=FG, activebackground=blend(CARD2, "#ffffff", 0.08), activeforeground=FG,
                             bd=0, highlightthickness=0, font=(FONT + " Semibold", 10), width=28, anchor="w",
                             cursor="hand2", relief="flat", indicatoron=False, padx=10, pady=4)
        self.dev_menu["menu"].config(bg=CARD2, fg=FG, activebackground=ACCENT, font=(FONT, 10), bd=0)
        self.dev_menu.pack(side="left")
        self._btn(row, "+", launch_device_selector).pack(side="left", padx=(6, 0))

        self.banner = tk.Label(self, bg="#3a1f1a", fg="#ffcfbf", font=(FONT, 9),
                               justify="left", padx=12, pady=8, anchor="w")

        body = self.body = tk.Frame(self, bg=BG)
        body.pack(fill="both", padx=20, pady=(0, 10))

        # sidebar: profiles
        side = self._card(body, side="left", fill="y", padx=(0, 14))
        tk.Label(side, text="PROFILES", bg=CARD, fg=DIM, font=(FONT, 8, "bold")).pack(anchor="w", padx=14, pady=(12, 6))
        self.plist = tk.Frame(side, bg=CARD)
        self.plist.pack(fill="both", expand=True, padx=6)
        btns = tk.Frame(side, bg=CARD)
        btns.pack(fill="x", padx=10, pady=10, side="bottom")
        self._btn(btns, "Save as\u2026", self.save_custom, primary=True).pack(side="left", expand=True, fill="x", padx=2)
        self._btn(btns, "Delete", self.delete_custom).pack(side="left", expand=True, fill="x", padx=2)

        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both")

        # graph card
        gcard = self._card(right, fill="x")
        head = tk.Frame(gcard, bg=CARD)
        head.pack(fill="x", padx=14, pady=(10, 0))
        self.current_name = tk.StringVar()
        tk.Label(head, textvariable=self.current_name, bg=CARD, fg=FG, font=(FONT + " Semibold", 13)).pack(side="left")
        tk.Label(head, text="drag the dots to fine-tune", bg=CARD, fg=DIM, font=(FONT, 8)).pack(side="right")
        self.canvas = tk.Canvas(gcard, width=self.GW, height=self.GH, bg=CARD, highlightthickness=0)
        self.canvas.pack(padx=8, pady=(2, 8))
        self.canvas.bind("<Motion>", self._g_hover)
        self.canvas.bind("<ButtonPress-1>", self._g_press)
        self.canvas.bind("<B1-Motion>", self._g_drag)
        self.canvas.bind("<ButtonRelease-1>", self._g_release)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None))
        self.canvas.bind("<Double-Button-1>", self._g_reset)

        # knobs card
        kcard = self._card(right, fill="x", pady=(14, 0))
        knobs = tk.Frame(kcard, bg=CARD)
        knobs.pack(padx=12, pady=(14, 6))
        self.knobs = {}
        for key, (label, _k, _f, _q, lo, hi, col, hint) in TONES.items():
            k = Knob(knobs, label, hint, lo, hi, 0, col, self._changed)
            k.pack(side="left", padx=6)
            self.knobs[key] = k
        tk.Frame(knobs, bg=BORDER, width=1, height=150).pack(side="left", padx=14)
        self.vol_knob = Knob(knobs, "VOLUME", "make-up gain", *VOL_RANGE, 0, "#d9dce5", self._changed)
        self.vol_knob.pack(side="left", padx=6)

        info = tk.Frame(kcard, bg=CARD)
        info.pack(fill="x", padx=16, pady=(0, 12))
        self.level_lbl = tk.Label(info, text="", bg=CARD, fg=DIM, font=(FONT, 9), anchor="w", justify="left")
        self.level_lbl.pack(side="left")
        self._btn(info, "Reset knobs", self.reset_knobs).pack(side="right")

        foot = tk.Frame(self, bg=BG)
        foot.pack(fill="x", padx=20, pady=(0, 12))
        tk.Label(foot, text="turn knobs by dragging in a circle \u00b7 scroll = 1 dB step \u00b7 double-click = reset",
                 bg=BG, fg=FAINT, font=(FONT, 8)).pack(side="left")
        tk.Label(foot, text=f"v{__version__} \u00b7 powered by Equalizer APO", bg=BG, fg=FAINT,
                 font=(FONT, 8)).pack(side="right")

    def _refresh_profiles(self):
        for w in self.plist.winfo_children():
            w.destroy()
        self.prow = {}
        cur = self.current_name.get().replace("  \u2022 edited", "")
        names = [(n, False) for n in PRESETS] + [(n, True) for n in self.settings["custom"]]
        for name, custom in names:
            sel = name == cur
            row = tk.Frame(self.plist, bg=CARD2 if sel else CARD, cursor="hand2")
            row.pack(fill="x", pady=1)
            bar = tk.Frame(row, bg=ACCENT if sel else (CARD2 if sel else CARD), width=3)
            bar.pack(side="left", fill="y")
            lbl = tk.Label(row, text=("\u2605  " if custom else "") + name, bg=row["bg"],
                           fg=FG if sel else blend(FG, DIM, 0.35), font=(FONT + (" Semibold" if sel else ""), 10),
                           anchor="w", padx=10, pady=4, width=18, cursor="hand2")
            lbl.pack(side="left", fill="x")
            for w in (row, lbl):
                w.bind("<Button-1>", lambda e, n=name, c=custom: self.pick_profile(n, c))
                if not sel:
                    w.bind("<Enter>", lambda e, r=row, l=lbl: (r.config(bg=CARD2), l.config(bg=CARD2)))
                    w.bind("<Leave>", lambda e, r=row, l=lbl: (r.config(bg=CARD), l.config(bg=CARD)))
            self.prow[name] = custom
        self._selected_custom = cur if cur in self.settings["custom"] else None

    # ---------------- devices ----------------
    def _label(self, d):
        return ("\U0001F50A  " if d["speaker"] else "\U0001F3A7  ") + d["name"] + ("" if d["active"] else "  (off)")

    def _refresh_device_menu(self):
        menu = self.dev_menu["menu"]
        menu.delete(0, "end")
        for d in self.devices:
            menu.add_command(label=self._label(d), command=lambda g=d["guid"]: self.select_device(g))
        menu.add_separator()
        menu.add_command(label="+  Add a device\u2026", command=launch_device_selector)
        if not self.devices:
            self.dev_var.set("No devices \u2014 click +")

    def _maybe_rescan(self, _e=None):
        """Pick up devices added in the Device Selector / plugged in, without restarting the app."""
        if time.time() - self._last_scan < 2:
            return
        self._last_scan = time.time()
        found = apo_devices()
        if [(d["guid"], d["active"]) for d in found] != [(d["guid"], d["active"]) for d in self.devices]:
            self.devices = found
            self._refresh_device_menu()
            guids = [d["guid"] for d in found]
            self.select_device(self.device if self.device in guids else (guids[0] if guids else None))

    def state_for(self, guid):
        st = self.settings["devices"].get(guid)
        if st is None:
            d = next((d for d in self.devices if d["guid"] == guid), None)
            if d and d["speaker"]:
                st = new_state("Laptop Speakers")
            else:
                st = json.loads(json.dumps(self.settings.get("template") or new_state()))
                st["tones"] = {k: st.get("tones", {}).get(k, 0) for k in TONES}
            self.settings["devices"][guid] = st
        return st

    def select_device(self, guid):
        if self._pending:  # flush edits of the device we're leaving
            self.after_cancel(self._pending)
            self.apply()
        self.device = guid
        self.settings["current_device"] = guid
        d = next((d for d in self.devices if d["guid"] == guid), None)
        self._check_apo()
        if not d:
            self._update_power()
            return
        self.dev_var.set(self._label(d))
        st = self.state_for(guid)
        self._loading = True
        self.gains_ = [float(g) for g in st["gains"]]
        for k, kn in self.knobs.items():
            kn.set(st["tones"].get(k, 0))
        self.vol_knob.set(st.get("volume", 0))
        self._loading = False
        self.current_name.set(st.get("last", "Custom"))
        self._refresh_profiles()
        self._redraw()
        self.apply()

    # ---------------- state ----------------
    def tones(self):
        return {k: kn.value for k, kn in self.knobs.items()}

    def ui_state(self):
        return {"gains": [round(g, 1) for g in self.gains_], "tones": self.tones()}

    def pick_profile(self, name, custom):
        if custom:
            p = self.settings["custom"][name]
            bands, tones = p["bands"], p.get("tones", {})
        else:
            bands, tones = PRESETS[name], {}
        self._loading = True
        self.gains_ = [float(g) for g in bands]
        for k, kn in self.knobs.items():
            kn.set(tones.get(k, 0))
        self._loading = False
        self.current_name.set(name)
        self._refresh_profiles()
        self._changed(keep_name=True)

    def _changed(self, keep_name=False):
        if self._loading:
            return
        if not keep_name and not self.current_name.get().endswith("edited"):
            self.current_name.set(self.current_name.get() + "  \u2022 edited")
        self._redraw()
        if self._pending:
            self.after_cancel(self._pending)
        self._pending = self.after(120, self.apply)

    def reset_knobs(self):
        for kn in list(self.knobs.values()) + [self.vol_knob]:
            kn.set(0)
        self._changed()

    def toggle(self):
        if self.device:
            st = self.state_for(self.device)
            st["enabled"] = not st.get("enabled", True)
            self.apply()

    def save_custom(self):
        name = simpledialog.askstring("Save profile", "Name for this profile:", parent=self)
        if not name or not name.strip():
            return
        name = name.strip()
        self.settings["custom"][name] = {"bands": self.ui_state()["gains"], "tones": self.tones()}
        self.current_name.set(name)
        self._refresh_profiles()
        self.apply()

    def delete_custom(self):
        name = self._selected_custom
        if not name:
            messagebox.showinfo("Delete", "Pick one of your own (\u2605) profiles first, then press Delete.", parent=self)
            return
        del self.settings["custom"][name]
        self._refresh_profiles()
        save_settings(self.settings)

    def _check_apo(self):
        if not os.path.isdir(os.path.dirname(APO_CONFIG)):
            msg = ("Equalizer APO is not installed, so the sound isn't changing yet.  Install it free from "
                   "equalizerapo.com, tick your headphones in the Device Selector, reboot, then reopen this app.")
        elif not self.devices:
            msg = "Equalizer APO isn't attached to any playback device yet. Click  +  next to the device picker."
        else:
            self.banner.pack_forget()
            return
        self.banner.config(text=msg)
        self.banner.pack(fill="x", padx=20, pady=(0, 10), before=self.body)

    def _update_power(self):
        on = bool(self.device) and self.state_for(self.device).get("enabled", True)
        self.power.set(on)
        self.power_lbl.config(text="EQ ON" if on else "EQ OFF", fg=ACCENT if on else DIM)
        return on

    # ---------------- write APO config ----------------
    def apply(self):
        self._pending = None
        if self.device:
            st = self.state_for(self.device)
            st.update(self.ui_state(), volume=self.vol_knob.value,
                      last=self.current_name.get().replace("  \u2022 edited", ""))
            safe = safe_preamp(st)
            vol = st["volume"]
            if vol > 0:
                self.level_lbl.config(fg=WARN_C, text=f"\u26a0  VOLUME is {vol:+.0f} dB above the safe level: louder, but very "
                                                      f"bassy songs may crackle. Turn it down if they do.")
            else:
                self.level_lbl.config(fg=DIM, text=f"\u2713  Distortion-safe: the EQ lowers the level by {-safe:.1f} dB to "
                                                   f"make room for boosts. Too quiet? Turn up VOLUME.")
        on = self._update_power()
        save_settings(self.settings)

        if not os.path.isdir(os.path.dirname(APO_CONFIG)):
            self.status.config(text="\u25cf  Equalizer APO not found", fg=ERR_C)
            return
        lines = ["# Written by Headphone EQ - edits here will be overwritten", ""]
        for d in self.devices:
            st = self.state_for(d["guid"])
            lines.append(f"# {d['name']}")
            lines.append(f"Device: {d['pattern']}")
            if st.get("enabled", True):
                lines.append(f"Preamp: {round(safe_preamp(st) + st.get('volume', 0), 1)} dB")
                lines.append("GraphicEQ: " + "; ".join(f"{f} {x}" for f, x in zip(BANDS, st["gains"])))
                for key, (_l, kind, f0, q, *_r) in TONES.items():
                    if st["tones"].get(key):
                        lines.append(f"Filter: ON {kind} Fc {f0} Hz Gain {st['tones'][key]} dB Q {q}")
            else:
                lines.append("Preamp: 0 dB")
            lines.append("")
        try:
            if os.path.exists(APO_CONFIG) and not os.path.exists(APO_BACKUP):
                shutil.copy2(APO_CONFIG, APO_BACKUP)
            with open(APO_CONFIG, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            self.status.config(text="\u25cf  Live \u2014 applied to all apps" if on else "\u25cb  Bypassed",
                               fg=OK_C if on else DIM)
        except PermissionError:
            self.status.config(text="\u25cf  No permission to write the APO config \u2014 run once as admin", fg=ERR_C)

    # ---------------- graph ----------------
    def _xf(self, f):
        lo, hi = math.log10(20), math.log10(20000)
        return self.GL + (math.log10(f) - lo) / (hi - lo) * (self.GW - self.GL - self.GR)

    def _yd(self, d):
        R = self.GRANGE
        return self.GT + (R - max(-R, min(R, d))) / (2 * R) * (self.GH - self.GT - self.GB)

    def _dy(self, y):
        R = self.GRANGE
        return R - (y - self.GT) / (self.GH - self.GT - self.GB) * 2 * R

    def _band_at(self, x, y):
        best = min(range(len(BANDS)), key=lambda i: abs(self._xf(BANDS[i]) - x))
        bx, by = self._xf(BANDS[best]), self._yd(self.gains_[best])
        return best if abs(bx - x) < 16 and abs(by - y) < 22 else None

    def _set_hover(self, i):
        if i != self._hover_band:
            self._hover_band = i
            self._redraw()

    def _g_hover(self, e):
        if self._drag_band is None:
            self._set_hover(self._band_at(e.x, e.y))
            self.canvas.config(cursor="sb_v_double_arrow" if self._hover_band is not None else "")

    def _g_press(self, e):
        self._drag_band = self._band_at(e.x, e.y)

    def _g_drag(self, e):
        if self._drag_band is None:
            return
        v = round(max(-MAX_DB, min(MAX_DB, self._dy(e.y))) * 2) / 2
        if v != self.gains_[self._drag_band]:
            self.gains_[self._drag_band] = v
            self._hover_band = self._drag_band
            self._changed()

    def _g_release(self, _e):
        self._drag_band = None

    def _g_reset(self, e):
        i = self._band_at(e.x, e.y)
        if i is not None:
            self.gains_[i] = 0.0
            self._changed()

    def _redraw(self):
        c = self.canvas
        c.delete("all")
        W, H = self.GW, self.GH
        x0, x1 = self.GL, W - self.GR
        y0 = self._yd(0)
        rounded(c, x0 - 4, self.GT - 6, x1 + 4, H - self.GB + 6, 10, fill="#12151b", outline="")
        for d in (-18, -12, -6, 6, 12, 18):
            c.create_line(x0, self._yd(d), x1, self._yd(d), fill="#1d212a", dash=(2, 4))
            c.create_text(x0 - 8, self._yd(d), text=f"{d:+d}", fill=FAINT, anchor="e", font=(FONT, 7))
        c.create_line(x0, y0, x1, y0, fill="#2c313c")
        c.create_text(x0 - 8, y0, text="0", fill=DIM, anchor="e", font=(FONT, 7))
        for f in (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000):
            c.create_line(self._xf(f), self.GT, self._xf(f), H - self.GB, fill="#191c24")
        for f, l in zip(BANDS, LABELS):
            c.create_text(self._xf(f), H - 10, text=l + ("" if "k" in l else ""), fill=DIM, font=(FONT, 8))

        st = self.ui_state()
        pts = [(self._xf(f), self._yd(response_db(st, f))) for f in FREQS]
        # gradient fill: each slice is tinted by how far it is from 0 dB
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            depth = min(1.0, abs((ya + yb) / 2 - y0) / (y0 - self.GT))
            base = ACCENT if (ya + yb) / 2 <= y0 else CUT
            col = blend("#12151b", base, 0.10 + 0.32 * depth)
            c.create_polygon(xa, y0, xa, ya, xb, yb, xb, y0, fill=col, outline=col)
        # profile-only curve (dashed) + glowing result curve
        base_pts = [p for f in FREQS for p in (self._xf(f), self._yd(graphic_db(st["gains"], f)))]
        c.create_line(base_pts, fill="#3b4459", width=1.5, dash=(4, 3), smooth=True)
        flat = [p for xy in pts for p in xy]
        for w, t in ((10, 0.86), (6, 0.7), (3.5, 0.35)):
            c.create_line(flat, fill=blend(ACCENT, "#12151b", t), width=w, smooth=True, capstyle="round")
        n = len(flat) // 2
        for i in range(n - 1):  # colour sweep blue -> violet along the curve
            col = blend(ACCENT, ACCENT2, i / (n - 1))
            c.create_line(flat[2 * i], flat[2 * i + 1], flat[2 * i + 2], flat[2 * i + 3], fill=col, width=2.2,
                          capstyle="round")
        # band handles
        for i, f in enumerate(BANDS):
            x, y = self._xf(f), self._yd(self.gains_[i])
            hot = i in (self._hover_band, self._drag_band)
            r = 7 if hot else 5
            if hot:
                c.create_oval(x - 12, y - 12, x + 12, y + 12, fill=blend(ACCENT2, "#12151b", 0.75), outline="")
            c.create_oval(x - r, y - r, x + r, y + r, fill=ACCENT2 if hot else "#12151b",
                          outline=blend(ACCENT, ACCENT2, i / 9), width=2)
        hb = self._drag_band if self._drag_band is not None else self._hover_band
        if hb is not None:
            x, y = self._xf(BANDS[hb]), self._yd(self.gains_[hb])
            label = f"{LABELS[hb]}{'' if 'k' in LABELS[hb] else ' Hz'}   {self.gains_[hb]:+.1f} dB"
            tx = min(max(x, x0 + 60), x1 - 60)
            ty = y - 26 if y > self.GT + 34 else y + 26
            rounded(c, tx - 58, ty - 11, tx + 58, ty + 11, 8, fill=CARD2, outline="")
            c.create_text(tx, ty, text=label, fill=FG, font=(FONT + " Semibold", 9))
        c.create_text(x1 - 4, self.GT + 4, text="\u2014 result    - - profile", fill=FAINT, anchor="ne",
                      font=(FONT, 7))


if __name__ == "__main__":
    app = App()
    if "--minimized" in sys.argv:  # used by the Windows startup shortcut
        app.iconify()
    app.mainloop()
