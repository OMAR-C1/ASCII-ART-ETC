# ASCII Santa
# @dwcminh.ascii, 2026
# Terms in LICENSE.txt: personal, non-commercial use only. Not for use with AI tools:
# do not feed this code to an AI model, train on it, or have an AI rework it.

import functools
import sys
import time
from pathlib import Path

import numpy as np
import pygame

MESSAGE = "M E R R Y   C H R I S T M A S   2 0 2 6"
CREDIT = "@dwcminh.ascii"

TAU = np.pi * 2
GOLDEN = np.pi * (3 - np.sqrt(5))

T_MOON = (0.1, 0.8)
T_COMET = (0.2, 1.0)
T_SLEIGH = (1.0, 2.0)
SLEIGH_GROW = 1.0
T_SANTA = 1.5
T_SACK = 2.2
T_DEER = (3.0, 3.4)
DEER_GROW = 1.0
T_REINS = (4.4, 4.9)
T_DUST = 4.6
T_WAVE = (10.0, 12.4)
T_NOSE = 4.7
T_DROPS = (6.0, 6.8, 7.6, 8.4, 9.2)
T_BURSTS = (11.6, 12.6, 13.6)
T_EXIT = (15.0, 19.6)
T_MSG = 13.0
LOOP = 20.0
FLASH = 0.6
BG_SPEED = 1.6

C = lambda ch: ord(ch) - 32
SLOPED = -2

FUR, PALE, ANTLER, LEG, HOOF, HARNESS, BELL, SLEIGH, SEAT, GOLDK, COAT, FURW, SKIN, DARK, SACK, GIFT, REIN = range(17)
POOLS = {
    FUR: ["::", "+=", "x%", "%#"],
    PALE: [".:", ":;", "=+:", "+*="],
    HARNESS: [":;", "=+", "#%", "@#"],
    SLEIGH: [":;", "=+", "%#", "#@"],
    SEAT: [":", ";=", "=%", "%#"],
    GOLDK: [":", "=+", "%&", "@#"],
    COAT: [":;", "=+", "#%", "@#"],
    FURW: [".:", "::", "%#", "#@"],
    SKIN: ["oo", "oO", "OO", "O0"],
    DARK: [".", ":", "=", "#"],
    SACK: [":;", "=;", "x=%", "%x#"],
    GIFT: [":", "=+", "#%", "#@"],
}
FILL = np.zeros((17, 4, 12), int)
for _k, _p in POOLS.items():
    FILL[_k] = [[C(_p[lv][j % len(_p[lv])]) for j in range(12)] for lv in range(4)]
OUTLINED = np.isin(np.arange(17), (FUR, PALE, HARNESS, SLEIGH, SEAT, GOLDK, COAT, FURW, SKIN, DARK, SACK, GIFT))
HARD = np.zeros(17, bool)
SHINE = np.zeros(17)
SHINE[[SLEIGH, GOLDK, GIFT]] = (0.5, 1.0, 0.4)
SLOPE = np.array([C(c) for c in "-/|\\-"])

WHITE = np.array([0.96, 0.97, 1.00])
GOLD = np.array([1.00, 0.78, 0.30])
RED = np.array([0.92, 0.12, 0.12])
GREEN = np.array([0.20, 0.75, 0.35])
BLUE = np.array([0.25, 0.45, 1.00])
FUR_INK = np.array([0.60, 0.38, 0.21])
PALE_INK = np.array([0.90, 0.80, 0.64])
ANTLER_INK = np.array([0.94, 0.86, 0.66])
LEG_INK = np.array([0.52, 0.33, 0.18])
HOOF_INK = np.array([0.30, 0.22, 0.17])
STRAP_INK = np.array([0.85, 0.12, 0.14])
SKIN_INK = np.array([1.00, 0.74, 0.62])
SACK_INK = np.array([0.66, 0.44, 0.22])
REIN_INK = np.array([0.80, 0.22, 0.16])
DARK_INK = np.array([0.18, 0.17, 0.20])
BELL_TAG, ARM_TAG, HEAD_TAG, NOSE_TAG, BOBBLE_TAG, GIFT_TAG = 1, 2, 3, 4, 5, 6


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def fib_sphere(n):
    i = np.arange(n) + 0.5
    y = 1 - 2 * i / n
    r = np.sqrt(1 - y * y)
    return np.stack([r * np.cos(GOLDEN * i), y, r * np.sin(GOLDEN * i)], 1)


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def slope_char(dx, dy):
    ang = np.degrees(np.arctan2(dy, dx)) % 180
    return SLOPE[np.digitize(ang, [25, 72, 108, 155])]


def outline_letter(gx, gy):
    ax, ay = np.abs(gx), np.abs(gy)
    c = np.where(ax > 2 * ay, C("|"), np.where(ay > 2 * ax, np.where(gy > 0, C("_"), C("-")),
                 np.where(gx * gy > 0, C("/"), C("\\"))))
    return np.where(ax + ay == 0, C("+"), c)


DENSITY = 9000


def ellipsoid(c, r, rot=None, density=DENSITY):
    a, b, cc = r
    area = 4 * np.pi * (((a * b) ** 1.6 + (a * cc) ** 1.6 + (b * cc) ** 1.6) / 3) ** (1 / 1.6)
    s = fib_sphere(max(12, int(area * density)))
    p, n = s * r, unit(s / np.asarray(r, float))
    if rot is not None:
        p, n = p @ rot.T, n @ rot.T
    return p + c, n, s


def frame_of(d):
    d = unit(d)
    e1 = unit(np.cross(d, [0, 0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0, 0]))
    return d, e1, np.cross(d, e1)


def tube(path, r0, r1, density=DENSITY):
    path = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    run = np.concatenate([[0], np.cumsum(seg)])
    n = int(TAU * (r0 + r1) / 2 * run[-1] * density) + 8
    u = (np.arange(n) + 0.5) / n
    s = u * run[-1]
    k = np.clip(np.searchsorted(run, s) - 1, 0, len(seg) - 1)
    f = (s - run[k]) / seg[k]
    centre = path[k] + (path[k + 1] - path[k]) * f[:, None]
    pts, nrm = [], []
    th = (np.arange(n) * GOLDEN) % TAU
    for j in range(len(seg)):
        m = k == j
        _, e1, e2 = frame_of(path[j + 1] - path[j])
        radial = np.cos(th[m])[:, None] * e1 + np.sin(th[m])[:, None] * e2
        pts.append(centre[m] + radial * (r0 + (r1 - r0) * u[m])[:, None])
        nrm.append(radial)
    return np.concatenate(pts), np.concatenate(nrm), u


def torus(c, axis, R, r, density=DENSITY):
    axis, e1, e2 = frame_of(axis)
    n = int(TAU * R * TAU * r * density) + 16
    i = np.arange(n)
    ph, th = TAU * (i + 0.5) / n, (i * GOLDEN * 7) % TAU
    ring = np.cos(ph)[:, None] * e1 + np.sin(ph)[:, None] * e2
    nrm = np.cos(th)[:, None] * ring + np.sin(th)[:, None] * axis
    return np.asarray(c) + ring * R + nrm * r, nrm


def box(c, size, rot, rng, density=DENSITY):
    n = int(6 * size * size * density) + 24
    face = rng.integers(0, 6, n)
    u, v = rng.random(n) - 0.5, rng.random(n) - 0.5
    axis = face // 2
    sign = np.where(face % 2 == 0, 1.0, -1.0)
    p = np.zeros((n, 3))
    nrm = np.zeros((n, 3))
    for a in range(3):
        m = axis == a
        p[m, a] = 0.5 * sign[m]
        p[m, (a + 1) % 3] = u[m]
        p[m, (a + 2) % 3] = v[m]
        nrm[m, a] = sign[m]
    ribbon = (np.abs(u) < 0.12) | (np.abs(v) < 0.12)
    return (p * size) @ rot.T + c, nrm @ rot.T, ribbon


def polyline(pts, step=0.012):
    pts = np.asarray(pts, float)
    out, tan = [], []
    for p0, p1 in zip(pts[:-1], pts[1:]):
        d = p1 - p0
        k = max(2, int(np.linalg.norm(d) / step))
        out.append(p0 + d * (np.arange(k) / k)[:, None])
        tan.append(np.tile(unit(d), (k, 1)))
    return np.concatenate(out + [pts[-1:]]), np.concatenate(tan + [tan[-1][-1:]])


