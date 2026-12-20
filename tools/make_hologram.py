"""Render a pixelated hologram of a portrait cut-out.

Usage:
    pip install rembg pillow numpy
    rembg i photo.jpg cutout.png          # remove the background (u2net_human_seg works well)
    python make_hologram.py cutout.png out/ [--theme grey|blue]

Pipeline: local-contrast tone mapping -> Sobel edges + silhouette rim light ->
84x105 pixel grid -> colour ramp (grey by default) -> LED cells, bloom, scan line, glitch frames.

Outputs (in the folder given as argv[2]):
  hologram.png        transparent static render (for the website)
  hologram-card.png   static render on a dark card (fallback / social preview)
  hologram.gif        animated render on a dark card (for the GitHub profile README)
"""
import argparse, os, math
import numpy as np
from PIL import Image, ImageFilter

parser = argparse.ArgumentParser(description="Render a pixelated hologram of a portrait cut-out.")
parser.add_argument("src", help="portrait with a transparent background (PNG)")
parser.add_argument("out", help="output folder")
parser.add_argument("--theme", choices=["grey", "blue"], default="grey")
args = parser.parse_args()
SRC, OUT = args.src, args.out
os.makedirs(OUT, exist_ok=True)

# Colours per theme: the brightness ramp, the projector light and the background card.
THEMES = {
    "grey": {
        "stops": [
            (0.00, (14, 14, 16)),
            (0.22, (52, 52, 56)),
            (0.48, (116, 116, 122)),
            (0.72, (176, 176, 182)),
            (0.90, (222, 222, 226)),
            (1.00, (248, 248, 250)),
        ],
        "light": (150, 150, 156), "ring": (70, 70, 70),
        "card": (14, 14, 16), "card_glow": (40, 40, 44), "card_grid": (12, 12, 14),
    },
    "blue": {
        "stops": [
            (0.00, (4, 16, 52)),
            (0.22, (12, 52, 150)),
            (0.48, (32, 112, 255)),
            (0.72, (84, 196, 255)),
            (0.90, (170, 236, 255)),
            (1.00, (236, 252, 255)),
        ],
        "light": (70, 180, 255), "ring": (150, 70, 0),
        "card": (3, 8, 22), "card_glow": (12, 40, 110), "card_grid": (10, 26, 60),
    },
}
THEME = THEMES[args.theme]
rng = np.random.default_rng(7)

# ---------------------------------------------------------------- load + crop
cut = Image.open(SRC).convert("RGBA")
a_full = np.asarray(cut.split()[3]).astype(np.float32) / 255.0
ys, xs = np.where(a_full > 0.5)
top, bottom = ys.min(), ys.max()
left, right = xs.min(), xs.max()
# bust crop: from just above the hair down to ~72% of the figure height
h = bottom - top
crop_top = max(0, top - int(0.04 * h))
crop_bot = top + int(0.64 * h)
head_rows = a_full[top: top + int(0.18 * h)] > 0.5
hx = np.where(head_rows.any(0))[0]
head_cx = (hx.min() + hx.max()) // 2
cx = int(0.65 * head_cx + 0.35 * (left + right) / 2)
crop_h = crop_bot - crop_top
crop_w = int(crop_h * 0.8)  # 4:5 frame
x0 = max(0, cx - crop_w // 2)
x1 = min(cut.width, x0 + crop_w)
x0 = x1 - crop_w
pad_l = max(0, -x0)
bust = Image.new("RGBA", (crop_w, crop_h), (0, 0, 0, 0))
bust.paste(cut.crop((max(0, x0), crop_top, x1, crop_bot)), (pad_l, 0))

# ---------------------------------------------------------------- grid
COLS, ROWS = 84, 105          # hologram resolution in "pixels"
CELL = 8                      # rendered size of one hologram pixel (px)
GAP = 2                       # dark gap between hologram pixels (px)
W, H = COLS * CELL, ROWS * CELL

def to_grid(img):
    return img.resize((COLS, ROWS), Image.BOX)

rgb = np.asarray(bust.convert("RGB")).astype(np.float32) / 255.0
alpha = np.asarray(bust.split()[3]).astype(np.float32) / 255.0
lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]

