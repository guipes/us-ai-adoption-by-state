"""
Animated hex map: business AI use by US state (Census BTOS).

Reads   data/raw/btos_ai_by_state_periods.csv   state estimates per survey round
        data/raw/btos_ai_national_periods.csv   national estimates per survey round
Writes  data/processed/btos_ai_by_state_pooled.csv   pooled state estimates, gaps, 95% test
        output/btos_ai_by_state.gif, output/btos_ai_by_state.mp4   1080x1350 (4:5) animation
        output/frame_now.png, output/frame_future.png               still frames

See README.md for the method. Run from the repository root:
    python src/make_btos_ai_map.py
"""
import os, subprocess, shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import RegularPolygon, Rectangle, FancyBboxPatch
from matplotlib import font_manager
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
PROCESSED = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "output")
W, H, DPI = 1080, 1350, 100

# Inter (https://rsms.me/inter/) if installed, otherwise matplotlib's default font
_installed = {f.name for f in font_manager.fontManager.ttflist}
FONT = "Inter" if "Inter" in _installed else "DejaVu Sans"
plt.rcParams["font.family"] = FONT

# ---------------------------------------------------------------- data
per = pd.read_csv(os.path.join(RAW, "btos_ai_by_state_periods.csv"))
nat = pd.read_csv(os.path.join(RAW, "btos_ai_national_periods.csv"))
MEAS = ["ai_current", "ai_future"]
US = {m: nat[m].mean() for m in MEAS}
US_SE = {m: np.sqrt((nat[m + "_se"] ** 2).sum()) / len(nat) for m in MEAS}

rows = []
for st, g in per.groupby("state"):
    r = {"state": st}
    for m in MEAS:
        gg = g.dropna(subset=[m])
        k = len(gg)
        r[m] = gg[m].mean() if k else np.nan
        r[m + "_se"] = np.sqrt((gg[m + "_se"] ** 2).sum()) / k if k else np.nan
        r[m + "_periods"] = k
        r[m + "_gap_pp"] = r[m] - US[m]
        r[m + "_clear95"] = bool(abs(r[m + "_gap_pp"]) > 1.96 * np.sqrt(r[m + "_se"] ** 2 + US_SE[m] ** 2)) if k else False
        r[m + "_enough"] = k >= 2
    rows.append(r)
P = pd.DataFrame(rows).set_index("state")
os.makedirs(PROCESSED, exist_ok=True)
P.round(3).to_csv(os.path.join(PROCESSED, "btos_ai_by_state_pooled.csv"))

REGIONS = {
    "Northeast": "CT ME MA NH RI VT NJ NY PA",
    "Midwest": "IL IN MI OH WI IA KS MN MO NE ND SD",
    "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
    "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA",
}
REG = {}
for name, sts in REGIONS.items():
    s = P.loc[sts.split()]
    REG[name] = {m: s.loc[s[m + "_enough"], m].mean() for m in MEAS}
# Benchmark for the region bars: the simple average of all states (same method as the regions),
# so the bars compare like with like. The US estimate weights firms, not states.
STATE_AVG = {m: P.loc[P[m + "_enough"], m].mean() for m in MEAS}

# ---------------------------------------------------------------- hex layout
# (row, x) ; odd rows sit half a hex to the right
LAYOUT = {
    0: {"AK": 0, "ME": 11},
    1: {"VT": 9.5, "NH": 10.5},
    2: {"WA": 1, "ID": 2, "MT": 3, "ND": 4, "MN": 5, "WI": 6, "MI": 8, "NY": 9, "MA": 10},
    3: {"OR": 1.5, "NV": 2.5, "WY": 3.5, "SD": 4.5, "IA": 5.5, "IL": 6.5, "IN": 7.5,
        "OH": 8.5, "PA": 9.5, "CT": 10.5, "RI": 11.5},
    4: {"CA": 1, "UT": 2, "CO": 3, "NE": 4, "MO": 5, "KY": 6, "WV": 7, "VA": 8, "MD": 9, "NJ": 10},
    5: {"AZ": 1.5, "NM": 2.5, "KS": 3.5, "AR": 4.5, "TN": 5.5, "NC": 6.5, "SC": 7.5,
        "DC": 8.5, "DE": 9.5},
    6: {"OK": 3, "LA": 4, "MS": 5, "AL": 6, "GA": 7},
    7: {"HI": 0.5, "TX": 3.5, "FL": 7.5},
}
POS = {st: (x, r) for r, d in LAYOUT.items() for st, x in d.items()}
assert len(POS) == 51 and set(POS) == set(P.index), set(P.index) ^ set(POS)

