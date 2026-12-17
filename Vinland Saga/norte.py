#!/usr/bin/env python3
"""Saga del norte en caracteres: tormenta, noche de auroras y una tierra nueva.

Uso:       python3 norte.py              (verlo en ventana)
           python3 norte.py --video      (guarda norte.mp4 vertical; requiere ffmpeg)
Requiere:  pygame y numpy
Teclas:    R reiniciar · ESPACIO pausa · M sonido · ESC salir
"""
import argparse
import math
import os
import subprocess
import tempfile
import wave

import numpy as np
import pygame

ANCHO, ALTO = 540, 960
CW, CH = 4, 6
COLS, FILAS = ANCHO // CW, ALTO // CH
PX, PY = np.meshgrid(np.arange(COLS, dtype=np.float32) * CW + CW / 2,
                     np.arange(FILAS, dtype=np.float32) * CH + CH / 2)
DUR = 34.0
HY = 540.0                      # horizonte
FH = int(HY // CH)              # primera fila de mar

GLIFOS = " .·:'`,;-_~=+*!|/\\()[]<>^vxzoOXY17#%&@$08"
IDX = {c: i for i, c in enumerate(GLIFOS)}


def rampa(s):
    return np.array([IDX[c] for c in s], np.uint8)


R_CIELO = rampa("..::-=+*")
R_NUBE = rampa(".:-~=+*#%")
R_ROCA = rampa(".:;/\\|#%&")
R_NIEVE = rampa(":;+*#%@")
R_PINO = rampa("^^A" if "A" in IDX else "^^*#%")
R_AGUA = rampa(".-~~==+*#")
R_ESPUMA = rampa(":*oO%@")
R_MADERA = rampa("-=+=#%#")
R_VELA = rampa(":;+=x%#@")
R_METAL = rampa("+*oO0@")


def col(r, g, b):
    return np.array((r, g, b), np.float32)


def suave(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def clave(t, puntos):
    """Interpola un número o un color entre momentos de la historia."""
    ts = [p[0] for p in puntos]
    vs = np.array([p[1] for p in puntos], np.float32)
    if vs.ndim == 1:
        return float(np.interp(t, ts, vs))
    return np.array([np.interp(t, ts, vs[:, i]) for i in range(vs.shape[1])], np.float32)


def _textura(n=256):
    r = np.random.default_rng(793)
    t = np.zeros((n, n), np.float32)
    amp = .5
    for frec in (4, 8, 16, 32, 64, 128):
        base = r.random((frec, frec)).astype(np.float32)
        x = np.arange(n) * frec / n
        i = x.astype(int)
        f = suave(x - i).astype(np.float32)
        filas = base[i % frec] + (base[(i + 1) % frec] - base[i % frec]) * f[:, None]
        t += amp * (filas[:, i % frec] + (filas[:, (i + 1) % frec] - filas[:, i % frec]) * f[None, :])
        amp *= .6
    return (t - t.min()) / (t.max() - t.min())


RUIDO = _textura()


def ruido(x, y):
    return RUIDO[np.asarray(y).astype(np.int32) & 255, np.asarray(x).astype(np.int32) & 255]


def poli(pts, X, Y):
    d = np.zeros(X.shape, bool)
    for (a, b), (c, e) in zip(pts, pts[-1:] + pts[:-1]):
        if b != e:
            d ^= ((b > Y) != (e > Y)) & (X < (c - a) * (Y - b) / (e - b) + a)
    return d


def linea(X, Y, a, b, g0, g1=None):
    """Trazo grueso de a hasta b; el grosor puede afinarse."""
    g1 = g0 if g1 is None else g1
    dx, dy = b[0] - a[0], b[1] - a[1]
    u = np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / (dx * dx + dy * dy + 1e-6), 0, 1)
    return np.hypot(X - a[0] - dx * u, Y - a[1] - dy * u) <= g0 + (g1 - g0) * u


class Lienzo:
    def __init__(self):
        self.c = np.zeros((FILAS, COLS, 3), np.float32)
        self.g = np.zeros((FILAS, COLS), np.uint8)

    def pintar(self, m, color, glifos, tono, zona=(slice(None), slice(None))):
        c, g = self.c[zona], self.g[zona]
        if not m.any():
            return
        c[m] = color[m] if getattr(color, "ndim", 1) == 3 else color
        v = tono[m] if isinstance(tono, np.ndarray) else np.full(int(m.sum()), tono)
        g[m] = glifos[(np.clip(v, 0, .999) * len(glifos)).astype(np.int32)]


# ───────────────────────────── el estado del mundo ─────────────────────────────
class Mundo:
    def __init__(self, t):
        self.t = t
        self.tormenta = clave(t, [(0, 1), (10, 1), (13.5, .06), (34, .08)])
        self.aurora = clave(t, [(11, 0), (14.5, 1), (20.5, 1), (23.5, 0)])
        self.estrellas = clave(t, [(9.5, 0), (13, 1), (21, 1), (24, 0)])
        self.fiordo = clave(t, [(9.5, 0), (15, 1)])
        self.verde = clave(t, [(20.5, 0), (24, 1)])
        self.alba = clave(t, [(21, 0), (25, 1)])
        self.cenit = clave(t, [(0, (7, 12, 22)), (10, (7, 12, 22)), (14, (2, 5, 24)), (21, (3, 7, 30)),
                               (25, (34, 40, 98)), (30, (52, 96, 170))])
        self.medio = clave(t, [(0, (30, 44, 60)), (10, (30, 44, 60)), (14, (6, 22, 54)), (21, (12, 28, 62)),
                               (25, (168, 82, 118)), (30, (178, 158, 178))])
        self.bajo = clave(t, [(0, (78, 98, 108)), (10, (78, 98, 108)), (14, (22, 70, 88)), (21, (44, 66, 100)),
                              (25, (255, 150, 74)), (30, (255, 208, 128))])
        self.rayos = [1.5, 3.9, 4.15, 6.6, 8.8]
        self.destello = 0.0
        self.rayo = None
        for i, r in enumerate(self.rayos):
            if 0 <= t - r < .45:
                d = math.exp(-(t - r) * 9) * (1 if (t - r) % .14 < .09 else .35)
                if d > self.destello:
                    self.destello, self.rayo = d, i
        # sol al amanecer, luna de noche
        self.sol = (270.0, clave(t, [(22, HY + 90), (27, HY - 82), (34, HY - 150)]))
        self.luna = (388.0, clave(t, [(10.5, 300), (16, 150), (22, 190), (25, 330)]))
        self.luna_v = clave(t, [(11, 0), (14, 1), (21, 1), (24, 0)])


# ───────────────────────────── cielo ───────────────────────────────────────────
def cielo(L, m):
    t = m.t
    px, py = PX[:FH], PY[:FH]
    a = (py / HY)[..., None]
    c = np.where(a < .55, m.cenit + (m.medio - m.cenit) * suave(a / .55),
                 m.medio + (m.bajo - m.medio) * suave((a - .55) / .45))
    tono = .05 + .3 * a[..., 0] + ruido(px * 1.7, py * 1.3) * .25

    if m.estrellas > 0:
        h = np.sin(px * 12.9898 + py * 78.233) * 43758.5453
        h -= np.floor(h)
        e = (h > .985) & (py < HY - 120)
        brillo = (.55 + .45 * np.sin(t * 3 + h * 900)) * m.estrellas
        c[e] += (brillo[e] * 190)[:, None] * col(.9, .95, 1.0)
        tono[e] = np.where(h[e] > .996, .95, .15)

    if m.aurora > 0:
        for k, (base, alto, color) in enumerate(((330, 230, col(30, 250, 140)), (250, 170, col(60, 190, 255)),
                                                 (390, 150, col(160, 80, 255)))):
            onda = base + np.sin(px * .012 + t * .45 + k * 2) * 52 + np.sin(px * .031 - t * .8 + k) * 20
            sube = (onda - py) / alto
            cortina = np.where(sube >= 0, np.exp(-sube * 2.6), np.exp(sube * 22))
            pliegue = .25 + .95 * ruido(px * .9 + t * (9 + 4 * k) + k * 70, py * .06 + k * 31) ** 2 \
                + .3 * np.sin(px * .11 + np.sin(px * .023 + t) * 4 + t * 2)
            f = np.clip(cortina * pliegue, 0, 1.2) * m.aurora * (.85 if k < 2 else .55)
            c += f[..., None] * color * .85
            tono += f * .45

    if m.luna_v > 0:
        lx, ly = m.luna
        d = np.hypot(px - lx, py - ly)
        c += (np.exp(-(d / 75) ** 2) * m.luna_v)[..., None] * col(56, 76, 96)
        disco = d < 34
        cara = col(214, 226, 236) * (.74 + .4 * ruido(px * 3.1, py * 3.1))[..., None]
        c[disco] = c[disco] * (1 - m.luna_v) + cara[disco] * m.luna_v
        tono[disco] = .9

    if m.alba > 0:
        sx, sy = m.sol
        dx, dy = px - sx, py - sy
        d = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx)
        haz = np.clip(np.sin(ang * 17 + t * .35) + np.sin(ang * 9 - t * .22), 0, 2) * np.exp(-d / 260) * m.alba
        c += haz[..., None] * col(84, 52, 14)
        c += (np.exp(-(d / 130) ** 2) * m.alba)[..., None] * col(120, 76, 20)
        tono += haz * .2
        disco = d < 52
        c[disco] = col(255, 236, 178)
        tono[disco] = .99

    # nubes en perspectiva: más apretadas cerca del horizonte
    prof = 1.0 / (np.maximum(HY - py, 6) / HY + .16)
    u = (px - 270) * prof * .34 + t * (9 + 34 * m.tormenta)
    v = prof * 46 + t * (3 + 10 * m.tormenta)
    n = ruido(u, v) * .68 + ruido(u * 2.7 + 90, v * 2.3) * .32
    cubre = .62 - .34 * m.tormenta
    masa = suave((n - cubre) * 3.6) * (1 - .45 * suave((py - HY + 90) / 90))
    luz_nube = suave((ruido(u + 5, v + 9) - .4) * 2.4)
    oscura = col(15, 21, 32) * m.tormenta + (m.medio * .62) * (1 - m.tormenta)
    clara = col(88, 104, 120) * m.tormenta + (m.bajo * 1.05) * (1 - m.tormenta)
    nube = oscura + (clara - oscura) * (luz_nube * (.35 + .65 * a[..., 0]))[..., None]
    nube += m.destello * (suave((n - .5) * 3) * 190)[..., None] * col(.8, .86, 1.0)
    opaca = (masa * (.95 if m.tormenta > .5 else .72))[..., None]
    c = c * (1 - opaca) + nube * opaca
    tono = np.where(masa > .3, .15 + n * .75, tono)
    c += m.destello * col(44, 52, 70)

    L.c[:FH] = c
    nub = masa > .3
    L.g[:FH] = np.where(nub, R_NUBE[(np.clip(tono, 0, .999) * len(R_NUBE)).astype(int)],
                        R_CIELO[(np.clip(tono, 0, .999) * len(R_CIELO)).astype(int)])

    if m.rayo is not None and m.destello > .25:
        relampago(L, m)


