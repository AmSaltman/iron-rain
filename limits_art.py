#!/usr/bin/env python3
"""python3 limits_art.py [name ...]  ->  limits/*.jpg : the rendered illustrations on the Limits slide.

Each solid is a signed-distance function, ray-marched with one soft key light and a rim light, on the card's own
background colour. Labels and thin lines are not in the images: limitFigures() in index.html draws them on top.
Needs numpy, scipy and Pillow. Only needed again if an illustration changes.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
PX = 4                                   # image pixels per picture unit; a picture is 294 x 118 units
BG = np.array([20, 20, 21]) / 255
GREY, AMBER, RED, RUST = (np.array(c) / 255 for c in ([205, 208, 214], [242, 178, 51], [226, 84, 70], [196, 112, 78]))


# ---------- distance functions ----------
def V(*a):
    return np.array(a, dtype=np.float32)


def length(p):
    return np.sqrt((p * p).sum(-1))


def ball(p, c, r):
    return length(p - V(*c)) - r


def ellipsoid(p, c, r):
    q, r = p - V(*c), V(*r)
    k0, k1 = length(q / r), length(q / (r * r))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def capsule(p, a, b, ra, rb=None):
    a, b = V(*a), V(*b)
    rb = ra if rb is None else rb
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return length(p - a - t[:, None] * ab) - (ra + (rb - ra) * t)


def tube(p, pts, r0, r1=None):
    r1 = r0 if r1 is None else r1
    d, n = None, len(pts) - 1
    for i in range(n):
        e = capsule(p, pts[i], pts[i + 1], r0 + (r1 - r0) * i / n, r0 + (r1 - r0) * (i + 1) / n)
        d = e if d is None else np.minimum(d, e)
    return d


def blend(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def curve(pts, n=14):
    """Catmull-Rom through the points."""
    P = np.array([pts[0]] + list(pts) + [pts[-1]], float)
    out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = P[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]


# ---------- noise ----------
def volume(seed, lo, hi=None, n=96):
    """Periodic random field, smoothed; with hi, a band-pass field whose level sets wind like brain folds."""
    v = np.random.default_rng(seed).standard_normal((n, n, n)).astype(np.float32)
    a = gaussian_filter(v, lo, mode='wrap')
    if hi:
        a = a - gaussian_filter(v, hi, mode='wrap')
    return a / a.std()


def sample(vol, p, scale):
    return map_coordinates(vol, (p * scale + 48).T, order=1, mode='grid-wrap')


# ---------- renderer ----------
def rot(yaw, pitch=0.0, roll=0.0):
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    return (np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])).astype(np.float32)


def render(canvas, sdf, cx, cy, unit, half, color=None, R=None, steps=70, rim=0.55, gloss=0.25, fade=None, ss=2, detail=1.0):
    """Draw a solid centred at (cx, cy) picture units; unit = picture units per model unit; half = half-size in model units."""
    R = np.eye(3, dtype=np.float32) if R is None else R
    k = PX * ss
    x0, y0, x1, y1 = (int(round(v)) for v in ((cx - half[0] * unit) * PX, (cy - half[1] * unit) * PX, (cx + half[0] * unit) * PX, (cy + half[1] * unit) * PX))
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, canvas.shape[1]), min(y1, canvas.shape[0])
    X, Y = np.meshgrid((np.arange(x0 * ss, x1 * ss) + 0.5) / k, (np.arange(y0 * ss, y1 * ss) + 0.5) / k)
    o = np.stack([(X - cx) / unit, -(Y - cy) / unit, np.full_like(X, 2.5)], -1).reshape(-1, 3).astype(np.float32)
    f = lambda q: sdf(q @ R)             # camera space -> model space
    z = np.zeros(len(o), np.float32); live = np.arange(len(o)); hit = np.zeros(len(o), bool)
    for _ in range(steps):
        q = o[live].copy(); q[:, 2] -= z[live]
        d = f(q)
        h = d < 0.002
        hit[live[h]] = True
        z[live] += np.where(h, 0, d * 0.8 * detail)
        live = live[~h & (z[live] < 5)]
        if not len(live):
            break
    idx = np.where(hit)[0]
    p = o[idx].copy(); p[:, 2] -= z[idx]
    e = 0.004
    ks = V([1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1])
    n = sum(kk * f(p + kk * e)[:, None] for kk in ks); n /= length(n)[:, None] + 1e-9
    occ = np.clip(1 - sum((s - f(p + n * s)) * w for s, w in ((0.03, 5), (0.08, 2.5), (0.18, 1.2))), 0.12, 1)
    L1, L2 = V(-0.55, 0.65, 0.55), V(0.85, 0.1, -0.35)
    L1, L2 = L1 / np.linalg.norm(L1), L2 / np.linalg.norm(L2)
    dif = np.clip(n @ L1, 0, 1); back = np.clip(n @ L2, 0, 1)
    fres = (1 - np.clip(n[:, 2], 0, 1)) ** 3
    H = L1 + V(0, 0, 1); H = H / np.linalg.norm(H)
    spec = np.clip(n @ H, 0, 1) ** 40
    base = np.broadcast_to(GREY, (len(idx), 3)) if color is None else color(p @ R)
    c = base * ((0.06 + 0.85 * dif ** 1.2) * occ + 0.35 * back * occ)[:, None] + (base * 0.6 + 0.4) * (rim * fres * (0.35 + 0.65 * occ))[:, None] + (gloss * spec * occ)[:, None]
    img = np.zeros((len(o), 4), np.float32); img[idx, :3] = c; img[idx, 3] = 1
    if fade:                              # dissolve into the background between two model heights
        yy = o[:, 1]; img *= np.clip((yy - fade[0]) / (fade[1] - fade[0]), 0, 1)[:, None] ** 1.3
    img = img.reshape(X.shape + (4,)); img = img.reshape(y1 - y0, ss, x1 - x0, ss, 4).mean((1, 3))
    canvas[y0:y1, x0:x1] = canvas[y0:y1, x0:x1] * (1 - img[..., 3:]) + img[..., :3]


def glow(canvas, x, y, r, col, a):
    """Soft light around a point, picture units."""
    Y, X = np.mgrid[0:canvas.shape[0], 0:canvas.shape[1]] / PX
    canvas += (np.exp(-((X - x) ** 2 + (Y - y) ** 2) / (r * r)) * a)[..., None] * col


# ---------- the solids ----------
FOLD, SOFT = volume(7, 3.0, 4.4, 128), volume(3, 5)


def brain(p):
    """Side view, front to the left: folded cerebrum, cerebellum, stem."""
    c = blend(ellipsoid(p, (-0.02, 0.1, 0), (0.98, 0.66, 0.62)), ellipsoid(p, (-0.2, -0.28, 0), (0.55, 0.3, 0.5)), 0.18)
    c = blend(c, ellipsoid(p, (0.5, -0.02, 0), (0.5, 0.48, 0.5)), 0.15)
    near = np.abs(c) < 0.25
    if near.any():
        w = np.abs(sample(FOLD, p[near], 50))
        c[near] += 0.075 * np.exp(-w / 0.42) - 0.02      # sulci run along the zero lines of the field
    b = ellipsoid(p, (0.52, -0.52, 0), (0.36, 0.23, 0.42))
    b = b + 0.009 * np.sin(p[:, 1] * 95 + 14 * p[:, 0])
    s = capsule(p, (0.16, -0.4, 0), (0.3, -0.98, 0), 0.13, 0.09)
    return np.minimum(np.minimum(c, b), s)


AORTA = curve([(0.02, 0.2, 0.0), (-0.04, 0.55, 0.05), (0.02, 0.86, 0.0), (0.24, 0.93, -0.12), (0.42, 0.74, -0.25), (0.42, 0.45, -0.3)], 12)
PULM = curve([(0.2, 0.25, 0.3), (0.2, 0.5, 0.24), (0.32, 0.64, 0.1), (0.62, 0.68, -0.05)], 12)
LAD = curve([(0.2, 0.32, 0), (0.17, 0.1, 0), (0.24, -0.15, 0), (0.25, -0.42, 0), (0.33, -0.74, 0)], 6)
RCA = curve([(-0.12, 0.3, 0), (-0.27, 0.12, 0), (-0.38, -0.1, 0), (-0.34, -0.3, 0)], 6)
DIAG = [curve(q, 5) for q in ([(0.18, 0.05, 0), (0.33, -0.05, 0), (0.45, -0.25, 0), (0.48, -0.42, 0)], [(0.24, -0.17, 0), (0.36, -0.32, 0), (0.42, -0.55, 0)],
                              [(0.25, -0.3, 0), (0.12, -0.38, 0), (0.05, -0.52, 0)], [(-0.36, -0.03, 0), (-0.2, -0.16, 0), (-0.12, -0.32, 0)])]


def heart(p):
    """An anatomical heart, seen from the front."""
    lv = blend(ellipsoid(p, (0.14, -0.06, 0.0), (0.47, 0.46, 0.42)), ellipsoid(p, (0.27, -0.42, 0.06), (0.3, 0.44, 0.28)), 0.3)
    rv = blend(ellipsoid(p, (-0.1, -0.08, 0.1), (0.38, 0.4, 0.36)), ellipsoid(p, (0.08, -0.36, 0.12), (0.3, 0.32, 0.28)), 0.2)
    ra = ellipsoid(p, (-0.38, 0.2, 0.02), (0.26, 0.32, 0.28))
    la = ellipsoid(p, (0.42, 0.28, -0.05), (0.22, 0.2, 0.26))
    m = blend(blend(blend(lv, rv, 0.1), ra, 0.07), la, 0.07)
    g = blend(tube(p, AORTA, 0.145, 0.115), tube(p, PULM, 0.13, 0.09), 0.02)
    for a, b in (((-0.02, 0.84, 0), (-0.08, 1.25, 0)), ((0.12, 0.92, -0.05), (0.13, 1.25, -0.05)), ((0.26, 0.92, -0.12), (0.33, 1.25, -0.12))):
        g = blend(g, capsule(p, a, b, 0.05), 0.04)
    g = np.maximum(g, p[:, 1] - 1.13)
    g = np.minimum(g, np.maximum(capsule(p, (-0.36, 0.25, -0.05), (-0.32, 1.0, -0.08), 0.1), p[:, 1] - 0.82))
    g = np.maximum(g, p[:, 0] - 0.6)                      # great vessels end in clean cuts, as in an anatomy plate
    d = blend(m, g, 0.05)
    near = np.abs(m) < 0.12
    if near.any():
        q = p[near]
        q = q * V(1, 1, 0)                                  # drawn on the front, following the muscle surface
        v = np.minimum(tube(q, LAD, 0.026, 0.012), tube(q, RCA, 0.026, 0.012))
        for t in DIAG:
            v = np.minimum(v, tube(q, t, 0.017, 0.008))
        lift = 0.03 * np.exp(-(np.maximum(v + 0.02, 0) / 0.02) ** 2) * (p[near][:, 2] > 0)
        d[near] = np.minimum(d[near], m[near] - lift) * 0.8
    return d


def scar(level, col):
    """Colour spreading over the heart from the lower left ventricle; level 0..1."""
    def f(p):
        r = length((p - V(0.3, -0.42, 0.35)) * V(1, 0.8, 0.7)) + 0.16 * sample(SOFT, p, 34) * 0.6
        t = (np.clip((level - r) / 0.12, 0, 1) * np.clip((0.42 - p[:, 1]) / 0.12, 0, 1))[:, None]
        return GREY * (1 - t) + col * 1.5 * t
    return f


def torso(p):
    """Head, neck, shoulders and chest."""
    q = p.copy(); q[:, 0] = np.abs(q[:, 0])
    d = blend(ellipsoid(q, (0, 0.76, -0.03), (0.185, 0.215, 0.225)), ellipsoid(q, (0, 0.6, 0.07), (0.115, 0.15, 0.125)), 0.09)
    d = blend(d, capsule(q, (0, 0.72, 0.175), (0, 0.615, 0.205), 0.012, 0.02), 0.05)
    d = blend(d, ellipsoid(q, (0, 0.5, 0.13), (0.05, 0.04, 0.045)), 0.05)
    d = blend(d, ellipsoid(q, (0.185, 0.66, -0.03), (0.022, 0.06, 0.04)), 0.012)
    d = blend(d, capsule(q, (0, 0.52, -0.05), (0, 0.24, -0.06), 0.105, 0.125), 0.05)
    d = blend(d, capsule(q, (0.02, 0.24, -0.08), (0.4, 0.06, -0.06), 0.09, 0.12), 0.14)
    d = blend(d, ellipsoid(q, (0, -0.25, -0.02), (0.38, 0.5, 0.22)), 0.12)
    d = blend(d, ellipsoid(q, (0.16, -0.08, 0.07), (0.2, 0.15, 0.1)), 0.16)
    d = blend(d, capsule(q, (0.05, 0.18, 0.09), (0.36, 0.15, 0.0), 0.006), 0.07)
    d = blend(d, capsule(q, (0.48, 0.0, -0.05), (0.56, -0.7, -0.06), 0.13, 0.1), 0.05)
    return d


def slab(p):
    q = np.abs(p) - V(0.3, 0.72, 0.42)
    return length(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - 0.02


def artery(p):
    """A vessel cut open along its length."""
    y = p[:, 1] - 0.1 * np.sin(p[:, 0] * 1.6)
    r = np.sqrt(y * y + p[:, 2] ** 2)
    wall = np.abs(r - 0.5) - 0.075
    inside = (p[:, 2] - 0.12 - 0.02 * np.sin(p[:, 0] * 5)) * 0.9
    return np.maximum(np.maximum(wall, inside), np.abs(p[:, 0]) - 1.55) * 0.8


rng = np.random.default_rng(11)
CELLS = [((x, 0.1 * np.sin(x * 1.6) + yy, zz), rot(*rng.uniform(-1.3, 1.3, 3))) for x, yy, zz in
         [(-1.25, 0.12, -0.05), (-0.98, -0.2, 0.0), (-0.7, 0.2, -0.12), (0.42, -0.14, 0.02), (0.72, 0.16, -0.08), (0.95, -0.2, 0.0), (1.25, 0.08, 0.0), (-0.42, -0.24, -0.1), (1.38, -0.24, -0.1)]]


def cells(p):
    d = np.full(len(p), 9.0, np.float32)
    for c, R in CELLS:                      # biconcave discs
        q = (p - V(*c)) @ R
        r = np.sqrt(q[:, 0] ** 2 + q[:, 1] ** 2)
        d = np.minimum(d, np.sqrt(np.maximum(r - 0.085, 0) ** 2 + q[:, 2] ** 2) - (0.036 + 0.012 * np.clip(r / 0.085, 0, 1)))
    return d * 0.9


CR = np.random.default_rng(5)
CRATER = [(v / np.linalg.norm(v), r) for v, r in zip(CR.standard_normal((190, 3)), 0.014 + 0.075 * CR.uniform(0, 1, 190) ** 4)]


def mars(p):
    d = length(p) - 1
    near = np.abs(d) < 0.1
    if near.any():
        u = p[near] / length(p[near])[:, None]; h = 0.0025 * sample(SOFT, u, 60) + 0.002 * sample(SOFT, u, 170)
        for c, r in CRATER:
            t = np.arccos(np.clip(u @ V(*c), -1, 1)) / r
            h += r * 0.08 * (np.exp(-((t - 1) / 0.25) ** 2) - 0.8 * np.exp(-(t / 0.8) ** 4))
        d[near] -= h
    return d * 0.9


def mars_color(p):
    a = sample(SOFT, p, 22) * 0.6 + sample(SOFT, p, 60) * 0.4 + sample(SOFT, p, 140) * 0.2
    t = np.clip(0.55 + 0.75 * a, 0, 1)[:, None]
    return RUST * (0.4 + 0.95 * t)


# ---------- the pictures ----------
def art_mars(c):
    render(c, mars, 74, 59, 40, (1.08, 1.08), mars_color, rot(0.4, 0.2), rim=0.25, gloss=0)


def art_body(c):
    render(c, slab, 78, 48, 44, (0.9, 1.0), None, rot(-0.6, 0.3), rim=0.4, gloss=0.1)
    glow(c, 73, 50, 6, AMBER, 0.85)
    render(c, torso, 213, 61, 57, (0.8, 1.05), None, rot(-0.45, 0.04), fade=(-0.66, -0.15), rim=0.6, gloss=0.12)
    glow(c, 215, 68, 5.5, AMBER, 0.85)


def art_hearts(c):
    for x, col in ((49, None), (147, scar(0.4, AMBER)), (245, scar(2.0, RED * 0.75))):
        render(c, heart, x, 46, 37, (0.9, 1.2), col, rot(-0.12, 0.05), rim=0.45, gloss=0.3)


def track(canvas, a, b, seed):
    """An iron nucleus crossing tissue: a straight bright core with fine electron tracks branching off it."""
    g, k = np.random.default_rng(seed), PX * 2
    im = Image.new('F', (canvas.shape[1] * 2, canvas.shape[0] * 2), 0); d = ImageDraw.Draw(im)
    a, b = np.array(a, float), np.array(b, float); u = (b - a) / np.linalg.norm(b - a)
    for t in g.uniform(0.02, 0.97, 150):
        p, ang, n = a + (b - a) * t, np.arctan2(u[1], u[0]) + g.choice([-1, 1]) * g.uniform(0.4, 1.5), int(2 + g.exponential(4))
        for _ in range(min(n, 18)):
            ang += g.normal(0, 0.45); q = p + 0.75 * np.array([np.cos(ang), np.sin(ang)])
            d.line([tuple(p * k), tuple(q * k)], fill=0.5, width=1); p = q
    d.line([tuple(a * k), tuple(b * k)], fill=1.6, width=6)
    m = np.asarray(im).reshape(canvas.shape[0], 2, canvas.shape[1], 2).mean((1, 3))
    canvas *= 1 - 0.8 * np.clip(m, 0, 1)[..., None]
    canvas += m[..., None] * V(1, 0.78, 0.42) + (gaussian_filter(m, 5) * 0.9 + gaussian_filter(m, 16) * 0.9)[..., None] * AMBER


def art_ion(c):
    render(c, artery, 72, 47, 42, (1.62, 0.85), lambda p: np.where((np.hypot(p[:, 1] - 0.1 * np.sin(p[:, 0] * 1.6), p[:, 2]) < 0.45)[:, None], V(0.5, 0.2, 0.18), V(0.72, 0.52, 0.5)), rot(0.0, 0.3), rim=0.3, gloss=0.2)
    render(c, cells, 72, 47, 42, (1.62, 0.85), lambda p: np.broadcast_to(V(0.7, 0.24, 0.2), p.shape), rot(0.0, 0.3), rim=0.35, gloss=0.25)
    x = np.arange(c.shape[1]) / PX
    m = np.clip(np.minimum(x - 7, 137 - x) / 26, 0, 1)[None, :, None]
    c[:] = c * m + BG * (1 - m)
    render(c, brain, 218, 45, 42, (1.1, 1.05), None, rot(-0.25, 0.12), rim=0.4, gloss=0.12, detail=0.75, steps=110)
    track(c, (44, 4), (96, 90), 1)
    track(c, (186, 4), (238, 90), 2)


ART = {'mars': art_mars, 'body': art_body, 'hearts': art_hearts, 'ion': art_ion}

if __name__ == '__main__':
    os.makedirs(os.path.join(HERE, 'limits'), exist_ok=True)
    for name in sys.argv[1:] or ART:
        cv = np.ones((118 * PX, 294 * PX, 3), np.float32) * BG
        ART[name](cv)
        out = os.path.join(HERE, 'limits', name + '.jpg')
        Image.fromarray((np.clip(cv, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out, quality=88, subsampling=0)
        print(name, os.path.getsize(out) // 1024, 'KB')
