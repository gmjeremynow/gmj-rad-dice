"""Paint per-face images for GM Jeremy's Rad Dice (80s skate / neon style).

Uses the standard Dice So Nice! meshes (tools/dsn-meshes.json, extracted with
extract_dsn_meshes.py) to map every face pixel to a 3D point, so colour blocks,
splatter, checkerboard bands and stripe bands are painted in 3D and flow across
edges. Starbursts, sunsets, palms, bolts and skateboards are drawn per face.
"""
import json, math, os, sys, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
MESHES = json.load(open(os.path.join(HERE, "dsn-meshes.json")))
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf"
T, SS = 256, 3
W = T * SS

def hexc(h): return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)], float)
TEAL, MAGENTA, PURPLE, BLUE = map(hexc, ["#17c6d8", "#ff2fa8", "#7b3cf0", "#2a48d6"])
YELLOW, PINK, CYAN, BLACK, WHITE = "#ffe81a", "#ff3fb4", "#2ee6f0", "#111111", "#f4f4f4"
NUM_COLORS = [YELLOW, PINK, CYAN]

LABELS = {
    "d6":   [str(i) for i in range(1, 7)],
    "d8":   [str(i) for i in range(1, 9)],
    "d10":  [str(i) for i in range(1, 10)] + ["0"],
    "d12":  [str(i) for i in range(1, 13)],
    "d20":  [str(i) for i in range(1, 21)],
    "d100": ["10", "20", "30", "40", "50", "60", "70", "80", "90", "00"],
}
MESH_OF = {"d100": "d10"}
DOTTED = {"d8", "d10", "d12", "d20"}

def unit(v): v = np.array(v, float); return v / np.linalg.norm(v)
def rand_dir(rng):
    z = rng.uniform(-1, 1); a = rng.uniform(0, 2 * math.pi); r = math.sqrt(1 - z * z)
    return np.array([r * math.cos(a), r * math.sin(a), z])

def design(seed):
    rng = random.Random(seed)
    seeds = [rand_dir(rng) for _ in range(7)]
    cols = [TEAL, MAGENTA, PURPLE, TEAL, MAGENTA, BLUE, PURPLE]
    dots = [(rand_dir(rng), rng.uniform(0.012, 0.045), rng.random() < 0.8) for _ in range(260)]
    checker = [(rand_dir(rng), rng.uniform(-0.35, 0.35)) for _ in range(2)]
    stripe = (rand_dir(rng), rng.uniform(-0.3, 0.3))
    return seeds, cols, dots, checker, stripe

def paint_3d(Pn, d):
    """Pn: (...,3) points on the die scaled to unit radius. Returns RGB float."""
    seeds, cols, dots, checker, stripe = d
    U = Pn / np.linalg.norm(Pn, axis=-1, keepdims=True)
    sims = np.stack([U @ s for s in seeds], -1)
    rgb = np.array(cols)[np.argmax(sims, -1)]
    # soft darkening toward block borders gives a painted look
    top2 = np.sort(sims, -1)
    rgb *= (0.82 + 0.18 * np.clip((top2[..., -1] - top2[..., -2]) * 6, 0, 1))[..., None]
    # neon stripe band (yellow / pink)
    n, off = stripe; s = Pn @ n - off
    inband = np.abs(s) < 0.11
    k = np.floor((s + 0.11) / 0.044).astype(int) % 2
    rgb[inband & (k == 0)] = hexc(YELLOW); rgb[inband & (k == 1)] = hexc(PINK)
    # checkerboard bands
    for n, off in checker:
        s = Pn @ n - off
        a = unit(np.cross(n, [0.3, 0.9, 0.1])); b = np.cross(n, a)
        t = np.arctan2(Pn @ b, Pn @ a)
        inside = np.abs(s) < 0.13
        cell = 0.065
        par = (np.floor((s + 0.13) / cell) + np.floor(t / cell)).astype(int) % 2
        rgb[inside & (par == 0)] = hexc(BLACK); rgb[inside & (par == 1)] = hexc(WHITE)
        edge = inside & (np.abs(np.abs(s) - 0.13) < 0.012)
        rgb[edge] = hexc(BLACK)
    # splatter
    for dvec, r, black in dots:
        m = np.linalg.norm(U - dvec, axis=-1) < r
        rgb[m] = hexc(BLACK) if black else hexc(random.choice([YELLOW, CYAN, PINK]))
    return rgb

# ---- per-face 2D art -----------------------------------------------------
def starburst(dr, cx, cy, r, color):
    pts = []
    for i in range(28):
        a = i * math.pi / 14; rr = r if i % 2 == 0 else r * 0.62
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    dr.polygon(pts, fill=color, outline=BLACK, width=int(r * 0.05))

def sunset(dr, cx, cy, r, palms=False):
    for i in range(24):
        y0 = cy - r + i * 2 * r / 24
        frac = i / 23
        c = tuple(int(a + (b - a) * frac) for a, b in zip((255, 220, 40), (255, 50, 170)))
        half = math.sqrt(max(r * r - (y0 + r / 24 - cy) ** 2, 0))
        if i > 11 and i % 2: continue    # horizon stripes
        dr.rectangle([cx - half, y0, cx + half, y0 + 2 * r / 24], fill=c)
    if palms:
        for side in (-1, 1):
            bx, by = cx + side * r * 0.95, cy + r * 1.0
            tx, ty = cx + side * r * 1.05, cy - r * 0.55
            dr.line([(bx, by), ((bx + tx) / 2 + side * r * 0.08, (by + ty) / 2), (tx, ty)], fill=BLACK, width=int(r * 0.13), joint="curve")
            for ang in (-170, -135, -95, -55, -15, 25, 160):
                a = math.radians(ang)
                ex, ey = tx + r * 0.55 * math.cos(a), ty + r * 0.42 * math.sin(a) + r * 0.12
                dr.line([(tx, ty), ((tx + ex) / 2, (ty + ey) / 2 - r * 0.08), (ex, ey)], fill=BLACK, width=int(r * 0.11), joint="curve")

