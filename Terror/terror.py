#!/usr/bin/env python3
"""Terror en caracteres: un pasillo, una luz que falla y alguien que se acerca.

Uso:       python3 terror.py              (verlo en ventana)
        python3 terror.py --video      (guarda terror.mp4 para redes; requiere ffmpeg)
Requiere:  pygame y numpy
Teclas:    R reiniciar · ESPACIO pausa · M sonido · ESC salir
Aviso:     tiene destellos y un grito fuerte.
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
DUR = 22.0                       # la historia dura 22 s y se repite
FOCO, CX, HY = 430.0, 270.0, 430.0
FONDO_Z = 14.0                   # distancia de la puerta del fondo

GLIFOS = " .·:'`,;-_~=+*!|/\\()[]<>^vxzXY17#%&@$08"
IDX = {c: i for i, c in enumerate(GLIFOS)}


def rampa(s):
    return np.array([IDX[c] for c in s], np.uint8)


R_MURO = rampa(" .:;!|#%")
R_PIEL = rampa(".:-=+*#%@")
R_PELO = rampa(" |/\\()|!")
R_TELA = rampa(".:;=+x%#")
R_RUIDO = rampa(" .:-+*#%@$&")


def col(r, g, b):
    return np.array((r, g, b), np.float32)


def suave(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def _textura(n=256):
    r = np.random.default_rng(31)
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


def poli(pts):
    m = np.zeros(PX.shape, bool)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    z = (slice(max(0, int(min(ys) // CH) - 1), max(0, min(FILAS, int(max(ys) // CH) + 2))),
         slice(max(0, int(min(xs) // CW) - 1), max(0, min(COLS, int(max(xs) // CW) + 2))))
    x, y = PX[z], PY[z]
    d = np.zeros(x.shape, bool)
    for (a, b), (c, e) in zip(pts, pts[-1:] + pts[:-1]):
        if b != e:
            d ^= ((b > y) != (e > y)) & (x < (c - a) * (y - b) / (e - b) + a)
    m[z] = d
    return m


def elip(cx, cy, rx, ry):
    return ((PX - cx) / rx) ** 2 + ((PY - cy) / ry) ** 2 <= 1


def trazo(x1, y1, x2, y2, g1, g2):
    dx, dy = x2 - x1, y2 - y1
    d = math.hypot(dx, dy) or 1
    nx, ny = -dy / d, dx / d
    g1, g2 = max(g1, 2.1), max(g2, 2.1)
    return poli([(x1 + nx * g1, y1 + ny * g1), (x2 + nx * g2, y2 + ny * g2),
                 (x2 - nx * g2, y2 - ny * g2), (x1 - nx * g1, y1 - ny * g1)])


class Lienzo:
    def __init__(self):
        self.c = np.zeros((FILAS, COLS, 3), np.float32)
        self.g = np.zeros((FILAS, COLS), np.uint8)

    def pintar(self, m, color, glifos, tono):
        self.c[m] = color[m] if getattr(color, "ndim", 1) == 3 else color
        v = tono[m] if isinstance(tono, np.ndarray) else np.full(int(m.sum()), tono)
        self.g[m] = glifos[(np.clip(v, 0, .999) * len(glifos)).astype(np.int32)]


# ───────────────────────────── el pasillo (3D) ─────────────────────────────────
CUADROS = [(-1, 3.2), (1, 4.9), (-1, 8.6), (1, 10.6), (-1, 13.9), (1, 15.8)]      # lado, posición z
PUERTAS = [(1, 2.4), (-1, 5.6), (1, 7.6), (-1, 11.2), (1, 13.0), (-1, 16.6)]


def pasillo(L, avance, luz_foco, linterna, ojos_rojos, puerta_abre, mirada):
    """Perspectiva de un punto: cada celda calcula qué superficie está viendo."""
    dx = (PX - CX) / FOCO
    dy = (HY - PY) / FOCO
    fin = FONDO_Z - avance
    lejos = np.full(PX.shape, 1e9, np.float32)
    z_muro = 1.0 / np.maximum(np.abs(dx), 1e-4)              # paredes en x = ±1
    z_piso = np.where(dy < 0, 1.0 / np.maximum(-dy, 1e-4), lejos)
    z_techo = np.where(dy > 0, 1.35 / np.maximum(dy, 1e-4), lejos)
    z = np.minimum(np.minimum(z_muro, z_piso), np.minimum(z_techo, fin))
    cual = np.where(z == fin, 3, np.where(z == z_muro, 0, np.where(z == z_piso, 1, 2)))
    mundo_z = z + avance
    X, Y = dx * z, dy * z
    base = np.zeros((FILAS, COLS, 3), np.float32)
    tono = np.zeros(PX.shape, np.float32)

    # paredes: papel tapiz viejo y zócalo de madera
    m = cual == 0
    raya = np.mod(mundo_z * 3.2, 1) < .22
    mancha = ruido(mundo_z * 41 + np.sign(dx) * 90, Y * 47)
    moho = suave((ruido(mundo_z * 19, Y * 23 + 60) - .52) * 5)
    papel = col(128, 112, 90) * (.62 + .6 * mancha)[..., None]
    papel[raya] *= .68
    papel = papel * (1 - moho[..., None] * .65) + col(30, 36, 24) * moho[..., None] * .65
    base[m] = papel[m]
    tono[m] = (.25 + mancha * .5 + raya * .25)[m]
    bajo = m & (Y < -.34)
    tabla = np.mod(mundo_z * 2.4, 1)
    madera = col(78, 46, 30) * (.7 + .5 * ruido(mundo_z * 90, Y * 12))[..., None]
    madera[(tabla < .09) | (np.abs(Y + .34) < .035)] *= .45
    base[bajo] = madera[bajo]
    tono[bajo] = np.where(tabla < .09, .9, .45)[bajo]

    # piso de duela y techo
    m = cual == 1
    veta = ruido(X * 60, mundo_z * 9)
    junta = (np.mod(X * 3.3, 1) < .07) | (np.mod(mundo_z * .9 + np.floor(X * 3.3) * .37, 1) < .025)
    piso = col(96, 62, 40) * (.55 + .8 * veta)[..., None]
    piso[junta] *= .35
    alfombra = np.abs(X) < .42
    piso[alfombra] = (col(92, 18, 22) * (.6 + .7 * ruido(X * 130, mundo_z * 130))[..., None])[alfombra]
    piso[alfombra & (np.abs(np.abs(X) - .34) < .028)] = col(128, 92, 44)
    base[m] = piso[m]
    tono[m] = (.2 + veta * .6)[m]
    m = cual == 2
    techo = col(70, 64, 58) * (.55 + .8 * ruido(X * 23, mundo_z * 17))[..., None]
    techo[np.mod(mundo_z * .8, 1) < .09] *= .4
    base[m] = techo[m]
    tono[m] = .25

    # pared del fondo y su puerta
    m = cual == 3
    base[m] = (col(100, 86, 70) * (.6 + .6 * ruido(X * 37, Y * 37))[..., None])[m]
    tono[m] = .4
    hoja = m & (np.abs(X) < .48) & (Y < .62)
    base[hoja] = (col(70, 38, 24) * (.7 + .5 * ruido(X * 140, Y * 14))[..., None])[hoja]
    base[hoja & ((np.abs(np.abs(X) - .24) < .025) | (np.abs(Y - .1) < .025))] *= .4
    tono[hoja] = .6
    hueco = hoja & (X > .48 - puerta_abre * .9)
    base[hueco] = col(2, 1, 2)
    tono[hueco] = 0
    base[m & (np.hypot(X - .34, Y + .22) < .045) & ~hueco] = col(190, 150, 70)

    # puertas laterales
    pared = cual == 0
    lado = np.sign(dx)
    for s, pz in PUERTAS:
        rz = mundo_z - pz
        marco = pared & (lado == s) & (rz > -.08) & (rz < 1.08) & (Y < .72)
        base[marco] = col(52, 32, 22)
        tono[marco] = .75
        dentro = marco & (rz > .05) & (rz < .95) & (Y < .62)
        v = col(64, 36, 24) * (.6 + .6 * ruido(rz * 150, Y * 11 + pz * 30))[..., None]
        base[dentro] = v[dentro]
        tono[dentro] = .45
        base[dentro & ((np.abs(rz - .5) < .02) | (np.abs(Y - .12) < .02) | (np.abs(Y + .45) < .02))] *= .4
        base[dentro & (np.abs(rz - .83) < .035) & (np.abs(Y + .2) < .035)] = col(200, 160, 80)

    # retratos antiguos: los ojos siguen a la cámara
    brillo_ojos = np.zeros(PX.shape, bool)
    for i, (s, pz) in enumerate(CUADROS):
        rz = mundo_z - pz
        marco = pared & (lado == s) & (rz > 0) & (rz < .8) & (Y > -.12) & (Y < .66)
        if not marco.any():
            continue
        base[marco] = col(150, 112, 48) * 1.0
        tono[marco] = .85
        lienzo = marco & (rz > .08) & (rz < .72) & (Y > -.05) & (Y < .59)
        base[lienzo] = col(34, 28, 24)
        tono[lienzo] = .2
        rostro = lienzo & (((rz - .4) / .17) ** 2 + ((Y - .34) / .18) ** 2 < 1)
        busto = lienzo & (((rz - .4) / .3) ** 2 + ((Y + .08) / .24) ** 2 < 1)
        base[busto] = col(20, 14, 18)
        base[rostro] = (col(176, 156, 132) * (.7 + .5 * ruido(rz * 120, Y * 120 + i * 9))[..., None])[rostro]
        tono[rostro] = .55
        for ox in (.34, .47):
            cuenca = rostro & (((rz - ox) / .045) ** 2 + ((Y - .37) / .038) ** 2 < 1)
            base[cuenca] = col(14, 6, 8)
            pupila = rostro & (np.abs(rz - ox - mirada * .022) < .017) & (np.abs(Y - .37) < .017)
            base[pupila] = col(255, 40, 30) if ojos_rojos else col(215, 205, 185)
            tono[pupila] = .9
            if ojos_rojos:
                brillo_ojos |= pupila
        boca = rostro & (np.abs(rz - .4) < .06) & (np.abs(Y - .25 - (rz - .4) ** 2 * (6 if ojos_rojos else -3)) < .012)
        base[boca] = col(30, 8, 10)

    # luz: foco colgante + linterna de mano + oscuridad con la distancia
    zf = max(1.2, 6.2 - avance)
    d_foco = X ** 2 * .7 + (Y - 1.0) ** 2 * .45 + (z - zf) ** 2 * .2
    lx, ly = linterna
    cono = np.exp(-(((PX - lx) / 185) ** 2 + ((PY - ly) / 250) ** 2) ** 1.6)
    luz = (luz_foco * 1.05 * np.exp(-d_foco * .55) + cono * 1.15 * np.exp(-z * .17) + .045 * np.exp(-z * .05))
    calida = col(.86, .94, .88)             # luz enferma, verdosa
    L.c[:] = base * luz[..., None] * calida
    L.c += (np.exp(-z * .5) * .0 + np.clip((z - 8) / 14, 0, 1))[..., None] * col(3, 5, 9)
    L.c[brillo_ojos] = col(255, 34, 24)
    L.g[:] = R_MURO[(np.clip(tono, 0, .999) * len(R_MURO)).astype(np.int32)]
    L.g[luz < .11] = IDX['.']
    L.g[brillo_ojos] = IDX['@']

    # el foco y su cable
    if zf > 1.3:
        sx, sy = CX, HY - FOCO * .86 / zf
        cable = (np.abs(PX - sx) < 2.5) & (PY > HY - FOCO * 1.35 / zf) & (PY < sy)
        L.pintar(cable, col(30, 26, 22), rampa("|"), .5)
        bombilla = elip(sx, sy, max(5, 30 / zf), max(7, 40 / zf))
        L.pintar(bombilla, col(255, 232, 170) * max(.12, luz_foco), rampa("@"), .5)
        halo = np.exp(-((PX - sx) ** 2 + (PY - sy) ** 2) / (60 / zf * 6) ** 2)
        L.c += halo[..., None] * col(80, 74, 46) * luz_foco


# ───────────────────────────── ella ────────────────────────────────────────────
def figura(L, t, z, brazo, tension, luz):
    """Vestido pálido, pelo negro sobre la cara, brazos demasiado largos."""
    u = FOCO / z                                    # píxeles por metro
    tic = 1.0 if math.sin(t * 2.9) + math.sin(t * 7.7) > 1.25 else 0.0
    cx = CX + math.sin(t * .9) * u * .02
    suelo = HY + u * 1.0
    P = lambda x, y: (cx + x * u, suelo - y * u)
    k = luz * (1.15 if z < 4 else 1.0)

    sombra = elip(cx, suelo, .34 * u, .06 * u)
    L.c[sombra] *= .25

    pliegues = np.sin((PX - cx) / max(3.0, u * .028) + ruido(PX * .7, PY * .2) * 4)
    tela = col(196, 190, 180) * (.55 + .3 * pliegues + .3 * ruido(PX * 1.3, PY * 1.1))[..., None]
    caida = np.clip((suelo - PY) / (u * 1.4), 0, 1)
    tela *= (.3 + .8 * caida)[..., None] * k
    borde_bajo = [P(.27 - i * .06, .12 + (.07 if i % 2 else 0) + math.sin(t * 3 + i) * .012) for i in range(10)]
    vestido = poli([P(-.15, 1.40), P(.15, 1.40), P(.17, 1.05), P(.29, .14)] + borde_bajo + [P(-.29, .14), P(-.17, 1.05)])
    L.pintar(vestido, tela, R_TELA, .5 + pliegues * .4)

    piel = col(174, 168, 160) * k
    for s in (-1, 1):
        sube = brazo if s == 1 else brazo * .55
        codo = P(s * (.27 + sube * .05), .96 + sube * .22)
        mano = P(s * (.29 - sube * .13), .48 + sube * .68)
        hombro = P(s * .14, 1.36)
        L.pintar(trazo(*hombro, *codo, .045 * u, .03 * u), col(150, 144, 138) * k, R_TELA, .6)
        L.pintar(trazo(*codo, *mano, .027 * u, .02 * u), piel, R_PIEL, .5)
        for d in range(-2, 3):                      # dedos largos
            punta = (mano[0] + d * .032 * u + math.sin(t * 9 + d) * u * .006, mano[1] + (.2 - abs(d) * .025) * u)
            L.pintar(trazo(*mano, *punta, .011 * u, .005 * u), piel * .92, R_PIEL, .35)
    for s in (-1, 1):                               # pies que no tocan el piso
        L.pintar(trazo(*P(s * .08, .2), *P(s * .07, .02), .032 * u, .016 * u), piel * .7, R_PIEL, .4)

    ladeo = tension * .12 + tic * .07
    hx, hy = P(ladeo, 1.54 - abs(ladeo) * .2)
    cabeza = elip(hx, hy, .115 * u, .15 * u)
    L.pintar(cabeza, piel, R_PIEL, .6)
    negro = col(9, 7, 9)
    hebra = ruido((PX - hx) * 130 / max(u * .45, 1) + 40, (PY - hy) * 9 / max(u * .45, 1))
    brillo = negro + (suave((hebra - .58) * 4) * 58 * k)[..., None] * col(.85, .85, 1.0)
    pelo = poli([(hx - .1 * u, hy - .14 * u), (hx, hy - .185 * u), (hx + .11 * u, hy - .13 * u),
                 (hx + .17 * u, hy + .14 * u), (hx + .2 * u, hy + .56 * u), (hx + .09 * u, hy + .42 * u),
                 (hx + .04 * u, hy + .6 * u), (hx + .025 * u, hy + .02 * u), (hx - .015 * u, hy - .08 * u),
                 (hx - .045 * u, hy + .05 * u), (hx - .06 * u, hy + .66 * u), (hx - .11 * u, hy + .44 * u),
                 (hx - .2 * u, hy + .58 * u), (hx - .16 * u, hy + .12 * u)])
    L.pintar(pelo, brillo, R_PELO, hebra)
    ox, oy = hx + .012 * u, hy - .012 * u           # un ojo asoma entre el pelo
    cuenca = elip(ox, oy, max(3.0, .028 * u), max(3.0, .024 * u))
    L.pintar(cuenca, col(6, 2, 3), R_PIEL, 0.0)
    pupila = elip(ox, oy, max(2.2, .009 * u), max(3.1, .009 * u))
    L.pintar(pupila, col(255, 250, 235), R_PIEL, .99)
    if tension > .6:
        boca = elip(hx - .005 * u, hy + .085 * u, .022 * u, .045 * u)
        L.pintar(boca & ~pelo, col(12, 2, 4), R_PIEL, .1)


# ───────────────────────────── el susto ────────────────────────────────────────
def rostro(L, t, s):
    """Primer plano de su cara. `s` es la escala (crece hacia la cámara)."""
    X = (PX - 270) / (s * 300)
    Y = (PY - 470) / (s * 300)
    grano = ruido((X + 3) * 120, (Y + 3) * 120)
    arruga = ruido((X + 3) * 46 + 80, (Y + 3) * 30)
    # forma de la cara: ancha arriba, mentón alargado
    ancho = .80 - .26 * suave(Y / 1.3) - .06 * suave(-Y - .6)
    alto = np.where(Y < 0, 1.06, 1.42)
    r = (X / ancho) ** 2 + (Y / alto) ** 2
    cara = r < 1
    volumen = np.sqrt(np.clip(1 - r, 0, 1))
    luz = .22 + .9 * volumen + .25 * np.exp(-(X ** 2 * 26 + (Y - .12) ** 2 * 5)) - .25 * np.clip(-Y - .2, 0, 1)
    for lado in (-1, 1):                               # pómulos hundidos
        luz -= .42 * np.exp(-(((X - lado * .5) / .17) ** 2 + ((Y - .42 - lado * X * .3) / .26) ** 2))
    piel = col(170, 170, 158) * (np.clip(luz - .1, 0, .92) * (.62 + .7 * grano))[..., None]
    piel = piel - (suave((arruga - .55) * 5) * 62)[..., None] * col(.7, 1, 1)
    grieta = np.abs(ruido((X + 3) * 17 + Y * 9, (Y + 3) * 23) - .5) < .014
    piel[grieta & (np.abs(X) + np.abs(Y) > .5)] *= .35
    L.c[:] = col(0, 0, 0)
    L.g[:] = 0
    L.pintar(cara, np.clip(piel, 0, 255), R_PIEL, np.clip(luz * .85 + grano * .2, 0, 1))

    # cuencas negras con pupilas diminutas
    for lado in (-1, 1):
        ex, ey = lado * .33, -.26
        deforma = ruido((X + 3) * 60, (Y + 3) * 60) * .09
        d = np.hypot((X - ex) / .235, (Y - ey - lado * (X - ex) * .25) / .2) + deforma
        ojera = np.exp(-((d - 1.05) / .28) ** 2)
        L.c *= 1 - (ojera * .72)[..., None] * col(.7, .95, .95)
        hueco = d < 1
        L.pintar(hueco, col(4, 0, 2), R_PIEL, .0)
        tiembla_x = math.sin(t * 41 + lado) * .006
        tiembla_y = math.cos(t * 37) * .006
        dp = np.hypot(X - ex + tiembla_x - lado * .012, Y - ey + tiembla_y)
        L.pintar(dp < .036, col(255, 250, 238), rampa("@"), .5)
        L.c += (np.exp(-(dp / .07) ** 2) * hueco)[..., None] * col(120, 40, 30)
        for j in range(3):                              # lágrimas negras
            gx = ex + (j - 1) * .075 + np.sin(Y * 19 + j * 2) * .014
            largo = .36 + .3 * ((j * 37 + (lado > 0) * 11) % 7) / 7 + min(.25, max(0, t) * .1)
            hilo = (np.abs(X - gx) < .017 * np.clip(1.3 - (Y - ey) / largo, .3, 1)) & (Y > ey + .16) & (Y < ey + largo) & cara
            L.pintar(hilo, col(12, 4, 8), rampa("!|"), .5)
    nariz = cara & (((np.abs(X) - .055) / .032) ** 2 + ((Y - .18) / .06) ** 2 < 1)
    L.pintar(nariz, col(22, 6, 8), R_PIEL, .1)

    # boca demasiado abierta, con dientes
    abre = .30 + .16 * suave(t / .35) + .025 * math.sin(t * 33)
    bx = X / (.34 + .03 * math.sin(t * 27))
    by = (Y - .68 + bx ** 2 * .1) / abre
    jag = (ruido((X + 3) * 90, (Y + 3) * 40) - .5) * .14
    b = bx ** 2 + by ** 2 + jag
    labios = (b < 1.32) & (b >= 1) & cara
    L.c[labios] *= col(.55, .2, .2)
    boca = b < 1
    garganta = col(70, 4, 10) * np.clip(1 - np.hypot(bx, by - .2) * 1.15, 0, 1)[..., None]
    L.pintar(boca, garganta + col(5, 0, 1), R_PIEL, np.clip(.3 - np.hypot(bx, by), 0, 1))
    for arriba in (True, False):
        n = 13 if arriba else 11
        fase = np.mod(bx * n * .5 + (.25 if arriba else .7), 1)
        punta = 1 - np.abs(fase - .5) * 2
        variar = .65 + .7 * ruido(np.floor(bx * n * .5 + 20) * 37, np.full(PX.shape, 9 if arriba else 90))
        orilla = np.sqrt(np.clip(1 - bx ** 2, 0, 1))
        largo = (.16 + .36 * punta) * variar
        diente = boca & (np.abs(bx) < .92) & (fase > .1) & (fase < .9)
        diente &= (by < -orilla + largo) if arriba else (by > orilla - largo * .85)
        marfil = col(214, 204, 166) * (.55 + .6 * grano)[..., None] * (1 - np.abs(bx) * .55)[..., None]
        L.pintar(diente, marfil, rampa("#%8"), grano)

    # pelo negro en mechones que enmarcan y cruzan la cara
    ondea = np.sin(Y * 3.1 + t * 5) * .025
    hebra = ruido((X + ondea + 3) * 150, Y * 9 + X * 4)
    cortina = (np.abs(X + ondea) > .56 + .12 * np.sin(Y * 2.3 + X) - .09 * (Y < -.5)) | (Y < -.93 + .17 * hebra)
    mechon = vacio = np.zeros(PX.shape, bool)
    for x0, curva, gr, hasta in ((-.2, -.16, .03, .9), (.12, .3, .018, 1.6), (-.46, .1, .05, 1.7), (.5, -.08, .042, 1.5), (.02, -.5, .012, .3)):
        centro = x0 + curva * (Y + 1) ** 2 * .22 + np.sin(Y * 7 + x0 * 20 + t * 6) * .012
        mechon = mechon | ((np.abs(X - centro) < gr * (1 + (hebra - .5))) & (Y < hasta))
    pelo = (cortina & (hebra > .24)) | (mechon & (hebra > .3))
    color = col(5, 4, 6) + (suave((hebra - .62) * 4) * 62)[..., None] * col(.9, .9, 1.05)
    L.pintar(pelo, color, R_PELO, hebra)
    L.c *= (1 - .55 * suave((np.hypot(X * .8, Y * .62) - .62) * 1.7))[..., None]


def mano(L, cx, cy, s, giro, alfa):
    """Huella de una mano en el vidrio de la pantalla."""
    c, sn = math.cos(giro), math.sin(giro)
    R = lambda x, y: (cx + (x * c - y * sn) * s, cy + (x * sn + y * c) * s)
    m = np.zeros(PX.shape, bool)
    palma = [R(-30, -12), R(-8, -24), R(22, -20), R(32, 4), R(22, 38), R(-6, 46), R(-26, 26)]
    m |= poli(palma)
    for x0, y0, x1, y1, g in ((-30, 4, -62, -26, 9), (-22, -18, -34, -70, 8), (-3, -24, -5, -86, 8.5),
                              (15, -22, 24, -78, 8), (29, -8, 46, -52, 7)):
        m |= trazo(*R(x0, y0), *R(x1, y1), g * s, g * .75 * s)
        px, py = R(x1, y1)
        m |= elip(px, py, g * s, g * 1.15 * s)
    textura = ruido(PX * 2.2, PY * 2.2)
    m &= textura > .3
    L.c[m] = L.c[m] * (1 - alfa) + col(150, 164, 170) * (.5 + textura[m])[:, None] * alfa * .9
    L.g[m] = R_PIEL[(np.clip(textura[m] - .25, 0, .99) * len(R_PIEL)).astype(np.int32)]


# ───────────────────────────── guion ───────────────────────────────────────────
APARICIONES = [(4.45, 7.0, 11.0, 0.0, 0.0), (7.45, 9.6, 6.4, 0.0, .25), (10.05, 11.8, 3.7, .2, .7), (12.2, 13.6, 2.05, 1.0, 1.0)]
APAGONES = [(4.0, 4.45), (7.0, 7.45), (9.6, 10.05), (11.8, 12.2)]


class Escena:
    def __init__(self):
        ruta = pygame.font.match_font("dejavusansmono,liberationmono,consolas,menlo", bold=True)
        fuente = pygame.font.Font(ruta, 7)
        self.atlas = np.zeros((len(GLIFOS), CH, CW), np.float32)
        for i, c in enumerate(GLIFOS):
            s = fuente.render(c, True, (255, 255, 255), (0, 0, 0))
            celda = pygame.Surface((CW, CH))
            celda.blit(s, ((CW - s.get_width()) // 2, (CH - s.get_height()) // 2))
            self.atlas[i] = pygame.surfarray.array3d(celda)[:, :, 0].T / 255
        self.atlas = np.clip(self.atlas * 1.4, 0, 1)
        yy, xx = np.mgrid[0:ALTO, 0:ANCHO]
        d = ((xx / ANCHO - .5) * 1.4) ** 2 + ((yy / ALTO - .5) * 1.15) ** 2
        self.viñeta = (np.clip(1.15 - d * 1.05, .1, 1) * 128)[..., None].astype(np.int16)
        self.r = np.random.default_rng(0)

    def componer(self, L):
        color = np.clip(L.c, 0, 255)
        alfa = self.atlas[L.g].transpose(0, 2, 1, 3).reshape(ALTO, ANCHO, 1)
        grande = lambda a: np.repeat(np.repeat(a, CH, 0), CW, 1)
        base = grande(color * .72)
        img = base + (grande(np.minimum(color * 1.42, 255)) - base) * alfa
        lienzo = pygame.surfarray.make_surface(img.astype(np.uint8).swapaxes(0, 1))
        halo = pygame.surfarray.make_surface(np.clip((color - 150) * 1.8, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 80), (6, 130)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            difuso = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            difuso.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(difuso, (0, 0), special_flags=pygame.BLEND_ADD)
        return lienzo

    def pelicula(self, lienzo, falla, fundido):
        """Grano, viñeta, color separado y saltos de imagen."""
        a = pygame.surfarray.array3d(lienzo).swapaxes(0, 1).astype(np.int16)
        d = 1 + int(falla * 14)
        a[:, :, 0] = np.roll(a[:, :, 0], d, 1)
        a[:, :, 2] = np.roll(a[:, :, 2], -d, 1)
        for _ in range(int(falla * 14)):
            y = int(self.r.integers(0, ALTO - 44))
            h = int(self.r.integers(4, 40))
            a[y:y + h] = np.roll(a[y:y + h], int(self.r.integers(-70, 70) * falla), 1)
        grano = self.r.integers(-10, 11, (ALTO // 2, ANCHO // 2), dtype=np.int16)
        a += np.repeat(np.repeat(grano, 2, 0), 2, 1)[..., None]
        a = (np.clip(a, 0, 255) * self.viñeta) >> 7
        a = (np.clip(a, 0, 255) * int(fundido * 256)) >> 8 if fundido < 1 else np.clip(a, 0, 255)
        return pygame.surfarray.make_surface(a.astype(np.uint8).swapaxes(0, 1))

    def render(self, t):
        t %= DUR
        L = Lienzo()
        falla, temblor = 0.0, 0.0
        fundido = min(1.0, t / 1.2, (DUR - t) / .8)
        linterna = (270 + math.sin(t * 1.3) * 34 + math.sin(t * 3.7) * 9, 500 + math.sin(t * .9) * 46)
        apagado = any(a <= t < b for a, b in APAGONES)

        if t < 13.6:                                                   # el pasillo
            avance = t * .11
            parpadeo = 1.0 if math.sin(t * 13) + math.sin(t * 29.7) > -1.45 else .25
            rojo = t >= 10.05
            pasillo(L, avance, parpadeo, linterna, rojo, suave((t - 2) / 8) * .75, math.sin(t * .8))
            for inicio, fin, z, brazo, tension in APARICIONES:
                if inicio <= t < fin:
                    figura(L, t, z - (t - inicio) * .12, brazo, tension, min(1.0, .45 + .55 * parpadeo))
                    if t - inicio < .35:
                        falla = .8 * (1 - (t - inicio) / .35)
            if t >= 12.2:
                L.c = L.c * col(1.18, .66, .66)
                temblor = 3 * suave((t - 12.2) / 1.4)
            if apagado:
                L.c *= .02
                falla = .25
        elif t < 15.3:                                                 # oscuridad total
            u = (t - 13.6) / 1.7
            L.g[:] = 0
            if not 1.05 < t - 13.6 < 1.2 and t > 14.0:
                sep, r = 15 + u * u * 40, 3 + u * u * 7
                for s in (-1, 1):
                    d = np.hypot(PX - 270 - s * sep, PY - 410)
                    L.pintar(d < r, col(255, 245, 230), rampa("@"), .5)
                    L.c += np.exp(-(d / (r * 3)) ** 2)[..., None] * col(70, 12, 8)
        elif t < 17.6:                                                 # susto
            u = t - 15.3
            s = 1.0 + .42 * suave(u / .16) - .1 * suave((u - .16) / .3) + u * .12
            rostro(L, u, s)
            if .55 < u < .67 or 1.45 < u < 1.57:
                L.c = L.c[..., ::-1] * 0 + L.c.mean(axis=2, keepdims=True) * col(1.5, .15, .12)
            temblor = 16 * max(.25, 1 - u * .5)
            falla = .7 if u < .2 else .12 + (.8 if 1.9 < u else 0)
        elif t < 18.1:                                                 # estática
            n = ruido(PX * 7 + self.r.integers(0, 255), PY * 7 + self.r.integers(0, 255))
            L.c[:] = (suave((n - .35) * 3) * 165)[..., None] * col(.9, .92, 1)
            L.g[:] = R_RUIDO[(n * (len(R_RUIDO) - 1)).astype(np.int32)]
            falla = .9
        else:                                                          # vacío... o no
            avance = 2.0 + (t - 18.1) * .05
            parpadeo = 1.0 if math.sin(t * 9) + math.sin(t * 23) > -1.2 else .15
            pasillo(L, avance, parpadeo * .8, linterna, True, 1.0, 0.0)
            if t > 19.4:
                mano(L, 138, 560, 1.45, -.3, min(1, (t - 19.4) * 6) * .85)
            if t > 20.15:
                mano(L, 404, 330, 1.25, .35, min(1, (t - 20.15) * 6) * .8)
                falla = max(0, .5 - (t - 20.15) * 2)
            if 21.0 < t < 21.3:                                        # un último vistazo
                rostro(L, .5, 1.9)
                L.c *= .5
                falla = .6

        lienzo = self.componer(L)
        lienzo = self.pelicula(lienzo, falla, max(0.0, fundido))
        if temblor:
            lienzo.scroll(int(self.r.uniform(-temblor, temblor)), int(self.r.uniform(-temblor, temblor) * .6))
        return lienzo


# ───────────────────────────── sonido ──────────────────────────────────────────
SR = 44100


def banda_sonora():
    """22 segundos sincronizados con la imagen."""
    n = int(SR * DUR)
    s = np.zeros(n)
    r = np.random.default_rng(66)
    T = np.arange(n) / SR

    def meter(en, onda, v=1.0):
        i = int(en * SR)
        largo = min(len(onda), n - i)
        s[i:i + largo] += onda[:largo] * v

    def tt(seg):
        return np.arange(int(SR * seg)) / SR

    def suavizar(x, k):
        return np.convolve(x, np.ones(k) / k, "same")

    calla = 1 - ((T > 13.6) & (T < 15.3)) * .97
    zumbido = (np.sin(math.tau * 43 * T) + np.sin(math.tau * 46.2 * T) + .4 * np.sin(math.tau * 87 * T)) * .07
    s += zumbido * (.5 + T / DUR) * calla
    s += suavizar(r.standard_normal(n), 160) * .5 * calla

    x = tt(.05)
    tic = r.standard_normal(len(x)) * np.exp(-x * 160) + np.sin(math.tau * 1900 * x) * np.exp(-x * 220)
    for k in range(13):                                        # reloj
        meter(.6 + k, tic, .09 if k % 2 else .13)
    x = tt(.22)
    latido = np.sin(math.tau * 52 * x) * np.exp(-x * 17)
    en = 7.2
    while en < 13.5:                                           # latidos cada vez más rápidos
        meter(en, latido, .5)
        meter(en + .18, latido, .34)
        en += max(.42, 1.1 - (en - 7.2) * .12)
    x = tt(.12)
    golpe = suavizar(r.standard_normal(len(x)), 30) * np.exp(-x * 40) * 2
    for a, _ in APAGONES:                                      # chispazo al irse la luz
        meter(a, r.standard_normal(int(SR * .08)) * np.exp(-tt(.08) * 45), .25)
        meter(a + .05, golpe, .7)
    for i, (inicio, *_) in enumerate(APARICIONES):             # golpe de cuerdas al verla
        x = tt(1.5)
        cuerdas = sum(np.sin(math.tau * f * x + 3 * np.sin(math.tau * 6.5 * x)) for f in (622, 659, 932, 987))
        meter(inicio, cuerdas * np.exp(-x * 2.6) * np.minimum(1, x / .01), .045 + i * .018)
        x = tt(.9)
        meter(inicio, np.sin(math.tau * (60 - 18 * x) * x) * np.exp(-x * 4), .5)
    x = tt(3.4)                                                # susurros
    susurro = np.diff(r.standard_normal(len(x) + 1)) * np.maximum(0, np.sin(math.tau * 3.3 * x)) ** 3
    meter(10.2, susurro * np.sin(math.pi * x / 3.4), .09)
    x = tt(1.3)                                                # respiración en la oscuridad
    meter(14.0, suavizar(r.standard_normal(len(x)), 12) * np.sin(math.pi * x / 1.3) ** 2, .28)

    x = tt(2.5)                                                # EL GRITO
    f = 820 + 520 * np.minimum(1, x * 6) - 190 * x + 70 * np.sin(math.tau * 31 * x)
    fase = np.cumsum(f) * math.tau / SR
    grito = sum(np.sin(fase * m + 2.5 * np.sin(fase * .51)) / m for m in (1, 2, 3, 5))
    grito += r.standard_normal(len(x)) * .9 + np.sign(np.sin(fase * .5)) * .4
    env = np.minimum(1, x / .012) * np.clip((2.5 - x) / .35, 0, 1) * (1 - .25 * x / 2.5)
    meter(15.3, np.tanh(grito * 1.6) * env, .72)
    meter(15.3, np.sin(math.tau * 41 * tt(1.6)) * np.exp(-tt(1.6) * 2), .8)
    meter(17.6, r.standard_normal(int(SR * .5)), .2)          # estática
    for en in (19.4, 20.15):                                   # manotazos en el vidrio
        x = tt(.45)
        meter(en, (np.sin(math.tau * 75 * x) + suavizar(r.standard_normal(len(x)), 18) * 2) * np.exp(-x * 14), .8)
    meter(21.0, np.tanh(grito[:int(SR * .3)] * 1.6), .4)
    s *= np.minimum(1, T / .5) * np.minimum(1, (DUR - T) / .5)
    return (np.clip(s, -1, 1) * 30000).astype(np.int16)


def exportar(destino="terror.mp4"):
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.init()
    pygame.display.set_mode((ANCHO, ALTO))
    escena = Escena()
    with tempfile.TemporaryDirectory() as tmp:
        audio = os.path.join(tmp, "a.wav")
        with wave.open(audio, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(banda_sonora().tobytes())
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                               "-s", f"{ANCHO}x{ALTO}", "-r", "30", "-i", "-", "-i", audio,
                               "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-crf", "24",
                               "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", destino], stdin=subprocess.PIPE)
        total = int(DUR * 30)
        for i in range(total):
            ff.stdin.write(pygame.image.tobytes(escena.render(i / 30), "RGB"))
            if i % 30 == 0:
                print(f"\rGrabando... {i * 100 // total}%", end="", flush=True)
        ff.stdin.close()
        ff.wait()
    print(f"\rListo: {os.path.abspath(destino)}")


def main():
    ap = argparse.ArgumentParser(description="Animación de terror en caracteres")
    ap.add_argument("--video", action="store_true", help="guardar terror.mp4")
    if ap.parse_args().video:
        return exportar()
    pygame.mixer.pre_init(SR, -16, 1, 512)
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
        canales = pygame.mixer.get_init()[2]
        if canales > 1:
            onda = np.repeat(onda[:, None], canales, 1)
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
        t += dt
        if sonido and int(t // DUR) != vuelta:          # el audio arranca con cada vuelta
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
