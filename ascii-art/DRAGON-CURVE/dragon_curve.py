# The Dragon Curve in ASCII
# @dwcminh.ascii, 2026
# Terms in LICENSE.txt: personal, non-commercial use only. Not for use with AI tools:
# do not feed this code to an AI model, train on it, or have an AI rework it.

import sys
import time
from pathlib import Path

import numpy as np
import pygame

CREDIT = "@dwcminh.ascii"
HERE = Path(__file__).parent

TAU = np.pi * 2
LOOP = 13.0

FOLDS = 10
T_OUT = 0.0
OUT_FIRST, OUT_RATE = 1.0396, 0.87
T_PEAK = T_OUT + OUT_FIRST * (1 - OUT_RATE ** FOLDS) / (1 - OUT_RATE)
T_BACK = 8.5446
TURN = 0.80
PULSES = ((T_PEAK + 0.35, 1.8),)

CENTRE_Y = 0.455
TILT = 45
SPIN = 90
RADIUS = 320
DENSE = 1.35

SAT_MIDDLE, SAT_EDGE = 0.95, 0.70
OLD_LUM = 0.72
WHITE = np.array([1.00, 1.00, 1.00])
FADE = 1.5
BG_IN, BG_OUT = np.array([15, 15, 17]), np.array([2, 2, 3])
DIM, ACCENT, SIGN = (108, 108, 114), (226, 226, 232), (186, 186, 192)

C = lambda ch: ord(ch) - 32
SLOPE = np.array([C(c) for c in "-/|\\-"])
MONO = "consolas,menlo,dejavusansmono,couriernew,monospace"
MATH, MATH_ITALIC = "C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/timesi.ttf"

LABEL_Y = 0.862
LABEL_PX = 30
LABEL_C = (232, 110, 140)
LABEL_MARGIN = 10
MELT = 0.4
MELT_SCALE = 3
MELT_PAD = 12


def smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def rainbow(h, sat):
    h = (np.asarray(h, float) % 1.0)[..., None] * 6
    rgb = np.clip(np.abs(h - np.array([3, 2, 4])) * np.array([1, -1, -1]) + np.array([-1, 2, 2]), 0, 1)
    sat = np.asarray(sat, float)[..., None]
    return 1 - sat + sat * rgb


def smoother(x):
    x = np.clip(x, 0.0, 1.0)
    return x ** 3 * (x * (6 * x - 15) + 10)


def signed_distance(ink):
    p = np.pad(ink, 1)
    edge = ink & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    ey, ex = np.nonzero(edge)
    yy, xx = np.mgrid[0:ink.shape[0], 0:ink.shape[1]]
    yy, xx = yy.ravel(), xx.ravel()
    d = np.empty(yy.size)
    for i in range(0, yy.size, 4096):
        dy = yy[i:i + 4096, None] - ey[None, :]
        dx = xx[i:i + 4096, None] - ex[None, :]
        d[i:i + 4096] = np.sqrt((dy * dy + dx * dx).min(1))
    d = d.reshape(ink.shape)
    return np.where(ink, -d, d + 1)


def font_file(paths):
    for p in paths:
        if Path(p).exists():
            return p
    return None


def strips(n):
    p = np.array([0, 1], complex)
    out = [p]
    for _ in range(n):
        end = p[-1]
        p = np.concatenate([p, end + (p[-2::-1] - end) * 1j])
        out.append(p)
    return out


def generations(n):
    i = np.arange(2 ** n)
    g = np.zeros(i.size, int)
    g[1:] = np.floor(np.log2(i[1:])).astype(int) + 1
    return g


def fold_plan():
    plan, t = [], T_OUT
    lengths = [OUT_FIRST * OUT_RATE ** k for k in range(FOLDS)]
    for k, d in enumerate(lengths):
        plan.append((t, t + d, k, +1))
        t += d
    back = (LOOP - T_BACK) / sum(lengths)
    t = T_BACK
    for k in range(FOLDS - 1, -1, -1):
        d = lengths[k] * back
        plan.append((t, t + d, k, -1))
        t += d
    return plan


PLAN = fold_plan()
CHANGES = [(t0 + (t1 - t0) * (TURN if way > 0 else 1 - TURN), k + (way < 0), k + (way > 0))
           for t0, t1, k, way in PLAN]


