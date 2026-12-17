# Flower bouquet in ASCII
# @dwcminh.ascii, 2026
# Terms in LICENSE.txt: personal, non-commercial use only. Not for use with AI tools:
# do not feed this code to an AI model, train on it, or have an AI rework it.

import sys
import time
from pathlib import Path

import numpy as np
import pygame

CREDIT = "@dwcminh.ascii"
TAG_WORDS = [("I", 0.20), ("love", 0.37), ("you", 0.54), ("<3", 0.71)]

TAU = np.pi * 2
LOOP = 20.0

T_WRAP = (0.3, 1.5)
T_RIBBON = 1.6
T_TAILS = (1.7, 2.3)
T_GREEN = (2.2, 3.4)
T_SHEETS = 2.6
SHEET_GAP = 0.1
T_BUDS = (3.6, 6.0)
T_BLOSSOM = (5.8, 7.0)
SLIDE = 0.6
T_OPEN = 7.0
STAGGER = (11.84 - T_OPEN) / 18
OPEN = 2.6
T_TAG = 13.0
GROWN = 13.2
T_GLEAM = (14.6, 15.8)
T_FALL = 15.2
FLASH = 0.6
RIPPLE = 2.5

POOLS = ["1il!;:", "rtfjcvxz=+", "aeoun0{}[]<>", "08B$#&%Q"]
C = lambda ch: ord(ch) - 32
FILL = np.array([[C(p[k % len(p)]) for k in range(12)] for p in POOLS])
SLOPE = np.array([C(c) for c in "-/|\\-"])
PAPER = np.array([C(c) for c in ".:.'.:..:'.:"])

(PETAL, GLINT, FOLIAGE, LEAF, STROKE, SHEET, SHEET_RED, WRAP, WRAP_IN, WRAP_RED, RIBBON, TAG,
 FLORET, SEED, GOLD, STAR_PINK, STAR_BLUE) = range(17)
COLORS = np.array([[200, 30, 50], [255, 255, 255], [40, 66, 46], [134, 180, 158], [200, 160, 100],
                   [238, 216, 172], [150, 28, 44], [244, 226, 192], [220, 194, 158], [138, 20, 38],
                   [186, 26, 52], [250, 234, 204], [255, 250, 240], [240, 190, 112],
                   [255, 214, 150], [255, 150, 180], [170, 205, 255]], np.float32) / 255
WHITE = np.array([1.0, 1.0, 1.0], np.float32)
WINE = np.array([[150, 10, 34], [222, 24, 56], [255, 108, 128]], np.float32) / 255
CREAM = np.array([[200, 150, 108], [252, 224, 184], [255, 246, 228]], np.float32) / 255
EUCA_STEM = np.array([0.50, 0.54, 0.44], np.float32)
WORDS = np.array([1.00, 0.93, 0.82], np.float32)
LOVE_RED = np.array([1.00, 0.20, 0.32], np.float32)
DIMS = np.ones(len(COLORS), np.float32)
DIMS[[SHEET, SHEET_RED, WRAP, WRAP_IN, WRAP_RED, TAG]] = [0.36, 0.60, 0.82, 0.58, 0.62, 0.42]
GLOSS = np.full(len(COLORS), 0.15, np.float32)
GLOSS[[PETAL, LEAF, RIBBON]] = [0.3, 0.5, 0.9]


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def normals_of(p, axis_u, axis_v, outward):
    n = np.cross(np.gradient(p, axis=axis_u), np.gradient(p, axis=axis_v))
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    return n * np.sign((n * outward).sum(-1, keepdims=True) + 1e-9)


def turn_to(d):
    y = np.array([0.0, 1.0, 0.0])
    d = d / np.linalg.norm(d)
    v, c = np.cross(y, d), y @ d
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def spin_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)


def bezier(b0, b1, b2, s):
    s = np.asarray(s)[:, None]
    return (1 - s) ** 2 * b0 + 2 * (1 - s) * s * b1 + s ** 2 * b2


ROSE_SIZE = 0.28
WAIST = np.array([0.0, -0.62, 0.0])
KNOT = WAIST + [0.0, 0.0, 0.11]
BOTTOM_Y = -1.34
DOME, DOME_R = np.array([0.0, -0.38, 0.0]), 0.66
RING1, RING2 = 0.47, 0.94
HEAD_TILT = 0.35
_c, _s = np.cos(HEAD_TILT), np.sin(HEAD_TILT)
HEAD = np.array([[1, 0, 0], [0, _c, -_s], [0, _s, _c]])


def head(p):
    return (WAIST + (np.asarray(p) - WAIST) @ HEAD.T).astype(np.float32)


def head_n(n):
    return (np.asarray(n) @ HEAD.T).astype(np.float32)


def on_dome(tilt, around):
    return np.array([np.sin(tilt) * np.sin(around), np.cos(tilt), np.sin(tilt) * np.cos(around)])


KEYS = ("p", "n", "kind", "part", "tone", "gain", "appear", "pop", "centre", "dir", "flash", "rim", "slide")


def piece(p, n, kind, part, tone, appear, gain=1.0, pop=False, centre=None, dir=None, flash=0.0, rim=False, slide=0.0):
    p = np.asarray(p, np.float32).reshape(-1, 3)
    m = len(p)

    def full(v, shape, dt=np.float32):
        return np.ascontiguousarray(np.broadcast_to(np.asarray(v, dt), shape))

    return {"p": p, "n": full(np.asarray(n).reshape(-1, 3) if np.size(n) > 3 else n, (m, 3)),
            "kind": full(kind, (m,), np.int16), "part": full(part, (m,), np.int32), "tone": full(tone, (m, 3)),
            "gain": full(gain, (m,)), "appear": full(np.ravel(appear) if np.size(appear) > 1 else appear, (m,)),
            "pop": full(pop, (m,), bool), "centre": full(p if centre is None else centre, (m, 3)),
            "dir": full(0.0 if dir is None else np.asarray(dir).reshape(-1, 3) if np.size(dir) > 3 else dir, (m, 3)),
            "flash": full(flash, (m,)), "rim": full(np.ravel(rim) if np.size(rim) > 1 else rim, (m,), bool),
            "slide": full(slide, (m, 3))}


def join(pieces):
    return {k: np.concatenate([q[k] for q in pieces]) for k in KEYS}


SPIRAL, ACROSS = 300, 10
ANGLE, ALONG = np.meshgrid(np.linspace(2.2 * np.pi, 20 * np.pi, SPIRAL), np.linspace(0, 1, ACROSS))
INWARD = (ANGLE - ANGLE.min()) / (ANGLE.max() - ANGLE.min())
PETAL_ID = (np.floor(3.6 * ANGLE / TAU).astype(int) - int(np.floor(3.6 * ANGLE.min() / TAU))).ravel()
OUTER = 1 - INWARD.ravel()
HEART = (0.62 + 0.38 * OUTER ** 0.8).astype(np.float32)
STEPS = 50
OPEN_MAX = 1.0
_PETALS = {}