def relampago(L, m):
    r = np.random.default_rng(100 + m.rayo)
    x, y = float(r.uniform(70, 470)), 40.0
    X, Y = PX[:FH], PY[:FH]
    cuerpo = np.zeros(X.shape, bool)
    while y < HY - 14:
        nx, ny = x + float(r.uniform(-34, 34)), y + float(r.uniform(22, 48))
        ny = min(ny, HY - 6)
        cuerpo |= linea(X, Y, (x, y), (nx, ny), 2.6)
        if r.random() < .3:
            bx, by = nx, ny
            for _ in range(3):
                cx, cy = bx + float(r.uniform(-40, 40)), by + float(r.uniform(14, 34))
                cuerpo |= linea(X, Y, (bx, by), (cx, min(cy, HY - 6)), 2.1)
                bx, by = cx, cy
        x, y = nx, ny
    L.pintar(cuerpo, col(236, 242, 255), rampa("|/\\#@"), ruido(X * 9, Y * 9), (slice(0, FH), slice(None)))


# ───────────────────────────── fiordos ─────────────────────────────────────────
def montañas(L, m):
    if m.fiordo <= 0:
        return
    px, py = PX[:FH], PY[:FH]
    x = PX[0]
    lado = np.abs(x - 270) / 270
    f = m.fiordo
    deriva = (m.t - 10) * 1.0
    capas = (  # alto_centro, alto_orilla, frecuencia, semilla, color, niebla
        (62, 190, .23, 11, col(78, 92, 122), .55),
        (20, 300, .33, 83, col(46, 56, 78), .30),
        (-60, 420, .46, 157, col(26, 32, 42), .08))
    for i, (ac, ao, frec, sem, roca, niebla) in enumerate(capas):
        abre = (1 - f) * (170 + i * 90)
        xx = x + np.where(x < 270, abre, -abre)
        pico = ruido(xx * frec + sem, np.full(x.shape, sem)) * .72 + ruido(xx * frec * 3.7, np.full(x.shape, sem + 40)) * .28
        la = np.clip(np.abs(xx - 270) / 270, 0, 1.15)
        alto = (ac + (ao - ac) * la ** 1.7) * (.45 + 1.05 * pico) * (.35 + .65 * f)
        if i == 2:
            alto = np.where(la < .34, -40, alto)
        cresta = HY - alto
        if m.verde > 0 and i > 0:                               # bosque de pinos en las crestas
            paso = 14 if i == 2 else 10
            pino = (1 - np.abs(np.mod(xx + deriva, paso) / paso * 2 - 1)) * (19 if i == 2 else 11)
            pino *= .55 + ruido(np.floor((xx + deriva) / paso) * 17, np.full(x.shape, sem))
            cresta = cresta - pino * m.verde * (alto > 8)
        dentro = (py >= cresta[None, :]) & (alto[None, :] > 2)
        if not dentro.any():
            continue
        hondo = py - cresta[None, :]
        veta = ruido(px * 1.6 + py * (.9 if i != 1 else -.9) + sem, py * .55)
        pend = np.gradient(cresta)[None, :]
        cara = np.clip(.62 + np.sign(270 - px) * np.tanh(pend * .25) * .3, 0, 1)
        roc = roca * (.45 + veta * .85)[..., None] * (.6 + cara * .7)[..., None]
        tono = .15 + veta * .75
        # luz según la hora
        luz_alba = m.alba * np.exp(-np.abs(px - 270) / 240)
        borde = np.exp(-hondo / 16)
        roc += (borde * luz_alba * 1.25)[..., None] * col(230, 118, 46)
        roc += (borde * m.aurora * .8)[..., None] * col(26, 110, 92)
        nieve = (hondo < 46 * veta + 8) & (alto[None, :] > 105 + i * 40) & (veta > .34) & (i < 2 or m.verde < .5)
        blanca = col(142, 164, 190) * (.6 + cara * .65)[..., None]
        blanca = blanca * (1 - m.alba) + col(255, 188, 148) * (.55 + cara * .6)[..., None] * m.alba
        roc[nieve] = blanca[nieve]
        if m.verde > 0:
            bosque = (~nieve) & (ruido(px * .8 + sem, py * 1.4) > .46 - .1 * i) & (hondo > -30) & (HY - py < alto[None, :] * .72 + ruido(px * .9, py * .9 + sem) * 90 - 30)
            hoja = col(34, 96, 62) * (.45 + 1.0 * ruido(px * 4.1, py * 3.3))[..., None] + (luz_alba * borde)[..., None] * col(190, 150, 30)
            roc[bosque] = roc[bosque] * (1 - m.verde) + hoja[bosque] * m.verde
        bruma = np.clip(niebla + .7 * suave((py - HY + 70) / 70), 0, .85)[..., None]
        roc = roc * (1 - bruma) + (m.bajo * .8) * bruma
        roc += m.destello * 40
        glifos = R_ROCA
        L.pintar(dentro, roc, glifos, tono, (slice(0, FH), slice(None)))
        L.pintar(dentro & nieve, roc, R_NIEVE, veta, (slice(0, FH), slice(None)))
        if m.verde > .5 and i > 0:
            copa = dentro & (hondo < 16) & (~nieve)
            L.pintar(copa, roc, R_PINO, ruido(px * 7, py * 7), (slice(0, FH), slice(None)))

    if m.verde > 0:                                             # cascada en el acantilado
        xc = 62 - (1 - f) * 200 + np.sin(py * .03) * 4
        ancho = 4 + suave((py - 420) / 120) * 8
        agua = (np.abs(px - xc) < ancho) & (py > np.maximum(392, cresta[None, :] + 26)) & (py < HY - 4)
        chorro = ruido(px * 3, py * 1.2 - m.t * 150)
        L.pintar(agua & (chorro > .34), col(226, 238, 245) * (.6 + chorro * .5)[..., None] * (.4 + .6 * m.verde),
                 rampa("|!:|"), chorro, (slice(0, FH), slice(None)))