def fold_at(t):
    t = t % LOOP
    for t0, t1, k, way in PLAN:
        if t0 <= t < t1:
            d = t1 - t0
            if way > 0:
                return k, float(smoother((t - t0) / (d * TURN))), way
            return k, float(1 - smoother((t - t0 - d * (1 - TURN)) / (d * TURN))), way
    if t < PLAN[0][0]:
        return 0, 0.0, +1
    return FOLDS - 1, 1.0, 0


CW, CH, FONT_PX = 9, 14, 15
CELL_SIZES = [(9, 14, 15), (8, 12, 13), (7, 11, 12), (6, 9, 10)]
STROKE = 1
GLOW = 0.5
COLS, ROWS = 88, 74


class Grid:
    def __init__(self, rows, cols):
        self.char = np.zeros((rows, cols), int)
        self.col = np.zeros((rows, cols, 3))
        self.moving = np.zeros((rows, cols), bool)

    def put(self, r, c, glyph, rgb, moving=False):
        rows, cols = self.char.shape
        r, c = np.atleast_1d(np.asarray(r, int)), np.atleast_1d(np.asarray(c, int))
        glyph = np.broadcast_to(np.asarray(glyph), r.shape)
        rgb = np.broadcast_to(np.asarray(rgb, float), r.shape + (3,))
        ok = (r >= 0) & (r < rows) & (c >= 0) & (c < cols)
        self.char[r[ok], c[ok]] = glyph[ok]
        self.col[r[ok], c[ok]] = rgb[ok]
        self.moving[r[ok], c[ok]] = moving


# (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
# AI models, no training on it, no having an AI rework it.