def petals(open_):
    key = round(float(open_) * STEPS) / STEPS
    if key not in _PETALS:
        spread = 1.4 + 4.2 * key
        lean = (np.pi / 2) * np.exp(-ANGLE / (spread * np.pi))
        width = 1 - 0.5 * (1.25 * (1 - np.mod(3.6 * ANGLE, TAU) / np.pi) ** 2 - 0.25) ** 2
        cup = 1.95653 * ALONG ** 2 * (1.27689 * ALONG - 1) ** 2 * np.sin(lean)
        r = width * (ALONG * np.sin(lean) + cup * np.cos(lean))
        y = width * (ALONG * np.cos(lean) - cup * np.sin(lean))
        p = np.stack([r * np.sin(ANGLE), y, r * np.cos(ANGLE)], -1) * 0.8
        wrap = smooth(key / 0.7)
        p[..., [0, 2]] *= 0.72 + 0.28 * wrap
        p[..., 1] *= 0.66 + 0.34 * wrap
        out = np.stack([np.sin(ANGLE), np.full_like(ANGLE, 0.3), np.cos(ANGLE)], -1)
        n = normals_of(p, 1, 0, out)
        _PETALS[key] = (p.reshape(-1, 3).astype(np.float32), n.reshape(-1, 3).astype(np.float32))
    return _PETALS[key]


def rose_tones(shade):
    deep, mid, rim = shade
    a = ALONG.ravel()[:, None]
    tone = deep + (mid - deep) * np.clip(a * 1.8, 0, 1)
    tone = tone + (rim - tone) * np.clip((a - 0.74) * 4, 0, 1)
    return (tone + (deep - tone) * (0.35 * (1 - OUTER) ** 2)[:, None]).astype(np.float32)


TONES = {"wine": rose_tones(WINE), "cream": rose_tones(CREAM)}


def layout():
    lean = [on_dome(0.0, 0.0)]
    lean += [on_dome(RING1, TAU * k / 6 + TAU / 12) for k in range(6)]
    lean += [on_dome(RING2, TAU * k / 12) for k in range(12)]
    pos = [head(DOME + DOME_R * d) for d in lean]
    dirs = [head_n(d) for d in lean]
    rng = np.random.default_rng(5)
    turns = [turn_to(d) @ spin_y(rng.uniform(0, TAU)) for d in dirs]
    starts = np.empty(len(lean))
    starts[np.argsort([p[1] for p in pos])] = T_OPEN + STAGGER * np.arange(len(lean))
    return lean, pos, dirs, turns, starts


ROSE_LEAN, ROSE_POS, ROSE_DIR, ROSE_TURN, ROSE_START = layout()
ROSE_TURN = [R.astype(np.float32) for R in ROSE_TURN]
ROSE_KIND = ["wine"] + ["cream", "wine"] * 3 + ["wine", "wine", "cream"] * 4
N_ROSES = len(ROSE_KIND)
BUD_POP = np.empty(N_ROSES)
BUD_POP[np.argsort([p[1] for p in ROSE_POS])] = T_BUDS[0] + (T_BUDS[1] - T_BUDS[0] - SLIDE) * np.arange(N_ROSES) / (N_ROSES - 1)


def opening(t):
    e = smooth((t - ROSE_START) / OPEN)
    return OPEN_MAX * e * (1.35 - 0.35 * e)


def foliage():
    tilt, a = np.meshgrid(np.linspace(0, 1.32, 22), np.linspace(0, TAU, 96, endpoint=False))
    r = 0.60 + 0.012 * np.sin(7 * a + 14 * tilt)
    p = DOME + r[..., None] * np.stack([np.sin(tilt) * np.sin(a), np.cos(tilt), np.sin(tilt) * np.cos(a)], -1)
    n = normals_of(p, 1, 0, np.array([0.0, 1.0, 0.0]))
    appear = T_GREEN[0] + 0.5 * tilt / 1.32
    return piece(head(p.reshape(-1, 3)), head_n(n.reshape(-1, 3)), FOLIAGE, 50, COLORS[FOLIAGE], appear, gain=0.55)


def disc(centre, normal, radius):
    n = unit(normal)
    e1 = unit(np.cross(n, [0.0, 1.0, 0.0]) if abs(n[1]) < 0.95 else np.cross(n, [1.0, 0.0, 0.0]))
    e2 = np.cross(n, e1)
    rr, th = np.meshgrid(np.linspace(0.12, 1, 6), np.linspace(0, TAU, 22, endpoint=False))
    p = centre + e1 * (radius * rr * np.cos(th))[..., None] + e2 * (0.88 * radius * rr * np.sin(th))[..., None] \
        + n * (0.2 * radius * rr ** 2)[..., None]
    return p.reshape(-1, 3), normals_of(p, 1, 0, n).reshape(-1, 3)


def eucalyptus():
    rng = np.random.default_rng(3)
    out = []
    for i in range(10):
        a = TAU * (i + 0.5) / 10 + rng.uniform(-0.18, 0.18)
        tilt = rng.uniform(1.0, 1.3)
        base = DOME + 0.58 * on_dome(tilt, a)
        d = on_dome(min(tilt + 0.45, 1.75), a)
        length = rng.uniform(0.30, 0.42)
        s = np.linspace(0, 1, 70)
        stem = bezier(base, base + d * length * 0.55 + [0, 0.05, 0], base + d * length + [0, -0.03, 0], s)
        along = unit(np.gradient(stem, axis=0))
        t0, slide = T_GREEN[0] + 0.3 + 0.08 * ((3 * i) % 10), head_n(d * 0.45)
        out.append(piece(head(stem), head_n([0.0, 0.3, 1.0]), STROKE, 90, EUCA_STEM, t0, dir=head_n(along), slide=slide))
        side = unit(np.cross(d, [0.0, 1.0, 0.0]))
        for j, sj in enumerate([0.2, 0.36, 0.52, 0.68, 0.84, 0.98]):
            sd = 1 if j % 2 else -1
            r = 0.058 * (1 - 0.4 * sj)
            centre = stem[int(sj * 69)] + (side * sd * r * 0.95 if j < 5 else d * r * 0.9)
            p, n = disc(centre, d * 0.25 + [0, 0.8, 0] + side * sd * 0.35 + rng.normal(0, 0.2, 3), r)
            out.append(piece(head(p), head_n(n), LEAF, 300 + 10 * i + j, COLORS[LEAF] * rng.uniform(0.85, 1.1),
                             t0, slide=slide))
    return out