# ---------------------------------------------------------------- colors
INK = "#1d1d1f"
GRAY = "#6e6e73"
LIGHT = "#a1a1a6"
GREEN = "#1f8a4c"
BG = "#ffffff"
NODATA = "#dcdcdc"
EDGES = [-10, -7, -5, -3, -1, 1, 3, 5, 7, 10]  # percentage points
BINS = ["#6b3d0f", "#985a1c", "#c2893b", "#e0b870", "#f1dcae",  # below
        "#e6e6e6",                                              # within +/-1
        "#cfe8c8", "#97cf98", "#58ad6c", "#2b8a50", "#0f5f35"]  # above


def hex2rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255.0


def bin_color(gap):
    return hex2rgb(BINS[int(np.searchsorted(EDGES, gap, side="right"))])


FADE = 0.8  # fill blends toward white when the gap is inside the margin of error


def state_color(st, m):
    """Return (fill, edge). Clear gaps are solid; uncertain gaps keep only a colored outline."""
    r = P.loc[st]
    if not r[m + "_enough"]:
        return hex2rgb(NODATA), hex2rgb(NODATA)
    c = bin_color(r[m + "_gap_pp"])
    if not r[m + "_clear95"]:
        return c + (1 - c) * FADE, c
    return c, c


def lum(c):
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ease(t):
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- drawing helpers
def text(ax, x, y, s, size, color=INK, weight="normal", ha="left", va="baseline", alpha=1, **kw):
    return ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va,
                   alpha=alpha, family=FONT, **kw)


def rich(ax, fig, x, y, parts, size, weight="bold"):
    """Draw text segments of different colors on one line."""
    r = fig.canvas.get_renderer()
    for s, col in parts:
        t = text(ax, x, y, s, size, col, weight)
        bb = t.get_window_extent(renderer=r)
        # convert px width (display) to data units (1 data unit = 1 px here)
        x += bb.width
    return x


VIEWS = {
    "ai_current": {"tab": "Using AI now", "sub": "in the two weeks before the survey"},
    "ai_future": {"tab": "Expect to use AI", "sub": "in the next six months"},
}