# ───────────────────────────── mar ─────────────────────────────────────────────
def mar(L, m):
    t = m.t
    px, py = PX[FH:], PY[FH:]
    d = py - HY + 3
    z = 420.0 / d                                   # distancia
    wx = (px - 270) * z / 42
    wz = z * 9 + t * (1.1 + 2.0 * m.tormenta)
    cerca = np.clip(d / 90, 0, 1)
    h = np.zeros(px.shape, np.float32)
    sx = np.zeros(px.shape, np.float32)
    sz = np.zeros(px.shape, np.float32)
    for kx, kz, w, a in ((.55, .9, 1.3, 1.0), (-.9, 1.35, 1.9, .62), (1.7, .55, 2.6, .36),
                         (-2.6, 2.2, 3.4, .2), (4.1, 3.3, 4.6, .11)):
        fase = wx * kx + wz * kz + t * w + ruido(wx * 9 + kx * 40, wz * 9) * 2.4
        s, c = np.sin(fase), np.cos(fase)
        h += a * s
        sx += a * kx * c
        sz += a * kz * c
    fuerza = (.32 + .68 * m.tormenta) * cerca
    # reflejo: se lee el cielo y las montañas en espejo, torcidos por la ola
    fila = np.clip((HY - d * .92 + sz * (4 + 30 * m.tormenta) * cerca) / CH, 0, FH - 1).astype(np.int32)
    columna = np.clip((px + sx * (5 + 26 * m.tormenta) * cerca) / CW, 0, COLS - 1).astype(np.int32)
    reflejo = L.c[fila, columna]
    hondo = col(5, 17, 28) * (1 - m.alba) + col(30, 34, 66) * m.alba
    fres = np.clip(.82 - .55 * cerca * (.4 + .6 * m.tormenta) - sz * .12 * fuerza, .12, .9)[..., None]
    agua = hondo + (reflejo - hondo) * fres
    pendiente = np.clip(.5 + h * .22 * fuerza - sz * .1, 0, 1)
    agua *= (.55 + .9 * pendiente)[..., None]
    # crestas y espuma
    grano = ruido(px * 1.9 + t * 30, py * 3.1)
    espuma = suave((h - 1.05) * 1.7) * m.tormenta * cerca * suave((grano - .38) * 4)
    agua = agua + espuma[..., None] * (col(188, 214, 222) - agua)
    # camino de luz del sol o la luna
    brillo = np.zeros(px.shape, np.float32)
    for (lx, _), peso, color in ((m.sol, m.alba, col(255, 196, 92)), (m.luna, m.luna_v, col(150, 196, 232))):
        if peso <= 0:
            continue
        camino = np.exp(-((px - lx + sx * 9) / (16 + d * .3)) ** 2)
        chispa = suave((ruido(px * .9 + t * 8, py * 4.2 - t * 26) - .46) * 5)
        b = camino * (.22 + chispa * .95) * peso
        agua += b[..., None] * color
        brillo = np.maximum(brillo, b)
    if m.aurora > 0:
        agua += (suave((sz - .5) * .8) * m.aurora * cerca)[..., None] * col(10, 90, 68)
    agua += m.destello * (suave(h * .5) * 90 + 16)[..., None] * col(.8, .9, 1.0)
    L.c[FH:] = agua
    tono = np.clip(.42 + h * .2 * (.35 + .65 * cerca) + ruido(px * .8 + wz * 3, py * 2) * .25 - .12, 0, .999)
    g = R_AGUA[(tono * len(R_AGUA)).astype(int)]
    g = np.where(espuma > .25, R_ESPUMA[(np.clip(grano, 0, .999) * len(R_ESPUMA)).astype(int)], g)
    g = np.where(brillo > .7, IDX['*'], g)
    L.g[FH:] = g