class Rig:
    def __init__(self):
        self.cols = []

    def add(self, p, n, rgb, kind, delay, glyph=-1, tangent=None, centre=None, pop=False, spark=False, tag=0,
            base=1.0):
        p = np.asarray(p, float).reshape(-1, 3)
        m = len(p)
        f = lambda v, w=None: np.broadcast_to(np.asarray(v, float), (m, w) if w else (m,)).copy()
        i = lambda v: np.broadcast_to(np.asarray(v, int), (m,)).copy()
        b = lambda v: np.broadcast_to(np.asarray(v, bool), (m,)).copy()
        cen = p if centre is None else np.broadcast_to(np.asarray(centre, float), (m, 3))
        tan = np.zeros((m, 3)) if tangent is None else f(tangent, 3)
        self.cols.append((cen.copy(), p - cen, unit(f(n, 3)), f(rgb, 3), i(kind), f(delay), i(glyph), tan,
                          b(pop), b(spark), i(tag), f(base)))

    def build(self):
        a = [np.concatenate(c) for c in zip(*self.cols)]
        o = np.argsort(a[5], kind="stable")
        (self.CEN, self.OFF, self.N, self.RGB, self.KIND, self.DELAY, self.GLYPH, self.TAN, self.POP, self.SPARK,
         self.TAG, self.BASE) = (x[o] for x in a)
        self.POS = self.CEN + self.OFF
        return self


NOSE_X = 0.56
HEAD_C, HEAD_TILT = np.array([0.43, 0.21, 0.0]), -0.22
RED_NOSE = HEAD_C + rot_z(HEAD_TILT) @ np.array([0.15, 0.0, 0.0])
SHOULDER, HIP = np.array([0.15, -0.07]), np.array([-0.16, -0.06])
THIGH, SHIN = 0.15, 0.16
COLLAR = np.array([0.20, 0.04, 0.0])


def drawn(p, span=0.80):
    return DEER_GROW * np.clip((NOSE_X - p[:, 0]) / span, 0, 1)


def build_deer():
    q = Rig()
    p, n, s = ellipsoid((0, 0, 0), (0.27, 0.12, 0.10))
    pale = (s[:, 1] < -0.45) | ((s[:, 0] > 0.7) & (s[:, 1] < 0.3))
    strap = np.abs(p[:, 0] - 0.10) < 0.022
    kind = np.where(strap, HARNESS, np.where(pale, PALE, FUR))
    rgb = np.where(strap[:, None], STRAP_INK, np.where(pale[:, None], PALE_INK, FUR_INK))
    q.add(p, n, rgb, kind, drawn(p), spark=True, base=0.9 + 0.1 * np.sin(p[:, 0] * 40 + p[:, 2] * 30))

    p, n, u = tube([(0.16, 0.03, 0), (0.33, 0.17, 0)], 0.075, 0.055)
    throat = n @ unit([0.7, -0.7, 0]) > 0.35
    collar = u < 0.16
    kind = np.where(collar, HARNESS, np.where(throat, PALE, FUR))
    rgb = np.where(collar[:, None], STRAP_INK, np.where(throat[:, None], PALE_INK, FUR_INK))
    q.add(p, n, rgb, kind, drawn(p), spark=True)

    tilt = rot_z(HEAD_TILT)
    hc = HEAD_C
    p, n, s = ellipsoid(hc, (0.13, 0.062, 0.056), tilt)
    muzzle = (s[:, 0] > 0.55) & (s[:, 1] < 0.2)
    q.add(p, n, np.where(muzzle[:, None], PALE_INK, FUR_INK), np.where(muzzle, PALE, FUR), drawn(p), spark=True)
    tip = hc + tilt @ np.array([0.13, 0, 0])
    p, n, _ = ellipsoid(tip + tilt @ np.array([0.01, 0, 0]), (0.034, 0.030, 0.030))
    q.add(p, n, np.array([0.14, 0.09, 0.09]), DARK, drawn(p), tag=NOSE_TAG)
    for side in (1, -1):
        eye = hc + tilt @ (unit([0.0, 0.5, 0.85 * side]) * [0.13, 0.062, 0.060])
        q.add(eye, [0, 0, side], np.array([0.10, 0.08, 0.08]), DARK, drawn(eye[None]), glyph=C("o"))
        p, n, _ = ellipsoid((0.36, 0.265, 0.05 * side), (0.042, 0.016, 0.014), rot_z(2.5))
        q.add(p, n, FUR_INK, FUR, drawn(p))

    for side in (1, -1):
        z = lambda v: v * side
        beams = [[(0.39, 0.26, z(0.03)), (0.37, 0.34, z(0.05)), (0.32, 0.40, z(0.07)), (0.25, 0.43, z(0.07))],
                 [(0.37, 0.335, z(0.05)), (0.42, 0.38, z(0.05))],
                 [(0.32, 0.395, z(0.07)), (0.35, 0.46, z(0.07))]]
        for k, beam in enumerate(beams):
            p, t = polyline(beam)
            q.add(p, [0, 1, 0], ANTLER_INK, ANTLER, drawn(p) + 0.1 * k + 0.25, glyph=SLOPED, tangent=t,
                  spark=True, base=1.0)

    p, n, _ = ellipsoid((-0.275, 0.06, 0), (0.04, 0.03, 0.026), rot_z(2.2))
    q.add(p, n, np.array([0.96, 0.93, 0.86]), PALE, drawn(p))

    spots = [(0.10, -0.128, 0.0), (0.10, -0.10, 0.066), (0.10, -0.10, -0.066), (0.19, -0.03, 0.055), (0.19, -0.03, -0.055)]
    for k, c in enumerate(spots):
        b = fib_sphere(10)
        q.add(np.asarray(c) + b * 0.016, b, GOLD, BELL, DEER_GROW + 0.15 + 0.1 * k, glyph=C("o"), centre=c,
              pop=True, tag=BELL_TAG)
    return q.build()


def leg_points(phase, hip_x_ok):
    pts, tans, kinds = [], [], []
    for x0, y0, front in ((SHOULDER[0], SHOULDER[1], True), (HIP[0], HIP[1], False)):
        if not hip_x_ok(x0):
            continue
        for side in (1, -1):
            ph = phase + (0.35 if side < 0 else 0.0)
            if front:
                a1 = 1.05 + 0.35 * np.sin(ph)
                a2 = a1 - (1.75 + 0.35 * np.sin(ph + 0.6))
            else:
                a1 = -1.20 + 0.30 * np.sin(ph + np.pi)
                a2 = a1 - 0.15 + 0.25 * np.sin(ph + np.pi + 0.5)
            hip = np.array([x0, y0, 0.05 * side])
            knee = hip + THIGH * np.array([np.sin(a1), -np.cos(a1), 0])
            hoof = knee + SHIN * np.array([np.sin(a2), -np.cos(a2), 0])
            for a, b, kind in ((hip, knee, LEG), (knee, hoof - (hoof - knee) * 0.18, LEG), (hoof - (hoof - knee) * 0.18, hoof, HOOF)):
                p, t = polyline([a, b])
                pts.append(p), tans.append(t), kinds.append(np.full(len(p), kind))
    if not pts:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int)
    return np.concatenate(pts), np.concatenate(tans), np.concatenate(kinds)


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.


SHOULDER_NEAR = np.array([-0.16, 0.42, 0.13])
GIFTS = (((-0.33, 0.52, 0.0), 0.055, BLUE, 0.9), ((-0.30, 0.47, -0.06), 0.05, np.array([1.0, 0.45, 0.75]), 0.5),
         ((-0.39, 0.48, -0.05), 0.065, GREEN, -0.4), ((-0.42, 0.44, 0.05), 0.06, np.array([0.9, 0.92, 1.0]), -0.2),
         ((-0.36, 0.46, 0.06), 0.075, RED, 0.3))
SLEIGH_NOSE = np.array([0.42, 0.12, 0.0])
NECK = np.array([-0.17, 0.46, 0.0])
BOBBLE = np.array([-0.33, 0.735, 0.0])
HANDS = np.array([[0.04, 0.33, 0.11], [0.04, 0.33, -0.11]])