def dried():
    rng = np.random.default_rng(9)
    out, seeds, seed_t = [], [], []
    for i in range(14):
        a = TAU * i / 14 + rng.uniform(-0.2, 0.2)
        tilt = rng.uniform(0.95, 1.3)
        base = DOME + 0.56 * on_dome(tilt, a)
        d = on_dome(tilt + rng.uniform(0.1, 0.35), a)
        length = rng.uniform(0.34, 0.52)
        bend = rng.normal(0, 0.06, 3)
        s = np.linspace(0, 1, 90)
        stem = bezier(base, base + d * length * 0.5 + bend, base + d * length + 1.5 * bend, s)
        along = unit(np.gradient(stem, axis=0))
        t0, slide = T_GREEN[0] + 0.1 + 0.07 * ((5 * i) % 14), head_n(d * 0.4)
        out.append(piece(head(stem), head_n([0.0, 0.3, 1.0]), STROKE, 91, COLORS[STROKE], t0, dir=head_n(along),
                         slide=slide))
        side = unit(np.cross(d, rng.normal(0, 1, 3)))
        ends = [(stem[-1], t0 + SLIDE)]
        for j, sj in enumerate(np.linspace(0.35, 0.9, 6)):
            way = unit(d * 0.75 + side * (1 if j % 2 else -1) * 0.65)
            reach = rng.uniform(0.05, 0.10)
            u = np.linspace(0, 1, 14)
            twig = stem[int(sj * 89)] + way * (reach * u)[:, None]
            out.append(piece(head(twig), head_n([0.0, 0.3, 1.0]), STROKE, 91, COLORS[STROKE], t0,
                             dir=head_n(way), slide=slide))
            ends.append((twig[-1], t0 + SLIDE))
        for e, te in ends:
            seeds += list(e + rng.normal(0, 0.012, (4, 3)))
            seed_t += [te] * 4
    return out, head(np.array(seeds)), np.array(seed_t, np.float32)


def florets():
    rng = np.random.default_rng(41)
    centres = []
    for _ in range(20000):
        if len(centres) >= 48:
            break
        d = on_dome(np.arccos(rng.uniform(np.cos(1.42), 1)), rng.uniform(0, TAU))
        if min(np.arccos(np.clip(d @ r, -1, 1)) for r in ROSE_LEAN) < 0.30:
            continue
        if centres and min(np.arccos(np.clip(d @ c, -1, 1)) for c in centres) < 0.11:
            continue
        centres.append(d)
    pts = []
    for d in centres:
        e1 = unit(np.cross(d, [0.0, 0.0, 1.0]) if abs(d[2]) < 0.95 else np.cross(d, [1.0, 0.0, 0.0]))
        e2 = np.cross(d, e1)
        for _ in range(rng.integers(8, 14)):
            off = rng.normal(0, 0.045, 2)
            pts.append(DOME + (DOME_R + rng.uniform(-0.01, 0.04)) * d + e1 * off[0] + e2 * off[1])
    n = len(pts)
    p = head(np.array(pts))
    up = (p[:, 1] - p[:, 1].min()) / np.ptp(p[:, 1])
    return p, T_BLOSSOM[0] + (T_BLOSSOM[1] - T_BLOSSOM[0] - 0.3) * up + 0.3 * rng.random(n), rng.random(n)


FLORET_P, FLORET_AT, FLORET_PHASE = florets()
N_FLORETS = len(FLORET_P)


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.


SHEET_DEG = [100, 122, 145, 168, 192, 215, 238, 260]
_sh = np.random.default_rng(12)
SHEETS = [dict(kind=SHEET_RED if i in (0, 7) else SHEET, w=_sh.uniform(0.42, 0.48), h=_sh.uniform(0.46, 0.54),
               r=0.56 + 0.014 * i, dy=_sh.uniform(-0.05, 0.05), roll=_sh.uniform(-0.25, 0.25), lean=_sh.uniform(0.35, 0.55))
          for i in range(8)]
SU, SV = np.meshgrid(np.linspace(0, 1, 40), np.linspace(0, 1, 34))


SHEET_AT = T_SHEETS + SHEET_GAP * np.argsort(np.argsort([-abs(d - 180) for d in SHEET_DEG]))
SHEETS_UP = float(SHEET_AT.max()) + SLIDE


def sheet_pose(i, t):
    return np.radians(SHEET_DEG[i]), -0.6 * SHEETS[i]["h"] * (1 - smooth((t - SHEET_AT[i]) / SLIDE))


def sheet_frame(i, pose):
    s = SHEETS[i]
    a, lift = pose
    out, across, up = np.array([np.sin(a), 0, np.cos(a)]), np.array([np.cos(a), 0, -np.sin(a)]), np.array([0.0, 1, 0])
    rise = out * np.sin(s["lean"]) + up * np.cos(s["lean"])
    across, rise = across * np.cos(s["roll"]) + rise * np.sin(s["roll"]), rise * np.cos(s["roll"]) - across * np.sin(s["roll"])
    return np.array([0.0, -0.20 + s["dy"], 0.0]) + out * s["r"] - rise * lift, across, rise, np.cross(across, rise)


def sheet_at(i, pose, u, v):
    base, across, rise, face = sheet_frame(i, pose)
    s = SHEETS[i]
    bow = 0.03 * np.sin(np.pi * u) * v + 0.02 * v ** 2
    return base + across * ((u - 0.5) * s["w"])[..., None] + rise * (v * s["h"])[..., None] + face * bow[..., None]


_SHEETS = {}


def sheets(t):
    if t > SHEETS_UP and "still" in _SHEETS:
        return _SHEETS["still"]
    out = []
    for i, s in enumerate(SHEETS):
        pose = sheet_pose(i, t)
        p = sheet_at(i, pose, SU, SV)
        n = normals_of(p, 1, 0, sheet_frame(i, pose)[3])
        middle = head(sheet_at(i, pose, np.array([0.5]), np.array([0.5]))[0])
        out.append(piece(head(p.reshape(-1, 3)), head_n(n.reshape(-1, 3)), s["kind"], 200 + i, COLORS[s["kind"]],
                         SHEET_AT[i], pop=True, centre=middle))
    out = join(out)
    if t > SHEETS_UP:
        _SHEETS["still"] = out
    return out