# ───────────────────────────── el drakkar ──────────────────────────────────────
def barco(L, m, U, V, zona):
    """Dibuja el barco en sus propias coordenadas: U a proa, V hacia arriba."""
    t = m.t
    P = lambda mask, color, glifos, tono: L.pintar(mask, color, glifos, tono, zona)
    grano = ruido(U * 1.3 + 300, V * 1.3 + 300)
    ambiente = col(.55, .66, .82) * m.tormenta + col(.68, .82, 1.0) * m.estrellas * (1 - m.tormenta)
    ambiente = ambiente + col(1.18, .98, .82) * m.alba
    ambiente = np.clip(ambiente + (1 - m.tormenta) * (1 - m.estrellas) * (1 - m.alba) * .75, .3, 1.3)
    ambiente = ambiente + m.destello * .8
    tinte = lambda r, g, b: col(r, g, b) * ambiente

    # jarcias
    for a, b in (((0, 318), (182, 82)), ((0, 318), (-178, 86)), ((0, 290), (112, 56)), ((0, 290), (-112, 56))):
        P(linea(U, V, a, b, 2.0), tinte(112, 92, 68), rampa("|/\\"), grano)
    # mástil
    mastil = (np.abs(U) < 5.5 - V * .006) & (V > 20) & (V < 326)
    P(mastil, tinte(132, 90, 52) * (.65 + .6 * grano)[..., None], R_MADERA, grano)

    # vela cuadrada, hinchada por el viento
    viento = .65 + .35 * m.tormenta
    k = np.clip((V - 118) / 170, 0, 1)
    comba = np.sin(math.pi * k)
    u = U - comba * (15 * viento + math.sin(t * 2.3) * 4)
    medio = 108 + comba * 15 - k * 6
    orilla = 120 - np.cos(np.clip(u / 112, -1, 1) * math.pi / 2) * 16 * viento \
        + np.sin(u * .13 + t * 9) * (1.5 + 3.5 * m.tormenta)
    vela = (np.abs(u) < medio) & (V > orilla) & (V < 286 + np.cos(np.clip(u / 120, -1, 1) * math.pi) * 2)
    if vela.any():
        franja = np.floor((u / medio + 1) * 3.5).astype(np.int32) % 2 == 0
        tela = np.where(franja[..., None], col(178, 40, 32), col(222, 204, 164))
        vol = .5 + .62 * np.cos(np.clip(u / medio, -1, 1) * 1.15 - .35) ** 2 * (.45 + .55 * np.clip((V - 90) / 150 + comba * .5, 0, 1))
        arruga = 1 + .14 * np.sin(u * .09 + V * .05 + np.sin(V * .06 + t * 3) * 1.6)
        parche = 1 - .3 * suave((ruido(u * .7 + 40, V * .7) - .6) * 5)
        costura = 1 - .28 * (np.mod(V + u * .04, 31) < 4)
        tela = tela * (vol * arruga * parche * costura)[..., None] * ambiente
        if m.alba > 0:                                              # el sol atraviesa la tela
            tela += (m.alba * np.exp(-(u / 90) ** 2 - ((V - 170) / 90) ** 2))[..., None] * col(66, 36, 6)
        P(vela, tela, R_VELA, np.clip(vol * arruga * .75 + grano * .2 - .1, 0, 1))
        P(vela & ((np.abs(u) > medio - 4) | (V < orilla + 5)), tinte(96, 68, 44), rampa("=#"), grano)
    verga = (np.abs(V - 288) < 5) & (np.abs(U - 8 * viento) < 134)
    P(verga, tinte(122, 82, 46), R_MADERA, grano)
    # gallardete
    largo = (U * -1) / 86
    onda = np.sin(U * .075 + t * (7 + 6 * m.tormenta)) * 8 * largo
    bandera = (largo > 0) & (largo < 1) & (np.abs(V - 318 - onda) < 11 * (1 - largo) + 1)
    P(bandera, tinte(206, 46, 36), rampa("~=#"), grano)
    P(np.hypot(U, V - 330) < 6, tinte(230, 190, 90), R_METAL, grano)

    # tripulación: cascos redondos y capas
    for i, x in enumerate((-108, -64, -26, 50, 98)):
        sube = math.sin(t * 2.6 + i * 1.7) * 2
        capa = ((U - x) / 15) ** 2 + ((V - 66 - sube) / 24) ** 2 < 1
        P(capa, tinte(*((74, 52, 40), (48, 62, 70), (92, 40, 34))[i % 3]), rampa("%#&"), grano)
        P(np.hypot(U - x, V - 92 - sube) < 9.5, tinte(196, 148, 112), rampa("o0"), grano)
        casco = (np.hypot(U - x, V - 96 - sube) < 12) & (V > 95 + sube)
        P(casco, tinte(150, 162, 172), R_METAL, grano)

    # casco del barco: tracas solapadas
    a = np.clip(np.abs(U) / 176, 0, 1.2)
    borda = 56 + 42 * a ** 4
    quilla = -34 + 70 * a ** 3.2
    cuerpo = (np.abs(U) <= 176) & (V <= borda) & (V >= quilla)
    if cuerpo.any():
        alto = np.clip((V - quilla) / (borda - quilla + 1e-3), 0, 1)
        traca = np.mod(alto * 5, 1)
        veta = ruido(U * .6 + 17, V * 4 + 200)
        madera = col(122, 74, 42) * (.42 + .5 * traca + .42 * veta)[..., None] * (.55 + .6 * alto)[..., None] * ambiente
        madera[traca < .17] *= .38
        madera[alto > .9] = (col(178, 118, 58) * ambiente)
        clavo = (np.abs(np.mod(U + np.floor(alto * 5) * 7, 22) - 11) < 2.2) & (np.abs(traca - .32) < .14)
        madera[clavo] = col(206, 172, 104) * ambiente
        P(cuerpo, madera, R_MADERA, np.clip(traca * .6 + veta * .4, 0, 1))

    # remos
    if m.tormenta < .6:
        for i in range(8):
            x = -110 + i * 31
            fase = t * 2.7 - i * .09
            pala = (x - 30 - math.cos(fase) * 24, -48 + max(0, math.sin(fase)) * 22)
            P(linea(U, V, (x, 16), pala, 2.3), tinte(162, 118, 72), rampa("//|"), grano)
            P(linea(U, V, pala, (pala[0] - 8, pala[1] - 10), 4.2), tinte(178, 134, 84), rampa("#%"), grano)
            P(np.hypot(U - x, V - 16) < 4.2, col(12, 8, 6), rampa("o"), .5)

    # escudos en la borda
    pintas = ((176, 38, 30), (222, 190, 96), (36, 78, 112), (206, 196, 172), (44, 94, 70))
    for i in range(7):
        x = -132 + i * 44
        y = 52 + 42 * (abs(x) / 176) ** 4
        dx, dy = U - x, V - y
        r = np.hypot(dx, dy)
        esc = r < 18
        if not esc.any():
            continue
        c1, c2 = pintas[i % 5], pintas[(i + 3) % 5]
        pinta = np.where(((dx > 0) ^ (dy > 0))[..., None], col(*c1), col(*c2))
        pinta = pinta * (.72 + .022 * np.clip(dy - dx * .6, -12, 12))[..., None] * ambiente
        P(esc, pinta, rampa("%#@"), grano)
        P(esc & (r > 14), tinte(96, 86, 76), rampa("o0"), grano)
        P(r < 5, tinte(224, 214, 190), R_METAL, .9)

    # proa: cuello curvo y cabeza de dragón
    cuello = ((158, 56), (184, 92), (196, 132), (193, 172), (198, 204), (214, 220))
    grosor = (17, 14, 11.5, 9.5, 9, 9)
    madera = tinte(160, 100, 52) * (.55 + .8 * grano)[..., None]
    for i in range(len(cuello) - 1):
        P(linea(U, V, cuello[i], cuello[i + 1], grosor[i], grosor[i + 1]), madera, R_MADERA, grano)
    for x, y in ((181, 101), (187, 124), (183, 148), (182, 172), (186, 196)):      # crin
        P(poli([(x + 3, y - 8), (x - 20, y + 9), (x + 2, y + 9)], U, V), tinte(196, 144, 64), rampa("<^#"), grano)
    cabeza = [(204, 232), (226, 240), (258, 222), (262, 213), (236, 215), (228, 208), (252, 196), (244, 190),
              (214, 196), (200, 214)]
    P(poli(cabeza, U, V), madera * 1.15, rampa("=#%@"), grano)
    for a0, b0 in (((210, 234), (190, 260)), ((190, 260), (172, 262)), ((222, 238), (214, 258))):
        P(linea(U, V, a0, b0, 4.2, 1.8), tinte(214, 166, 78), rampa("^/"), grano)
    P(np.hypot(U - 222, V - 224) < 5, col(255, 196, 40), rampa("@"), .5)

    # popa enroscada
    pts = [(-158, 56), (-184, 94), (-197, 136), (-194, 176)]
    for i in range(1, 15):
        ang = math.pi - i * .43
        r = 27 - i * 1.6
        pts.append((-168 + math.cos(ang) * r * -1 * -1, 178 + math.sin(ang) * r))
    for i in range(len(pts) - 1):
        g0, g1 = max(3.0, 17 - i * 1.1), max(3.0, 17 - (i + 1) * 1.1)
        P(linea(U, V, pts[i], pts[i + 1], g0, g1), madera, R_MADERA, grano)