def render(t):
    """t=0: AI now; t=1: AI in next six months (values blended in between)."""
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    fig.canvas.draw()
    L = 64  # left margin

    # title
    rich(ax, fig, L, 92, [("About ", INK), ("1 in 4", GREEN), (" US firms use AI,", INK)], 36)
    rich(ax, fig, L, 144, [("and the gap between states is ", INK), ("wide", GREEN)], 36)
    sub = ("Share of firms that used AI in the two weeks before each survey round, and that\n"
           "expect to use it in the next six months, by state, compared with the US average.\n"
           "Survey estimates, averaged over three rounds collected Oct 19 to Nov 29, 2026.")
    text(ax, L, 176, sub, 15, GRAY, va="top", linespacing=1.3)

    # tabs
    ty = 314
    r = fig.canvas.get_renderer()
    tabs = []
    x = L
    for i, m in enumerate(MEAS):
        active = (1 - t) if i == 0 else t
        col = hex2rgb(INK) * active + hex2rgb(LIGHT) * (1 - active)
        tt = text(ax, x, ty, VIEWS[m]["tab"], 19, col, "bold")
        w = tt.get_window_extent(renderer=r).width
        tabs.append((x, w))
        if i == 0:
            text(ax, x + w + 18, ty, "↔", 19, LIGHT)
            x += w + 18 + 40
    ax.add_patch(Rectangle((L, ty + 14), W - 2 * L, 1.5, color="#e5e5ea", lw=0))
    ux = tabs[0][0] * (1 - ease(t)) + tabs[1][0] * ease(t)
    uw = tabs[0][1] * (1 - ease(t)) + tabs[1][1] * ease(t)
    ax.add_patch(Rectangle((ux, ty + 11), uw, 5, color=GREEN, lw=0))

    # US average
    us_val = US["ai_current"] * (1 - t) + US["ai_future"] * t
    subtxt = VIEWS["ai_current"]["sub"] if t < 0.5 else VIEWS["ai_future"]["sub"]
    sa = abs(1 - 2 * t)  # fade sub-label through the middle
    xx = rich(ax, fig, L, 366, [("US average: ", GRAY)], 17, "normal")
    xx = rich(ax, fig, xx, 366, [(f"{us_val:.1f}%", INK)], 17, "bold")
    text(ax, xx, 366, f" of firms {subtxt}", 17, GRAY, alpha=0.25 + 0.75 * sa)

    # hex map
    R = 41.0
    hw = np.sqrt(3) * R
    vy = 1.5 * R
    gx0 = (W - 12.5 * hw) / 2 + hw / 2 + 2
    gy0 = 428
    for st, (gx, row) in POS.items():
        cx = gx0 + gx * hw
        cy = gy0 + row * vy
        (f0, e0), (f1, e1) = state_color(st, "ai_current"), state_color(st, "ai_future")
        c = f0 * (1 - t) + f1 * t
        e = e0 * (1 - t) + e1 * t
        ax.add_patch(RegularPolygon((cx, cy), 6, radius=R - 4, orientation=0,
                                    facecolor=c, edgecolor=e, lw=3, joinstyle="round"))
        dark = lum(c) < 0.33
        tc = "white" if dark else INK
        text(ax, cx, cy - 2, st, 13.5, tc, "bold", ha="center", va="center")
        rr = P.loc[st]
        v0 = rr["ai_current"] if rr["ai_current_enough"] else None
        v1 = rr["ai_future"] if rr["ai_future_enough"] else None
        if v0 is not None and v1 is not None:
            lab = f"{v0 * (1 - t) + v1 * t:.0f}%"
        else:
            vv = v0 if t < 0.5 else v1
            lab = f"{vv:.0f}%" if vv is not None else "n/a"
        text(ax, cx, cy + 19, lab, 10.5, tc, ha="center", va="center", alpha=0.92)

    # legend
    ly = 940
    sw = 62
    lx0 = (W - sw * len(BINS)) / 2
    for i, col in enumerate(BINS):
        ax.add_patch(Rectangle((lx0 + i * sw + 1, ly), sw - 2, 16, color=col, lw=0))
    for i, e in enumerate(EDGES):
        lab = f"{e:+d}".replace("-", "−")
        text(ax, lx0 + (i + 1) * sw, ly + 36, lab, 11, GRAY, ha="center")
    text(ax, lx0, ly - 10, "← below US average", 11.5, GRAY)
    text(ax, lx0 + sw * len(BINS), ly - 10, "above US average →", 11.5, GRAY, ha="right")
    text(ax, W / 2, ly - 10, "gap in percentage points", 11.5, GRAY, ha="center")
    # outline note
    ny = ly + 66
    def mini(x, fill, edge):
        ax.add_patch(RegularPolygon((x, ny - 5), 6, radius=9, orientation=0,
                                    facecolor=fill, edgecolor=edge, lw=2))
    g = hex2rgb("#2b8a50")
    mini(lx0 + 8, g, g)
    text(ax, lx0 + 24, ny, "Gap is statistically clear", 11.5, GRAY)
    mini(lx0 + 222, g + (1 - g) * FADE, g)
    text(ax, lx0 + 238, ny, "Within the margin of error (95%)", 11.5, GRAY)
    mini(lx0 + 512, hex2rgb(NODATA), hex2rgb(NODATA))
    text(ax, lx0 + 528, ny, "Not enough responses", 11.5, GRAY)

    # region bars
    by = 1056
    text(ax, L, by, "Each region vs. the average state", 17, INK, "bold")
    text(ax, L, by + 24, "Simple average of the states in each Census region, compared with the simple average of all states", 12, GRAY)
    zero_x = 470
    scale = 34  # px per percentage point
    rowh = 33
    for i, name in enumerate(["Northeast", "Midwest", "South", "West"]):
        y = by + 54 + i * rowh
        v = REG[name]["ai_current"] * (1 - t) + REG[name]["ai_future"] * t
        us = STATE_AVG["ai_current"] * (1 - t) + STATE_AVG["ai_future"] * t
        g = v - us
        text(ax, L, y + 14, name, 14, INK, "bold")
        c = bin_color(g)
        x0 = zero_x if g >= 0 else zero_x + g * scale
        ax.add_patch(FancyBboxPatch((x0, y), abs(g) * scale, 20, boxstyle="round,pad=0,rounding_size=4",
                                    facecolor=c, edgecolor="none"))
        lab = f"{g:+.1f} pp · {v:.1f}%".replace("-", "−")
        if g >= 0:
            text(ax, zero_x + g * scale + 10, y + 15, lab, 12.5, INK)
        else:
            text(ax, zero_x + 10, y + 15, lab, 12.5, INK)
    ax.add_patch(Rectangle((zero_x - 0.75, by + 46), 1.5, rowh * 4 + 2, color=GRAY, lw=0))
    sa_v = STATE_AVG["ai_current"] * (1 - t) + STATE_AVG["ai_future"] * t
    text(ax, zero_x - 8, by + 44, f"All states {sa_v:.1f}%", 10.5, GRAY, ha="right")

    # footer
    fy = 1246
    foot = ("Source: U.S. Census Bureau, Business Trends and Outlook Survey (BTOS), state and national estimates. Three\n"
            "rounds collected Oct 19 to Nov 29, 2026, averaged; current use refers to the two weeks before each collection (Oct 5 to\n"
            "Nov 15). The survey now calls AI “Super Intelligence (SI), formerly AI”, so this is not comparable with earlier BTOS AI estimates.")
    text(ax, L, fy, foot, 10.5, LIGHT, va="top", linespacing=1.3)
    text(ax, L, 1336, "Visualization: Guilherme Maranhão", 10.5, GRAY, "bold")

    fig.canvas.draw()
    img = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba()).convert("RGB")
    plt.close(fig)
    return img


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    HOLD_MS, FADE_FRAMES, FADE_MS = 2600, 14, 55
    a = render(0.0)
    b = render(1.0)
    a.save(os.path.join(OUT, "frame_now.png"))
    b.save(os.path.join(OUT, "frame_future.png"))
    ts = [ease((i + 1) / (FADE_FRAMES + 1)) for i in range(FADE_FRAMES)]
    fwd = [render(x) for x in ts]
    back = [render(1 - x) for x in ts]
    frames = [a] + fwd + [b] + back
    durs = [HOLD_MS] + [FADE_MS] * FADE_FRAMES + [HOLD_MS] + [FADE_MS] * FADE_FRAMES

    # GIF: one shared adaptive palette keeps colors steady between frames
    big = Image.new("RGB", (W, H * 3))
    for k, im in enumerate([a, b, fwd[len(fwd) // 2]]):
        big.paste(im, (0, H * k))
    pal = big.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in frames]
    q[0].save(os.path.join(OUT, "btos_ai_by_state.gif"), save_all=True, append_images=q[1:],
              duration=durs, loop=0, optimize=False, disposal=1)

    # MP4 at 30 fps (H.264, yuv420p for LinkedIn)
    tmp = os.path.join(OUT, "_mp4_frames")
    os.makedirs(tmp, exist_ok=True)
    n = 0
    for im, d in zip(frames, durs):
        for _ in range(max(1, round(d / 1000 * 30))):
            im.save(os.path.join(tmp, f"f{n:05d}.png"))
            n += 1
    ff = shutil.which("ffmpeg")
    if ff:
        # two loops so the clip is long enough for feeds
        subprocess.run([ff, "-y", "-loglevel", "error", "-stream_loop", "1", "-framerate", "30",
                        "-i", os.path.join(tmp, "f%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "18", "-movflags", "+faststart", os.path.join(OUT, "btos_ai_by_state.mp4")],
                       check=True)
    shutil.rmtree(tmp)
    print("done", n, "mp4 frames")