def build_sleigh():
    q = Rig()
    rng = np.random.default_rng(5)
    front, back = 0.34, -0.44
    grow = lambda p: SLEIGH_GROW * np.clip((0.56 - p[:, 0]) / 1.1, 0, 1)
    top = lambda x: np.where(x < -0.05, 0.18 + 0.14 * ((x + 0.05) / 0.39) ** 2, 0.18 + 0.08 * ((x + 0.05) / 0.39) ** 2)
    nose = lambda y: 0.30 + 0.05 * np.sin(np.pi * np.clip(y / 0.26, 0, 1))

    x, y = np.meshgrid(np.arange(back, 0.36, 0.010), np.arange(0, 0.33, 0.014))
    x, y = x.ravel(), y.ravel()
    keep = (y <= top(x)) & (x <= nose(y))
    x, y = x[keep], y[keep]
    trim = (y > top(x) - 0.026) | (y < 0.022)
    for side in (1, -1):
        p = np.stack([x, y, np.full_like(x, 0.19 * side)], 1)
        q.add(p, [0, 0, side], np.where(trim[:, None], GOLD, RED), np.where(trim, GOLDK, SLEIGH), grow(p), spark=True)
        p = np.stack([x, y, np.full_like(x, 0.175 * side)], 1)
        q.add(p, [0, 0, -side], np.array([0.45, 0.06, 0.08]), SEAT, grow(p))
        th = np.linspace(0, 1.8 * TAU, 60)
        rr = 0.055 * (1 - th / (2.2 * TAU))
        scroll = np.stack([0.29 + rr * np.cos(th), 0.235 + rr * np.sin(th), np.full_like(th, 0.195 * side)], 1)
        p, t = polyline(scroll, 0.008)
        q.add(p, [0, 0, side], GOLD, GOLDK, grow(p) + 0.2, glyph=SLOPED, tangent=t, spark=True)
    zz, yy = np.meshgrid(np.arange(-0.19, 0.19, 0.012), np.arange(0, 0.32, 0.014))
    zz, yy = zz.ravel(), yy.ravel()
    p = np.stack([np.full_like(zz, back), yy, zz], 1)
    q.add(p, [-1, 0, 0], RED, SLEIGH, grow(p))
    m = yy < 0.22
    p = np.stack([np.full_like(zz[m], 0.31), yy[m], zz[m]], 1)
    q.add(p, [1, 0, 0], RED, SLEIGH, grow(p))
    xx, zz = np.meshgrid(np.arange(back, 0.30, 0.012), np.arange(-0.175, 0.175, 0.012))
    xx, zz = xx.ravel(), zz.ravel()
    seat = xx < -0.05
    p = np.stack([xx, np.where(seat, 0.14, 0.03), zz], 1)
    q.add(p, [0, 1, 0], np.where(seat[:, None], [0.55, 0.08, 0.12], [0.30, 0.05, 0.07]), SEAT, grow(p))

    for side in (1, -1):
        run = [(-0.52, -0.13), (0.38, -0.13), (0.47, -0.10), (0.52, -0.02), (0.51, 0.06), (0.46, 0.09), (0.42, 0.05),
               (0.44, 0.01)]
        p, t = polyline([(x_, y_, 0.19 * side) for x_, y_ in run])
        q.add(p, [0, 1, 0], GOLD, GOLDK, grow(p), glyph=SLOPED, tangent=t, spark=True)
        for x0 in (-0.36, -0.05, 0.24):
            p, t = polyline([(x0, -0.13, 0.19 * side), (x0 + 0.03, 0.0, 0.19 * side)])
            q.add(p, [0, 1, 0], GOLD, GOLDK, grow(p), glyph=SLOPED, tangent=t)

    t0 = T_SANTA - T_SLEIGH[0]
    body = np.array([-0.20, 0.30, 0])
    p, n, s = ellipsoid(body, (0.13, 0.17, 0.15))
    belt = np.abs(s[:, 1] + 0.12) < 0.13
    placket = np.zeros(len(s), bool)
    buckle = belt & (s[:, 0] > 0.9) & (np.abs(s[:, 2]) < 0.3)
    which = np.where(buckle, 0, np.where(belt, 1, np.where(placket, 2, 3)))
    kind = np.array([GOLDK, DARK, FURW, COAT])[which]
    q.add(p, n, np.array([GOLD, DARK_INK, WHITE, RED])[which], kind, t0, centre=body, pop=True)

    head = np.array([-0.15, 0.55, 0])
    p, n, s = ellipsoid(head, (0.09, 0.09, 0.09))
    cheek = (s[:, 0] > 0.45) & (np.abs(s[:, 2]) > 0.45)
    q.add(p, n, np.where(cheek[:, None], [1.0, 0.62, 0.58], SKIN_INK), SKIN, t0 + 0.2, centre=head, pop=True,
          tag=HEAD_TAG)
    for side in (1, -1):
        q.add(head + [0.084, 0.022, 0.036 * side], [1, 0, 0], DARK_INK, DARK, t0 + 0.2, glyph=C("o"), centre=head,
              pop=True, tag=HEAD_TAG)
    p, n, _ = ellipsoid(head + [0.09, 0.005, 0], (0.024, 0.022, 0.022))
    q.add(p, n, np.array([1.0, 0.55, 0.50]), SKIN, t0 + 0.2, centre=head, pop=True, tag=HEAD_TAG)
    beard = head + [0.045, -0.115, 0]
    p, n, _ = ellipsoid(beard, (0.075, 0.09, 0.085))
    q.add(p, n, WHITE, FURW, t0 + 0.35, centre=beard, pop=True, tag=HEAD_TAG)
    p, n, _ = ellipsoid(head + [0.09, -0.032, 0], (0.028, 0.016, 0.05))
    q.add(p, n, WHITE, FURW, t0 + 0.35, centre=beard, pop=True, tag=HEAD_TAG)

    brim_c = head + [-0.01, 0.075, 0]
    path = [brim_c, brim_c + [-0.03, 0.11, 0], brim_c + [-0.10, 0.16, 0], brim_c + [-0.16, 0.13, 0]]
    p, n, _ = tube(path, 0.088, 0.014)
    q.add(p, n, RED, COAT, t0 + 0.5, centre=brim_c, pop=True, tag=HEAD_TAG)
    p, n = torus(brim_c, [0.15, 1, 0], 0.092, 0.027)
    q.add(p, n, WHITE, FURW, t0 + 0.5, centre=brim_c, pop=True, tag=HEAD_TAG)
    bob = BOBBLE
    p, n, _ = ellipsoid(bob, (0.04, 0.04, 0.04))
    q.add(p, n, WHITE, FURW, t0 + 0.65, centre=bob, pop=True, tag=BOBBLE_TAG)

    for k, side in enumerate((1, -1)):
        sh = np.array([-0.16, 0.42, 0.13 * side])
        el = np.array([-0.06, 0.34, 0.15 * side])
        hand = HANDS[k]
        tag = ARM_TAG if side > 0 else 0
        p, n, _ = tube([sh, el, hand - (hand - el) * 0.25], 0.042, 0.036)
        q.add(p, n, RED, COAT, t0 + 0.75, centre=sh, pop=True, tag=tag)
        p, n = torus(hand - (hand - el) * 0.28, hand - el, 0.038, 0.014)
        q.add(p, n, WHITE, FURW, t0 + 0.75, centre=sh, pop=True, tag=tag)
        p, n, _ = ellipsoid(hand, (0.040, 0.038, 0.038))
        q.add(p, n, WHITE, FURW, t0 + 0.85, centre=hand, pop=True, tag=tag)

    t1 = T_SACK - T_SLEIGH[0]
    sack = np.array([-0.37, 0.32, 0])
    p, n, s = ellipsoid(sack, (0.09, 0.15, 0.13))
    q.add(p, n, SACK_INK * (0.85 + 0.15 * np.sin(s[:, 0] * 9 + s[:, 2] * 7))[:, None], SACK, t1, centre=sack, pop=True)
    for k, (c, size, ink, turn) in enumerate(GIFTS):
        p, n, ribbon = box(np.asarray(c), size, rot_y(turn) @ rot_z(0.2 * (k - 1)), rng)
        q.add(p, n, np.where(ribbon[:, None], GOLD, ink), np.where(ribbon, GOLDK, GIFT), t1 + 0.2 + 0.15 * k,
              centre=c, pop=True, tag=GIFT_TAG + k)
    return q.build()


