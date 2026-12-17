#!/usr/bin/env python3
"""Nochebuena en la cabaña: una sala animada hecha con caracteres.

Uso:       python3 cabana.py  [--nombre "Tu nombre"]
Requiere:  pygame y numpy
Teclas:    L o clic: echar leña · ESPACIO pausa · M música · ESC salir
"""
import argparse
import math

import numpy as np
import pygame

ANCHO, ALTO = 540, 960
CW, CH = 5, 8
COLS, FILAS = ANCHO // CW, ALTO // CH

PX, PY = np.meshgrid(np.arange(COLS) * CW + 2.5, np.arange(FILAS) * CH + 4.0)
rng = np.random.default_rng(24)

GLIFOS = (" .,:;'`-_=+*x%#@&$oO0|/\\()[]{}<>^~!?vVwWzZ✦★♥·•"
        "ABCDEFGHIJKLMNPQRSTUXYÁÉÍÓÚÑabcdefghijklmnpqrstuy123456789")
GLIFOS = "".join(dict.fromkeys(GLIFOS))
IDX = {c: i for i, c in enumerate(GLIFOS)}

LUCES = [(255, 70, 80), (255, 205, 70), (80, 200, 255), (110, 255, 140), (255, 120, 220)]


def mezcla(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))

class Capa:
    """Cada celda tiene carácter, color de letra, color de fondo y emisión."""

    def __init__(self):
        self.g = np.zeros((FILAS, COLS), np.uint8)
        self.fg = np.zeros((FILAS, COLS, 3), np.float32)
        self.bg = np.zeros((FILAS, COLS, 3), np.float32)
        self.em = np.zeros((FILAS, COLS), np.float32)    

    def copia(self):
        c = Capa.__new__(Capa)
        c.g, c.fg, c.bg, c.em = self.g.copy(), self.fg.copy(), self.bg.copy(), self.em.copy()
        return c

    def pintar(self, m, chars=None, fg=None, bg=None, em=0.0):
        """Rellena una máscara. `chars` puede llevar varios para dar textura."""
        if chars is not None:
            lista = np.array([IDX.get(c, 0) for c in chars], np.uint8)
            self.g[m] = lista[rng.integers(0, len(lista), int(m.sum()))] if len(lista) > 1 else lista[0]
        if fg is not None:
            self.fg[m] = fg
        if bg is not None:
            self.bg[m] = bg
        self.em[m] = em

    def poner(self, x, y, ch, fg, em=0.0, bg=None):
        c, f = int(x // CW), int(y // CH)
        if 0 <= c < COLS and 0 <= f < FILAS:
            self.g[f, c] = IDX.get(ch, IDX['*'])
            self.fg[f, c] = fg
            self.em[f, c] = em
            if bg is not None:
                self.bg[f, c] = bg

    def texto(self, x, y, s, fg, em=0.0):
        x0 = x - len(s) * CW / 2
        for i, ch in enumerate(s):
            if ch != " ":
                self.poner(x0 + i * CW + 2, y, ch, fg, em)


def recuadro(x0, y0, x1, y1):
    return (slice(max(0, int(y0 // CH) - 1), max(0, int(y1 // CH) + 2)),
            slice(max(0, int(x0 // CW) - 1), max(0, int(x1 // CW) + 2)))


def rect(x0, y0, x1, y1):
    m = np.zeros(PX.shape, bool)
    z = recuadro(x0, y0, x1, y1)
    m[z] = (PX[z] >= x0) & (PX[z] < x1) & (PY[z] >= y0) & (PY[z] < y1)
    return m


def elipse(cx, cy, rx, ry):
    m = np.zeros(PX.shape, bool)
    z = recuadro(cx - rx, cy - ry, cx + rx, cy + ry)
    m[z] = ((PX[z] - cx) / rx) ** 2 + ((PY[z] - cy) / ry) ** 2 <= 1
    return m


def poligono(pts):
    m = np.zeros(PX.shape, bool)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    z = recuadro(min(xs), min(ys), max(xs), max(ys))
    x, y = PX[z], PY[z]
    dentro = np.zeros(x.shape, bool)
    for (a, b), (c, d) in zip(pts, pts[-1:] + pts[:-1]):
        if b != d:
            dentro ^= ((b > y) != (d > y)) & (x < (c - a) * (y - b) / (d - b) + a)
    m[z] = dentro
    return m


def borde(m):
    interior = m.copy()
    for eje in (0, 1):
        for paso in (1, -1):
            interior &= np.roll(m, paso, eje)
    return m & ~interior


VENTANAS = [(20, 262, 122, 430), (418, 262, 520, 430)]
BOCA = (168, 660, 372, 792)                      
BOTAS = [(122, (200, 38, 50)), (206, (30, 130, 80)), (290, (205, 45, 55)), (374, (40, 95, 170))]


def forma_bota(x, y, vaiven):
    d = lambda yy: vaiven * (yy - y) / 90
    pts = [(x, y), (x + 36, y), (x + 36, y + 52), (x + 52, y + 68), (x + 54, y + 82),
           (x + 42, y + 92), (x + 18, y + 90), (x - 1, y + 70), (x, y + 40)]
    return poligono([(a + d(b), b) for a, b in pts])


def construir_fondo():
    c = Capa()
    # pared de troncos
    for i, y in enumerate(range(0, 816, 40)):
        base = (78, 46, 28) if i % 2 else (88, 52, 31)
        c.pintar(rect(0, y, 540, y + 40), "  -  ~ ", mezcla(base, (190, 125, 75), .35), base)
        c.pintar(rect(0, y, 540, y + 8), "_", (130, 82, 50), mezcla(base, (140, 90, 55), .3))
        c.pintar(rect(0, y + 32, 540, y + 40), "=", (40, 22, 14), (38, 21, 13))
        for _ in range(3):                                   
            x = rng.uniform(10, 530)
            c.poner(x, y + 20, '@', (44, 24, 14))
            c.poner(x - 5, y + 20, '(', (125, 80, 48))
            c.poner(x + 5, y + 20, ')', (125, 80, 48))
    
    c.pintar(rect(0, 0, 540, 34), "==-~", (135, 86, 50), (54, 30, 18))
    c.pintar(rect(0, 32, 540, 40), "▔" if "▔" in IDX else "=", (20, 10, 6), (24, 12, 8))
    # piso de duela
    c.pintar(rect(0, 816, 540, 960), "  . - ", (150, 100, 62), (70, 41, 24))
    for k, y in enumerate(range(816, 960, 24)):
        c.pintar(rect(0, y, 540, y + 8), "_", (32, 18, 10))
        for x in range((k * 67) % 110, 540, 130):
            c.pintar(rect(x, y + 8, x + 5, y + 24), "|", (32, 18, 10))

    def ladrillos(m, x0, y0, ancho, alto, tonos, junta):
        for j, y in enumerate(range(y0, 816, alto)):
            for i, x in enumerate(range(x0 - (j % 2) * ancho // 2, 540, ancho)):
                t = tonos[(i * 7 + j * 3 + (i * j) % 5) % len(tonos)]
                b = m & rect(x, y, x + ancho, y + alto)
                c.pintar(b, "  . : ", mezcla(t, (255, 230, 200), .25), t)
                c.pintar(b & rect(x, y, x + CW, y + alto), "|", junta, mezcla(t, junta, .6))
                c.pintar(b & rect(x, y + alto - CH, x + ancho, y + alto), "_", junta)

    chimenea = poligono([(176, 212), (364, 212), (394, 500), (146, 500)])
    ladrillos(chimenea, 146, 208, 45, 24, [(98, 90, 92), (118, 108, 106), (84, 78, 84), (108, 94, 86)], (38, 32, 34))
    c.pintar(borde(chimenea), "|", (40, 32, 32))
    c.pintar(rect(164, 204, 376, 224), "=", (180, 130, 80), (96, 58, 34))
    base = rect(92, 522, 448, 800)
    ladrillos(base, 92, 520, 40, 16, [(146, 56, 40), (164, 66, 44), (126, 46, 36), (156, 76, 50)], (66, 40, 34))
    # hueco con arco
    x0, y0, x1, y1 = BOCA
    boca = rect(x0, y0 + 34, x1, y1) | (elipse(270, y0 + 36, (x1 - x0) / 2, 36) & (PY < y0 + 36))
    arco = (rect(x0 - 16, y0 + 34, x1 + 16, y1) | elipse(270, y0 + 36, (x1 - x0) / 2 + 16, 52) & (PY < y0 + 36)) & ~boca
    c.pintar(arco, "#%#:", (170, 150, 138), (92, 78, 74))
    c.pintar(boca, " ", bg=(16, 7, 6))
    # piedra del hogar
    c.pintar(rect(76, 792, 464, 824), ".:-=", (150, 138, 132), (86, 76, 74))
    c.pintar(rect(76, 792, 464, 800), "=", (210, 195, 180), (112, 100, 94))
    # repisa
    c.pintar(rect(76, 498, 464, 524), "-=~", (205, 150, 92), (112, 66, 36))
    c.pintar(rect(76, 498, 464, 506), "=", (245, 195, 130), (146, 92, 52))
    c.pintar(rect(86, 524, 454, 532), "▔" if "▔" in IDX else "=", (40, 20, 12), (44, 24, 14))

    # corona sobre la chimenea
    r = np.hypot((PX - 270) / 54, (PY - 332) / 54)
    aro = (r < 1) & (r > .56)
    c.pintar(aro, "&%#*&", (50, 160, 80), (18, 70, 38))
    c.pintar(aro & (rng.random(PX.shape) < .09), "•", (235, 45, 55))
    for lado in (-1, 1):                                        # moño
        c.pintar(poligono([(270, 384), (270 + lado * 30, 370), (270 + lado * 28, 398)]), "%#", (255, 80, 80), (150, 20, 35))
        c.pintar(poligono([(270, 388), (270 + lado * 8, 388), (270 + lado * 22, 432), (270 + lado * 8, 426)]),
                "%", (230, 60, 70), (130, 16, 30))
    c.pintar(elipse(270, 386, 9, 9), "@", (255, 210, 90), (150, 30, 30))

    # reloj y adornos de la repisa
    c.pintar(rect(96, 478, 106, 498), "|", (160, 210, 120), (40, 80, 40))       # arbolitos
    for x, h in ((112, 46), (138, 32)):
        c.pintar(poligono([(x, 498 - h), (x + 14, 496), (x - 14, 496)]), "^*^", (90, 200, 120), (22, 80, 46))
    c.pintar(rect(392, 468, 428, 498), "#", (200, 40, 55), (140, 22, 38))      # regalito
    c.pintar(rect(405, 468, 415, 498), "|", (255, 215, 100), (170, 120, 30))
    c.pintar(rect(398, 458, 422, 468), "&", (255, 215, 100))

    # guirnalda bajo la repisa
    for i in range(330):
        u = i / 329
        x = 82 + u * 376
        y = 530 + abs(math.sin(u * math.pi * 3)) * 16
        for _ in range(3):
            c.poner(x + rng.uniform(-5, 5), y + rng.uniform(-7, 7), rng.choice(list("*%&+x")),
                    mezcla((20, 90, 46), (80, 190, 105), rng.random()), .05, (14, 52, 30))

    # tapete
    for rx, ry, col in ((205, 64, (112, 24, 36)), (180, 52, (150, 122, 86)), (168, 46, (22, 36, 66))):
        c.pintar(elipse(268, 890, rx, ry), "x+:", mezcla(col, (255, 225, 170), .35), col)

    # árbol pequeño en su maceta
    c.pintar(rect(42, 800, 66, 826), "|", (150, 96, 56), (80, 48, 28))
    for k, (y, w) in enumerate(((600, 30), (650, 40), (706, 52))):
        hoja = poligono([(54, y - 6), (54 + w, y + 96), (54 - w, y + 96)])
        c.pintar(hoja, "&%*^x", (60, 175, 100) if k % 2 else (44, 150, 92), (13, 60, 40))
    c.pintar(poligono([(28, 824), (80, 824), (72, 858), (36, 858)]), "=#", (215, 90, 60), (130, 48, 32))

    # canasta de leña
    for x, y in ((478, 778), (502, 778), (466, 798), (490, 798), (514, 798)):
        c.pintar(elipse(x, y, 13, 13), "(@)", (220, 165, 105), (130, 84, 48))
    c.pintar(poligono([(452, 806), (532, 806), (522, 852), (462, 852)]), "#x", (190, 140, 80), (96, 64, 34))

    # regalos en el piso
    for x, y, w, h, col in ((6, 850, 44, 38, (40, 100, 180)), (62, 866, 40, 30, (175, 40, 120)),
                            (470, 862, 52, 44, (30, 135, 85))):
        c.pintar(rect(x, y, x + w, y + h), ":%", mezcla(col, (255, 255, 255), .25), col)
        c.pintar(rect(x, y, x + w, y + 8), "=", (255, 235, 190), mezcla(col, (255, 255, 255), .15))
        c.pintar(rect(x + w / 2 - 5, y, x + w / 2 + 5, y + h), "|", (120, 70, 10), (245, 195, 80))
        c.texto(x + w / 2, y - 6, "\\o/", (255, 215, 100), .2)

    # galletas para Santa
    c.pintar(elipse(420, 906, 30, 11), "-", (120, 130, 160), (205, 210, 225))
    for x, y in ((408, 902), (426, 898), (434, 908)):
        c.pintar(elipse(x, y, 9, 7), "•", (80, 40, 18), (196, 134, 70))
    return c


# ───────────────────────────── fuego ───────────────────────────────────────────
PALETA = np.array([(40, 8, 4), (90, 14, 4), (150, 30, 4), (205, 55, 6), (240, 92, 10),
                   (255, 135, 20), (255, 176, 40), (255, 214, 80), (255, 240, 150), (255, 253, 225)], np.float32)
FUEGO_CH = np.array([IDX[c] for c in " .:^*x%&#@"], np.uint8)


class Fuego:
    def __init__(self):
        self.c0, self.c1 = 188 // CW, 354 // CW
        self.f0, self.f1 = 672 // CH, 772 // CH
        self.w, self.h = self.c1 - self.c0, self.f1 - self.f0
        self.calor = np.zeros((self.h + 2, self.w))
        x = np.linspace(-1, 1, self.w)
        self.forma = np.clip(1.25 - x * x, 0, 1)
        for _ in range(40):
            self.paso(0)

    def paso(self, extra):
        base = rng.uniform(.35, 1.25, self.w) * self.forma * (1 + extra * .5)
        self.calor[-2:] = base
        abajo = self.calor[1:-1]
        mas = self.calor[2:]
        nuevo = (abajo + np.roll(abajo, 1, 1) + np.roll(abajo, -1, 1) + mas) / 4
        enfria = rng.random(nuevo.shape) * (.13 - extra * .055)
        self.calor[:-2] = np.clip(np.roll(nuevo - enfria, rng.integers(-1, 2), 1), 0, 1)

    def dibujar(self, capa):
        v = np.clip(self.calor[:self.h] * 1.25, 0, 1)
        n = (v * 9).astype(int)
        vivo = n > 0
        zona = (slice(self.f0, self.f1), slice(self.c0, self.c1))
        capa.g[zona][vivo] = FUEGO_CH[n][vivo]
        capa.fg[zona][vivo] = PALETA[np.minimum(n + 1, 9)][vivo]
        capa.bg[zona][vivo] = (PALETA[n] * .62)[vivo]
        capa.em[zona][vivo] = .35 + .65 * v[vivo]


LEÑOS = [poligono([(194, 758), (340, 776), (336, 792), (190, 774)]),
         poligono([(204, 778), (350, 756), (354, 772), (208, 794)])]


# ───────────────────────────── escena ──────────────────────────────────────────
FUENTE = {
    'F': "11111 10000 10000 11110 10000 10000 10000", 'E': "11111 10000 10000 11110 10000 10000 11111",
    'L': "10000 10000 10000 10000 10000 10000 11111", 'I': "11111 00100 00100 00100 00100 00100 11111",
    'Z': "11111 00001 00010 00100 01000 10000 11111", 'N': "10001 11001 11001 10101 10011 10011 10001",
    'A': "01110 10001 10001 11111 10001 10001 10001", 'V': "10001 10001 10001 10001 10001 01010 00100",
    'D': "11110 10001 10001 10001 10001 10001 11110"}


class Escena:
    def __init__(self, nombre=""):
        self.nombre = nombre.strip()
        self.fondo = construir_fondo()
        self.fuego = Fuego()
        self.atlas = self._atlas()
        self.letra = pygame.font.SysFont("dejavusansmono", 13, bold=True)
        self.letra_g = pygame.font.SysFont("dejavusansmono", 17, bold=True)
        self.chispas, self.extra = [], 0.0
        self.copos = [(rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(.06, .17), rng.uniform(0, 6))
                      for _ in range(110)]
        self.vidrio = [rect(*v) for v in VENTANAS]
        # cuánta luz del fuego recibe cada celda
        d = np.hypot((PX - 270) / 330, (PY - 730) / 390)
        self.luz_fuego = np.exp(-d * d * 1.25)[..., None]

    def _atlas(self):
        ruta = pygame.font.match_font("dejavusansmono,liberationmono,consolas,menlo", bold=True)
        fuente = pygame.font.Font(ruta, 9)
        atlas = np.zeros((len(GLIFOS), CH, CW), np.float32)
        for i, c in enumerate(GLIFOS):
            s = fuente.render(c, True, (255, 255, 255), (0, 0, 0))
            celda = pygame.Surface((CW, CH))
            celda.blit(s, ((CW - s.get_width()) // 2, (CH - s.get_height()) // 2))
            atlas[i] = pygame.surfarray.array3d(celda)[:, :, 0].T / 255
        return np.clip(atlas * 1.25, 0, 1)

    def leña(self):
        self.extra = 1.0
        for _ in range(45):
            self.chispas.append([rng.uniform(215, 325), rng.uniform(740, 775), rng.uniform(-22, 22),
                                 rng.uniform(-130, -45), rng.uniform(.5, 1.4)])

    # — capas animadas —
    def ventanas(self, c, t):
        for k, (x0, y0, x1, y1) in enumerate(VENTANAS):
            m = self.vidrio[k]
            h = np.clip((PY - y0) / (y1 - y0), 0, 1)[m][:, None]
            c.g[m] = 0
            c.bg[m] = np.array((8, 14, 46)) * (1 - h) + np.array((30, 52, 104)) * h
            c.em[m] = 1
            for i in range(16):                                   # estrellas
                x, y = x0 + 8 + (i * 37 + k * 19) % 88, y0 + 8 + (i * 53) % 80
                c.poner(x, y, '✦' if math.sin(t * 2 + i * 1.7) > .8 else '·', (190, 205, 255), 1)
            if k == 0:
                c.pintar(elipse(54, 300, 19, 19), "O0o", (255, 250, 215), (222, 208, 150), 1)
                c.pintar(elipse(63, 294, 16, 16), " ", bg=(11, 20, 56), em=1)
            # colinas nevadas y pinos
            loma = m & (PY > 392 + 9 * np.sin(PX / 24 + k * 2))
            c.pintar(loma, " . ", (255, 255, 255), (150, 172, 215), .9)
            for px, ph in ((x0 + 24, 50), (x0 + 78, 66), (x0 + 96, 40)):
                c.pintar(m & poligono([(px, 410 - ph), (px + 16, 410), (px - 16, 410)]), "^*", (60, 120, 110), (10, 34, 46), .8)
            # nieve
            for i, (u, v, vel, fase) in enumerate(self.copos[k::2]):
                x = x0 + (u * (x1 - x0) + math.sin(t * 1.3 + fase) * 7) % (x1 - x0)
                y = y0 + ((v + t * vel) % 1) * (y1 - y0)
                c.poner(x, y, '*' if i % 5 == 0 else '·', (235, 244, 255), 1)
            # trineo lejano por la ventana derecha
            p = ((t - 6) % 17) / 5
            if k == 1 and t > 6 and p < 1:
                sx, sy = x0 - 40 + p * 180, 330 - p * 30
                for i, ch in enumerate("_o=~^~^"):
                    if x0 < sx + i * CW < x1 - 4:
                        c.poner(sx + i * CW, sy - (i > 3) * 4, ch, (255, 190, 120), 1)
            # marco, cruceta, nieve acumulada y cortinas
            marco = rect(x0 - 10, y0 - 10, x1 + 10, y1 + 10) & ~m
            c.pintar(marco, "=|", (215, 160, 100), (112, 68, 38))
            c.pintar(m & (rect((x0 + x1) / 2 - 3, y0, (x0 + x1) / 2 + 3, y1) | rect(x0, 340, x1, 350)),
                     "+", (215, 160, 100), (112, 68, 38))
            c.pintar(m & (PY > y1 - 14 + 6 * np.sin(PX / 9)), "~", (255, 255, 255), (200, 216, 245), .8)
            c.pintar(rect(x0 - 16, y1 + 8, x1 + 16, y1 + 24), "=", (240, 190, 125), (140, 88, 50))
            for lado, xb in ((1, x0 - 14), (-1, x1 + 14)):
                cortina = poligono([(xb, y0 - 16), (xb + lado * 40, y0 - 16), (xb + lado * 16, 362),
                                    (xb + lado * 26, y1 + 6), (xb, y1 + 6)])
                onda = np.sin(PX / 3.2)
                c.pintar(cortina & (onda > 0), "|", (240, 80, 85), (148, 24, 40))
                c.pintar(cortina & (onda <= 0), "(", (170, 38, 52), (104, 14, 30))
                c.pintar(rect(min(xb, xb + lado * 20), 356, max(xb, xb + lado * 20), 368), "=", (255, 220, 110), (170, 125, 35))

    def series(self, c, t):
        for i in range(108):
            x = i * CW + 2
            y = 46 + abs(math.sin(x / 108 * math.pi)) * 20
            c.poner(x, y, '~', (60, 120, 70), .4)
            if i % 4 == 2:
                col = LUCES[(i // 4) % 5]
                k = .35 + .65 * (.5 + .5 * math.sin(t * 3 + i * 1.9)) ** .5
                c.poner(x, y + 8, '@', tuple(v * k for v in col), k, tuple(v * k * .6 for v in col))
        for i in range(17):                                       # luces de la guirnalda
            u = (i + .5) / 17
            y = 530 + abs(math.sin(u * math.pi * 3)) * 16
            col = LUCES[(i + int(t * 1.5)) % 5]
            c.poner(82 + u * 376, y, 'o', col, 1)
        r = [(248, 280), (304, 306), (314, 362), (232, 366), (226, 304), (270, 282)]
        for i, (x, y) in enumerate(r):                            # luces de la corona
            if (int(t * 2.5) + i) % 3:
                c.poner(x, y, '✦', (255, 225, 120), 1)
        for y, w in ((620, 12), (648, 24), (676, 18), (704, 32), (736, 28), (770, 42), (792, 30)):
            for lado in (-1, 0, 1):
                col = LUCES[(y // 8 + lado + int(t * 2)) % 5]
                c.poner(54 + lado * w * .8, y + lado * 6, 'o', col, .9)
        c.texto(54, 590, "★", (255, 225, 100), 1)

    def velas(self, c, t):
        for i, (x, h) in enumerate(((172, 40), (190, 56), (350, 56), (368, 40))):
            c.pintar(rect(x - 6, 498 - h, x + 4, 498), "|", (255, 250, 235), (205, 190, 165), .45)
            baile = math.sin(t * 11 + i * 2.3) + math.sin(t * 17 + i)
            c.poner(x - 1 + (baile > 1) * 4 - (baile < -1) * 4, 498 - h - 14, "'", (255, 190, 60), 1)
            c.poner(x - 1, 498 - h - 6, '@' if baile > 0 else 'O', (255, 235, 140), 1)
        # reloj: marca la medianoche que se acerca
        c.pintar(elipse(270, 476, 24, 23), " ", bg=(120, 70, 36), em=.15)
        c.pintar(elipse(270, 476, 17, 16), " ", bg=(240, 228, 200), em=.5)
        for x, y, s in ((270, 464, "12"), (282, 476, "3"), (270, 488, "6"), (258, 476, "9")):
            c.texto(x, y, s, (60, 36, 20), .5)
        a = math.tau * (t % 60) / 60
        for d in (5, 10):
            c.poner(270 + math.sin(a) * d, 476 - math.cos(a) * d, '•', (190, 30, 40), .6)

    def botas(self, c, t):
        for i, (x, color) in enumerate(BOTAS):
            vaiven = math.sin(t * 1.4 + i * 1.3) * 3.5
            y = 556
            c.pintar(rect(x + 16, 532, x + 21, 556), "|", (230, 200, 140))
            # bastón de caramelo que asoma
            bx = x + (26 if i % 2 else 6)
            pts = [(bx, y - k * 4) for k in range(7)]
            pts += [(bx + 9 - 9 * math.cos(a), y - 28 - 11 * math.sin(a)) for a in np.linspace(.3, math.pi, 8)]
            for k, (px, py) in enumerate(pts):
                col = (235, 40, 55) if (k // 2) % 2 else (255, 250, 250)
                c.poner(px, py, '#', col, .55, mezcla(col, (60, 10, 10), .45))
            # dulces
            for k in range(3):
                c.poner(x + 10 + k * 9, y - 5, '@o%'[k], LUCES[(i + k) % 5], .5)
            m = forma_bota(x, y, vaiven)
            c.pintar(m, ":", mezcla(color, (255, 200, 190), .3), color, .12)
            c.pintar(borde(m), "|", mezcla(color, (0, 0, 0), .55), None, .12)
            c.pintar(m & (elipse(x + 46 + vaiven, y + 82, 14, 14) | elipse(x + 2 + vaiven * .7, y + 68, 11, 12)),
                     "x", (150, 95, 70), (232, 215, 190), .2)
            # franja tejida
            c.pintar(m & rect(0, y + 30, 540, y + 46), "*", (255, 245, 225), mezcla(color, (0, 0, 0), .3), .2)
            puño = rect(x - 7, y - 2, x + 43, y + 18)
            c.pintar(puño, "~°" if "°" in IDX else "~.", (195, 190, 200), (240, 236, 232), .28)
            letrero = (self.nombre.upper()[:8] if i == 1 and self.nombre else ["♥", "★", "♥", "★"][i])
            self.rotulos.append((letrero, x + 18 + vaiven * .1, y + 8, (165, 20, 35), self.letra))

    def chimenea(self, c, t):
        self.fuego.dibujar(c)
        for k, m in enumerate(LEÑOS):
            c.pintar(m, "=" if k else "~", (210, 120, 60), (74, 36, 20), .5)
            c.pintar(borde(m), "-", (255, 140, 40), None, .8)
        for x in range(196, 352, 10):                              # brasas
            v = .5 + .5 * math.sin(t * 4 + x * .7)
            c.poner(x, 788, '▪' if '▪' in IDX else '#', (255, 90 + 90 * v, 20), .5 + .5 * v)
        for x in range(186, 362, 22):                              # rejilla
            for y in (772, 780):
                c.poner(x, y, '|', (40, 30, 30), .3)

    def volar_chispas(self, c, dt):
        if rng.random() < .25 + self.extra:
            self.chispas.append([rng.uniform(225, 315), 720, rng.uniform(-16, 16), rng.uniform(-75, -30), rng.uniform(.4, 1.1)])
        for s in self.chispas:
            s[0] += s[2] * dt + math.sin(s[1] / 9) * .4
            s[1] += s[3] * dt
            s[4] -= dt
            if 176 < s[0] < 364 and s[1] > 668:
                c.poner(s[0], s[1], '*' if s[4] > .6 else '·', (255, 200, 90), 1)
        self.chispas = [s for s in self.chispas if s[4] > 0]

    def gato(self, c, t):
        r = math.sin(t * 1.7) * 2.2                                # respiración
        naranja, claro = (206, 118, 46), (245, 205, 150)
        cuerpo = elipse(196, 886 - r / 2, 52, 27 + r)
        c.pintar(cuerpo, "~;:", claro, naranja, .3)
        c.pintar(cuerpo & (np.sin((PX + PY * .4) / 6) > .65), "(", (120, 56, 20), (162, 82, 30), .12)
        cabeza = elipse(240, 890, 31, 25)
        for dx in (-17, 17):
            c.pintar(poligono([(240 + dx * 1.3, 858), (240 + dx * 1.45, 884), (240 + dx * .2, 876)]), "^", (255, 170, 160), naranja, .15)
        c.pintar(cabeza, ":", claro, (235, 146, 62), .38)
        c.pintar(borde(cabeza), "'", (255, 225, 180), (150, 76, 28), .22)
        c.pintar(elipse(240, 901, 15, 9), ".", (160, 110, 90), (250, 228, 196), .2)
        parpadea = (t % 7) > 6.6
        ojos = "-" if parpadea else "^"
        self.rotulos.append((f"{ojos}   {ojos}", 240, 886, (45, 20, 8), self.letra_g))
        self.rotulos.append(("ω", 240, 899, (140, 40, 55), self.letra_g))
        for x in (218, 262):
            c.texto(x, 899, "=-" if x < 240 else "-=", (255, 240, 220), .6)
        for i in range(30):                                        # cola que se mueve
            u = i / 29
            x = 150 + u * 74
            y = 898 + math.sin(u * math.pi) * 13 + math.sin(t * 2.2) * u * u * 6
            c.pintar(elipse(x, y, 8 - u * 2, 7), "~", claro, (184, 100, 36) if i % 8 > 2 else (132, 66, 24), .14)
        for i in range(3):                                         # zzz
            u = (t * .35 + i / 3) % 1
            c.poner(256 + u * 30 + math.sin(u * 8) * 4, 858 - u * 56, 'z' if u < .5 else 'Z',
                    tuple(v * (1 - u * .7) for v in (255, 245, 220)), .9)

    def taza(self, c, t):
        c.pintar(rect(328, 872, 364, 902), ":", (255, 255, 255), (206, 214, 226), .3)
        asa = elipse(366, 885, 11, 11) & ~elipse(365, 885, 5, 6) & (PX > 364)
        c.pintar(asa, ")", (255, 255, 255), (206, 214, 226), .3)
        c.pintar(elipse(346, 872, 18, 5), "~", (240, 220, 190), (92, 50, 28), .3)
        c.texto(346, 888, "★", (205, 30, 45), .7)
        for i in range(12):
            u = (t * .4 + i / 12) % 1
            x = 338 + (i % 3) * 8 + math.sin(u * 7 + i) * 6
            c.poner(x, 866 - u * 48, '(' if i % 2 else ')', tuple(v * (1 - u) for v in (225, 225, 235)), .7)

    def titulo(self, c, t):
        for w, fila, tonos, t0 in (("FELIZ", 10, [(255, 215, 180), (255, 105, 90), (232, 50, 60)], .4),
                                   ("NAVIDAD", 19, [(255, 250, 215), (255, 218, 110), (240, 165, 50)], 1.0)):
            inicio = (COLS - (len(w) * 6 - 1) * 2) // 2
            for li, letra in enumerate(w):
                for j, renglon in enumerate(FUENTE[letra].split()):
                    for i, bit in enumerate(renglon):
                        if bit != '1' or t < t0 + li * .12 + j * .04:
                            continue
                        col, f = inicio + li * 12 + i * 2, fila + j
                        brillo = (col * CW - t * 190) % 800 < 36
                        tono = (255, 255, 255) if brillo else tonos[0 if j < 2 else 1 if j < 5 else 2]
                        for q in range(2):
                            c.poner((col + q) * CW + 6, (f + 1) * CH + 2, '#', (30, 12, 6), .6)   # sombra
                            c.poner((col + q) * CW, f * CH, '@' if brillo else '#', tono, 1,
                                    tuple(v * .28 for v in tono))

    # — composición —
    def render(self, t, dt=1 / 30):
        self.extra = max(0, self.extra - dt * .25)
        self.fuego.paso(self.extra)
        self.fuego.paso(self.extra)
        c = self.fondo.copia()
        self.rotulos = []
        self.ventanas(c, t)
        self.series(c, t)
        self.velas(c, t)
        self.chimenea(c, t)
        self.volar_chispas(c, dt)
        self.botas(c, t)
        self.gato(c, t)
        self.taza(c, t)
        self.titulo(c, t)
        self.rotulos.append(("para Santa", 420, 928, (255, 235, 200), self.letra))
        if t > 2.5:
            c.pintar(rect(100, 936, 440, 960), " ", bg=(20, 10, 8), em=1)
            self.rotulos.append(("noche de paz, noche de amor", 270, 948, (255, 226, 160), self.letra_g))

        # la luz del fuego tiembla y baña la sala
        temblor = 1 + .07 * math.sin(t * 9) + .05 * math.sin(t * 23.7) + .03 * math.sin(t * 4.1) + self.extra * .2
        sala = np.array((.34, .32, .42)) + self.luz_fuego * np.array((1.0, .72, .44)) * temblor
        em = c.em[..., None]
        k = sala * (1 - em) + em
        fg, bg = c.fg * k, c.bg * k
        alfa = self.atlas[c.g].transpose(0, 2, 1, 3).reshape(FILAS * CH, COLS * CW, 1)
        grande = lambda a: np.repeat(np.repeat(a, CH, 0), CW, 1)
        img = grande(bg) * (1 - alfa) + grande(fg) * alfa
        img *= min(1, t * 1.5)
        lienzo = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).swapaxes(0, 1))
        # resplandor de todo lo que emite luz
        halo = c.fg * np.where(c.em > .7, c.em, 0)[..., None] * (c.g > 0)[..., None]
        halo = pygame.surfarray.make_surface(np.clip(halo, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 95), (5, 130), (12, 150)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            suave = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            suave.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(suave, (0, 0), special_flags=pygame.BLEND_ADD)
        for texto, x, y, color, fuente in self.rotulos:
            if t > 1:
                s = fuente.render(texto, True, color)
                lienzo.blit(s, s.get_rect(center=(int(x), int(y))))
        return lienzo


# ───────────────────────────── sonido ──────────────────────────────────────────
def crear_audio(sr=44100):
    """Noche de paz (F. Gruber, 1818, dominio público) en caja de música, con crepitar."""
    n = dict(c=261.63, d=293.66, e=329.63, f=349.23, G=392.0, A=440.0, B=493.88,
             C=523.25, D=587.33, E=659.25, F=698.46)
    cancion = ("G1.5 A.5 G1 e3 G1.5 A.5 G1 e3 D2 D1 B3 C2 C1 G3 A2 A1 C1.5 B.5 A1 G1.5 A.5 G1 e3 "
               "A2 A1 C1.5 B.5 A1 G1.5 A.5 G1 e3 D2 D1 F1.5 D.5 B1 C3 E3 C1 G1 e1 G1.5 f.5 d1 c5").split()
    pulso = .34
    salida = np.zeros(int(sr * (sum(float(s[1:]) for s in cancion) * pulso + 1.5)))
    pos = .3
    for s in cancion:
        dur = float(s[1:]) * pulso
        t = np.arange(int((dur + .9) * sr)) / sr
        onda = sum(v * np.sin(math.tau * n[s[0]] * m * t) * np.exp(-t * k)
                   for m, v, k in ((1, 1, 2.2), (2, .28, 3.5), (4.02, .1, 6), (.5, .35, 1.8)))
        i = int(pos * sr)
        largo = min(len(onda), len(salida) - i)
        salida[i:i + largo] += onda[:largo] * np.minimum(1, t[:largo] / .006)
        pos += dur
    salida *= .6 / np.abs(salida).max()
    r = np.random.default_rng(3)
    ruido = np.convolve(r.standard_normal(len(salida)), np.ones(60) / 60, "same")
    salida += ruido * .09                                          # rumor del fuego
    for _ in range(int(len(salida) / sr * 7)):                     # chasquidos
        i = r.integers(0, len(salida) - 600)
        salida[i:i + 500] += r.standard_normal(500) * np.exp(-np.arange(500) / 60) * r.uniform(.02, .16)
    return (np.clip(salida, -1, 1) * 26000).astype(np.int16)


def main():
    ap = argparse.ArgumentParser(description="Nochebuena en la cabaña")
    ap.add_argument("--nombre", default="", help="nombre que va en una botita")
    args = ap.parse_args()

    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    alto = min(ALTO, pygame.display.Info().current_h - 90)
    tam = (round(ANCHO * alto / ALTO), alto)
    pantalla = pygame.display.set_mode(tam)
    pygame.display.set_caption("Nochebuena en la cabaña")
    escena = Escena(args.nombre)

    musica = None
    if pygame.mixer.get_init():
        onda = crear_audio()
        canales = pygame.mixer.get_init()[2]
        if canales > 1:
            onda = np.repeat(onda[:, None], canales, 1)
        musica = pygame.sndarray.make_sound(np.ascontiguousarray(onda))
        musica.play(loops=-1)

    reloj, t, pausa, sonando = pygame.time.Clock(), 0.0, False, True
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.MOUSEBUTTONDOWN or (e.type == pygame.KEYDOWN and e.key == pygame.K_l):
                escena.leña()
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                pausa = not pausa
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_m and musica:
                sonando = not sonando
                musica.set_volume(1 if sonando else 0)
        dt = min(reloj.tick(30) / 1000, .1)
        if pausa:
            continue
        t += dt
        lienzo = escena.render(t, dt)
        if tam != (ANCHO, ALTO):
            lienzo = pygame.transform.smoothscale(lienzo, tam)
        pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    main()