def wrap():
    a, v = np.meshgrid(np.linspace(0, TAU, 160, endpoint=False), np.linspace(0, 1, 30))
    top = -0.10 + 0.30 * (1 - np.cos(a)) / 2 + 0.045 * np.cos(9 * a)
    r = (0.075 + (0.80 + 0.14 * (1 - np.cos(a)) / 2) * v ** 0.75) * (1 + 0.08 * v * np.sin(9 * a) + 0.02 * np.sin(23 * a + 9 * v))
    y = WAIST[1] + v * (top - WAIST[1])
    p = np.stack([r * np.sin(a), y, r * np.cos(a)], -1)
    n = normals_of(p, 1, 0, np.stack([np.sin(a), np.zeros_like(a), np.cos(a)], -1))
    appear = T_WRAP[0] + 0.45 + (T_WRAP[1] - T_WRAP[0] - 0.55) * v + 0.1 * (1 + np.cos(a)) / 2
    cream = piece(head(p.reshape(-1, 3)), head_n(n.reshape(-1, 3)), WRAP, 60, COLORS[WRAP], appear, rim=v > 0.965)
    side = (np.abs(np.sin(a)) > 0.72) & (np.cos(a) < 0.3)
    q = np.stack([1.05 * r * np.sin(a), y + 0.05 * v, 1.05 * r * np.cos(a)], -1)
    red = piece(head(q[side]), head_n(n[side]), WRAP_RED, 61, COLORS[WRAP_RED], appear[side] - 0.1, rim=(v > 0.965)[side])
    return [cream, red]


def skirt():
    a, v = np.meshgrid(np.linspace(0, TAU, 120, endpoint=False), np.linspace(0, 1, 24))
    r = 0.075 + 0.20 * v ** 0.9 * (1 + 0.14 * np.sin(7 * a + 1))
    y = WAIST[1] - v * (WAIST[1] - BOTTOM_Y) * (1 - 0.05 * (1 + np.sin(5 * a)) * v)
    p = np.stack([r * np.sin(a), y, r * np.cos(a)], -1)
    n = normals_of(p, 1, 0, np.stack([np.sin(a), np.zeros_like(a), np.cos(a)], -1))
    return piece(p, n, WRAP, 62, COLORS[WRAP], T_WRAP[0] + 0.45 * (1 - v), rim=v > 0.95)


def bow():
    out = []
    a, w = np.meshgrid(np.linspace(0, TAU, 120, endpoint=False), np.linspace(-1, 1, 6))
    band = np.stack([0.088 * np.sin(a), WAIST[1] + 0.026 * w, 0.088 * np.cos(a)], -1)
    out.append(piece(band, np.stack([np.sin(a), 0 * a, np.cos(a)], -1), RIBBON, 70, COLORS[RIBBON], T_RIBBON,
                     pop=True, centre=WAIST))
    for side, k in ((-1, 71), (1, 72)):
        u, q = np.meshgrid(np.linspace(0, TAU, 90), np.linspace(0, 1, 10))
        rx, ry = 0.04 + 0.10 * q, 0.012 + 0.05 * q
        x, y = side * (0.02 + rx + rx * np.cos(u + np.pi)), ry * np.sin(u)
        tip = side * 0.25
        x, y = x * np.cos(tip) - y * np.sin(tip), x * np.sin(tip) + y * np.cos(tip)
        z = 0.04 * np.sin(u / 2) ** 2 + 0.02 * q
        p = KNOT + np.stack([x, y, z], -1)
        out.append(piece(p, normals_of(p, 1, 0, np.array([0.0, 0.3, 1.0])), RIBBON, k, COLORS[RIBBON], T_RIBBON,
                         pop=True, centre=KNOT))
    u, q = np.meshgrid(np.linspace(0, TAU, 40, endpoint=False), np.linspace(0, 1, 6))
    p = KNOT + np.stack([0.034 * q * np.cos(u), 0.030 * q * np.sin(u), 0.04 - 0.02 * q ** 2], -1)
    out.append(piece(p, normals_of(p, 1, 0, np.array([0.0, 0.0, 1.0])), RIBBON, 75, COLORS[RIBBON], T_RIBBON,
                     pop=True, centre=KNOT))
    return out


TAILS = [(-1, 0.86, 0.24, 0.0, 0.032), (1, 0.88, 0.22, 1.7, 0.032), (-1, 0.58, 0.13, 3.1, 0.026), (1, 0.60, 0.14, 4.4, 0.026)]


def tails(t):
    out = []
    for j, (side, length, spread, ph, half) in enumerate(TAILS):
        s, w = np.meshgrid(np.linspace(0, 1, 46), np.linspace(-1, 1, 7))
        wv = np.sin(TAU * (1.4 * s - t / RIPPLE) + ph) * s
        twist = 0.35 * side + 0.9 * wv
        centre = np.stack([side * (0.025 + spread * s) + 0.04 * wv, -0.03 - length * s,
                           0.03 + 0.15 * s + 0.02 * np.cos(TAU * (1.4 * s - t / RIPPLE) + ph) * s], -1)
        p = KNOT + centre + np.stack([np.cos(twist), 0 * s, np.sin(twist)], -1) * (half * w)[..., None]
        n = normals_of(p, 1, 0, np.array([0.0, 0.0, 1.0]))
        keep = s < 1 - 0.07 * (1 - np.abs(w))
        appear = T_TAILS[0] + (T_TAILS[1] - T_TAILS[0]) * s * (0.8 + 0.2 * j / 3)
        out.append(piece(p[keep], n[keep], RIBBON, 76 + j, COLORS[RIBBON], appear[keep]))
    return join(out)


TAG_W, TAG_H, STRING = 0.19, 0.31, 0.24
PIN = KNOT + [0.0, -0.02, 0.22]
TU, TV = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 1, 40))
TAG_KEEP = ((TV * TAG_H >= 0.04 - (0.5 * TAG_W - np.abs((TU - 0.5) * TAG_W))) &
            (np.hypot((TU - 0.5) * TAG_W, TV * TAG_H - 0.03) > 0.012))


def tag_pose(t):
    age = max(t - T_TAG, 0.0)
    swing = 0.5 * np.exp(-age / 1.1) * np.cos(TAU * age / 1.25) + 0.07 * np.sin(TAU * t / 2.5)
    R = spin_y(0.18 * np.sin(TAU * t / 5))
    across = R @ np.array([np.cos(swing), np.sin(swing), 0.0], np.float32)
    down = R @ np.array([np.sin(swing), -0.94 * np.cos(swing), 0.34], np.float32)
    return across, down, unit(np.cross(down, across)).astype(np.float32), swing


def tag(t):
    across, down, face, _ = tag_pose(t)
    top = PIN + down * STRING
    p = top + across * ((TU - 0.5) * TAG_W)[..., None] + down * (TV * TAG_H)[..., None]
    string = PIN + down * (STRING * np.linspace(0, 1, 12))[:, None]
    return join([piece(p[TAG_KEEP], face, TAG, 80, COLORS[TAG], T_TAG, pop=True, centre=top),
                 piece(string, face, STROKE, 92, COLORS[TAG] * 0.8, T_TAG, dir=down)])


def build_still():
    dry, seeds, seed_t = dried()
    return join([foliage()] + eucalyptus() + dry + wrap() + [skirt()] + bow()), seeds, seed_t


STILL, SEED_P, SEED_AT = build_still()


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.


