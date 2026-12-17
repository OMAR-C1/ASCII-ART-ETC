#!/usr/bin/env python3
"""Saga del norte en caracteres: tormenta, noche de auroras y una tierra nueva.

Uso:       python3 norte.py              (verlo en ventana)
        python3 norte.py --video      (guarda norte.mp4 vertical; requiere ffmpeg)
Requiere:  pygame y numpy
Teclas:    H muestra la ayuda · ESPACIO pausa · ← → moverse · 1-4 capítulos · ESC salir
Foto:      python3 norte.py --foto 20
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
DUR = 42.0
CAPITULOS = (0.0, 11.5, 22.5, 31.0)      # teclas 1-4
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


# ───────────────────────────── vida en el cielo ────────────────────────────────
FUGACES = ((14.6, 90, 130, 1), (17.9, 470, 90, -1), (20.4, 150, 70, 1))


def fugaces_y_nieve(L, m):
    """Estrellas fugaces y una nevada ligera sobre el fiordo."""
    t = m.t
    for inicio, x0, y0, lado in FUGACES:
        f = (t - inicio) / .9
        if not 0 < f < 1:
            continue
        x, y = x0 + lado * f * 250, y0 + f * 120
        cola = (x - lado * 80, y - 38)
        z = zona_de(min(x, cola[0]) - 8, max(x, cola[0]) + 8, cola[1] - 8, y + 8)
        X, Y = PX[z], PY[z]
        estela = linea(X, Y, cola, (x, y), .5, 3.4)
        cerca = np.clip(1 - np.hypot(X - x, Y - y) / 90, 0, 1)
        color = col(210, 230, 255) * (cerca * math.sin(math.pi * f) * 1.2 + .1)[..., None]
        L.pintar(estela, color, rampa(".-=*@"), cerca, z)
    nieve = clave(t, [(12, 0), (15, 1), (20, 1), (23, 0)])
    if nieve <= 0:
        return
    r = np.random.default_rng(21)
    a = r.random((170, 4))
    y = (a[:, 1] * ALTO + t * (22 + a[:, 2] * 46)) % ALTO
    x = (a[:, 0] * ANCHO + np.sin(t * (.6 + a[:, 3]) + a[:, 1] * 9) * 18 - t * 7) % ANCHO
    gy, gx = (y // CH).astype(int), (x // CW).astype(int)
    L.c[gy, gx] += ((95 + a[:, 2] * 110) * nieve)[:, None] * col(.85, .93, 1.0)
    L.g[gy, gx] = np.where(a[:, 2] > .8, IDX['*'], IDX['.'])


# ───────────────────────────── peñascos de la tormenta ─────────────────────────
PEÑASCOS = ((-1, 58, 250, 92, 3), (-1, 150, 110, 52, 19), (1, 505, 185, 80, 41))


def peñascos(L, m):
    """Rocas que salen del mar; las olas revientan contra ellas."""
    fuerza = suave((m.tormenta - .08) / .92)
    if fuerza <= 0:
        return
    t = m.t
    for i, (lado, x, alto, ancho, sem) in enumerate(PEÑASCOS):
        cx = x + lado * (1 - fuerza) * 260 + lado * t * 3
        base = 614 + i * 12
        z = zona_de(cx - ancho * 1.6, cx + ancho * 1.6, base - alto * 1.5, base + 60)
        X, Y = PX[z], PY[z]
        if not X.size:
            continue
        perfil = np.clip(1 - (np.abs(X - cx) / ancho) ** 1.7, 0, 1) ** .6
        dientes = (ruido(X * .55 + sem, np.full(X.shape, sem)) - .5) * 92 + (ruido(X * 2.1, np.full(X.shape, sem + 7)) - .5) * 30
        cima = base - alto * perfil - dientes * (perfil > .02)
        roca = (Y >= cima) & (Y <= base + 4) & (perfil > .02)
        veta = ruido(X * 1.5 + Y * .8 + sem, Y * .7)
        cara = np.clip(.62 - lado * (X - cx) / ancho * .4, .2, 1)
        color = col(58, 70, 86) * (.45 + veta * 1.1)[..., None] * cara[..., None]
        color += (np.exp(-np.clip(Y - cima, 0, None) / 9) * (78 + 170 * m.destello))[..., None] * col(.7, .85, 1.0)
        L.pintar(roca, color, R_ROCA, veta, z)
        golpe = max(0.0, math.sin(t * 2.1 + i * 2.3)) ** 3
        grano = ruido(X * 2.4 + t * 40, Y * 2.4 + t * 90)
        nube = np.exp(-((X - cx) / (ancho * (.9 + golpe * .5))) ** 2 - ((Y - base) / (12 + 95 * golpe)) ** 2)
        espuma = (nube * (.55 + grano) > .72)
        L.pintar(espuma, col(196, 220, 230) * (.5 + grano * .65)[..., None] * (.45 + .55 * fuerza), R_ESPUMA, grano, z)


# ───────────────────────────── la flota lejana ─────────────────────────────────
FLOTA = ((74, 574, .25, 1.6, 0.0), (468, 560, .18, -1.2, 2.1), (132, 552, .12, .8, 4.0))


def flota(L, m):
    """Otros drakkar que navegan detrás, con una antorcha a proa."""
    presencia = clave(m.t, [(13, 0), (16.5, 1), (30, 1), (33, 0)])
    if presencia <= 0:
        return
    for x0, y0, s, vel, fase in FLOTA:
        x = x0 + (m.t - 20) * vel * 2.2
        y = y0 + math.sin(m.t * 1.4 + fase) * 2
        z = zona_de(x - 230 * s, x + 230 * s, y - 320 * s, y + 130 * s)
        X, Y = PX[z], PY[z]
        if not X.size:
            continue
        U, V = (X - x) / s, (y - Y) / s
        silueta = col(18, 20, 34) * (1 - m.alba) + col(74, 34, 40) * m.alba
        casco = poli([(-176, 70), (-130, 16), (-80, -4), (90, -4), (146, 18), (184, 84), (130, 46), (-124, 46)], U, V)
        cuello = linea(U, V, (160, 40), (196, 150), 13, 9) | linea(U, V, (196, 150), (222, 140), 12, 6)
        popa = linea(U, V, (-166, 50), (-192, 140), 13, 8)
        palo = (np.abs(U) < 8) & (V > 30) & (V < 310)
        forma = casco | cuello | popa | palo
        L.c[z][forma] = L.c[z][forma] * (1 - presencia) + silueta * presencia
        L.g[z][forma] = IDX['#']
        vela = (np.abs(U - 10) < 104 - np.abs(V - 190) * .12) & (V > 104 + np.abs(U) * .06) & (V < 290)
        franja = np.floor(U / 42).astype(np.int32) % 2 == 0
        tela = np.where(franja[..., None], col(104, 34, 36), col(130, 124, 120))
        tela = tela * (1 - m.alba) + np.where(franja[..., None], col(190, 66, 40), col(246, 190, 130)) * m.alba
        L.c[z][vela] = L.c[z][vela] * (1 - presencia) + tela[vela] * presencia
        L.g[z][vela] = IDX['=']
        llama = 1 + math.sin(m.t * 13 + fase * 5) * .25
        antorcha = np.exp(-(((X - (x + 205 * s)) ** 2 + (Y - (y - 170 * s)) ** 2) / (90 * llama)))
        L.c[z] += (antorcha * presencia * (1 - m.alba * .7))[..., None] * col(255, 150, 50) * 1.3
        L.g[z][antorcha > .45] = IDX['@']


# ───────────────────────────── la ballena ──────────────────────────────────────
def salpicon(L, x, y, edad, radio, semilla, color):
    """Gotas que saltan y vuelven a caer."""
    if not 0 < edad < 1.3:
        return
    r = np.random.default_rng(semilla)
    a = r.random((110, 3))
    gx = x + (a[:, 0] - .5) * radio * (.8 + edad * 2.2)
    gy = y - (150 + 260 * a[:, 1]) * edad + 330 * edad * edad + a[:, 2] * 14
    vivo = (gx >= 0) & (gx < ANCHO) & (gy >= 0) & (gy < ALTO) & (gy < y + 20)
    cx, cy = (gx[vivo] // CW).astype(int), (gy[vivo] // CH).astype(int)
    L.c[cy, cx] = color * max(.35, 1.2 - edad * .7)
    L.g[cy, cx] = IDX['o'] if edad < .5 else IDX['.']


def ballena(L, m):
    """Salta junto al barco y después se despide con la cola."""
    t = m.t
    claro = col(170, 224, 232)
    f = (t - 16.4) / 2.5
    if 0 < f < 1:                                                # el salto
        x = 74 + f * 150
        y = 935 - math.sin(math.pi * f) * 235
        ang = 1.05 - f * 2.1
        c, sn = math.cos(ang), math.sin(ang)
        z = zona_de(x - 210, x + 210, y - 210, y + 210)
        X, Y = PX[z], PY[z]
        U = ((X - x) * c - (Y - y) * sn) / 1.3
        V = -((X - x) * sn + (Y - y) * c) / 1.3
        perfil = np.sqrt(np.clip(1 - (U / 128) ** 2, 0, 1)) * (40 - np.clip(-U, 0, None) * .2)
        cuerpo = (np.abs(U) < 128) & (np.abs(V) <= perfil + 2)
        cuerpo |= poli([(-112, 4), (-160, 34), (-146, 2), (-160, -30), (-112, -5)], U, V)
        cuerpo |= poli([(8, -22), (-44, -76), (-24, -16)], U, V)          # aleta
        piel = col(28, 56, 82) * (.7 + .65 * ruido(U * .8 + 9, V * .8 + 9))[..., None]
        vientre = V < -perfil * .18
        piel[vientre] = col(150, 182, 190)
        piel[vientre & (np.mod(V + U * .04, 8) < 3)] *= .6
        piel += (np.exp(-(perfil - V) / 7) * (perfil > 4))[..., None] * col(56, 140, 150)
        dentro = cuerpo & (Y < 934)
        L.pintar(dentro, piel, rampa("=+*#%@"), ruido(U * 1.5, V * 1.5), z)
        L.pintar(dentro & (np.hypot(U - 84, V - 2) < 5.5), col(235, 250, 255), rampa("@"), .5, z)
    salpicon(L, 90, 928, t - 16.5, 120, 7, claro)
    salpicon(L, 216, 928, t - 18.7, 190, 8, claro)
    g = (t - 19.6) / 2.0
    if 0 < g < 1:                                                # la cola
        x = 440
        y = 915 - math.sin(math.pi * g) * 150
        giro = math.sin(g * 5) * .25
        c, sn = math.cos(giro), math.sin(giro)
        z = zona_de(x - 120, x + 120, y - 110, 940)
        X, Y = PX[z], PY[z]
        U = (X - x) * c + (Y - y) * sn
        V = (X - x) * sn - (Y - y) * c
        aleta = poli([(0, -6), (-26, 18), (-92, 48), (-70, 18), (-30, -16), (-10, -26),
                      (10, -26), (30, -16), (70, 18), (92, 48), (26, 18)], U, V)
        tallo = linea(U, V, (0, -12), (8, -150), 15, 27)
        piel = col(62, 112, 140) * (.7 + .65 * ruido(U + 30, V + 30))[..., None]
        piel += (suave((V - 6) / 34) * 150)[..., None] * col(.5, 1.0, 1.0)
        L.pintar((aleta | tallo) & (Y < 920), piel, rampa("=+*#%@"), ruido(U * 2, V * 2), z)
        grano = ruido(X * 2 + t * 30, Y * 3)
        L.pintar((np.abs(Y - 920) < 7) & (np.abs(X - x) < 62) & (grano > .46), claro, R_ESPUMA, grano, z)


# ───────────────────────────── delfines del amanecer ───────────────────────────
DELFINES = ((25.2, 24, 872, 1), (27.0, 62, 926, 1), (28.0, 520, 862, -1), (29.5, 474, 930, -1),
            (30.6, 30, 884, 1))


def delfines(L, m):
    claro = col(255, 232, 198)
    for i, (inicio, x0, agua, lado) in enumerate(DELFINES):
        f = (m.t - inicio) / 1.5
        salpicon(L, x0, agua, m.t - inicio, 50, 30 + i, claro)
        salpicon(L, x0 + lado * 150, agua, m.t - inicio - 1.45, 60, 50 + i, claro)
        if not 0 < f < 1:
            continue
        x, y = x0 + lado * f * 150, agua - math.sin(math.pi * f) * 124
        ang = math.atan2(math.cos(math.pi * f) * math.pi * 112, 150)
        c, sn = math.cos(ang), math.sin(ang)
        z = zona_de(x - 105, x + 105, y - 105, y + 105)
        X, Y = PX[z], PY[z]
        dx, dy = (X - x) * lado, y - Y
        U, V = (dx * c + dy * sn) / 1.55, (-dx * sn + dy * c) / 1.55
        grosor = 15 * np.sqrt(np.clip(1 - (U / 46) ** 2, 0, 1))
        cuerpo = (np.abs(U) < 46) & (np.abs(V) < grosor)
        cuerpo |= poli([(42, 4), (60, -2), (42, -5)], U, V)
        cuerpo |= poli([(6, 10), (-18, 30), (-12, 9)], U, V)
        cuerpo |= poli([(-40, 3), (-60, 17), (-52, 0), (-60, -15), (-40, -3)], U, V)
        piel = np.where((V < -3)[..., None], col(232, 190, 170), col(66, 68, 108))
        piel = piel + (suave((V - 6) / 9) * 90)[..., None] * col(1.6, 1.0, .5)
        L.pintar(cuerpo & (Y < agua + 4), piel, rampa("+*#%@"), ruido(U * 3, V * 3), z)


# ───────────────────────────── la aldea ────────────────────────────────────────
CASAS = ((392, 8, 30, 27), (452, 14, 44, 38), (515, 6, 34, 30), (424, -14, 24, 21), (492, -22, 27, 23),
         (38, -4, 30, 25), (88, -16, 20, 18))


def aldea(L, m):
    """Casas largas en la orilla, con humo y ventanas encendidas."""
    ver = clave(m.t, [(25.5, 0), (30, 1)])
    if ver <= 0:
        return
    z = (slice(int((HY - 190) // CH), FH), slice(None))
    px, py = PX[z], PY[z]

    def poner(mascara, color, glifos, tono):
        mezcla_ = L.c[z] * (1 - ver) + color * ver
        L.pintar(mascara, mezcla_, glifos, tono, z)

    for lado_x, hasta in ((540, 352), (0, 128)):                 # lengua de tierra
        d = np.abs(px - lado_x) / abs(hasta - lado_x)
        cima = HY - 30 * np.clip(1 - d ** 2, 0, 1) - (ruido(px * 2, py * 0 + 3) - .5) * 9
        tierra = (py > cima) & (d < 1)
        pasto = col(92, 92, 40) * (.55 + ruido(px * 3, py * 3))[..., None]
        poner(tierra, pasto, rampa(";\"'#%" if '"' in IDX else ";'#%"), ruido(px * 5, py * 5))
    for i, (x, sube, ancho, alto) in enumerate(CASAS):
        base = HY - 14 - sube
        muro = (np.abs(px - x) < ancho * .82) & (py > base - alto * .45) & (py <= base + 4)
        tablas = np.where(np.mod(px - x, 8) < 4, 1.0, .68)
        poner(muro, col(112, 64, 38) * tablas[..., None], R_MADERA, .5 * tablas)
        techo = poli([(x - ancho, base - alto * .4), (x - ancho * .5, base - alto), (x + ancho * .5, base - alto),
                      (x + ancho, base - alto * .4)], px, py)
        paja = .6 + .7 * ruido(px * 2.6 + i * 30, py * .8)
        poner(techo, col(150, 104, 52) * paja[..., None], rampa("/\\|#"), ruido(px * 4, py * 4))
        luz = m.t * 7 + i * 3
        brillo = 1 + .18 * math.sin(luz) * math.sin(luz * 2.3)
        for dx in (-ancho * .45, ancho * .45):
            ventana = (np.abs(px - x - dx) < 3.6) & (np.abs(py - base + alto * .2) < 5)
            poner(ventana, col(255, 196, 76) * brillo, rampa("@"), .5)
        puerta = (np.abs(px - x) < 4.5) & (py > base - alto * .3) & (py <= base + 3)
        poner(puerta, col(34, 16, 10), rampa("|"), .5)
        if ancho >= 27:                                          # humo de la chimenea
            sobre = base - alto - py
            curva = x + np.sin(sobre * .045 - m.t * 1.6 + i) * (3 + sobre * .09) + sobre * .22
            grueso = 3 + sobre * .11
            humo = (sobre > 0) & (sobre < 105) & (np.abs(px - curva) < grueso) \
                & (ruido(px * 1.5 - m.t * 12, py * 1.5 + m.t * 26) > .42)
            a = (humo * np.clip(1 - sobre / 105, 0, 1) * .72 * ver)[..., None]
            L.c[z] += a * (col(214, 190, 186) - L.c[z])
            L.g[z][humo & (a[..., 0] > .12)] = IDX['~']
    # almenara encendida en la punta
    bx, by = 362, HY - 24
    poste = (np.abs(px - bx) < 2.4) & (py > by) & (py < HY + 2)
    poner(poste, col(70, 40, 26), rampa("|"), .5)
    lengua = by - 20 - 8 * np.sin(m.t * 11 + px * .5) - 10 * ruido(px * 4, np.full(px.shape, m.t * 34))
    fuego = (np.abs(px - bx) < 9 - np.clip(by - py, 0, None) * .28) & (py < by) & (py > lengua)
    poner(fuego, col(255, 168, 44), rampa("^*#@"), ruido(px * 6, py * 6 + m.t * 60))
    halo = np.exp(-(((px - bx) ** 2 + (py - by + 8) ** 2) / 900))
    L.c[z] += (halo * ver)[..., None] * col(150, 74, 14)


# ───────────────────────────── la orilla ───────────────────────────────────────
def pino(L, m, x, base, alto, semilla, luz_x):
    ancho = alto * .3
    z = zona_de(x - ancho - 8, x + ancho + 8, base - alto - 4, base + 6)
    X, Y = PX[z], PY[z]
    if not X.size:
        return
    k = np.clip((Y - (base - alto)) / (alto * .93), 0, 1)
    viento = math.sin(m.t * 1.2 + semilla) * 5 * (1 - k)
    diente = .5 + .5 * np.mod(k * 9, 1)
    copa = (np.abs(X - x - viento) < ancho * k * diente + 2) & (Y > base - alto) & (Y < base - alto * .07)
    hoja = ruido(X * 2.6 + semilla * 9, Y * 2.6)
    color = col(12, 38, 34) * (.5 + hoja * 1.2)[..., None]
    orilla_luz = suave((np.sign(luz_x - x) * (X - x - viento) / (ancho * k + 3) - .2) * 1.6)
    color += (orilla_luz * .9)[..., None] * col(190, 112, 34)
    L.pintar(copa, color, R_PINO, hoja, z)
    tronco = (np.abs(X - x) < 3 + alto * .012) & (Y >= base - alto * .09) & (Y < base + 4)
    L.pintar(tronco, col(50, 28, 18), rampa("|#"), hoja, z)


def persona(L, m, x, base, escala, saluda, capa):
    z = zona_de(x - 30 * escala, x + 30 * escala, base - 80 * escala, base + 4)
    X, Y = PX[z], PY[z]
    if not X.size:
        return
    U, V = (X - x) / escala, (base - Y) / escala
    grano = ruido(X * 3, Y * 3)
    cuerpo = poli([(-15, 4), (-8, 44), (8, 44), (15, 4)], U, V) | linea(U, V, (-6, 8), (-7, -2), 4) \
        | linea(U, V, (6, 8), (7, -2), 4)
    L.pintar(cuerpo, col(*capa) * (.6 + grano * .8)[..., None], rampa("%#&"), grano, z)
    L.pintar(np.hypot(U, V - 53) < 8.5, col(216, 150, 106), rampa("o0"), grano, z)
    L.pintar((np.hypot(U, V - 56) < 10) & (V > 55), col(152, 140, 136), R_METAL, grano, z)
    mano = (22 + math.sin(m.t * 6 + x) * 7, 66) if saluda else (17, 20)
    L.pintar(linea(U, V, (7, 38), mano, 3.6), col(*capa) * 1.2, rampa("/|"), grano, z)


def fogata(L, m, x, base):
    t = m.t
    z = zona_de(x - 120, x + 120, base - 180, base + 40)
    X, Y = PX[z], PY[z]
    pulso = 1 + .13 * math.sin(t * 9) + .09 * math.sin(t * 23)
    resplandor = np.exp(-(((X - x) / 88) ** 2 + ((Y - base + 16) / 70) ** 2)) * pulso
    L.c[z] += resplandor[..., None] * col(120, 56, 8)
    for a, b in (((-30, 4), (24, -10)), ((30, 4), (-24, -10))):
        L.pintar(linea(X, Y, (x + a[0], base + a[1]), (x + b[0], base + b[1]), 5), col(96, 52, 30),
                 rampa("=#"), ruido(X * 3, Y * 3), z)
    for ancho, alto, color, vel in ((28, 78, col(214, 62, 16), 1.0), (20, 58, col(255, 140, 24), 1.4),
                                    (11, 36, col(255, 232, 130), 1.9)):
        sube = np.clip((base - Y) / alto, 0, 1.4)
        onda = np.sin(Y * .13 + t * 9 * vel) * 7 * sube
        borde = ruido(X * 3.5, Y * 2.2 + t * 130 * vel)
        llama = (np.abs(X - x - onda) < ancho * (1 - sube) * (.6 + borde * .9)) & (Y <= base) & (sube < 1.3)
        L.pintar(llama, color * pulso, rampa("^*#%@"), borde, z)
    r = np.random.default_rng(77)
    a = r.random((34, 3))
    fase = (t * (.35 + a[:, 0] * .5) + a[:, 1]) % 1
    sx = x + (a[:, 2] - .5) * 40 + np.sin(fase * 9 + a[:, 0] * 8) * 14 * fase
    sy = base - 40 - fase * 190
    cx, cy = (sx // CW).astype(int), (sy // CH).astype(int)
    bien = (cx >= 0) & (cx < COLS) & (cy >= 0) & (cy < FILAS)
    L.c[cy[bien], cx[bien]] = col(255, 180, 60) * (1.2 - fase[bien])[:, None]
    L.g[cy[bien], cx[bien]] = IDX['.']


def orilla(L, m):
    """El último capítulo: playa, muelle, gente esperando junto al fuego."""
    llega = clave(m.t, [(31, 0), (35.5, 1)])
    if llega <= 0:
        return
    baja = (1 - llega) * 340
    z = zona_de(0, ANCHO, 640 + baja, ALTO)
    X, Y = PX[z], PY[z]
    if X.size:
        izq = 752 + baja + suave((X - 20) / 250) * 215 + (ruido(X * 1.1, np.full(X.shape, 61)) - .5) * 40
        der = 832 + baja + suave((520 - X) / 190) * 140 + (ruido(X * 1.1, np.full(X.shape, 133)) - .5) * 36
        cima = np.minimum(izq, der)
        tierra = (Y > cima) & (cima < ALTO - 4)
        hondo = np.clip((Y - cima) / 150, 0, 1)
        grano = ruido(X * 2.2, Y * 2.2)
        color = col(92, 66, 48) * (.5 + grano)[..., None] * (1 - hondo * .62)[..., None]
        color += (np.exp(-np.clip(Y - cima, 0, None) / 8) * 1.0)[..., None] * col(150, 96, 38)
        L.pintar(tierra, color, R_ROCA, grano, z)
        espuma = (np.abs(Y - cima + 5 + np.sin(m.t * 2.2 + X * .03) * 4) < 4) & (cima < 955) & (grano > .4)
        L.pintar(espuma, col(255, 232, 210) * (.6 + grano * .5)[..., None], R_ESPUMA, grano, z)
    # muelle de tablas
    for i in range(6):
        x = 520 - i * 30
        y = 812 + baja - i * 5
        zp = zona_de(x - 40, x + 24, y - 24, y + 90)
        X, Y = PX[zp], PY[zp]
        if not X.size:
            continue
        veta = ruido(X * 4 + i * 9, Y * .8)
        poste = (np.abs(X - x) < 5) & (Y > y - 18) & (Y < y + 64)
        L.pintar(poste, col(84, 52, 34) * (.6 + veta)[..., None], rampa("|#"), veta, zp)
        tabla = linea(X, Y, (x, y), (x - 30, y - 5), 6.5)
        L.pintar(tabla, col(146, 98, 58) * (.6 + veta * .8)[..., None], R_MADERA, veta, zp)
    for x, base, alto, sem in ((18, 800, 270, 1), (62, 786, 180, 4), (532, 852, 230, 9), (490, 866, 140, 6),
                               (-6, 905, 200, 2)):
        pino(L, m, x, base + baja, alto, sem, 270)
    fogata(L, m, 142, 850 + baja)
    persona(L, m, 82, 858 + baja, 1.25, False, (78, 46, 40))
    persona(L, m, 206, 888 + baja, 1.3, True, (44, 62, 78))
    persona(L, m, 432, 892 + baja, 1.15, True, (96, 44, 34))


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
        aldea(L, m)                     # antes del mar para que se refleje
        mar(L, m)
        peñascos(L, m)
        flota(L, m)
        navegar(L, m)
        ballena(L, m)
        delfines(L, m)
        primer_plano(L, m)
        orilla(L, m)
        lluvia_y_aves(L, m)
        fugaces_y_nieve(L, m)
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
AMBIENTE = .45          # volumen de mar, viento y lluvia (0 = sin ambiente, 1 = fuerte)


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
    def grave(x, k):                                            # filtrar dos veces quita el siseo
        return media(media(x, k), k)

    for canal in (0, 1):                                        # mar, viento y lluvia
        mar_ = grave(r.standard_normal(n), 90)
        oleaje = .3 + .7 * np.sin(math.tau * T / (3.7 + canal * .5) + canal * 2) ** 2
        viento = grave(r.standard_normal(n), 30) * (.5 + .5 * np.sin(math.tau * T * .23 + canal)) ** 2
        lluvia = grave(r.standard_normal(n), 5)
        s[:, canal] += AMBIENTE * (mar_ * oleaje * (.35 + .95 * tormenta) + viento * .22 * tormenta
                                   + lluvia * .03 * tormenta ** 3)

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
                                (27.3, (-7, 5, 9, 12), 3.0, .040), (29.9, (-12, 0, 4, 7, 16), 4.1, .042),
                                (33.8, (-7, 0, 5, 9), 3.4, .036), (37.0, (-12, 0, 4, 7, 12), 5.0, .040)):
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

    for semi, golpes, en in ((12, 2, 34.2), (9, 1, 35.5), (7, 1, 36.2), (4, 2, 36.9), (7, 1, 38.2),
                             (2, 1, 38.9), (0, 5, 39.6)):
        cuerda(en, semi, golpes * b * .96, .06)
    cuerno(31.4, 7, 1.4, .10)
    cuerno(32.7, 0, 3.0, .12)

    def chapuzon(en, v, pan):
        x = tt(1.1)
        agua = media(r.standard_normal(len(x)), 6)
        meter(en, agua * np.exp(-x * 4) * np.minimum(1, x * 40), v, pan)

    for i, (_, x0, *_resto) in enumerate(PEÑASCOS):             # olas contra las rocas
        for k in range(5):
            en = (math.pi / 2 - i * 2.3) / 2.1 + k * math.tau / 2.1
            if 0 < en < 11:
                chapuzon(en - .15, .34, -.6 if i < 2 else .6)
    chapuzon(16.5, .6, -.6)                                     # la ballena
    chapuzon(18.7, .9, -.3)
    chapuzon(21.4, .45, .6)
    for en, f0, f1, dura, pan in ((15.3, 190, 320, 1.6, -.5), (17.4, 410, 150, 1.9, -.2), (20.0, 160, 260, 2.2, .5)):
        x = tt(dura)                                            # su canto
        f = f0 + (f1 - f0) * (x / dura) + 9 * np.sin(math.tau * 5 * x)
        fase = np.cumsum(f) * math.tau / SR
        canto = (np.sin(fase) + .4 * np.sin(2 * fase)) * np.sin(math.pi * x / dura) ** 2
        meter(en, canto, .07, pan)
        meter(en + .45, canto, .03, -pan)
    for inicio, x0, _agua, lado in DELFINES:
        chapuzon(inicio, .2, x0 / ANCHO * 1.4 - .7)
        chapuzon(inicio + 1.45, .26, (x0 + lado * 150) / ANCHO * 1.4 - .7)
        x = tt(.35)
        silbido = np.sin(np.cumsum(2100 + 1500 * np.sin(math.tau * 4 * x)) * math.tau / SR) * np.sin(math.pi * x / .35)
        meter(inicio + .2, silbido, .035)
    for en, pan in ((13.4, -.5), (14.1, .3), (23.0, .5), (24.6, -.4), (26.9, .2), (33.0, -.6)):
        for k in range(2):                                      # graznidos de cuervo
            x = tt(.19)
            fase = np.cumsum(520 - 900 * x) * math.tau / SR
            voz = np.tanh(3 * np.sin(fase) + 2.4 * r.standard_normal(len(x)) * np.sin(fase * .5))
            meter(en + k * .27, voz * np.sin(math.pi * x / .19), .045, pan)
    for k in range(22):                                         # el barco cruje
        x = tt(.32)
        f = 130 + 60 * r.random() + 90 * x
        cruje = np.sign(np.sin(np.cumsum(f) * math.tau / SR)) * (np.sin(math.tau * 27 * x) > .2)
        meter(.8 + k * .52, media(cruje, 30) * np.sin(math.pi * x / .32), .07, float(r.uniform(-.4, .4)))
    fuego = np.clip((T - 32) / 3, 0, 1)                         # chasquidos de la fogata
    chispas = (r.random(n) > .99955) * r.uniform(-1, 1, n)
    chispas = np.convolve(chispas, np.exp(-np.arange(300) / 45), "same")
    s += ((chispas * .34 + grave(r.standard_normal(n), 120) * .5 * AMBIENTE) * fuego)[:, None] * np.array((1.0, .45))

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


AYUDA = ("ESPACIO  pausa", "← →      retroceder / avanzar 3 s", "1 2 3 4  ir a un capítulo",
         "R        desde el principio", "M        sonido", "F        pantalla completa",
         "S        guardar imagen", "H        esta ayuda", "ESC      salir")


class Reproductor:
    """Lleva el tiempo y mantiene el audio pegado a la imagen."""

    def __init__(self):
        self.t, self.pausa, self.mudo = 0.0, False, False
        self.onda, self.sonido = None, None
        if pygame.mixer.get_init():
            onda = banda_sonora()
            if pygame.mixer.get_init()[2] == 1:
                onda = onda.mean(axis=1).astype(np.int16)
            self.onda = np.ascontiguousarray(onda)

    def sonar(self):
        """Arranca el audio exactamente desde el instante actual."""
        if self.onda is None:
            return
        if self.sonido:
            self.sonido.stop()
        if self.pausa or self.mudo:
            return
        self.sonido = pygame.sndarray.make_sound(np.ascontiguousarray(self.onda[int(self.t * SR):]))
        self.sonido.play()

    def ir(self, t):
        self.t = t % DUR
        self.sonar()

    def avanzar(self, dt):
        if self.pausa:
            return
        self.t += min(dt, .25)
        if self.t >= DUR:
            self.ir(0.0)

    def tecla(self, k):
        if k == pygame.K_SPACE:
            self.pausa = not self.pausa
            self.sonar()
        elif k == pygame.K_m:
            self.mudo = not self.mudo
            self.sonar()
        elif k == pygame.K_r:
            self.ir(0.0)
        elif k == pygame.K_RIGHT:
            self.ir(min(DUR - .1, self.t + 3))
        elif k == pygame.K_LEFT:
            self.ir(max(0.0, self.t - 3))
        elif pygame.K_1 <= k < pygame.K_1 + len(CAPITULOS):
            self.ir(CAPITULOS[k - pygame.K_1])


def panel_ayuda(pantalla, fuente, t):
    ancho, alto = pantalla.get_size()
    renglon = fuente.get_linesize()
    caja = pygame.Surface((ancho - 40, renglon * (len(AYUDA) + 1) + 24), pygame.SRCALPHA)
    caja.fill((4, 8, 16, 215))
    for i, texto in enumerate(AYUDA):
        caja.blit(fuente.render(texto, True, (222, 232, 240)), (16, 12 + i * renglon))
    y = 18 + len(AYUDA) * renglon
    pygame.draw.rect(caja, (70, 82, 100), (16, y, ancho - 72, 5))
    pygame.draw.rect(caja, (240, 180, 80), (16, y, int((ancho - 72) * t / DUR), 5))
    pantalla.blit(caja, (20, 20))


def main():
    ap = argparse.ArgumentParser(description="Saga del norte en caracteres")
    ap.add_argument("--video", action="store_true", help="guardar norte.mp4")
    ap.add_argument("--foto", type=float, metavar="SEG", help="guardar una imagen del segundo indicado")
    args = ap.parse_args()
    if args.video:
        return exportar()
    if args.foto is not None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        pygame.init()
        pygame.display.set_mode((ANCHO, ALTO))
        pygame.image.save(pygame.transform.smoothscale(Escena().render(args.foto), (1080, 1920)), "norte.png")
        print("Listo: norte.png")
        return
    pygame.mixer.pre_init(SR, -16, 2, 1024)
    pygame.init()
    alto = min(ALTO, pygame.display.Info().current_h - 90)
    ventana = (round(ANCHO * alto / ALTO), alto)
    pantalla = pygame.display.set_mode(ventana)
    pygame.display.set_caption(" ")
    pantalla.fill((0, 0, 0))
    pygame.display.flip()
    escena = Escena()
    fuente = pygame.font.Font(pygame.font.match_font("dejavusansmono,liberationmono,monospace"), 14)
    rep = Reproductor()
    completa, ayuda, lienzo = False, False, None
    reloj = pygame.time.Clock()
    rep.sonar()
    reloj.tick()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_h:
                ayuda = not ayuda
            elif e.key == pygame.K_f:
                completa = not completa
                pantalla = pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if completa \
                    else pygame.display.set_mode(ventana)
            elif e.key == pygame.K_s and lienzo:
                nombre = f"norte_{int(rep.t * 10):03d}.png"
                pygame.image.save(lienzo, nombre)
                print("Guardada", os.path.abspath(nombre))
            else:
                rep.tecla(e.key)
        rep.avanzar(reloj.tick(30) / 1000)
        lienzo = escena.render(rep.t)
        ancho_p, alto_p = pantalla.get_size()
        k = min(ancho_p / ANCHO, alto_p / ALTO)
        tam = (round(ANCHO * k), round(ALTO * k))
        pantalla.fill((0, 0, 0))
        pantalla.blit(lienzo if tam == (ANCHO, ALTO) else pygame.transform.smoothscale(lienzo, tam),
                      ((ancho_p - tam[0]) // 2, (alto_p - tam[1]) // 2))
        if ayuda:
            panel_ayuda(pantalla, fuente, rep.t)
        pygame.display.flip()


if __name__ == "__main__":
    main()