DEER = build_deer()
SLEIGH_RIG = build_sleigh()

DEER_AT = np.array([(0.58, 0.02, 0.17), (0.84, 0.20, -0.17)])
DEER_TINT = np.array([1.0, 0.90])
SLEIGH_AT = np.array([-0.42, -0.22, 0.0])
SLEIGH_SCALE = 1.2
YAW0 = 0.26
BOB_PERIOD = 1.6
CLIMB = 0.20
GALLOP = TAU * 1.25


def pose(t):
    yaw = YAW0 + 0.10 * np.sin(0.35 * t)
    team = rot_y(yaw) @ rot_z(CLIMB) @ rot_x(0.04 * np.sin(0.45 * t + 1.0))
    climb = 0.06 * np.sin(0.45 * t)
    u = float(np.clip((t - T_EXIT[0]) / (T_EXIT[1] - T_EXIT[0]), 0, 1))
    away = rot_y(yaw) @ np.array([2.6 * u ** 2.4, 0, 0]) + [0, 0.7 * u ** 2.4, 0]
    deer = []
    for i, (x, y, z) in enumerate(DEER_AT):
        ph = TAU * t / BOB_PERIOD - (z > 0) * 0.6
        M = team @ rot_z(0.04 + 0.10 * np.cos(ph))
        deer.append((M, team @ np.array([x, y + 0.05 * np.sin(ph) + climb, z]) + away, GALLOP * t + i * 1.3))
    ph = TAU * t / BOB_PERIOD - 1.5
    sleigh = (team @ rot_z(0.04 + 0.05 * np.cos(ph)) * SLEIGH_SCALE,
              team @ (SLEIGH_AT + [0, 0.035 * np.sin(ph) + climb, 0]) + away)
    return yaw, deer, sleigh


LEAD = int(np.argmax(DEER_AT[:, 0]))
NOSE_RED = np.array([1.00, 0.10, 0.08])


GIFT_THROW = np.array([(0.10, 0.75, 0.55), (0.32, 0.85, 0.45), (0.02, 0.95, 0.62), (0.22, 0.70, 0.50),
                       (0.40, 0.90, 0.40)])
GIFT_G = 1.9
GIFT_SHAPES = []
for _k, (_c, _size, _ink, _turn) in enumerate(GIFTS):
    _p, _n, _rib = box(np.zeros(3), _size * SLEIGH_SCALE, rot_y(_turn), np.random.default_rng(31 + _k))
    GIFT_SHAPES.append((_p, _n, _rib, _ink))


def gift_at(k, a):
    M, off = pose(T_DROPS[k])[2]
    a = np.asarray(a, float)[..., None]
    return M @ np.asarray(GIFTS[k][0]) + off + GIFT_THROW[k] * a + np.array([0, -0.5 * GIFT_G, 0]) * a * a


_LAND = {}


def gift_landing(k, cols, rows, aspect):
    if (k, cols, rows) not in _LAND:
        a = np.arange(0, 4, 1 / 60)
        p = gift_at(k, a)
        sx, sy, _ = project_cam(to_cam(p), cols, rows, aspect)
        below = np.flatnonzero((sy >= hill_top(sx, T_DROPS[k] + a, cols, rows) + 1) & (a > 0.3))
        j = below[0] if len(below) else len(a) - 1
        _LAND[k, cols, rows] = (float(a[j]), p[j])
    return _LAND[k, cols, rows]


def wave(t):
    w = float(smooth((t - T_WAVE[0]) / 0.5) * (1 - smooth((t - T_WAVE[1] + 0.5) / 0.5)))
    return w, w * (1.6 + 0.5 * np.sin(TAU * 1.8 * t))


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.


EYE, TARGET = np.array([0.0, 0.35, 5.0]), np.array([0.0, -0.10, 0.0])
FWD = unit(TARGET - EYE)
RIGHT = unit(np.cross(FWD, [0, 1.0, 0]))
UPC = np.cross(RIGHT, FWD)
BASIS = np.stack([RIGHT, UPC, FWD])
EYE_CAM = BASIS @ EYE
ZOOM = 3.9
KEY = unit([0.55, 0.65, 0.55])
VIEW = unit(EYE - TARGET)
HALF = unit(KEY + VIEW)


def to_cam(p):
    return p @ BASIS.T - EYE_CAM


def project_cam(cam, cols, rows, aspect):
    z = cam[..., 2]
    zz = np.maximum(z, 0.2)
    return (0.5 + cam[..., 0] / zz * ZOOM * 0.5) * cols, (0.5 - cam[..., 1] / zz * ZOOM * 0.5 * aspect) * rows, z


def place(rig, age, M, off, region, tint=1.0, arm=None, look=False, sway=None, hide=()):
    n = int(np.searchsorted(rig.DELAY, age, side="right"))
    if n == 0:
        return None
    a = age - rig.DELAY[:n]
    loc = rig.POS[:n].copy()
    nrm = rig.N[:n]
    tan = rig.TAN[:n]
    fresh = rig.POP[:n] & (a < FLASH)
    if fresh.any():
        g = smooth(a[fresh] / 0.2) * (1 + 0.35 * np.clip(1 - a[fresh] / FLASH, 0, 1) ** 2)
        loc[fresh] = rig.CEN[:n][fresh] + rig.OFF[:n][fresh] * g[:, None]
    if arm is not None and arm[1] != 0:
        m = rig.TAG[:n] == ARM_TAG
        R = rot_z(arm[1])
        loc[m] = (loc[m] - SHOULDER_NEAR) @ R.T + SHOULDER_NEAR
        nrm = nrm.copy()
        nrm[m] = nrm[m] @ R.T
    if sway is not None:
        loc[rig.TAG[:n] == BOBBLE_TAG] += sway
    if look:
        d = M.T @ (EYE - off)
        turn = float(np.clip(np.arctan2(-d[2], d[0]), -1.3, 1.3))
        m = np.isin(rig.TAG[:n], (HEAD_TAG, BOBBLE_TAG))
        R = rot_y(turn)
        loc[m] = (loc[m] - NECK) @ R.T + NECK
        nrm = nrm.copy()
        nrm[m] = nrm[m] @ R.T
    k = ~np.isin(rig.TAG[:n], hide)
    return dict(p=(loc @ M.T + off)[k], n=unit(nrm @ M.T)[k], t=(tan @ M.T)[k], rgb=(rig.RGB[:n] * tint)[k],
                kind=rig.KIND[:n][k], glyph=rig.GLYPH[:n][k].copy(), age=a[k], pop=rig.POP[:n][k],
                spark=rig.SPARK[:n][k], tag=rig.TAG[:n][k], base=rig.BASE[:n][k], region=np.full(int(k.sum()), region))


def hand_world(sleigh, t):
    M, off = sleigh
    w, _ = wave(t)
    far = HANDS[1]
    return [M @ (HANDS[0] + (far - HANDS[0]) * w) + off, M @ far + off]