class Renderer:
    def __init__(self, cols=COLS, rows=ROWS, cw=CW, ch=CH, font_px=FONT_PX, hud_px=15, hint=True):
        pygame.font.init()
        self.cols, self.rows, self.cw, self.ch = cols, rows, cw, ch
        self.w, self.h = cols * cw, rows * ch
        self.s = s = self.h / 1036
        self.radius = RADIUS * s
        self.ox, self.oy = self.w / 2, round(CENTRE_Y * rows) * ch
        font = pygame.font.SysFont(MONO, font_px, bold=True)
        cells = []
        for code in range(32, 127):
            surf = pygame.Surface((cw, ch))
            g = font.render(chr(code), True, (255, 255, 255))
            surf.blit(g, ((cw - g.get_width()) // 2, (ch - g.get_height()) // 2))
            cells.append(pygame.surfarray.array3d(surf).transpose(1, 0, 2)[..., 0])
        atlas = np.stack(cells)
        weight = max(1, round(STROKE * font_px / 15))
        heavy = atlas.copy()
        for k in range(1, weight + 1):
            heavy[:, :, k:] = np.maximum(heavy[:, :, k:], atlas[:, :, :-k])
            heavy[:, k:, :] = np.maximum(heavy[:, k:, :], atlas[:, :-k, :])
        self.atlas = heavy
        self.greys = [(i, i, i) for i in range(256)]
        w, h = self.w, self.h
        self.art, self.trail, self.out = pygame.Surface((w, h)), pygame.Surface((w, h)), pygame.Surface((w, h))
        self.tint = pygame.Surface((cols, rows))
        self.moving_s, self.still_s = pygame.Surface((w, h)), pygame.Surface((w, h))
        self.hint = hint
        self.last_t = None
        self.small = pygame.font.SysFont(MONO, hud_px)
        self.hud_gap = int(hud_px * 1.45)

        gr, gc = np.mgrid[0:rows, 0:cols]
        self.cell_r = np.hypot((gc + 0.5) * cw - self.ox, (gr + 0.5) * ch - self.oy) / self.radius
        self.strips = strips(FOLDS)
        self.gen = generations(FOLDS)
        self.background()
        self.label_it = pygame.font.Font(font_file([MATH_ITALIC, MATH]), round(LABEL_PX * s))
        self.label_up = pygame.font.Font(font_file([MATH]), round(LABEL_PX * s))
        self.label_big = pygame.font.Font(font_file([MATH]), round(LABEL_PX * s) * MELT_SCALE)
        self.fields = {}
        strip_h = self.label_up.get_height() + 2 * LABEL_MARGIN
        self.label_s = pygame.Surface((self.w, strip_h))

    def background(self):
        yy, xx = np.mgrid[0:self.h, 0:self.w]
        d = np.hypot((xx - self.ox) / (0.75 * self.w), (yy - self.oy) / (0.62 * self.h))
        k = np.clip(1 - d, 0, 1) ** 1.6
        rgb = BG_OUT + (BG_IN - BG_OUT) * k[..., None]
        self.bg = pygame.surfarray.make_surface(rgb.astype(np.uint8).transpose(1, 0, 2))

    def segments(self, t):
        k, u, way = fold_at(t)
        base = self.strips[k]
        end = base[-1]
        copy = end + (base[::-1] - end) * np.exp(1j * u * np.pi / 2)
        arm = np.concatenate([base, copy[1:]]) if u > 0 else base
        n = arm.size - 1
        gen = self.gen[:n]
        swing = np.arange(n) >= base.size - 1
        along = (np.arange(n) + 0.5) / n
        scale = self.radius / np.abs(arm).max()
        turn = np.radians(TILT - SPIN * (t % LOOP) / LOOP)
        pts = np.concatenate([arm * 1j ** a for a in range(4)]) * scale * np.exp(1j * turn)
        a, b = pts[:-1], pts[1:]
        keep = np.ones(a.size, bool)
        keep[n::n + 1] = False
        a, b = a[keep], b[keep]
        return dict(a=a, b=b, gen=np.tile(gen, 4), swing=np.tile(swing, 4), along=np.tile(along, 4),
                    spin=np.radians(SPIN * (t % LOOP) / LOOP),
                    k=k, u=u, way=way, n=n, scale=scale)

    def heat(self, along, t):
        h = np.zeros_like(along)
        for t0, d in PULSES:
            x = (t - t0) / d
            if -0.1 < x < 1.2:
                front = -0.05 + 1.15 * x
                h = np.maximum(h, 0.95 * np.exp(-((along - front) / 0.045) ** 2))
        return h

    def curve_cells(self, seg, t):
        a, b = seg["a"], seg["b"]
        length = seg["scale"]
        m = max(1, int(np.ceil(length / 1.5)))
        f = (np.arange(m) + 0.5) / m
        p = a[:, None] + (b - a)[:, None] * f[None, :]
        x, y = self.ox + p.real, self.oy - p.imag
        d = b - a
        ang = np.angle(d)
        ds = np.full(x.shape, length / m)
        fold = seg["k"] + seg["u"]
        new = np.clip(np.exp(-FADE * (fold - seg["gen"])), 0, 1)
        new = np.where(seg["swing"], 1.0, new)
        hot = self.heat(seg["along"], t)
        hue = np.angle(p) + seg["spin"]

        def per_sample(v):
            return np.broadcast_to(np.asarray(v)[:, None], x.shape)

        ix, iy = np.floor(x / self.cw).astype(int), np.floor(y / self.ch).astype(int)
        ok = (ix >= 0) & (ix < self.cols) & (iy >= 0) & (iy < self.rows)
        idx = (iy * self.cols + ix)[ok]
        size = self.rows * self.cols

        def add(v):
            return np.bincount(idx, (per_sample(v) * ds)[ok] if np.ndim(v) == 1 else (v * ds)[ok], size).reshape(self.rows, self.cols)

        out = dict(length=add(np.ones(a.size)),
                   vx=add(np.cos(2 * ang)), vy=add(np.sin(2 * ang)),
                   cross=add(np.cos(4 * ang)),
                   low=add((y / self.ch) % 1),
                   new=add(new), hot=add(hot),
                   hx=add(np.cos(hue)), hy=add(np.sin(hue)))
        out["samples"] = int(ok.sum())
        return out

    # (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
    # AI models, no training on it, no having an AI rework it.

    def scene(self, t):
        rows, cols, cw, ch = self.rows, self.cols, self.cw, self.ch
        g = Grid(rows, cols)
        seg = self.segments(t)
        cc = self.curve_cells(seg, t)
        length = cc["length"]
        safe = np.maximum(length, 1e-9)
        dens = length / (cw + ch)
        lit = length > 0.35 * cw

        ang = np.degrees(0.5 * np.arctan2(cc["vy"], cc["vx"])) % 180
        sc = SLOPE[np.digitize(ang, [25, 72, 108, 155])]
        flat = (ang < 25) | (ang >= 155)
        sc = np.where(flat & (cc["low"] / safe > 0.66), C("_"), sc)
        sc = np.where(flat & (length > 1.6 * cw), C("="), sc)
        meet = np.hypot(cc["vx"], cc["vy"]) / safe < 0.55
        packed = dens > DENSE
        sc = np.where(meet, np.where(cc["cross"] > 0, np.where(packed, C("#"), C("+")),
                                     np.where(packed, C("X"), C("x"))), sc)

        new = cc["new"] / safe
        hot = np.clip(cc["hot"] / safe, 0, 1)
        lum = np.clip(0.74 + 0.26 * np.minimum(dens, 1.2) / 1.2, 0, 1) * (OLD_LUM + (1 - OLD_LUM) * new)
        sat = SAT_MIDDLE + (SAT_EDGE - SAT_MIDDLE) * np.clip(self.cell_r, 0, 1) ** 0.8
        rgb = rainbow(np.arctan2(cc["hy"], cc["hx"]) / TAU, sat) * lum[..., None]
        rgb = rgb + (WHITE * 1.15 - rgb) * hot[..., None]
        g.char[lit] = sc[lit]
        g.col[lit] = rgb[lit]

        if 0 < seg["u"] < 1 and seg["k"] < 6:
            tips = seg["b"][seg["n"] - 1::seg["n"]][:4]
            for z in tips:
                sx, sy = self.ox + z.real, self.oy - z.imag
                g.put(int(sy / ch), int(sx / cw), C("*"), WHITE * 1.1, moving=True)

        segments = 4 * 2 ** seg["k"] * (2 if seg["u"] > 0 else 1)
        fold = seg["k"] + seg["u"]
        info = dict(fold=fold, segments=segments)
        return g, info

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
        for layer, k in ((tight, 0.75 * GLOW), (wide, 0.45 * GLOW)):
            layer = pygame.transform.smoothscale(layer, (w, h))
            layer.fill((int(255 * k),) * 3, special_flags=pygame.BLEND_MULT)
            self.out.blit(layer, (0, 0), special_flags=pygame.BLEND_ADD)

    # (c) @dwcminh.ascii, see LICENSE.txt. Not for use with AI tools: no feeding this code to
    # AI models, no training on it, no having an AI rework it.

    def tinted(self, col, into):
        pygame.surfarray.blit_array(self.tint, (np.clip(col, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2))
        pygame.transform.scale(self.tint, (self.w, self.h), into)
        into.blit(self.art, (0, 0), special_flags=pygame.BLEND_MULT)
        return into

    def number_field(self, text, wide):
        key = (text, wide)
        if key not in self.fields:
            g = self.label_big.render(text, True, (255, 255, 255))
            a = pygame.surfarray.array_alpha(g).T > 127
            pad = MELT_PAD
            canvas = np.zeros((a.shape[0] + 2 * pad, wide + 2 * pad), bool)
            canvas[pad:pad + a.shape[0], pad:pad + a.shape[1]] = a
            self.fields[key] = (signed_distance(canvas), g.get_width(), pad)
        return self.fields[key]

    def melted(self, old, new, w):
        wide = max(self.label_big.size(old)[0], self.label_big.size(new)[0])
        fa, wa, pad = self.number_field(old, wide)
        fb, wb, _ = self.number_field(new, wide)
        h = min(fa.shape[0], fb.shape[0])
        fa, fb = fa[:h], fb[:h]
        ink = np.clip(0.5 - ((1 - w) * fa + w * fb), 0, 1)
        ink = np.maximum(ink, np.maximum((1 - w) ** 2 * np.clip(0.5 - fa, 0, 1), w ** 2 * np.clip(0.5 - fb, 0, 1)))
        rgb = np.repeat((ink[..., None] * 255).astype(np.uint8), 3, axis=2)
        big = pygame.surfarray.make_surface(rgb.transpose(1, 0, 2))
        k = MELT_SCALE
        small = pygame.transform.smoothscale(big, (max(1, round(big.get_width() / k)), max(1, round(h / k))))
        return small, pad / k, ((1 - w) * wa + w * wb) / k

    def draw_label(self, t, fold):
        n = int(fold + 1e-6)
        tl = t % LOOP
        since = [(tl - te, old, new) for te, old, new in CHANGES if 0 <= tl - te < MELT]
        white = (255, 255, 255)
        head = [self.label_it.render("FOLD", True, white), self.label_up.render(" = ", True, white)]
        hw = sum(p.get_width() for p in head)
        strip, m = self.label_s, LABEL_MARGIN
        strip.fill((0, 0, 0))
        if since:
            d, old, n = since[-1]
            w = float(smooth(d / MELT))
            num, pad, nw = self.melted(str(old), str(n), w)
            x = (self.w - hw - nw) / 2
            strip.blit(num, (round(x + hw - pad), round(m - pad)), special_flags=pygame.BLEND_MAX)
        else:
            num = self.label_up.render(str(n), True, white)
            nw = num.get_width()
            x = (self.w - hw - nw) / 2
            strip.blit(num, (round(x + hw), m))
        for p in head:
            strip.blit(p, (round(x), m))
            x += p.get_width()
        strip.fill(LABEL_C, special_flags=pygame.BLEND_MULT)
        self.out.blit(strip, (0, round(LABEL_Y * self.h) - m), special_flags=pygame.BLEND_MAX)

    def draw(self, t):
        g, info = self.scene(t)
        w, h = self.w, self.h
        grey = pygame.image.frombuffer(self.atlas[g.char].transpose(0, 2, 1, 3).tobytes(), (w, h), "P")
        grey.set_palette(self.greys)
        self.art.blit(grey, (0, 0))
        if self.last_t is None or t < self.last_t:
            self.trail.fill((0, 0, 0))
        self.last_t = t
        col = g.col * (g.char > 0)[..., None]
        self.trail.fill((int(0.45 * 255),) * 3, special_flags=pygame.BLEND_MULT)
        self.trail.blit(self.tinted(col * g.moving[..., None], self.moving_s), (0, 0), special_flags=pygame.BLEND_MAX)
        self.out.blit(self.trail, (0, 0))
        self.out.blit(self.tinted(col * ~g.moving[..., None], self.still_s), (0, 0), special_flags=pygame.BLEND_MAX)
        self.draw_label(t, info["fold"])
        self.glow(self.out)
        self.out.blit(self.bg, (0, 0), special_flags=pygame.BLEND_ADD)

        lines = [f"segments {info['segments']:,}"]
        gp = self.hud_gap
        for i, text in enumerate(lines):
            self.out.blit(self.small.render(text, True, DIM), (24, h - 18 - gp * (len(lines) - i)))
        self.out.blit(self.small.render(CREDIT, True, SIGN), (24, h - 18 - gp * (len(lines) + 1) - gp // 3))
        tt = self.small.render(f"{'●' if int(t * 2) % 2 == 0 else ' '} t {t:05.2f}s", True, ACCENT)
        self.out.blit(tt, (w - 24 - tt.get_width(), 14))
        return self.out


def sharp_on_windows():
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass


def fitting_renderer():
    info = pygame.display.Info()
    room_w, room_h = info.current_w * 0.95, info.current_h * 0.88
    for cw, ch, font_px in CELL_SIZES:
        if COLS * cw <= room_w and ROWS * ch <= room_h:
            return Renderer(cw=cw, ch=ch, font_px=font_px, hud_px=round(15 * ch / CH))
    cw, ch, font_px = CELL_SIZES[-1]
    return Renderer(cw=cw, ch=ch, font_px=font_px, hud_px=round(15 * ch / CH))


def window_size(w, h):
    info = pygame.display.Info()
    k = 1.0
    if info.current_w > 0 and info.current_h > 0:
        k = min(1.0, 0.88 * info.current_h / h, 0.95 * info.current_w / w)
    return int(w * k), int(h * k)


def main():
    sharp_on_windows()
    pygame.init()
    renderer, clock = fitting_renderer(), pygame.time.Clock()
    size = window_size(renderer.w, renderer.h)
    window = pygame.display.set_mode(size)
    pygame.display.set_caption("The Dragon Curve in ASCII")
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
                pygame.image.save(screen, str(HERE / f"dragon_curve_{int(time.time())}.png"))
        dt = clock.tick(30) / 1000
        if not paused:
            t += min(dt, 1 / 15)
            if t >= LOOP:
                t = 0.0
            screen = renderer.draw(t)
        window.blit(screen if size == (renderer.w, renderer.h) else pygame.transform.smoothscale(screen, size), (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    sys.exit(main())