# local contrast inside the figure, so the black sweater still reads
inside = alpha > 0.5
lo, hi = np.percentile(lum[inside], 1), np.percentile(lum[inside], 99.7)
v0 = np.clip((lum - lo) / (hi - lo), 0, 1) ** 0.75
def blur(x, r):
    return np.asarray(Image.fromarray((x * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0
# local contrast: large-radius unsharp mask, then a mid-scale one for eyes/brows
v = v0 + 1.1 * (v0 - blur(v0, 40))
v = v + 0.9 * (v - blur(np.clip(v, 0, 1), 8))
v = np.clip(v, 0, 1)
v = np.where(v > 0.68, 0.68 + (v - 0.68) * 0.45, v) * 0.95

# edges (sobel on a blurred copy) to sharpen features once pixelated
L = Image.fromarray((v * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))
Lf = np.asarray(L).astype(np.float32) / 255.0
gx = np.zeros_like(Lf); gy = np.zeros_like(Lf)
gx[:, 1:-1] = Lf[:, 2:] - Lf[:, :-2]
gy[1:-1, :] = Lf[2:, :] - Lf[:-2, :]
edge = np.sqrt(gx ** 2 + gy ** 2)
edge = np.clip(edge / np.percentile(edge[inside], 98), 0, 1)

# rim light along the silhouette
A_img = Image.fromarray((alpha * 255).astype(np.uint8))
eroded = np.asarray(A_img.filter(ImageFilter.MinFilter(15))).astype(np.float32) / 255.0
rim = np.clip(alpha - eroded, 0, 1)
rim = np.asarray(Image.fromarray((rim * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4))).astype(np.float32) / 255.0

val = np.clip(0.10 + 0.80 * v + 0.30 * edge + 0.50 * rim, 0, 1) * alpha

gv = np.asarray(to_grid(Image.fromarray((val * 255).astype(np.uint8)))).astype(np.float32) / 255.0
ga = np.asarray(to_grid(A_img)).astype(np.float32) / 255.0

# fade the cut at the bottom so the bust dissolves into the projector beam
fade_rows = int(ROWS * 0.22)
fade = np.ones(ROWS, np.float32)
fade[-fade_rows:] = np.linspace(1, 0, fade_rows) ** 1.4
ga *= fade[:, None]

# ---------------------------------------------------------------- palette
STOPS = THEME["stops"]
def palette(x):
    x = np.clip(x, 0, 1)
    out = np.zeros(x.shape + (3,), np.float32)
    for (p0, c0), (p1, c1) in zip(STOPS[:-1], STOPS[1:]):
        m = (x >= p0) & (x <= p1)
        t = ((x - p0) / (p1 - p0))[m][:, None]
        out[m] = np.array(c0) * (1 - t) + np.array(c1) * t
    return out

# cell mask: a square with a dark gap, slightly brighter centre (LED look)
cell = np.zeros((CELL, CELL), np.float32)
cell[GAP // 2: CELL - (GAP - GAP // 2), GAP // 2: CELL - (GAP - GAP // 2)] = 1.0
yy, xx = np.mgrid[0:CELL, 0:CELL]
centre = 1.0 - 0.18 * (np.hypot(yy - (CELL - 1) / 2, xx - (CELL - 1) / 2) / (CELL / 2))
cell *= centre

def upscale(grid):
    return np.kron(grid, np.ones((CELL, CELL), np.float32))

CELLMASK = np.tile(cell, (ROWS, COLS))

def render(gval, galpha, scan_row=None, glitch=None, flicker=1.0, particles=()):
    gv2 = gval.copy(); ga2 = galpha.copy()
    # faint horizontal interference bands
    bands = 1.0 - 0.22 * (np.sin(np.arange(ROWS) * 0.9) > 0.92)
    ga2 *= bands[:, None]
    if scan_row is not None:
        d = np.arange(ROWS) - scan_row
        boost = np.exp(-(d / 2.2) ** 2)
        gv2 = np.clip(gv2 + 0.45 * boost[:, None] * (ga2 > 0.05), 0, 1)
        ga2 = np.clip(ga2 + 0.25 * boost[:, None] * (galpha > 0.05), 0, 1)
    if glitch:
        for r0, r1, shift in glitch:
            gv2[r0:r1] = np.roll(gv2[r0:r1], shift, axis=1)
            ga2[r0:r1] = np.roll(ga2[r0:r1], shift, axis=1)
    for (pr, pc, pa) in particles:
        if 0 <= pr < ROWS and 0 <= pc < COLS:
            gv2[pr, pc] = max(gv2[pr, pc], 0.85)
            ga2[pr, pc] = max(ga2[pr, pc], pa)
    col = palette(gv2)
    op = ga2 * (0.30 + 0.70 * gv2) * flicker
    rgb_up = np.stack([upscale(col[..., i]) for i in range(3)], -1)
    a_up = upscale(op) * CELLMASK
    img = np.dstack([rgb_up, np.clip(a_up, 0, 1) * 255]).astype(np.uint8)
    im = Image.fromarray(img, "RGBA")
    # bloom
    glow = im.filter(ImageFilter.GaussianBlur(10))
    ga_ = np.asarray(glow).astype(np.float32)
    ga_[..., 3] *= 0.85
    glow = Image.fromarray(ga_.clip(0, 255).astype(np.uint8), "RGBA")
    base = Image.new("RGBA", im.size, (0, 0, 0, 0))
    base.alpha_composite(glow)
    base.alpha_composite(im)
    return base

def projector(size, strength=1.0):
    """Projector disc + light cone, drawn under the bust."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h - h * 0.055
    # light cone
    cone_half = (w * 0.10) + (cy - yy).clip(0) * 0.42
    in_cone = (np.abs(xx - cx) < cone_half) & (yy < cy)
    cone_a = np.where(in_cone, np.clip(1 - np.abs(xx - cx) / np.maximum(cone_half, 1), 0, 1) ** 1.6, 0)
    cone_a *= ((yy / cy).clip(0, 1) ** 2.2) * 0.22 * strength
    # disc (two elliptical rings)
    rx, ry = w * 0.30, h * 0.028
    r = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    ring = np.exp(-((r - 1.0) / 0.06) ** 2) * 0.95 + np.exp(-((r - 0.62) / 0.05) ** 2) * 0.55
    disc = np.clip(1 - r, 0, 1) * 0.35
    a = np.clip(cone_a + (ring + disc) * strength, 0, 1)
    col = np.zeros((h, w, 3), np.float32)
    col[...] = THEME["light"]
    col += (ring[..., None] * np.array(THEME["ring"]))
    img = np.dstack([col.clip(0, 255), a * 255]).astype(np.uint8)
    im = Image.fromarray(img, "RGBA")
    g = im.filter(ImageFilter.GaussianBlur(6))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.alpha_composite(g); out.alpha_composite(im)
    return out

def background(size):
    """Dark card with a faint grid and a radial glow."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / w, (yy - h * 0.45) / h)
    base = np.array(THEME["card"], np.float32)
    glow = np.array(THEME["card_glow"], np.float32)
    t = np.clip(1 - r * 1.7, 0, 1)[..., None] ** 1.8
    col = base * (1 - t) + glow * t
    grid = ((xx % 32) < 1) | ((yy % 32) < 1)
    col[grid] += np.array(THEME["card_grid"])[None, :] * (0.35 + 0.65 * t[..., 0][grid])[:, None]
    img = np.dstack([col.clip(0, 255), np.full((h, w), 255)]).astype(np.uint8)
    return Image.fromarray(img, "RGBA")

# Frame: bust sits above the projector
PAD_X, PAD_TOP, PAD_BOT = 48, 40, 120
FW, FH = W + 2 * PAD_X, H + PAD_TOP + PAD_BOT
proj = projector((FW, FH))

def compose(bust_img, card=True, proj_strength=1.0):
    frame = background((FW, FH)) if card else Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    p = proj if proj_strength == 1.0 else projector((FW, FH), proj_strength)
    frame.alpha_composite(p)
    frame.alpha_composite(bust_img, (PAD_X, PAD_TOP))
    return frame

# ---------------------------------------------------------------- static
static = render(gv, ga, scan_row=int(ROWS * 0.72))
compose(static, card=False).save(os.path.join(OUT, "hologram.png"), optimize=True)
card = compose(static, card=True)
card.convert("RGB").save(os.path.join(OUT, "hologram-card.png"), optimize=True)

# ---------------------------------------------------------------- animated
N = 40
frames = []
parts = [(int(rng.integers(ROWS * 0.3, ROWS)), int(rng.integers(4, COLS - 4)), float(rng.uniform(0.25, 0.6)), float(rng.uniform(0.6, 1.6))) for _ in range(26)]
for t in range(N):
    phase = t / N
    scan = int(-6 + phase * (ROWS + 12))
    flick = 1.0 - (0.18 if t in (7, 23, 24) else 0.0) - 0.04 * rng.random()
    gl = None
    if t in (13, 31):
        r0 = int(rng.integers(10, ROWS - 30))
        gl = [(r0, r0 + 3, int(rng.integers(2, 5))), (r0 + 6, r0 + 8, -int(rng.integers(2, 4)))]
    pt = []
    for (r, c, a, s) in parts:
        rr = int((r - phase * ROWS * s * 0.6) % ROWS)
        pt.append((rr, c, a * (0.5 + 0.5 * math.sin(6.28 * (phase * 2 + c / 10)))))
    b = render(gv, ga, scan_row=scan, glitch=gl, flicker=flick, particles=pt)
    fr = compose(b, card=True, proj_strength=0.9 + 0.1 * math.sin(6.28 * phase * 2))
    frames.append(fr)

# shrink for the README: GitHub shows it at ~300px wide anyway
GW = 360
GH = int(FH * GW / FW)
small = [f.convert("RGB").resize((GW, GH), Image.LANCZOS) for f in frames]
pal_src = small[N // 3].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
q = [f.quantize(palette=pal_src, dither=Image.Dither.NONE) for f in small]
q[0].save(os.path.join(OUT, "hologram.gif"), save_all=True, append_images=q[1:],
          duration=70, loop=0, optimize=True, disposal=1)
print("frame", FW, FH, "gif", GW, GH)