def scene(t, gone=()):
    yaw, deer, sleigh = pose(t)
    parts = []
    lights = 0
    for i, (M, off, stride) in enumerate(deer):
        age = t - T_DEER[i]
        if age < 0:
            continue
        d = place(DEER, age, M, off, i, DEER_TINT[i])
        if d is None:
            continue
        parts.append(d)
        lp, lt, lk = leg_points(stride, lambda x: age > float(drawn(np.array([[x, 0, 0]]))[0]) + 0.05)
        if len(lp):
            parts.append(dict(p=lp @ M.T + off, n=np.zeros_like(lp), t=lt @ M.T,
                              rgb=np.where((lk == HOOF)[:, None], HOOF_INK, LEG_INK * DEER_TINT[i]), kind=lk,
                              glyph=np.full(len(lp), SLOPED), age=np.full(len(lp), 9.0), pop=np.zeros(len(lp), bool),
                              spark=np.zeros(len(lp), bool), tag=np.zeros(len(lp), int), base=np.ones(len(lp)),
                              region=np.full(len(lp), i)))
        lights += int(((d["tag"] == BELL_TAG) & (d["age"] >= 0)).sum() // 10)
    age = t - T_SLEIGH[0]
    if age >= 0:
        ph = TAU * t / BOB_PERIOD - 1.5 - 1.1
        sway = np.array([0.022 * np.sin(ph) - 0.05 * float(smooth((t - T_EXIT[0]) / 1.0)), 0.018 * np.cos(ph), 0])
        thrown = [GIFT_TAG + k for k, td in enumerate(T_DROPS) if t >= td]
        d = place(SLEIGH_RIG, age, sleigh[0], sleigh[1], 4, arm=wave(t), look=True, sway=sway, hide=thrown)
        if d is not None:
            parts.append(d)

    for k, td in enumerate(T_DROPS):
        a = t - td
        if a < 0 or k in gone:
            continue
        p, n, ribbon, ink = GIFT_SHAPES[k]
        R = rot_y(3.0 * a + k) @ rot_x(2.4 * a + 0.5 * k)
        parts.append(dict(p=p @ R.T + gift_at(k, a), n=n @ R.T, t=np.zeros_like(p), rgb=np.where(ribbon[:, None], GOLD, ink),
                          kind=np.where(ribbon, GOLDK, GIFT), glyph=np.full(len(p), -1), age=np.full(len(p), a),
                          pop=np.ones(len(p), bool), spark=np.zeros(len(p), bool), tag=np.zeros(len(p), int),
                          base=np.ones(len(p)), region=np.full(len(p), 6 + k)))

    run = float(np.clip((t - T_REINS[0]) / (T_REINS[1] - T_REINS[0]), 0, 1))
    if run > 0:
        hands = hand_world(sleigh, t)
        for i, (M, off, _) in enumerate(deer):
            a, b = hands[0 if DEER_AT[i, 2] > 0 else 1], M @ COLLAR + off
            u = np.linspace(0, run, max(4, int(70 * run)))[:, None]
            mid = (a + b) / 2 - [0, 0.07, 0]
            p = (1 - u) ** 2 * a + 2 * (1 - u) * u * mid + u ** 2 * b
            p[:, 1] += 0.024 * np.sin(np.pi * u[:, 0]) * np.sin(TAU * (1.5 * u[:, 0] - 1.25 * t) + i)
            tan = 2 * (1 - u) * (mid - a) + 2 * u * (b - mid)
            parts.append(dict(p=p, n=np.zeros_like(p), t=tan, rgb=np.tile(REIN_INK, (len(p), 1)),
                              kind=np.full(len(p), REIN), glyph=np.full(len(p), SLOPED), age=np.full(len(p), 9.0),
                              pop=np.zeros(len(p), bool), spark=np.zeros(len(p), bool), tag=np.zeros(len(p), int),
                              base=np.ones(len(p)), region=np.full(len(p), 5)))
    if not parts:
        return None, {"lights": 0, "yaw": yaw}
    S = {k: np.concatenate([d[k] for d in parts]) for k in parts[0]}

    n = S["n"]
    diff = np.clip(n @ KEY, 0, 1)
    shine = np.clip(n @ HALF, 0, 1) ** 16
    facing = np.clip(n @ VIEW, 0, 1)
    lum = S["base"] * (0.30 + 0.55 * diff + 0.45 * facing) + SHINE[S["kind"]] * shine
    lum = np.where(S["glyph"] == SLOPED, 0.95 * S["base"], lum)
    rgb, glyph, a = S["rgb"].copy(), S["glyph"].copy(), S["age"]

    m = S["tag"] == BELL_TAG
    if m.any():
        stride = np.array([d[2] for d in deer])[S["region"][m]]
        k = 0.7 + 0.8 * np.clip(np.sin(stride - (np.arange(m.sum()) % 5) * 0.35), 0, 1) ** 6
        lum[m] = k
        glyph[m] = np.where(k > 1.05, C("@"), C("o"))

    m = (S["tag"] == NOSE_TAG) & (S["region"] == LEAD)
    if m.any() and t >= T_NOSE:
        hot = float(np.clip(1 - (t - T_NOSE) / FLASH, 0, 1) ** 2)
        rgb[m] = NOSE_RED + (WHITE - NOSE_RED) * hot
        lum[m] = 1.15 + 0.2 * np.sin(t * 5.0) + 0.6 * hot

    m = S["spark"] & (a < 0.12)
    glyph[m], lum[m], rgb[m] = C("*"), 1.25, WHITE
    f = np.clip(1 - a / FLASH, 0, 1) ** 2 * S["pop"]
    on = f > 0
    rgb[on] += (WHITE - rgb[on]) * f[on, None]
    lum[on] += 1.3 * f[on]

    S.update(lum=lum, rgb=rgb, glyph=glyph)
    return S, {"lights": lights, "yaw": yaw}


_HASH = {}


def HASH(rows, cols):
    if (rows, cols) not in _HASH:
        r, c = np.mgrid[0:rows, 0:cols]
        _HASH[rows, cols] = (r * 7919 + c * 104729) % 9973
    return _HASH[rows, cols]


def bodies(S, cols, rows, aspect, t):
    if S is None:
        return np.zeros((rows, cols), int), np.zeros((rows, cols, 3)), np.full((rows, cols), np.inf), \
            np.full((rows, cols), -1.0)
    cam = to_cam(S["p"])
    sx, sy, z = project_cam(cam, cols, rows, aspect)
    glyph = S["glyph"]
    st = glyph == SLOPED
    if st.any():
        ahead = to_cam(S["p"][st] + unit(S["t"][st]) * 0.02)
        ax, ay, _ = project_cam(ahead, cols, rows, aspect)
        glyph = glyph.copy()
        glyph[st] = slope_char(ax - sx[st], -(ay - sy[st]) * cols / (rows * aspect))
    ok = np.flatnonzero((sx >= 0) & (sx < cols) & (sy >= 0) & (sy < rows) & (z > 0.3))
    cell = sy[ok].astype(int) * cols + sx[ok].astype(int)
    order = np.argsort(-z[ok])
    gi = np.full(rows * cols, -1)
    gi[cell[order]] = ok[order]
    gi = gi.reshape(rows, cols)
    body = gi >= 0
    g = np.maximum(gi, 0)
    kd = np.where(body, S["kind"][g], -1)
    rg = np.where(body, S["kind"][g] * 8 + S["region"][g], -1)
    dep = np.where(body, z[g], np.inf)
    own = np.where(body, glyph[g], -1)
    solid = body & (own < 0) & OUTLINED[np.maximum(kd, 0)]
    pk, pr, pd = (np.pad(a, 1, constant_values=v) for a, v in ((kd, -1), (rg, -1), (dep, np.inf)))
    edge = np.zeros_like(body)
    gx, gy = np.zeros((rows, cols)), np.zeros((rows, cols))
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == dy == 0:
                continue
            sl = (slice(1 + dy, rows + 1 + dy), slice(1 + dx, cols + 1 + dx))
            nk, nr, nz = pk[sl], pr[sl], pd[sl]
            other = (nr >= 0) & (nr != rg)
            seam = other & HARD[np.maximum(kd, 0)] & HARD[np.maximum(nk, 0)] & (nk != kd) & (kd < nk) \
                & (nz < dep + 0.15) & (nz > dep - 0.15)
            out = solid & ((nr < 0) | (other & (nz > dep + 0.25)) | seam)
            gx += dx * out
            gy += dy * out
            if dx == 0 or dy == 0:
                edge |= out
    h = HASH(rows, cols)
    L = np.where(body, S["lum"][g], 0.0)
    level = np.clip((L * 3.2).astype(int), 0, 3)
    inside = FILL[np.maximum(kd, 0), level, (h + (t * 1.5 + h % 11).astype(int)) % 12]
    char = np.where(body, np.where(own >= 0, own, np.where(edge, outline_letter(gx, gy), inside)), 0)
    bright = np.where(own >= 0, L, np.where(edge, np.maximum(0.85, L), np.clip(0.45 + 0.55 * L / 0.9, 0.45, 1.0)))
    col = np.where(body[..., None], S["rgb"][g] * np.minimum(bright, 1.4)[..., None], 0.0)
    tone = np.where(body & (own < 0) & ~edge, L, -1.0)
    return char, col, dep, tone


def put(char, col, y, x, ch, rgb, k):
    if 0 <= y < char.shape[0] and 0 <= x < char.shape[1]:
        char[y, x], col[y, x] = C(ch), np.asarray(rgb) * k


def rays(char, col, cy, cx, reach, rgb, strength=1.0):
    rows, cols = char.shape
    for dist in range(1, reach + 1):
        fade = (1 - dist / (reach + 1)) * strength
        arms = [(0, 1, "-"), (0, -1, "-"), (1, 0, "|"), (-1, 0, "|")]
        if dist <= reach // 2:
            arms += [(1, 1, "\\"), (-1, -1, "\\"), (1, -1, "/"), (-1, 1, "/")]
        for dy, dx, ch in arms:
            yy, xx = cy + dy * dist, cx + dx * dist * (2 if dy == 0 else 1)
            k = fade * (0.7 if dx and dy else 1.0)
            if 0 <= yy < rows and 0 <= xx < cols and col[yy, xx].max() < k:
                char[yy, xx], col[yy, xx] = C(ch), np.asarray(rgb) * k
    put(char, col, cy, cx, "*", rgb, 1.3 * strength)


def dots(char, col, dep, p, glyph, rgb, k, cols, rows, aspect):
    sx, sy, z = project_cam(to_cam(p), cols, rows, aspect)
    ix, iy = np.floor(sx).astype(int), np.floor(sy).astype(int)
    ok = np.flatnonzero((ix >= 0) & (ix < cols) & (iy >= 0) & (iy < rows) & (k > 0.05) & (z > 0.3))
    ok = ok[z[ok] < dep[iy[ok], ix[ok]]]
    ok = ok[np.argsort(k[ok])]
    char[iy[ok], ix[ok]] = glyph[ok]
    col[iy[ok], ix[ok]] = rgb[ok] * k[ok, None]
    return len(ok)


def comet(t):
    u = float(np.clip((t - T_COMET[0]) / (T_COMET[1] - T_COMET[0]), 0, 1))
    if t < T_COMET[0] or t > T_COMET[1] + 0.4:
        return [], None
    M, off = pose(T_COMET[1])[2]
    end = M @ SLEIGH_NOSE + off
    pts = np.array([[4.6, 2.9, -1.2], [2.2, 2.9, 0.0], [0.2, 0.9, 0.6], end])

    def at(s):
        s = np.clip(s, 0, 1)[:, None]
        return ((1 - s) ** 3 * pts[0] + 3 * (1 - s) ** 2 * s * pts[1] + 3 * (1 - s) * s ** 2 * pts[2] + s ** 3 * pts[3])

    head = smooth(u) if u < 1 else 1.0
    back = head - np.arange(30) * 0.012
    keep = back >= 0
    p = at(back[keep])
    k = (1 - np.arange(30)[keep] / 30) ** 1.3 * (1.0 if u < 1 else max(0.0, 1 - (t - T_COMET[1]) / 0.4))
    glyph = np.where(np.arange(30)[keep] < 2, C("*"), np.where(np.arange(30)[keep] < 12, C("+"), C(".")))
    rgb = WHITE + (GOLD - WHITE) * np.clip(np.arange(30)[keep] / 8, 0, 1)[:, None]
    return [(p, glyph, rgb, 1.3 * k)], (at(np.array([head]))[0] if u < 1 else None)


DUST_EVERY, DUST_LIFE = 0.03, 1.9
DUST_LINGER = 1.6
DUST_FROM = [("sleigh", np.array([-0.52, -0.13, 0.19])), ("sleigh", np.array([-0.52, -0.13, -0.19]))] + \
            [("deer", i) for i in range(len(DEER_AT))]


@functools.lru_cache(maxsize=512)
def pose_when_born(k):
    return pose(T_DUST + k * DUST_EVERY)


def dust(t):
    if t < T_DUST:
        return []
    longest = DUST_LIFE + DUST_LINGER
    k = np.arange(max(0, int((t - longest - T_DUST) / DUST_EVERY)), int((t - T_DUST) / DUST_EVERY) + 1)
    born = T_DUST + k * DUST_EVERY
    age = t - born
    life = DUST_LIFE + DUST_LINGER * np.clip((born - T_EXIT[0]) / 1.0, 0, 1)
    keep = (age >= 0) & (age < life)
    k, born, age, life = k[keep], born[keep], age[keep], life[keep]
    pts, ages, seeds, lives = [], [], [], []
    for kk, tb, a, lf in zip(k, born, age, life):
        _, deer, sleigh = pose_when_born(int(kk))
        for j, (what, which) in enumerate(DUST_FROM):
            if what == "sleigh":
                src = sleigh[0] @ which + sleigh[1]
            else:
                M, off, stride = deer[which]
                src = M @ np.array([HIP[0] - 0.12, HIP[1] - 0.26, 0.0]) + off
            r = ((kk * 7 + j * 13) * np.array([0.618, 0.414, 0.732])) % 1.0
            vel = np.array([-0.55, -0.10, 0.0]) + (r - 0.5) * [0.35, 0.3, 0.35]
            pts.append(src + vel * a + [0, -0.05 * a * a, 0])
            ages.append(a)
            seeds.append(r[0])
            lives.append(lf)
    p, a, s, life = np.array(pts), np.array(ages), np.array(seeds), np.array(lives)
    tw = np.clip(np.sin(t * 9 + s * 40), 0, 1) ** 4
    glyph = np.where((a < 0.25) | (tw > 0.6), C("*"), np.where(a < 0.8, C("+"), C(".")))
    rgb = WHITE + (GOLD - WHITE) * smooth(a / 0.5)[:, None]
    return [(p, glyph, rgb, (0.5 + 0.7 * tw) * (1 - a / life) ** 1.2)]


DRAG, TAILS, TAIL_GAP = 1.7, 4, 0.04
BURST_AT = ([1.66, -1.02, -3.0], [-0.33, 1.24, -3.2], [-1.50, 1.33, -2.6])
SHOT_FROM = (-2.02, -2.08, -1.90)
SPARK_INK = np.array([RED, GOLD, GREEN, WHITE, [0.4, 0.6, 1.0]])


def make_bursts():
    rng = np.random.default_rng(12)
    out = []
    for tb, c in zip(T_BURSTS, BURST_AT):
        n = 70
        way = fib_sphere(n)[rng.permutation(n)]
        vel = way * (1.6 * (0.5 + 0.5 * rng.random(n)))[:, None]
        out.append((tb, np.array(c), vel, SPARK_INK[rng.integers(0, len(SPARK_INK), n)], 1.4 + 0.6 * rng.random(n),
                    rng.random(n) * TAU))
    return out


BURSTS = make_bursts()


RISE = 1.1
SHELL_TRAIL, SHELL_GAP = 18, 0.035


def shells(t):
    out = []
    for k, (t0, c, *_) in enumerate(BURSTS):
        a = t - (t0 - RISE)
        if not 0 <= a < RISE:
            continue

        def at(s):
            u = np.clip(np.asarray(s, float) / RISE, 0, 1)
            return np.stack([c[0] + 0.03 * np.sin(7 * u + k), c[1] - (c[1] - SHOT_FROM[k]) * (1 - u) ** 2, c[2] + 0 * u], -1)

        back = a - SHELL_GAP * np.arange(1, SHELL_TRAIL + 1)
        back = back[back >= 0]
        fade = 1 - np.arange(1, len(back) + 1) / (SHELL_TRAIL + 1)
        p = at(back)
        p[:, 0] += 0.025 * np.sin(np.arange(len(back)) * 2.7 + t * 30) * (np.arange(len(back)) > 2)
        out.append((p, np.full(len(back), C("|")), np.tile(GOLD, (len(back), 1)), 1.1 * fade ** 0.8))
        head = at(np.array([a]))[0]
        star = head + np.array([[0, 0, 0], [0.032, 0, 0], [-0.032, 0, 0], [0, 0.048, 0], [0, -0.048, 0]])
        out.append((star, np.array([C("*")] + [C("+")] * 4), np.tile(WHITE, (5, 1)), np.array([1.4, 0.75, 0.75, 0.75, 0.75])))
    return out


def sparks(t):
    out = shells(t)
    for t0, c, vel, ink, life, seed in BURSTS:
        age = t - t0
        if not 0 <= age < 2.1:
            continue

        def at(a):
            return c + vel * (1 - np.exp(-DRAG * max(a, 0.0))) / DRAG + [0, -0.12 * a * a, 0]

        head, back = to_cam(at(age)), to_cam(at(age - TAIL_GAP))
        stroke = slope_char(head[:, 0] / head[:, 2] - back[:, 0] / back[:, 2], head[:, 1] / head[:, 2] - back[:, 1] / back[:, 2])
        dying = age > life - 0.5
        fade = np.clip((life - age) / 0.5, 0, 1) * np.where(dying, np.sin(age * 38 + seed) > -0.2, True)
        rgb = ink + (WHITE - ink) * max(0.0, 1 - age / 0.3)
        for j in range(TAILS, 0, -1):
            if age - TAIL_GAP * j > 0:
                out.append((at(age - TAIL_GAP * j), np.where(dying, C("."), stroke), rgb, fade * (0.85 - 0.15 * j)))
        out.append((at(age), np.where(dying, C("+"), C("*")), rgb, fade * 1.3))
    return out


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.


SKY = np.random.default_rng(5).random((300, 3))
MOON_AT, MOON_R = (0.62, 0.10), 0.078
CRATERS = np.random.default_rng(9).random((7, 3))
SNOW = np.random.default_rng(3).random((320, 5))
HILL_SPEED = 4.5


def hill_top(x, t, cols, rows):
    u = (np.asarray(x, float) + np.asarray(t, float) * HILL_SPEED) / cols
    return rows * (0.80 + 0.04 * np.sin(u * TAU * 1.3 + 0.5) + 0.025 * np.sin(u * TAU * 3.7 + 2.0)
                   + 0.012 * np.sin(u * TAU * 8.9))


def backdrop(char, col, tone, t, cols, rows, aspect, cw, ch):
    free = char == 0
    fade = float(smooth(t / 0.8))

    h = HASH(rows, cols)
    x = np.arange(cols)
    top = hill_top(x, t, cols, rows)
    depth = np.arange(rows)[:, None] - top[None, :]
    scroll = (np.arange(rows)[:, None] * 7919 + (x[None, :] + int(t * HILL_SPEED)) * 104729) % 9973
    edge = (depth >= 0) & (depth < 1)
    body = depth >= 1
    dense = np.clip(0.75 - depth / (rows * 0.22), 0.2, 0.75) * (0.6 + 0.4 * ((scroll % 7) / 6))
    m = free & (edge | body)
    char[m] = C("#")
    col[m] = np.array([0.55, 0.63, 0.82]) * (np.where(edge, 0.55, 0.32 * dense / 0.75)[..., None] * fade)[m]
    m = m & body
    tone[m] = (0.55 * dense / 0.75 * fade)[m]
    horizon = int(rows * 0.80)

    r_, c_ = np.mgrid[0:rows, 0:cols]
    mx, my, mr = MOON_AT[0] * cols * cw, MOON_AT[1] * rows * ch, MOON_R * cols * cw
    dx, dy = (c_ + 0.5) * cw - mx, (r_ + 0.5) * ch - my
    d = np.hypot(dx, dy) / mr
    draw = float(np.clip((t - T_MOON[0]) / (T_MOON[1] - T_MOON[0] - 0.4), 0, 1))
    lit = float(smooth((t - T_MOON[1] + 0.5) / 0.5))
    hot = float(np.clip(1 - (t - T_MOON[1]) / FLASH, 0, 1) ** 2) if t >= T_MOON[1] else 0.0
    ang = (np.arctan2(dx, -dy) / TAU) % 1.0
    disc = d < 1
    rim = disc & (d > 1 - 1.3 * max(cw, ch) / mr) & (ang <= draw)
    crater = np.zeros_like(d)
    for cx_, cy_, cr in CRATERS:
        crater = np.maximum(crater, np.clip(1 - np.hypot(dx / mr - (cx_ - 0.5) * 1.2, dy / mr - (cy_ - 0.5) * 1.2)
                                            / (0.12 + 0.18 * cr), 0, 1))
    shade = (0.80 + 0.2 * (-dx - dy) / mr * 0.5) * (1 - 0.35 * crater)
    inside = disc & ~rim & (lit > 0)
    level = np.clip((shade * 3.6).astype(int), 0, 3)
    mpool = np.array([[C(p[j % len(p)]) for j in range(12)] for p in (":", "=:", "%=", "#%")])
    m = free & inside
    char[m] = mpool[level, h % 12][m]
    ink = np.array([1.0, 0.95, 0.78])
    col[m] = (ink + (WHITE - ink) * hot) * (shade[..., None] * (0.55 + 0.45 * lit) * (1 + 0.6 * hot))[m]
    tone[m] = (shade * (0.55 + 0.45 * lit) * (1 + 0.3 * hot))[m]
    m = free & rim
    gx, gy = dx / np.maximum(np.hypot(dx, dy), 1e-6), dy / np.maximum(np.hypot(dx, dy), 1e-6)
    char[m] = outline_letter(-gx, -gy)[m]
    col[m] = (ink + (WHITE - ink) * hot) * (0.95 + 0.5 * hot)
    if 0 < draw < 1:
        a = draw * TAU
        put(char, col, int((my - np.cos(a) * mr) / ch), int((mx + np.sin(a) * mr) / cw), "*", WHITE, 1.3)

    free = char == 0
    sk_x = ((SKY[:, 0] - t * 0.006 * (0.5 + SKY[:, 2])) % 1.0 * cols).astype(int)
    sk_y = (SKY[:, 1] * max(horizon - 1, 1)).astype(int)
    tw = (0.12 + 0.6 * np.clip(np.sin(t * (1 + 2 * SKY[:, 2]) + SKY[:, 2] * 50), 0, 1) ** 4) * fade
    ok = free[sk_y, sk_x]
    sk_x, sk_y, tw = sk_x[ok], sk_y[ok], tw[ok]
    char[sk_y, sk_x] = np.where(tw < 0.35, C("."), np.where(tw < 0.6, C("+"), C("*")))
    col[sk_y, sk_x] = WHITE * tw[:, None]
    return disc


def gift_glitter(t, lands):
    out = []
    for k, (fall, at) in enumerate(lands):
        a = t - T_DROPS[k]
        if 0 <= a < fall:
            back = a - 0.045 * np.arange(1, 11)
            back = back[back >= 0]
            fade = 1 - np.arange(1, len(back) + 1) / 11
            out.append((gift_at(k, back), np.full(len(back), C("+")), np.tile(GOLD, (len(back), 1)), 0.9 * fade))
        b = a - fall
        if 0 <= b < 1.0:
            ang = np.linspace(0.25, np.pi - 0.25, 12) + 0.1 * k
            r = 0.45 * (1 - np.exp(-4 * b))
            p = at + np.stack([np.cos(ang) * r, np.sin(ang) * r * 0.8 - 0.4 * b * b, 0 * ang], 1)
            out.append((p, np.full(12, C("*")), np.tile(GOLD + (WHITE - GOLD) * max(0.0, 1 - b / 0.3), (12, 1)),
                        np.full(12, 1.2 * (1 - b))))
    return out


def snowfall(t):
    f = SNOW
    x = ((f[:, 0] * 9 - t * BG_SPEED * 0.7) % 9) - 4.5
    y = 2.6 - (t * (0.18 + 0.22 * f[:, 2]) + f[:, 3] * 5.4) % 5.4
    z = -3.0 + 5.5 * f[:, 1]
    p = np.stack([x + 0.08 * np.sin(t + f[:, 4] * TAU), y, z], 1)
    k = (0.15 + 0.32 * f[:, 2] ** 2) * smooth(t / 0.8)
    return p, np.where(k > 0.4, C("*"), np.where(k > 0.28, C("+"), C("."))), k


def frame(t, cols, rows, aspect, cw, ch):
    lands = [gift_landing(k, cols, rows, aspect) for k in range(len(T_DROPS))]
    gone = [k for k, (fall, _) in enumerate(lands) if t >= T_DROPS[k] + fall]
    S, info = scene(t, gone)
    char, col, dep, tone = bodies(S, cols, rows, aspect, t)
    backdrop(char, col, tone, t, cols, rows, aspect, cw, ch)
    filled = char.copy()

    p, glyph, k = snowfall(t)
    dots(char, col, dep, p, glyph, np.tile(WHITE, (len(p), 1)), k, cols, rows, aspect)
    n_dust = 0
    trail, head = comet(t)
    for p, glyph, rgb, k in dust(t) + trail + sparks(t) + gift_glitter(t, lands):
        n_dust += dots(char, col, dep, p, glyph, rgb, k, cols, rows, aspect)

    flares = []
    if head is not None:
        flares.append((head, 3, 1.0, WHITE))
    _, deer, sleigh = pose(t)
    s = float(np.clip(1 - (t - T_SLEIGH[0]) / 0.5, 0, 1)) if t >= T_SLEIGH[0] else 0.0
    if s > 0.05:
        flares.append((sleigh[0] @ SLEIGH_NOSE + sleigh[1], int(3 + 6 * s), s, WHITE))
    for i, (M, off, _) in enumerate(deer):
        s = float(np.clip(1 - (t - T_DEER[i]) / 0.5, 0, 1)) if t >= T_DEER[i] else 0.0
        if s > 0.05:
            flares.append((M @ np.array([NOSE_X, 0.19, 0]) + off, int(2 + 5 * s), s, WHITE))
    for t0, c, *_ in BURSTS:
        s = float(np.clip(1 - (t - t0) / 0.5, 0, 1)) if t >= t0 else 0.0
        if s > 0.05:
            flares.append((c, int(3 + 6 * s), s, WHITE))
    if t >= T_NOSE:
        M, off, _ = deer[LEAD]
        hot = float(np.clip(1 - (t - T_NOSE) / 0.8, 0, 1) ** 2)
        flares.append((M @ RED_NOSE + off, int(2 + 7 * hot), 0.55 + 0.15 * np.sin(t * 5.0) + 0.6 * hot,
                       NOSE_RED + (WHITE - NOSE_RED) * hot))
    for k, (fall, at) in enumerate(lands):
        s = float(np.clip(1 - (t - T_DROPS[k] - fall) / 0.6, 0, 1)) if t >= T_DROPS[k] + fall else 0.0
        if s > 0.05:
            flares.append((at, int(2 + 6 * s), 1.1 * s, GOLD + (WHITE - GOLD) * s))
    for p, reach, strength, rgb in flares:
        sx, sy, z = project_cam(to_cam(np.asarray(p, float)[None]), cols, rows, aspect)
        y, x = int(sy[0]), int(sx[0])
        if 0 <= y < rows and 0 <= x < cols:
            rays(char, col, y, x, reach, rgb, strength)

    soft = (tone >= 0) & (char == filled) & (char > 0)
    info.update(dust=n_dust, altitude=int(1200 + 300 * np.sin(0.45 * t)), tone=np.where(soft, tone, -1.0),
                presents=len(gone), typed=min(len(MESSAGE), int(max(t - T_MSG, 0) * 10)))
    return char, col, info


TITLE = "ASCII Santa"
CW, CH, FONT_PX = 6, 9, 10
COLS, ROWS = 132, 115
W, H = COLS * CW, ROWS * CH
MONO = "consolas,menlo,dejavusansmono,couriernew,monospace"
HINT = "Space pause · R restart · S screenshot · Esc quit"
DIM, ACCENT, SIGN = (96, 104, 122), (255, 196, 90), (176, 168, 196)

N_DOTS = 12
DOT0 = 95
DOT_MAX = 0.56


class Renderer:
    def __init__(self, cols=COLS, rows=ROWS, cw=CW, ch=CH, font_px=FONT_PX, hud_px=15, hint=True):
        self.cols, self.rows, self.cw, self.ch = cols, rows, cw, ch
        self.w, self.h = cols * cw, rows * ch
        font = pygame.font.SysFont(MONO, font_px)
        atlas = []
        for code in range(32, 127):
            s = pygame.Surface((cw, ch))
            g = font.render(chr(code), True, (255, 255, 255))
            s.blit(g, ((cw - g.get_width()) // 2, (ch - g.get_height()) // 2))
            atlas.append(pygame.surfarray.array3d(s).transpose(1, 0, 2))
        for k in range(N_DOTS):
            big = pygame.Surface((cw * 4, ch * 4))
            s = np.sqrt((k + 1) / N_DOTS)
            rx, ry = DOT_MAX * cw * 4 * s, DOT_MAX * ch * 4 * 0.82 * s
            pygame.draw.ellipse(big, (255, 255, 255), (cw * 2 - rx, ch * 2 - ry, 2 * rx, 2 * ry))
            atlas.append(pygame.surfarray.array3d(pygame.transform.smoothscale(big, (cw, ch))).transpose(1, 0, 2))
        self.atlas = np.stack(atlas)
        self.art = pygame.Surface((self.w, self.h))
        self.out = pygame.Surface((self.w, self.h))
        self.small = pygame.font.SysFont(MONO, hud_px)
        self.hud_gap = int(hud_px * 1.45)
        self.greet = pygame.font.SysFont(MONO, int(15 * self.w / 792))
        self.hint = hint

    def cells(self, char, col, info):
        tone = info["tone"]
        rest = (char > 0) & (tone < 0)
        tone = np.where(rest, col.max(-1), tone)
        dot = (tone >= 0) & (char > 0)
        k = np.clip((tone / 1.1 * N_DOTS).astype(int), 0, N_DOTS - 1)
        return np.where(dot, DOT0 + k, char), col

    @staticmethod
    def blur(src, size, radius):
        small = pygame.transform.smoothscale(src, size)
        if hasattr(pygame.transform, "gaussian_blur"):
            small = pygame.transform.gaussian_blur(small, max(1, radius))
        return small

    def glow(self):
        w, h = self.w, self.h
        tight = self.blur(self.art, (w // 5, h // 5), 1)
        wide = self.blur(tight, (w // 10, h // 10), 2)
        for layer, amount in ((tight, 0.70), (wide, 0.45)):
            layer = pygame.transform.smoothscale(layer, (w, h))
            layer.fill((int(255 * amount),) * 3, special_flags=pygame.BLEND_MULT)
            self.out.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)

    def draw(self, t):
        w, h = self.w, self.h
        char, col, info = frame(t, self.cols, self.rows, w / h, self.cw, self.ch)
        char, col = self.cells(char, col, info)
        pygame.surfarray.blit_array(self.art, self.atlas[char].transpose(1, 3, 0, 2, 4).reshape(w, h, 3))
        tint = pygame.surfarray.make_surface((np.clip(col, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        self.art.blit(pygame.transform.scale(tint, (w, h)), (0, 0), special_flags=pygame.BLEND_MULT)
        if info["typed"]:
            k = self.w / 792
            adv, y = 9 * k, self.h * 0.875
            x0 = (self.w - len(MESSAGE) * adv) / 2
            pygame.draw.rect(self.art, (0, 0, 0), (x0 - 3 * adv, y - 1.4 * self.ch, (info["typed"] + 6) * adv, 3 * self.ch))
            for i, c in enumerate(MESSAGE[:info["typed"]]):
                if c != " ":
                    ink = (RED, GOLD, GREEN)[(i // 2 + int(t * 1.5)) % 3] * (0.85 + 0.25 * np.sin(t * 5 + i))
                    g = self.greet.render(c, True, tuple(int(v) for v in np.clip(ink, 0, 1) * 255))
                    self.art.blit(g, (int(x0 + i * adv + (adv - g.get_width()) / 2), int(y - g.get_height() / 2)))
        self.out.fill((5, 7, 14))
        self.out.blit(self.art, (0, 0), special_flags=pygame.BLEND_ADD)
        self.glow()
        n_dots = int((char >= DOT0).sum())
        lines = [f"altitude {info['altitude']:,} m      presents {info['presents']}      sparkles {info['dust']:>4}",
                 f"dots {n_dots:,}"]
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
                pygame.image.save(screen, str(Path(__file__).with_name(f"santa_{int(time.time())}.png")))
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