N_FALL = 18
FALL = np.random.default_rng(17).random((N_FALL, 8))
FALL_PERIOD = 5.0
FALL_POSES = [("(", ")"), ("/", ""), ("-", ""), ("\\", ""), ("{", "}"), ("<", ">")]
FALL_TURN = [0, 1, 2, 3, 4, 3, 2, 1]
FALL_FROM = [k for k in range(N_ROSES) if ROSE_DIR[k][2] > -0.2]


def falling(t):
    out = []
    for k, (a, b, c, d, e, f, g, h) in enumerate(FALL):
        since = t - T_FALL - k * FALL_PERIOD / N_FALL
        if since < 0:
            continue
        age = since % FALL_PERIOD
        rose = FALL_FROM[int(a * len(FALL_FROM))]
        start = ROSE_POS[rose] + ROSE_TURN[rose] @ (np.array([np.cos(b * TAU), 0.10, np.sin(b * TAU)]) * ROSE_SIZE * 0.35)
        drift = np.array([0.20 * (c - 0.5) * age + 0.06 * np.sin(age * (2 + 2 * d) + e * TAU),
                          -0.30 * age, 0.25 * age * f + 0.05 * np.cos(age * (2 + g) + h * TAU)])
        pose = FALL_TURN[int(age * (3 + 3 * d) + e * 8) % len(FALL_TURN)]
        fade = smooth(age / 0.3) * smooth((FALL_PERIOD - age) / 0.6)
        out.append((start + drift, rose, pose, fade))
    return out


POP = np.random.default_rng(13).random((N_ROSES, 12, 4))
N_STARS = 560
STARS = np.random.default_rng(21).random((N_STARS, 6))
STAR_FLARES = 6


def pops(t):
    P, S = [], []
    for k in range(N_ROSES):
        age = t - (ROSE_START[k] + 0.85 * OPEN)
        if not 0 < age < 1.4:
            continue
        g = POP[k]
        a, up = g[:, 0] * TAU, 0.4 + 0.8 * g[:, 1]
        speed = 0.45 + 0.5 * g[:, 2]
        v = np.stack([np.cos(a) * speed, up, np.sin(a) * speed], 1)
        P.append(ROSE_POS[k] + ROSE_DIR[k] * 0.12 + v * age - np.array([0, 0.9, 0]) * age ** 2)
        S.append((1 - age / 1.4) ** 1.2 * (0.8 + 0.5 * g[:, 3]))
    if not P:
        return np.zeros((0, 3), np.float32), np.zeros(0)
    return np.concatenate(P).astype(np.float32), np.concatenate(S)


def stars(t):
    g = STARS
    x = 3.2 * g[:, 0] - 1.6 + 0.04 * np.sin(t * 0.5 + g[:, 5] * TAU)
    y = -1.9 + 3.3 * ((g[:, 1] + t * 0.006 * (0.5 + g[:, 3])) % 1.0)
    z = -1.3 + 2.2 * g[:, 2]
    beat = 2.5 + 4.5 * g[:, 3]
    peak = np.clip(1 - np.abs((t / beat + g[:, 4]) % 1.0 - 0.5) * beat / 0.24, 0, 1)
    glow = 0.30 + 0.35 * g[:, 5] + peak ** 1.5
    kind = np.select([g[:, 2] % 0.25 < 0.045, g[:, 2] % 0.25 < 0.08, g[:, 2] % 0.25 < 0.105],
                     [STAR_PINK, STAR_BLUE, GOLD], GLINT)
    return np.stack([x, y, z], 1).astype(np.float32), glow, kind


def lights(t):
    key = np.array([-0.55, 0.75, 0.6])
    sheen = np.array([0.9 * np.sin(t * 0.5), 0.35, 0.6])
    return key / np.linalg.norm(key), sheen / np.linalg.norm(sheen)


def sway(t):
    return 0.24 * np.sin(TAU * t / LOOP) * smooth(t / 1.5)


EYE, TARGET = np.array([0.0, 1.2, 4.3]), np.array([0.0, -0.32, 0.0])
_FWD = (TARGET - EYE) / np.linalg.norm(TARGET - EYE)
_RIGHT = np.cross(_FWD, [0, 1.0, 0])
_RIGHT /= np.linalg.norm(_RIGHT)
_UP = np.cross(_RIGHT, _FWD)
VIEW = (-_FWD).astype(np.float32)
_RIGHT, _UP, _FWD = (v.astype(np.float32) for v in (_RIGHT, _UP, _FWD))
EYE32 = EYE.astype(np.float32)


def look(P):
    rel = P - EYE32
    return rel @ _RIGHT, rel @ _UP, rel @ _FWD


_ROSES = {}


def rose(k, open_, flash):
    key = (open_, flash)
    if k not in _ROSES or _ROSES[k][0] != key:
        p, n = petals(open_)
        size = np.float32(ROSE_SIZE * (1 + 0.12 * flash) * (1.35 - 0.35 * min(open_ / OPEN_MAX, 1)))
        R = ROSE_TURN[k]
        _ROSES[k] = (key, piece(ROSE_POS[k] + (p * size) @ R.T, n @ R.T, PETAL, 1000 + 100 * k + PETAL_ID,
                                TONES[ROSE_KIND[k]], BUD_POP[k], gain=HEART, pop=True, centre=ROSE_POS[k],
                                flash=0.75 * flash, slide=ROSE_DIR[k] * 0.55))
    return _ROSES[k][1]