def pose(m):
    t = m.t
    s = clave(t, [(0, 1.04), (11, 1.0), (16, .94), (24, .9), (34, .56)])
    x = clave(t, [(0, 232), (10, 268), (22, 262), (34, 270)]) + math.sin(t * .8) * 14 * m.tormenta
    wl = clave(t, [(0, 730), (13, 720), (24, 715), (34, 628)]) + math.sin(t * 1.9) * 26 * m.tormenta + math.sin(t * 1.3) * 3
    giro = math.sin(t * 1.55) * .15 * m.tormenta + math.sin(t * 2.7) * .035 * m.tormenta + math.sin(t * 1.1) * .012
    return x, wl, s, giro


def linea_agua(m, x, wl, s, px):
    return wl + 12 * s + (np.sin(px * .034 + m.t * 3.1) * (4 + 15 * m.tormenta) + np.sin(px * .081 - m.t * 4.3) * (2 + 6 * m.tormenta)) * s


def zona_de(x0, x1, y0, y1):
    return (slice(max(0, int(y0 // CH)), min(FILAS, int(y1 // CH) + 1)),
            slice(max(0, int(x0 // CW)), min(COLS, int(x1 // CW) + 1)))


def navegar(L, m):
    x, wl, s, giro = pose(m)
    c, sn = math.cos(giro), math.sin(giro)

    def locales(px, py):
        dx, dy = (px - x) / s, (wl - py) / s
        return dx * c + dy * sn, -dx * sn + dy * c

    agua_c, agua_g = L.c.copy(), L.g.copy()
    zona = zona_de(x - 300 * s, x + 310 * s, wl - 370 * s, wl + 60 * s)
    px, py = PX[zona], PY[zona]
    U, V = locales(px, py)
    antes = L.g[zona].copy(), L.c[zona].copy()
    barco(L, m, U, V, zona)
    es_barco = np.zeros(L.g.shape, bool)
    es_barco[zona] = (L.g[zona] != antes[0]) | (L.c[zona] != antes[1]).any(axis=2)

    # lo que queda bajo la línea de flotación vuelve a ser mar
    sumergido = py > linea_agua(m, x, wl, s, px)
    L.c[zona][sumergido] = agua_c[zona][sumergido]
    L.g[zona][sumergido] = agua_g[zona][sumergido]
    es_barco[zona] &= ~sumergido
    dibujado = L.c.copy()

    # reflejo quebrado
    zr = zona_de(x - 260 * s, x + 270 * s, wl - 6, wl + 190 * s)
    qx, qy = PX[zr], PY[zr]
    rizo = np.sin(qy * .21 - m.t * 5) * (3 + 12 * m.tormenta) + (ruido(qx * .4, qy * 2.2 - m.t * 20) - .5) * 16
    fila = np.clip((2 * (wl + 12 * s) - qy) / CH, 0, FILAS - 1).astype(np.int32)
    columna = np.clip((qx + rizo) / CW, 0, COLS - 1).astype(np.int32)
    hay = es_barco[fila, columna] & (qy > linea_agua(m, x, wl, s, qx))
    fuerza = (.6 - .38 * m.tormenta) * np.clip(1 - (qy - wl) / (210 * s), 0, 1)
    hay &= np.sin(qy * .52 + qx * .02 - m.t * 3) > -.55
    L.c[zr][hay] = L.c[zr][hay] * (1 - fuerza[hay])[:, None] + dibujado[fila, columna][hay] * fuerza[hay][:, None]

    # espuma del casco, estela y salpicaduras
    px, py = PX[zona], PY[zona]
    borde = linea_agua(m, x, wl, s, px)
    U = (px - x) / s
    grano = ruido(px * 2.3 + m.t * 70, py * 2.3)
    orla = (np.abs(py - borde - 4) < 5 + 8 * m.tormenta * s) & (U > -215) & (U < 190) & (grano > .5 - .12 * m.tormenta)
    claro = col(150, 190, 205) * (1 - m.alba) + col(255, 224, 186) * m.alba
    L.pintar(orla, claro * (.55 + grano * .7)[..., None], R_ESPUMA, grano, zona)
    n = int(30 + 190 * m.tormenta)
    r = np.random.default_rng(5)
    a = r.random((n, 4))
    fase = (m.t * (.8 + a[:, 0]) + a[:, 1]) % 1
    sx = x + (165 + a[:, 2] * 45 + fase * (a[:, 3] - .25) * 150) * s
    sy = wl - 4 - np.sin(fase * math.pi) * (16 + 130 * m.tormenta * a[:, 2]) * s + fase * 14
    vivo = (sx > 0) & (sx < ANCHO) & (sy > 0) & (sy < ALTO) & (fase < .9)
    for gx, gy, f in zip((sx[vivo] // CW).astype(int), (sy[vivo] // CH).astype(int), fase[vivo]):
        L.c[gy, gx] = claro * (1.3 - f * .5)
        L.g[gy, gx] = IDX['*'] if f < .35 else IDX['.']


def primer_plano(L, m):
    """Una ola grande delante de la cámara durante la tormenta."""
    if m.tormenta < .02:
        return
    t = m.t
    base = 985 - 150 * m.tormenta
    cresta = base + np.sin(PX * .011 + t * 1.7) * 46 * m.tormenta + np.sin(PX * .029 - t * 2.6) * 17 \
        + (ruido(PX * .6 + t * 40, np.full(PX.shape, t * 9)) - .5) * 30
    ola = PY > cresta
    hondo = np.clip((PY - cresta) / 130, 0, 1)
    veta = ruido(PX * .5 + PY * .9 + t * 45, PY * 1.7 - PX * .12)
    color = col(24, 74, 88) * (1 - hondo)[..., None] + col(2, 9, 18) * hondo[..., None]
    color = color * (.55 + veta * .95)[..., None] + m.destello * 60
    L.pintar(ola, color, R_AGUA, veta)
    labio = (PY > cresta - 9) & (PY < cresta + 30 * veta) & (ruido(PX * 2 + t * 90, PY * 2) > .42)
    L.pintar(labio, col(196, 222, 230) * (.55 + veta * .6)[..., None], R_ESPUMA, veta)


def lluvia_y_aves(L, m):
    t = m.t
    lluvia = suave((m.tormenta - .25) * 2)
    if lluvia > 0:
        for k, (vel, largo, fuerza) in enumerate(((1500, 66, 1.0), (1050, 42, .6))):
            u = np.floor((PX + PY * .36) / CW) + k * 57
            h = np.sin(u * 91.7 + k) * 4373.3
            h -= np.floor(h)
            fase = np.mod(PY - t * vel * (.8 + h * .4) + h * 4000, 330 + k * 90)
            gota = (fase < largo) & (h > .52)
            a = (gota * (fase / largo) * lluvia * fuerza * .62)[..., None]
            L.c += a * (col(160, 190, 214) - L.c)
            L.g[gota & (fase > largo * .4)] = IDX['/']
    aves = clave(t, [(13, 0), (15, 1)])
    if aves > 0:
        for i in range(7):
            vel = 17 + i * 3.1
            x = (i * 137 + (t - 13) * vel) % 660 - 60
            y = 215 + (i * 61) % 180 + math.sin(t * .9 + i) * 16 - max(0, t - 22) * (2 + i * .4)
            e = 11 + (i % 3) * 4
            ala = math.sin(t * (6.2 + i * .3) + i * 2) * e * .55 + e * .5
            z = zona_de(x - e * 2, x + e * 2, y - e * 2, y + e * 2)
            X, Y = PX[z], PY[z]
            if not X.size:
                continue
            ave = linea(X, Y, (x, y), (x - e, y - ala), 3.0, 2.0) | linea(X, Y, (x, y), (x + e, y - ala), 3.0, 2.0)
            ave |= linea(X, Y, (x - e, y - ala), (x - e * 1.8, y - ala * .5 + 3), 2.2)
            ave |= linea(X, Y, (x + e, y - ala), (x + e * 1.8, y - ala * .5 + 3), 2.2)
            L.pintar(ave, col(14, 12, 20), rampa("vv^"), ruido(X * 9, Y * 9), z)


# ───────────────────────────── montaje ─────────────────────────────────────────
class Escena:
    def __init__(self):
        ruta = pygame.font.match_font("dejavusansmono,liberationmono,consolas,menlo", bold=True)
        fuente = pygame.font.Font(ruta, 7)
        self.atlas = np.zeros((len(GLIFOS), CH, CW), np.float32)
        for i, ch in enumerate(GLIFOS):
            s = fuente.render(ch, True, (255, 255, 255), (0, 0, 0))
            celda = pygame.Surface((CW, CH))
            celda.blit(s, ((CW - s.get_width()) // 2, (CH - s.get_height()) // 2))
            self.atlas[i] = pygame.surfarray.array3d(celda)[:, :, 0].T / 255
        self.atlas = np.clip(self.atlas * 1.4, 0, 1)
        yy, xx = np.mgrid[0:ALTO, 0:ANCHO]
        d = ((xx / ANCHO - .5) * 1.3) ** 2 + ((yy / ALTO - .5) * 1.1) ** 2
        self.vineta = (np.clip(1.16 - d * .85, .25, 1) * 128)[..., None].astype(np.int16)

    def componer(self, L):
        color = np.clip(L.c, 0, 255)
        alfa = self.atlas[L.g].transpose(0, 2, 1, 3).reshape(ALTO, ANCHO, 1)
        grande = lambda a: np.repeat(np.repeat(a, CH, 0), CW, 1)
        base = grande(color * .76)
        img = base + (grande(np.minimum(color * 1.4 + 4, 255)) - base) * alfa
        lienzo = pygame.surfarray.make_surface(img.astype(np.uint8).swapaxes(0, 1))
        halo = pygame.surfarray.make_surface(np.clip((color - 140) * 1.5, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 70), (6, 120)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            difuso = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            difuso.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(difuso, (0, 0), special_flags=pygame.BLEND_ADD)
        return lienzo

    def render(self, t):
        t %= DUR
        m = Mundo(t)
        L = Lienzo()
        cielo(L, m)
        montañas(L, m)
        mar(L, m)
        navegar(L, m)
        primer_plano(L, m)
        lluvia_y_aves(L, m)
        lienzo = self.componer(L)
        a = pygame.surfarray.pixels3d(lienzo)
        fundido = max(0.0, min(1.0, t / 1.3, (DUR - t) / 1.4))
        v = (a.astype(np.int16) * self.vineta.swapaxes(0, 1)) >> 7
        a[:] = (np.clip(v, 0, 255) * int(fundido * 256)) >> 8
        del a
        if m.destello > .2:                                     # el trueno sacude la cámara
            lienzo.scroll(int(math.sin(t * 90) * 8 * m.destello), int(math.cos(t * 77) * 6 * m.destello))
        return lienzo


# ───────────────────────────── música y sonido ─────────────────────────────────
SR = 44100


def banda_sonora():
    """Música original en re dórico, mar, viento, truenos y tambores."""
    n = int(SR * DUR)
    T = np.arange(n) / SR
    s = np.zeros((n, 2))
    r = np.random.default_rng(793)

    def meter(en, onda, v=1.0, pan=0.0):
        i = int(en * SR)
        largo = min(len(onda), n - i)
        if largo > 0:
            s[i:i + largo, 0] += onda[:largo] * v * (1 - max(0, pan))
            s[i:i + largo, 1] += onda[:largo] * v * (1 + min(0, pan))

    def tt(seg):
        return np.arange(int(SR * seg)) / SR

    def media(x, k):
        c = np.cumsum(np.concatenate((np.zeros(k), x)))
        return (c[k:] - c[:-k]) / k

    def nota(semi):
        return 146.83 * 2 ** (semi / 12)

    tormenta = np.interp(T, [0, 10, 13.5, 34], [1, 1, .1, .1])
    for canal in (0, 1):                                        # mar, viento y lluvia
        mar_ = media(r.standard_normal(n), 60)
        oleaje = .55 + .45 * np.sin(math.tau * T / (3.7 + canal * .5) + canal * 2)
        viento = media(r.standard_normal(n), 14) * (.5 + .5 * np.sin(math.tau * T * .23 + canal)) ** 2
        lluvia = np.diff(r.standard_normal(n + 1))
        s[:, canal] += mar_ * oleaje * (.45 + .75 * tormenta) + viento * .16 * tormenta + lluvia * .016 * tormenta ** 2

    for en in (1.5, 3.9, 6.6, 8.8):                             # truenos
        x = tt(2.8)
        ruido_ = media(r.standard_normal(len(x)), 180) * 7
        meter(en + .12, ruido_ * np.exp(-x * 1.6) * np.minimum(1, x * 30), .42)
        meter(en, np.diff(r.standard_normal(int(SR * .16) + 1)) * np.exp(-tt(.16) * 25), .28)

    x = tt(.7)
    bombo = np.sin(math.tau * np.cumsum(46 + 70 * np.exp(-x * 26)) / SR) * np.exp(-x * 6.5)
    aro = media(r.standard_normal(len(x)), 8) * np.exp(-x * 30)
    pulso = 60 / 92
    k = 0
    en = .65
    while en < DUR - 1.5:                                       # tambor de guerra
        paso = k % 8
        fuerte = .62 if (en < 11 or en > 24) else .3
        if paso in (0, 3, 4):
            meter(en, bombo, fuerte * (1 if paso == 0 else .7))
        if paso in (2, 6) or (paso == 7 and (en < 11 or en > 26)):
            meter(en, aro + bombo * .25, fuerte * .5, .3 if paso == 6 else -.3)
        en += pulso / 2
        k += 1

    def cuerno(en, semi, dura, v):
        x = tt(dura)
        f = nota(semi - 12) * (1 - .06 * np.exp(-x * 7)) * (1 + .004 * np.sin(math.tau * 4.5 * x))
        fase = np.cumsum(f) * math.tau / SR
        onda = sum(np.sin(fase * h) / h ** 1.25 for h in range(1, 9))
        env = np.minimum(1, x / .28) * np.clip((dura - x) / .6, 0, 1)
        meter(en, onda * env, v)
        meter(en + .37, onda * env, v * .28, -.6)
        meter(en + .71, onda * env, v * .16, .6)

    cuerno(.5, 0, 2.6, .13)
    cuerno(2.9, 7, 2.0, .10)
    cuerno(10.3, 0, 3.0, .11)
    cuerno(23.6, 0, 1.3, .14)
    cuerno(24.9, 7, 3.4, .15)

    def coro(en, acorde, dura, v):
        x = tt(dura)
        env = np.minimum(1, x / 1.2) * np.clip((dura - x) / 1.2, 0, 1)
        for i, semi in enumerate(acorde):
            for desafina, pan in ((-.0035, -.7), (.0035, .7)):
                f = nota(semi) * (1 + desafina)
                fase = math.tau * f * x + .7 * np.sin(math.tau * (4.6 + i * .2) * x)
                meter(en, (np.sin(fase) + .35 * np.sin(2 * fase) + .16 * np.sin(3 * fase)) * env, v, pan)

    # re menor, do, sol, re menor … y al amanecer, re mayor
    for en, acorde, dura, v in ((0, (-12, -5, 0), 10.8, .022), (10.6, (-12, 0, 3, 7), 3.8, .030),
                                (13.9, (-14, -2, 2, 5), 3.6, .030), (17.1, (-7, 2, 5, 9), 3.6, .030),
                                (20.3, (-12, 0, 3, 7), 3.8, .034), (23.8, (-12, 0, 4, 7, 12), 3.9, .040),
                                (27.3, (-7, 5, 9, 12), 3.0, .040), (29.9, (-12, 0, 4, 7, 16), 4.1, .042)):
        coro(en, acorde, dura, v)

    def cuerda(en, semi, dura, v):                              # lira de arco
        x = tt(dura + .25)
        f = nota(semi) * (1 + .006 * np.sin(math.tau * 5.4 * x) * np.minimum(1, x * 2.5))
        fase = np.cumsum(f) * math.tau / SR
        onda = sum(np.sin(fase * h + h * .4) / h for h in range(1, 7))
        env = np.minimum(1, x / .11) * np.clip((dura + .25 - x) / .25, 0, 1)
        meter(en, onda * env, v)
        meter(en + .29, onda * env, v * .25, .5)

    b = pulso
    melodia = [(0, 2), (7, 1), (9, 1), (10, 1.5), (9, .5), (7, 2), (5, 1), (7, 1), (3, 1), (2, 1), (0, 3),
               (7, 1), (12, 2), (10, 1), (9, 1), (7, 2)]
    en = 12.0
    for semi, golpes in melodia:
        if en < 24:
            cuerda(en, semi, golpes * b * .96, .065)
            en += golpes * b
    en = 24.6
    for semi, golpes in ((12, 1.5), (14, .5), (16, 2), (14, 1), (12, 1), (9, 1), (12, 1), (14, 1.5), (16, .5), (19, 2), (12, 3)):
        cuerda(en, semi, golpes * b * .96, .085)
        cuerda(en, semi - 12, golpes * b * .96, .05)
        en += golpes * b

    s *= (np.minimum(1, T / .6) * np.clip((DUR - T) / 1.4, 0, 1))[:, None]
    s = np.tanh(s * 1.15) * .92
    return (s * 32000).astype(np.int16)


def exportar(destino="norte.mp4"):
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.init()
    pygame.display.set_mode((ANCHO, ALTO))
    escena = Escena()
    with tempfile.TemporaryDirectory() as tmp:
        audio = os.path.join(tmp, "a.wav")
        with wave.open(audio, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(banda_sonora().tobytes())
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{ANCHO}x{ALTO}", "-r", "30", "-i", "-", "-i", audio,
                               "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-crf", "23",
                               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", destino],
                              stdin=subprocess.PIPE)
        total = int(DUR * 30)
        for i in range(total):
            ff.stdin.write(pygame.image.tobytes(escena.render(i / 30), "RGB"))
            if i % 30 == 0:
                print(f"\rGrabando... {i * 100 // total}%", end="", flush=True)
        ff.stdin.close()
        ff.wait()
    print(f"\rListo: {os.path.abspath(destino)}")


def main():
    ap = argparse.ArgumentParser(description="Saga del norte en caracteres")
    ap.add_argument("--video", action="store_true", help="guardar norte.mp4")
    if ap.parse_args().video:
        return exportar()
    pygame.mixer.pre_init(SR, -16, 2, 1024)
    pygame.init()
    alto = min(ALTO, pygame.display.Info().current_h - 90)
    tam = (round(ANCHO * alto / ALTO), alto)
    pantalla = pygame.display.set_mode(tam)
    pygame.display.set_caption(" ")
    pantalla.fill((0, 0, 0))
    pygame.display.flip()
    escena = Escena()
    sonido = None
    if pygame.mixer.get_init():
        onda = banda_sonora()
        if pygame.mixer.get_init()[2] == 1:
            onda = onda.mean(axis=1).astype(np.int16)
        sonido = pygame.sndarray.make_sound(np.ascontiguousarray(onda))

    reloj = pygame.time.Clock()
    t, pausa, mudo, vuelta = 0.0, False, False, -1
    reloj.tick()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_SPACE:
                pausa = not pausa
                pygame.mixer.pause() if pausa else pygame.mixer.unpause()
            elif e.key == pygame.K_r:
                t, vuelta = 0.0, -1
            elif e.key == pygame.K_m and sonido:
                mudo = not mudo
                sonido.set_volume(0 if mudo else 1)
        dt = reloj.tick(30) / 1000
        if pausa:
            continue
        t += min(dt, .25)
        if sonido and int(t // DUR) != vuelta:
            vuelta = int(t // DUR)
            sonido.stop()
            sonido.play()
        lienzo = escena.render(t)
        if tam != (ANCHO, ALTO):
            lienzo = pygame.transform.smoothscale(lienzo, tam)
        pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    main()