def bolt(dr, cx, cy, r):
    p = [(0.15, -1), (-0.45, 0.1), (-0.05, 0.1), (-0.25, 1), (0.45, -0.2), (0.05, -0.2), (0.3, -1)]
    dr.polygon([(cx + x * r, cy + y * r) for x, y in p], fill=YELLOW, outline=BLACK, width=max(2, int(r * 0.08)))

def skateboard(dr, cx, cy, r):
    dr.rounded_rectangle([cx - r, cy - r * 0.16, cx + r, cy + r * 0.12], radius=int(r * 0.15), fill=PINK, outline=BLACK, width=max(2, int(r * 0.06)))
    dr.line([(cx - r * 0.8, cy - r * 0.02), (cx + r * 0.8, cy - r * 0.02)], fill=YELLOW, width=max(2, int(r * 0.06)))
    for wx in (-0.6, 0.6):
        dr.ellipse([cx + wx * r - r * 0.13, cy + r * 0.12, cx + wx * r + r * 0.13, cy + r * 0.38], fill=YELLOW, outline=BLACK, width=max(2, int(r * 0.05)))

ART = ["none", "starburst", "sunset", "palms", "bolt", "skate", "none", "starburst", "none"]

def layout(n, mesh):
    edge = 1 if mesh == "d10" else 2
    total = n + edge; per = math.ceil(math.sqrt(total))
    ts = 2 ** math.ceil(math.log2(math.sqrt(total) * 256))
    return edge, per, 256 / ts

def build(die, seed):
    mesh = MESH_OF.get(die, die); m = MESHES[mesh]
    pos = np.array(m["pos"]).reshape(-1, 3); uv = np.array(m["uv"]).reshape(-1, 2)
    R = np.linalg.norm(pos, axis=1).max()
    labels = LABELS[die]; edge, per, tuv = layout(len(labels), mesh)
    d = design(seed); rng = random.Random(seed + 1)
    faces = {}
    for tri in m["tris"]:
        c = uv[tri].mean(0); col, row = int(c[0] // tuv), int(c[1] // tuv); k = row * per + col
        if k >= edge: faces.setdefault(k, set()).update(tri)
    os.makedirs(f"{OUT}/faces/{die}", exist_ok=True)
    arts = (ART * 4)[:len(labels)]; rng.shuffle(arts)
    for k, vids in faces.items():
        vids = sorted(vids); col, row = k % per, k // per
        px = (uv[vids, 0] - col * tuv) / tuv * W; py = (uv[vids, 1] - row * tuv) / tuv * W
        M, *_ = np.linalg.lstsq(np.c_[px, py, np.ones(len(vids))], pos[vids], rcond=None)
        ys, xs = np.mgrid[0:W, 0:W] + 0.5
        P = (np.stack([xs, ys, np.ones_like(xs)], -1) @ M) / R
        img = Image.fromarray(np.clip(paint_3d(P, d), 0, 255).astype(np.uint8), "RGB")
        dr = ImageDraw.Draw(img)
        cx, cy = px.mean(), py.mean()
        r = np.min(np.linalg.norm(np.c_[px, py] - [cx, cy], axis=1))   # face inradius-ish
        j = k - edge; label = labels[j]; art = arts[j]
        if art == "starburst": starburst(dr, cx, cy, r * 0.85, {YELLOW: PINK, PINK: YELLOW, CYAN: PINK}[NUM_COLORS[j % 3]])
        elif art == "sunset": sunset(dr, cx, cy - r * 0.05, r * 0.62)
        elif art == "palms": sunset(dr, cx, cy - r * 0.05, r * 0.6, palms=True)
        elif art == "bolt": bolt(dr, cx - r * 0.58, cy, r * 0.48)
        elif art == "skate": skateboard(dr, cx, cy + r * 0.5, r * 0.78)
        text = label + ("." if die in DOTTED and label in ("6", "9") else "")
        size = r * (0.95 if len(label) == 1 else 0.72) * (1.3 if mesh == "d10" else 1.0)
        if art == "skate": cy -= r * 0.2
        if art == "bolt": cx += r * 0.12
        f = ImageFont.truetype(FONT, int(size))
        dr.text((cx, cy), text, font=f, fill=NUM_COLORS[j % 3], anchor="mm", stroke_width=max(3, int(size * 0.09)), stroke_fill=BLACK)
        img.resize((T, T), Image.LANCZOS).save(f"{OUT}/faces/{die}/{label}.png")
    return len(faces)

def d4_texture():
    """Per-face background for the d4 (its numbers are drawn by Dice So Nice!)."""
    pts = np.stack(np.meshgrid(np.linspace(-0.6, 0.6, W), np.linspace(-0.6, 0.6, W)), -1)
    P = np.concatenate([pts, np.full(pts.shape[:2] + (1,), 0.8)], -1)
    img = Image.fromarray(np.clip(paint_3d(P, design(404)), 0, 255).astype(np.uint8), "RGB")
    img.resize((512, 512), Image.LANCZOS).save(f"{OUT}/textures/d4-pattern.png")

for i, die in enumerate(LABELS):
    print(die, build(die, 1985 + i * 7), "faces")
d4_texture()