def scene(t):
    op = opening(t)
    yaw = sway(t)
    Ry = spin_y(yaw)
    parts, heads = [STILL, sheets(t), tails(t), tag(t)], []
    for k in range(N_ROSES):
        if (Ry @ ROSE_DIR[k]) @ VIEW < -0.3:
            continue
        flash = np.clip(1 - (t - ROSE_START[k]) / FLASH, 0, 1) ** 2 if t >= ROSE_START[k] else 0.0
        parts.append(rose(k, round(float(op[k]) * STEPS) / STEPS, round(float(flash), 1)))
        heads.append(((ROSE_POS[k] + ROSE_DIR[k] * 0.10 * (0.5 + op[k])) @ Ry.T, flash))
    v = join(parts)
    P = v["p"]
    growing = t < GROWN + FLASH
    age = t - v["appear"]
    if growing:
        pf = np.flatnonzero(v["pop"] & (age >= 0) & (age < FLASH))
        if len(pf):
            g = smooth(age[pf] / 0.2) * (1 + 0.35 * np.clip(1 - age[pf] / FLASH, 0, 1) ** 2)
            P = P.copy()
            P[pf] = v["centre"][pf] + (P[pf] - v["centre"][pf]) * g[:, None].astype(np.float32)
        sl = np.flatnonzero((age >= 0) & (age < SLIDE) & v["slide"].any(1))
        if len(sl):
            left = (1 - age[sl] / SLIDE) ** 3
            P = P.copy()
            P[sl] += v["slide"][sl] * left[:, None].astype(np.float32)
    P, N, D = P @ Ry.T, v["n"] @ Ry.T, v["dir"] @ Ry.T
    T, rgb, K = v["kind"].copy(), v["tone"].copy(), v["part"]

    key, sheen = (x.astype(np.float32) for x in lights(t))
    half_k = ((key + VIEW) / np.linalg.norm(key + VIEW)).astype(np.float32)
    half_s = ((sheen + VIEW) / np.linalg.norm(sheen + VIEW)).astype(np.float32)
    back = N @ VIEW < 0
    side = np.where(back, np.float32(-1), np.float32(1))
    diff = np.clip(side * (N @ key), 0, 1)
    a2 = np.clip(side * (N @ half_k), 0, 1) ** 2
    b2 = np.clip(side * (N @ half_s), 0, 1) ** 2
    a8, b8 = (a2 * a2) ** 2, (b2 * b2) ** 2
    shade = (0.62 + 0.60 * diff + GLOSS[T] * (a8 * a8 * a8 + 0.7 * b8 * b8 * b2)) * v["gain"]
    pp = np.flatnonzero(np.isin(T, [SHEET, SHEET_RED, WRAP, WRAP_RED, TAG]))
    shade[pp] = 0.42 + 0.48 * diff[pp] + 0.9 * (a2[pp] ** 3 + b2[pp] ** 3)
    inside = pp[back[pp] & ~v["rim"][pp] & (T[pp] == WRAP)]
    T[inside], rgb[inside] = WRAP_IN, COLORS[WRAP_IN]

    if T_GLEAM[0] < t < T_GLEAM[1] + 0.3:
        rb = np.flatnonzero(T == RIBBON)
        at = -0.35 + 0.70 * (t - T_GLEAM[0]) / (T_GLEAM[1] - T_GLEAM[0])
        g = np.exp(-((look(P[rb])[0] - at) / 0.05) ** 2)
        shade[rb] += 1.45 * g
        rgb[rb] += (WHITE - rgb[rb]) * (0.7 * g)[:, None]

    lit = np.flatnonzero(v["flash"] > 0)
    if len(lit):
        w = v["flash"][lit]
        rgb[lit] += (WHITE - rgb[lit]) * w[:, None]
        shade[lit] += 0.8 * w

    if growing:
        fresh = ~v["pop"] & (age >= 0) & (age < 0.14)
        T[fresh], shade[fresh], rgb[fresh] = GLINT, 1.2, WHITE
        hot = v["pop"] & (age >= 0) & (age < FLASH)
        f = (np.clip(1 - age[hot] / FLASH, 0, 1) ** 2).astype(np.float32)
        rgb[hot] += (WHITE - rgb[hot]) * f[:, None]
        shade[hot] += 1.3 * f
        seen = age >= 0
        P, N, D, shade, rgb, T, K = P[seen], N[seen], D[seen], shade[seen], rgb[seen], T[seen], K[seen]

    lit_up = np.clip(1 - (t - FLORET_AT) / FLASH, 0, 1) ** 2 * (t >= FLORET_AT)
    fs = (0.55 + 0.4 * np.clip(np.sin(t * 1.3 + FLORET_PHASE * 40), 0, 1) ** 4 + 0.9 * lit_up) * (t >= FLORET_AT)
    ss = 0.75 * (t >= SEED_AT) + 0.6 * np.clip(1 - (t - SEED_AT) / FLASH, 0, 1) * (t >= SEED_AT)
    sp, sk = pops(t)
    gp, gs, gt = stars(t)
    fx = (np.concatenate([np.concatenate([FLORET_P, SEED_P, sp]) @ Ry.T, gp]),
          np.concatenate([fs, ss, sk, gs]),
          np.concatenate([np.full(N_FLORETS, FLORET), np.full(len(SEED_P), SEED), np.full(len(sp), GOLD), gt]))
    fall = [(pos @ Ry.T, rose_k, pose, fade) for pos, rose_k, pose, fade in falling(t)]
    info = {"open": int((op > 0.98 * OPEN_MAX).sum()), "falling": len(fall),
            "grown": float(np.clip(t / T_OPEN, 0, 1))}
    return (P, shade, rgb, T, K, D), fx, heads, fall, Ry, info


def outline_letter(gx, gy):
    ax, ay = np.abs(gx), np.abs(gy)
    c = np.where(ax > 2 * ay, C("|"), np.where(ay > 2 * ax, np.where(gy > 0, C("_"), C("-")),
                 np.where(gx * gy > 0, C("/"), C("\\"))))
    return np.where((ax + ay) == 0, C("+"), c)


def slope_letter(dx, dy):
    ang = np.degrees(np.arctan2(-dy, dx)) % 180
    return SLOPE[np.digitize(ang, [22.5, 67.5, 112.5, 157.5])]


def rays(char, col, cy, cx, reach, rgb, strength=1.0, over=1.0):
    rows, cols = char.shape
    for dist in range(1, reach + 1):
        fade = (1 - dist / (reach + 1)) * strength
        arms = [(0, 1, "-"), (0, -1, "-"), (1, 0, "|"), (-1, 0, "|")]
        if dist <= reach // 2:
            arms += [(1, 1, "\\"), (-1, -1, "\\"), (1, -1, "/"), (-1, 1, "/")]
        for dy, dx, stroke in arms:
            yy, xx = cy + dy * dist, cx + dx * dist * (2 if dy == 0 else 1)
            k = fade * (0.7 if dx and dy else 1.0)
            if 0 <= yy < rows and 0 <= xx < cols and col[yy, xx].max() < k * over:
                char[yy, xx], col[yy, xx] = C(stroke), rgb * k
    if 0 <= cy < rows and 0 <= cx < cols:
        char[cy, cx], col[cy, cx] = C("*"), rgb * 1.3 * strength


FOCAL = 2.95
MIDDLE = 0.47
FOLD = 0.12


class Screen:
    def __init__(self, cols, rows, cw, ch):
        self.cols, self.rows = cols, rows
        self.aspect = (cols * cw) / (rows * ch)

    def __call__(self, P):
        x, y, z = look(np.asarray(P, np.float32).reshape(-1, 3))
        zz = np.maximum(z, 0.2)
        return (0.5 + x / zz * FOCAL * 0.5 / self.aspect) * self.cols, (MIDDLE - y / zz * FOCAL * 0.5) * self.rows, z


def tag_words(t, Ry, screen, char, col, part):
    if t < T_TAG:
        return
    across, down, face, _ = tag_pose(t)
    top = PIN + down * STRING
    fresh = np.clip(1 - (t - T_TAG) / FLASH, 0, 1) ** 2
    ph = (t - T_TAG) % 1.1
    beat = np.exp(-(ph / 0.06) ** 2) + 0.55 * np.exp(-((ph - 0.24) / 0.06) ** 2)
    first = int(screen((top + down * (TAG_WORDS[0][1] * TAG_H)) @ Ry.T)[1][0])
    for k, (word, v) in enumerate(TAG_WORDS):
        x, _, _ = screen((top + down * (v * TAG_H)) @ Ry.T)
        r, c0 = first + 2 * k, int(round(x[0] - len(word) / 2))
        for n, letter in enumerate(word):
            c = c0 + n
            if 0 <= r < char.shape[0] and 0 <= c < char.shape[1] and part[r, c] == 80:
                tint = LOVE_RED * (1.0 + 0.5 * beat) if word == "<3" else WORDS
                char[r, c] = C(letter)
                col[r, c] = tint + (WHITE - tint) * fresh


def frame(t, cols, rows, cw, ch):
    (P, shade, rgb, T, K, D), (fx_p, fx_s, fx_t), heads, fall, Ry, info = scene(t)
    screen = Screen(cols, rows, cw, ch)
    sx, sy, z = screen(P)
    order = np.argsort(-z)
    ix, iy = sx[order].astype(int), sy[order].astype(int)
    ok = (ix >= 0) & (ix < cols) & (iy >= 0) & (iy < rows) & (z[order] > 0.2)
    o = order[ok]
    ix, iy = ix[ok], iy[ok]

    part = np.full((rows, cols), -1)
    depth = np.full((rows, cols), 99.0)
    lum = np.zeros((rows, cols))
    tag = np.zeros((rows, cols), int)
    win = np.zeros((rows, cols), int)
    tint = np.zeros((rows, cols, 3), np.float32)
    part[iy, ix], depth[iy, ix], lum[iy, ix], tag[iy, ix], tint[iy, ix], win[iy, ix] = K[o], z[o], shade[o], T[o], rgb[o], o
    body = part >= 0
    thin = body & (tag == STROKE)

    pp = np.pad(np.where(thin, -2, part), 1, constant_values=-1)
    pd = np.pad(depth, 1, constant_values=99)
    edge = np.zeros_like(body)
    gx, gy = np.zeros((rows, cols)), np.zeros((rows, cols))
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == dy == 0:
                continue
            nb = pp[1 + dy:rows + 1 + dy, 1 + dx:cols + 1 + dx]
            nz = pd[1 + dy:rows + 1 + dy, 1 + dx:cols + 1 + dx]
            other_rose = (nb // 100 != part // 100) & (nb >= 1000) & (part >= 1000) & (nz >= depth)
            out = body & ~thin & ((nb == -1) | ((nb != part) & (nb != -2) & (nz > depth + FOLD)) | other_rose)
            gx += dx * out
            gy += dy * out
            if dx == 0 or dy == 0:
                edge |= out

    r, c = np.mgrid[0:rows, 0:cols]
    h = (r * 7919 + c * 104729) % 9973
    level = np.clip((lum * 3.2).astype(int), 0, 3)
    turn = (h + (t * 4 + h % 11).astype(int)) % 12
    papery = (tag == SHEET) | (tag == TAG)
    inside = np.where(papery, PAPER[turn], FILL[level, turn])
    char = np.where(body, np.where(edge, outline_letter(gx, gy), inside), 0)
    char = np.where(body & (tag == GLINT), C("*"), char)
    light = np.where(body, np.where(edge, np.maximum(0.85, lum), np.clip(0.45 + 0.55 * lum / 0.9, 0.45, 1.25)), 0)
    light = light * DIMS[tag]
    if thin.any():
        w = win[thin]
        a_x, a_y, _ = screen(P[w])
        b_x, b_y, _ = screen(P[w] + 0.03 * D[w])
        char[thin] = slope_letter(b_x - a_x, b_y - a_y)
        light[thin] = np.maximum(lum[thin], 0.75)
    col = tint * light[..., None]
    steady = body.copy()

    tag_words(t, Ry, screen, char, col, part)

    if len(fx_p):
        qx, qy, pz = screen(fx_p)
        qx, qy = qx.astype(int), qy.astype(int)
        m = (qx >= 0) & (qx < cols) & (qy >= 0) & (qy < rows) & (fx_s > 0.04) & (pz > 0.2)
        qx, qy, pz, s, k = qx[m], qy[m], pz[m], fx_s[m], fx_t[m]
        own = (k == FLORET) | (k == SEED)
        nearer = pz < depth[qy, qx] - 0.01
        show = np.where(own, ~body[qy, qx] | nearer, ~body[qy, qx] | (nearer & (s > 0.6)))
        qx, qy, s, k = qx[show], qy[show], s[show], k[show]
        draw = np.argsort(s)
        qx, qy, s, k = qx[draw], qy[draw], s[draw], k[draw]
        own = (k == FLORET) | (k == SEED)
        char[qy, qx] = np.select([k == FLORET, k == SEED], [np.where(s > 0.85, C("*"), np.where(s > 0.5, C("o"), C("."))),
                                                         np.where(s > 0.9, C("*"), C("."))],
                                 np.where(s > 0.7, C("*"), np.where(s > 0.35, C("+"), C("."))))
        col[qy, qx] = COLORS[k] * np.clip(np.where(own, s, 0.25 + s), 0, 1.3)[:, None]
        steady[qy, qx] = own
        hot = np.flatnonzero((k == FLORET) & (s > 0.9))
        for j in hot[np.argsort(-s[hot])[:3]]:
            rays(char, col, int(qy[j]), int(qx[j]), 2 + int(2 * min(s[j], 1.4)), COLORS[FLORET], 0.6)
        hot = np.flatnonzero(~own & (k != GOLD) & (s > 0.8))
        for j in hot[np.argsort(-s[hot])[:STAR_FLARES]]:
            rays(char, col, int(qy[j]), int(qx[j]), int(1 + 4 * min(s[j], 1.3) ** 2 / 1.3), COLORS[k[j]], 0.75 * min(s[j], 1.2))

    for pos, rose_k, pose, fade in fall:
        fx_, fy_, fz_ = screen(pos)
        cx, cy = int(fx_[0]), int(fy_[0])
        for j, letter in enumerate(FALL_POSES[pose]):
            x_ = cx + j
            if letter and 0 <= cy < rows and 0 <= x_ < cols and (not body[cy, x_] or fz_[0] < depth[cy, x_]):
                char[cy, x_] = C(letter)
                col[cy, x_] = (WINE if ROSE_KIND[rose_k] == "wine" else CREAM)[1] * (1.3 * fade)
                steady[cy, x_] = False

    for (hp, f) in heads:
        if f > 0.15:
            hx, hy, _ = screen(hp)
            rays(char, col, int(hy[0]), int(hx[0]), int(3 + 5 * f), WHITE, 0.6 + 0.6 * f)
    for t0, rgb, k_ in ((T_RIBBON, WHITE, 1), (T_GLEAM[1] + 0.15, COLORS[GOLD], 2)):
        g = (1 - (t - t0) / FLASH) ** 2 if k_ == 1 and t0 <= t < t0 + FLASH else \
            (np.exp(-((t - t0) / 0.2) ** 2) if k_ == 2 and abs(t - t0) < 0.6 else 0)
        if g > 0.02:
            kx, ky, _ = screen((KNOT + [0.0, 0.0, 0.04]) @ Ry.T)
            rays(char, col, int(ky[0]), int(kx[0]), int(2 + 6 * g), rgb, 0.6 + 0.6 * g)

    info["letters"] = int((char > 0).sum())
    return char, col, steady, info


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.


TITLE = "Flower bouquet in ASCII"
CW, CH, FONT_PX = 7, 10, 11
COLS, ROWS = 120, 112
W, H = COLS * CW, ROWS * CH
HINT = "Space pause · R restart · S screenshot · Esc quit"
DIM, ACCENT, SIGN = (120, 108, 104), (255, 150, 160), (200, 182, 168)
TRAIL = 0.45
MONO = "consolas,menlo,dejavusansmono,couriernew,monospace"
GREYS = [(i, i, i) for i in range(256)]
_ATLAS = {}


def glyph_atlas(cw, ch, font_px):
    if (cw, ch, font_px) not in _ATLAS:
        pygame.font.init()
        font = pygame.font.SysFont(MONO, font_px)
        cells = []
        for code in range(32, 127):
            s = pygame.Surface((cw, ch))
            g = font.render(chr(code), True, (255, 255, 255))
            s.blit(g, ((cw - g.get_width()) // 2, (ch - g.get_height()) // 2))
            cells.append(pygame.surfarray.array3d(s).transpose(1, 0, 2)[..., 0])
        _ATLAS[cw, ch, font_px] = np.stack(cells)
    return _ATLAS[cw, ch, font_px]


class Renderer:
    def __init__(self, cols=COLS, rows=ROWS, cw=CW, ch=CH, font_px=FONT_PX, hud_px=15, hint=True):
        self.cols, self.rows, self.cw, self.ch = cols, rows, cw, ch
        self.w, self.h = cols * cw, rows * ch
        self.atlas = glyph_atlas(cw, ch, font_px)
        self.art = pygame.Surface((self.w, self.h))
        self.trail = pygame.Surface((self.w, self.h))
        self.out = pygame.Surface((self.w, self.h))
        self.tint = pygame.Surface((cols, rows))
        self.moving, self.still = pygame.Surface((self.w, self.h)), pygame.Surface((self.w, self.h))
        self.small = pygame.font.SysFont(MONO, hud_px)
        self.hud_gap = int(hud_px * 1.45)
        self.hint = hint
        self.last_t = None

    @staticmethod
    def blur(src, size, radius):
        small = pygame.transform.smoothscale(src, size)
        if hasattr(pygame.transform, "gaussian_blur"):
            small = pygame.transform.gaussian_blur(small, max(1, radius))
        return small

    def glow(self, src):
        w, h = self.w, self.h
        tight = self.blur(src, (w // 4, h // 4), 2)
        wide = self.blur(tight, (w // 8, h // 8), 3)
        for layer, amount in ((tight, 0.75), (wide, 0.45)):
            layer = pygame.transform.smoothscale(layer, (w, h))
            layer.fill((int(255 * amount),) * 3, special_flags=pygame.BLEND_MULT)
            self.out.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)

    def tinted(self, col, into):
        pygame.surfarray.blit_array(self.tint, (np.clip(col, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        pygame.transform.scale(self.tint, (self.w, self.h), into)
        into.blit(self.art, (0, 0), special_flags=pygame.BLEND_MULT)
        return into

    def draw(self, t):
        w, h = self.w, self.h
        char, col, steady, info = frame(t, self.cols, self.rows, self.cw, self.ch)
        grey = pygame.image.frombuffer(self.atlas[char].transpose(0, 2, 1, 3).tobytes(), (w, h), "P")
        grey.set_palette(GREYS)
        self.art.blit(grey, (0, 0))
        if self.last_t is None or t < self.last_t:
            self.trail.fill((0, 0, 0))
        self.last_t = t
        self.trail.fill((int(TRAIL * 255),) * 3, special_flags=pygame.BLEND_MULT)
        self.trail.blit(self.tinted(col * ~steady[..., None], self.moving), (0, 0), special_flags=pygame.BLEND_MAX)
        self.out.blit(self.trail, (0, 0))
        self.out.blit(self.tinted(col * steady[..., None], self.still), (0, 0), special_flags=pygame.BLEND_MAX)
        self.glow(self.out)
        if t < T_OPEN:
            first = f"growing {info['grown'] * 100:5.1f}%"
        else:
            first = f"roses open {info['open']:>2}/{N_ROSES}      petals falling {info['falling']:>2}"
        lines = [first, f"letters {info['letters']:,}"]
        if self.hint:
            lines.append(HINT)
        g = self.hud_gap
        for i, text in enumerate(lines):
            self.out.blit(self.small.render(text, True, DIM), (24, h - 18 - g * (len(lines) - i)))
        self.out.blit(self.small.render(CREDIT, True, SIGN), (24, h - 18 - g * (len(lines) + 1) - g // 3))
        tt = self.small.render(f"{'●' if int(t * 2) % 2 == 0 else ' '} t {t:05.2f}s", True, ACCENT)
        self.out.blit(tt, (w - 24 - tt.get_width(), 20))
        return self.out


def window_size():
    info = pygame.display.Info()
    k = 1.0
    if info.current_w > 0 and info.current_h > 0:
        k = min(1.0, 0.88 * info.current_h / H, 0.95 * info.current_w / W)
    return int(W * k), int(H * k)


def main():
    pygame.init()
    size = window_size()
    window = pygame.display.set_mode(size)
    pygame.display.set_caption(TITLE)
    renderer, clock = Renderer(), pygame.time.Clock()
    t, paused = 0.0, False
    screen = renderer.draw(t)
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return 0
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                paused = not paused
            if e.type == pygame.KEYDOWN and e.key == pygame.K_r:
                t = 0.0
            if e.type == pygame.KEYDOWN and e.key == pygame.K_s:
                pygame.image.save(screen, str(Path(__file__).with_name(f"flower_bouquet_{int(time.time())}.png")))
        dt = clock.tick(30) / 1000
        if not paused:
            t += min(dt, 1 / 15)
            if t > LOOP:
                t = 0.0
            screen = renderer.draw(t)
        window.blit(screen if size == (W, H) else pygame.transform.smoothscale(screen, size), (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    sys.exit(main())
