#!/usr/bin/env python3
"""Expreso de Navidad: viaje en tren frente al monte Fuji, hecho con caracteres.

Uso:       python3 tren.py  [--nombre "Tu nombre"]
Requiere:  pygame y numpy
Teclas:    ↑ ↓ velocidad · H silbato · M sonido · ESPACIO pausa · ESC salir
"""
import argparse
import math

import numpy as np
import pygame

ANCHO, ALTO = 540, 960
CW, CH = 5, 8
COLS, FILAS = ANCHO // CW, ALTO // CH
PX, PY = np.meshgrid(np.arange(COLS) * CW + 2.5, np.arange(FILAS) * CH + 4.0)
rng = np.random.default_rng(25)

GLIFOS = (" .,:;'`-_=+*x%#@&$oO0|/\\()[]{}<>^~!?vVwWzZ✦★♥·•"
        "ABCDEFGHIJKLMNPQRSTUXYÁÉÍÓÚÑabcdefghijklmnpqrstuy123456789")
GLIFOS = "".join(dict.fromkeys(GLIFOS))
IDX = {c: i for i, c in enumerate(GLIFOS)}
LUCES = [(255, 70, 80), (255, 205, 70), (80, 200, 255), (110, 255, 140), (255, 120, 220)]


def mezcla(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


# ───────────────────────────── lienzo de caracteres ────────────────────────────
class Capa:
    """Cada celda tiene carácter, color de letra, color de fondo y emisión."""

    def __init__(self):
        self.g = np.zeros((FILAS, COLS), np.uint8)
        self.fg = np.zeros((FILAS, COLS, 3), np.float32)
        self.bg = np.zeros((FILAS, COLS, 3), np.float32)
        self.em = np.zeros((FILAS, COLS), np.float32)    # 0 = le afecta la sombra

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


# formas (solo se calculan dentro de su recuadro, para ir fluido)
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


VX0, VY0, VX1, VY1 = 26, 150, 514, 668          # la ventana
HORIZ = 512                                      # orilla del lago


def ruido(x, a, b):
    return np.sin(x / a) + .5 * np.sin(x / b + 1.7)


def mascara_ventana():
    r = 46
    m = rect(VX0 + r, VY0, VX1 - r, VY1) | rect(VX0, VY0 + r, VX1, VY1 - r)
    for cx in (VX0 + r, VX1 - r):
        for cy in (VY0 + r, VY1 - r):
            m |= elipse(cx, cy, r, r)
    return m


# ───────────────────────────── paisaje ─────────────────────────────────────────
def cielo_y_fuji():
    """Parte lejana: casi no se mueve, así que se calcula una sola vez."""
    c = Capa()
    paradas = [(150, (9, 12, 44)), (290, (32, 30, 92)), (390, (100, 60, 130)), (455, (205, 105, 135)), (512, (255, 180, 140))]
    ys = np.arange(FILAS) * CH + 4
    for k in range(3):
        c.bg[:, :, k] = np.interp(ys, [p[0] for p in paradas], [p[1][k] for p in paradas])[:, None]
    c.em[:] = 1
    for _ in range(150):
        c.poner(rng.uniform(VX0, VX1), rng.uniform(VY0, 370), rng.choice(list("··.+")), (200, 210, 255), 1)
    c.pintar(elipse(440, 205, 24, 24), "O0o", (255, 252, 225), (238, 228, 180), 1)
    c.pintar(elipse(452, 197, 20, 20), " ", bg=(16, 17, 56), em=1)
    # monte Fuji: laderas cóncavas y cima plana
    izq = [(-40, 512), (60, 484), (140, 440), (200, 385), (238, 342)]
    der = [(252, 336), (264, 343), (278, 337), (292, 344), (304, 340), (342, 385), (402, 440), (482, 484), (580, 512)]
    fuji = poligono(izq + der)
    sombra = fuji & (PX > 268 + (PY - 340) * .35)
    c.pintar(fuji, "   .:", (110, 118, 185), (58, 62, 124), 1)
    c.pintar(sombra, "  .", (80, 84, 150), (40, 42, 96), 1)
    linea = 414 + 16 * np.sin(PX / 11) + 9 * np.sin(PX / 4.6 + 1) - np.abs(PX - 270) * .06
    nieve = fuji & (PY < linea)
    c.pintar(nieve, "  .:'", (255, 255, 255), (226, 232, 255), 1)
    c.pintar(nieve & sombra, " .:", (225, 228, 255), (168, 170, 222), 1)
    for x0, largo, lado in ((226, 80, -1), (250, 100, -.4), (292, 92, .5), (318, 66, 1)):
        for i in range(largo // 6):                        # vetas de nieve
            c.pintar(rect(x0 + lado * i * 4, 396 + i * 6, x0 + lado * i * 4 + 6, 404 + i * 6) & fuji,
                     "\\" if lado > 0 else "/", (240, 244, 255), None, 1)
    c.pintar(borde(fuji) & (PY < 508), "^", (255, 205, 215), None, 1)
    return c


class Paisaje:
    def __init__(self):
        self.lejos = cielo_y_fuji()
        self.copos = [(rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(.05, .2), rng.uniform(0, 6), rng.random())
                      for _ in range(260)]

    @staticmethod
    def repetidos(desplazo, periodo, margen=90):
        """Posiciones en pantalla de un objeto que se repite al avanzar el tren."""
        n = math.floor((desplazo - margen) / periodo)
        while True:
            x = n * periodo - desplazo
            if x > VX1 + margen:
                return
            if x > VX0 - margen:
                yield x, n
            n += 1

    def pino(self, c, x, base, alto, tono, luces=False, t=0):
        for k in range(3):
            y = base - alto + k * alto * .25
            w = alto * (.16 + k * .07)
            hoja = poligono([(x, y), (x + w, y + alto * .48), (x - w, y + alto * .48)])
            c.pintar(hoja, "^*%", mezcla(tono, (150, 220, 190), .3), tono, .85)
            c.pintar(borde(hoja) & (PY < y + alto * .3), "^", (225, 238, 255), None, .9)
        c.pintar(rect(x - 2, base - alto * .06, x + 3, base + 6), "|", (90, 56, 36), (60, 36, 24), .8)
        if luces:
            for i in range(14):
                u = (i + .5) / 14
                px = x + math.sin(i * 2.4) * alto * .28 * u
                c.poner(px, base - alto + u * alto * .8, 'o', LUCES[(i + int(t * 3)) % 5], 1)
            c.poner(x, base - alto - 6, '★', (255, 225, 100), 1)

    def casa(self, c, x, base, n):
        w, h = 44 + (n % 3) * 8, 26 + (n % 2) * 8
        c.pintar(rect(x, base - h, x + w, base), "|", (110, 80, 80), (70, 46, 58), .85)
        techo = poligono([(x - 8, base - h), (x + w * .5, base - h - 24), (x + w + 8, base - h)])
        c.pintar(techo, "=~", (255, 255, 255), (196, 208, 240), .95)
        for i in range(2):
            c.pintar(rect(x + 7 + i * (w - 24), base - h + 8, x + 17 + i * (w - 24), base - h + 20),
                     "#", (255, 240, 160), (255, 190, 80), 1)
        for i in range(int(w // 8)):
            c.poner(x + i * 8 + 3, base - h + 2, '•', LUCES[(i + n) % 5], 1)

    def pagoda(self, c, x, base):
        for k in range(5):
            y, w = base - k * 24, 40 - k * 4
            c.pintar(rect(x - w * .5, y - 18, x + w * .5, y), "|", (255, 120, 90), (170, 40, 40), .9)
            alero = poligono([(x - w - 6, y - 14), (x - w * .5, y - 24), (x + w * .5, y - 24), (x + w + 6, y - 14)])
            c.pintar(alero, "=", (240, 246, 255), (150, 160, 205), .95)
            c.poner(x - 2, y - 8, '#', (255, 215, 110), 1)
        c.pintar(rect(x - 2, base - 150, x + 3, base - 118), "|", (255, 215, 120), None, 1)

    def torii(self, c, x, base):
        rojo, claro = (190, 42, 38), (255, 110, 80)
        for dx in (-24, 24):
            c.pintar(rect(x + dx - 4, base - 62, x + dx + 4, base), "|", claro, rojo, .9)
        c.pintar(rect(x - 34, base - 52, x + 34, base - 44), "=", claro, rojo, .9)
        c.pintar(poligono([(x - 46, base - 76), (x, base - 70), (x + 46, base - 76), (x + 40, base - 62), (x - 40, base - 62)]),
                 "=", claro, rojo, .9)
        c.pintar(rect(x - 42, base - 78, x + 42, base - 72), "~", (255, 255, 255), (210, 220, 245), 1)

    def dibujar(self, t, km):
        c = self.lejos.copia()
        # bosque lejano
        borde_b = 494 + 6 * ruido(PX + km * .12, 23, 9) + 3 * np.sin((PX + km * .12) / 3.1)
        c.pintar((PY > borde_b) & (PY <= HORIZ), "^^'", (90, 90, 160), (38, 36, 90), .9)
        # lago con el reflejo del Fuji
        lago = (PY > HORIZ) & (PY < 566)
        filas, columnas = np.nonzero(lago)
        espejo = np.clip((2 * HORIZ - PY[lago]) // CH, 0, FILAS - 1).astype(int)
        onda = (np.sin(PY[lago] / 3 + t * 3) * 1.6).astype(int)
        origen = np.clip(columnas + onda, 0, COLS - 1)
        c.bg[filas, columnas] = self.lejos.bg[espejo, origen] * .62 + np.array((8, 14, 40))
        c.g[lago] = 0
        brillo = lago & (np.sin(PX / 9 + PY * 1.7 + t * 2.2) > .86)
        c.pintar(brillo, "~-", (235, 200, 225), None, 1)
        # orilla con aldea, pagoda, torii y árboles
        loma = 570 + 5 * ruido(PX + km * .45, 41, 13)
        c.pintar(PY > loma - 12, "  . ", (255, 255, 255), (172, 186, 232), .9)
        d = km * .45
        for x, n in self.repetidos(d, 92):
            tipo = n % 7
            if tipo in (0, 3, 5):
                self.casa(c, x, 572, n)
            elif tipo == 1:
                self.pagoda(c, x + 30, 572)
            elif tipo == 4:
                self.torii(c, x + 34, 574)
            else:
                self.pino(c, x + 20, 574, 62, (20, 74, 76), tipo == 2, t)
                self.pino(c, x + 56, 576, 40, (16, 58, 66))
        # nieve cercana y pinos que pasan rápido
        cerca = 624 + 9 * ruido(PX + km * 1.6, 55, 17)
        c.pintar(PY > cerca, " .:  ", (255, 255, 255), (214, 224, 255), .9)
        c.pintar((PY > cerca) & (np.sin((PX + km * 1.6) / 14 + PY / 6) > .8), "~-", (150, 170, 230), None, .9)
        for x, n in self.repetidos(km * 1.6, 205):
            self.pino(c, x + (n * 37) % 80, 660, 92 + (n * 23) % 44, (10, 46, 52), n % 3 == 0, t)
        # postes y cables
        xs = list(self.repetidos(km * 3.4, 390))
        for x, _ in xs:
            c.pintar(rect(x, 300, x + 8, 668), "|", (74, 58, 70), (30, 22, 38), .7)
            c.pintar(rect(x - 16, 314, x + 24, 320), "=", (90, 72, 84), (30, 22, 38), .7)
        fase = (PX + km * 3.4) % 390 / 390
        for y in (320, 350):
            cable = y + 26 * 4 * fase * (1 - fase)
            c.pintar((PY >= cable - 4) & (PY < cable + 4), "-", (40, 30, 62), None, .8)
        return c

    def nevar(self, c, t, km):
        for u, v, vel, fase, z in self.copos:
            x = VX0 + (u * (VX1 - VX0) - km * (.2 + z) + math.sin(t + fase) * 8) % (VX1 - VX0)
            y = VY0 + ((v + t * vel) % 1) * (VY1 - VY0)
            c.poner(x, y, '*' if z > .88 else '·' if z > .35 else '.',
                    (255, 255, 255) if z > .5 else (180, 195, 240), 1)


# ───────────────────────────── interior del vagón ──────────────────────────────
def construir_vagon():
    c = Capa()
    madera = (92, 52, 34)
    c.pintar(rect(0, 0, 540, 960), " -   ", (158, 100, 64), madera)
    for x in range(0, 540, 45):
        c.pintar(rect(x, 0, x + 5, 960), "|", (50, 28, 18), (66, 36, 24))
    # techo crema
    techo = PY < 92 + ((PX - 270) / 270) ** 2 * 26
    c.pintar(techo, "  .", (255, 240, 205), (196, 174, 138), .15)
    c.pintar(borde(techo) | (techo & (PY > 80 + ((PX - 270) / 270) ** 2 * 26)), "=", (255, 215, 120), (140, 104, 62), .3)
    for x in (70, 470):
        c.pintar(elipse(x, 40, 34, 13), "=", (255, 255, 235), (255, 238, 180), 1)
    # marco de la ventana
    m = mascara_ventana()
    crece = m.copy()
    for _ in range(3):
        for eje in (0, 1):
            crece |= np.roll(crece, 1, eje) | np.roll(crece, -1, eje)
    c.pintar(crece & ~m, "=+-", (255, 214, 140), (150, 96, 48), .25)
    c.pintar(borde(crece), "#", (80, 46, 24), (52, 28, 16))
    # mesa
    c.pintar(rect(34, 690, 506, 716), "=-", (240, 180, 112), (150, 92, 50), .2)
    c.pintar(rect(40, 716, 500, 726), "_", (60, 30, 16), (50, 26, 14))
    c.pintar(rect(258, 726, 282, 820), "|", (150, 100, 70), (80, 48, 32))
    # asientos de terciopelo
    for x0, x1 in ((-30, 232), (308, 570)):
        resp = elipse((x0 + x1) / 2, 792, (x1 - x0) / 2, 40) | rect(x0, 792, x1, 960)
        c.pintar(resp, ":x:", (176, 44, 58), (112, 18, 34), .05)
        c.pintar(borde(resp), "~", (255, 214, 120), (150, 96, 40), .2)
        for y in range(810, 910, 30):
            for x in range(x0 + 34, x1 - 20, 40):
                c.poner(x + (y // 30 % 2) * 20, y, '•', (255, 200, 110), .2)
        cojin = rect(x0, 896, x1, 960)
        c.pintar(cojin, "%:", (196, 58, 70), (136, 28, 44), .05)
        c.pintar(rect(x0, 896, x1, 904), "=", (255, 120, 120), (168, 44, 58), .1)
    return c


FUENTE = {
    'F': "11111 10000 10000 11110 10000 10000 10000", 'E': "11111 10000 10000 11110 10000 10000 11111",
    'L': "10000 10000 10000 10000 10000 10000 11111", 'I': "11111 00100 00100 00100 00100 00100 11111",
    'Z': "11111 00001 00010 00100 01000 10000 11111", 'N': "10001 11001 11001 10101 10011 10011 10001",
    'A': "01110 10001 10001 11111 10001 10001 10001", 'V': "10001 10001 10001 10001 10001 01010 00100",
    'D': "11110 10001 10001 10001 10001 10001 11110"}


class Escena:
    def __init__(self, nombre=""):
        self.nombre = nombre.strip()
        self.atlas = self._atlas()
        self.vagon = construir_vagon()
        self.ventana = mascara_ventana()
        self.paisaje = Paisaje()
        self.km = 0.0
        self.vel = 62.0
        self.f_led = pygame.font.SysFont("dejavusansmono", 19, bold=True)
        self.f_peq = pygame.font.SysFont("dejavusansmono", 15, bold=True)
        ruta_ja = pygame.font.match_font("notosanscjkjp,notosanscjk,droidsansfallback,takaopgothic,vlgothic,ipagothic")
        self.f_ja = pygame.font.Font(ruta_ja, 22) if ruta_ja else None
        aviso = "★ FELIZ NAVIDAD ★  Disfruta tu viaje con vista al Monte Fuji ★  Próxima estación: Nochebuena  "
        if self.nombre:
            aviso += f"★  Pasajero especial: {self.nombre}  "
        if self.f_ja:
            aviso += "★  メリークリスマス  "
            self.led = (pygame.font.Font(ruta_ja, 19), aviso)
        else:
            self.led = (self.f_led, aviso)
        self.led_img = self.led[0].render(self.led[1], True, (255, 176, 60))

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

    def titulo(self, c, t):
        for w, fila, tonos, t0 in (("FELIZ", 26, [(255, 225, 225), (255, 110, 115), (228, 40, 62)], .6),
                                   ("NAVIDAD", 35, [(235, 255, 240), (125, 255, 180), (40, 200, 120)], 1.2)):
            inicio = (COLS - (len(w) * 6 - 1) * 2) // 2
            for li, letra in enumerate(w):
                for j, renglon in enumerate(FUENTE[letra].split()):
                    for i, bit in enumerate(renglon):
                        if bit != '1' or t < t0 + li * .12 + j * .04:
                            continue
                        col, f = inicio + li * 12 + i * 2, fila + j
                        brillo = (col * CW - t * 190) % 900 < 36
                        tono = (255, 255, 255) if brillo else tonos[0 if j < 2 else 1 if j < 5 else 2]
                        for q in range(2):
                            c.poner((col + q) * CW + 6, (f + 1) * CH + 2, '#', (20, 10, 40), 1, (16, 10, 36))
                            c.poner((col + q) * CW, f * CH, '@' if brillo else '#', tono, 1,
                                    tuple(v * .34 for v in tono))

    def trineo(self, c, t):
        p = ((t - 7) % 16) / 7
        if t < 7 or p > 1:
            return
        x, y = -90 + p * 700, 372 - p * 24 + math.sin(t * 4) * 5
        for i, ch in enumerate("<=o)~~~~}>°~~}>•"):
            if ch in IDX:
                col = (255, 80, 80) if i < 4 else (255, 80, 60) if ch == '•' else (240, 190, 120)
                c.poner(x + i * CW, y - (i > 3) * 2, ch, col, 1)
        for i in range(1, 24):
            if (i + int(t * 14)) % 3:
                c.poner(x - i * 6, y + math.sin(i + t * 8) * 4, '·' if i % 2 else '*', (255, 220, 130), 1)

    def decoracion(self, c, t, vaiven):
        # agarraderas que se mecen
        for i, x in enumerate((66, 138, 402, 474)):
            a = vaiven * .5 + math.sin(t * 2.1 + i) * .05
            for k in range(5):
                c.poner(x + math.sin(a) * k * 7, 92 + k * 6, '|', (230, 220, 200), .2)
            ax, ay = x + math.sin(a) * 40, 130
            aro = elipse(ax, ay, 13, 14) & ~elipse(ax, ay, 7, 8)
            c.pintar(aro, "O", (255, 250, 235), (200, 188, 166), .3)
        # guirnalda con luces sobre la ventana
        for i in range(250):
            u = i / 249
            x, y = 14 + u * 512, 140 + abs(math.sin(u * math.pi * 4)) * 24
            h = math.sin(i * 12.9) * 43758.5 % 1
            c.poner(x + (h - .5) * 9, y + (h * 7 % 1 - .5) * 13, "*%&+x"[int(h * 5)],
                    mezcla((24, 96, 50), (90, 190, 110), h * 3 % 1), .2, (14, 50, 30))
        for i in range(25):
            u = (i + .5) / 25
            x, y = 14 + u * 512, 144 + abs(math.sin(u * math.pi * 4)) * 24
            col = LUCES[(i + int(t * 2)) % 5]
            c.poner(x, y, '@', col, 1, tuple(v * .5 for v in col))
        for i, x in enumerate((142, 270, 398)):          # esferas colgantes
            a = vaiven + math.sin(t * 1.8 + i * 2) * .08
            bx, by = x + math.sin(a) * 34, 176 + (i == 1) * 12
            c.pintar(rect(bx - 2, 150, bx + 2, by - 9), "|", (230, 200, 120), None, .6)
            col = [(220, 40, 60), (235, 180, 40), (50, 130, 230)][i]
            c.pintar(elipse(bx, by, 11, 11), "O@o", mezcla(col, (255, 255, 255), .4), col, .5)
            c.poner(bx - 5, by - 5, '•', (255, 255, 255), 1)

    def mesa(self, c, t, vaiven):
        # pastel navideño japonés con fresas
        c.pintar(elipse(150, 690, 52, 8), "-", (150, 160, 190), (225, 230, 244), .3)
        c.pintar(rect(108, 652, 192, 688), "  .:", (255, 255, 255), (246, 238, 230), .3)
        c.pintar(rect(108, 668, 192, 676), "o", (255, 120, 130), (250, 190, 180), .3)
        c.pintar(elipse(150, 652, 42, 8), "~", (255, 255, 255), (255, 250, 245), .35)
        for x in (122, 150, 178):
            c.pintar(poligono([(x - 8, 638), (x + 8, 638), (x, 652)]), "•", (255, 190, 190), (222, 30, 52), .45)
            c.poner(x, 634, 'v', (80, 200, 100), .5)
        c.pintar(rect(134, 624, 138, 650), "|", (255, 240, 200), (210, 190, 150), .4)
        c.poner(135, 616, '@', (255, 225, 110), 1)
        c.poner(135 + math.sin(t * 13) * 3, 608, "'", (255, 170, 60), 1)
        # chocolate caliente
        for x, col in ((226, (30, 120, 84)), (322, (190, 34, 52))):
            c.pintar(rect(x - 16, 658, x + 16, 690), ":", mezcla(col, (255, 255, 255), .4), col, .25)
            c.pintar(elipse(x + 18, 672, 10, 10) & ~elipse(x + 18, 672, 4, 5) & (PX > x + 15), ")", (255, 255, 255), col, .25)
            c.pintar(elipse(x, 658, 16, 5), "~", (240, 220, 190), (96, 52, 30), .3)
            c.texto(x, 674, "★", (255, 240, 200), .8)
            for i in range(9):
                u = (t * .42 + i / 9) % 1
                c.poner(x - 8 + (i % 3) * 8 + math.sin(u * 7 + i) * 6 + vaiven * u * 90, 650 - u * 44,
                        '(' if i % 2 else ')', tuple(v * (1 - u * .8) for v in (235, 235, 245)), .8)
        # regalos
        for x, y, w, h, col in ((376, 652, 46, 38, (45, 100, 190)), (426, 664, 38, 26, (170, 40, 120))):
            c.pintar(rect(x, y, x + w, y + h), ":%", mezcla(col, (255, 255, 255), .25), col, .2)
            c.pintar(rect(x + w / 2 - 4, y, x + w / 2 + 4, y + h), "|", (150, 90, 20), (250, 200, 80), .3)
            c.texto(x + w / 2, y - 5, "\\o/", (255, 215, 100), .4)

    def shiba(self, c, t, vaiven):
        naranja, crema, oscuro = (214, 128, 50), (250, 232, 200), (120, 62, 24)
        r = math.sin(t * 2.2) * 1.5
        # cola enroscada que se menea
        cx, cy = 478 + math.sin(t * 7) * 6, 838
        cola = elipse(cx, cy, 25, 25) & ~elipse(cx - 3, cy + 3, 8, 8)
        c.pintar(cola, "~(;", crema, naranja, .25)
        cuerpo = elipse(420, 862, 54 + r, 58) | rect(372, 862, 468, 908)
        c.pintar(cuerpo, ";:~", (245, 185, 110), naranja, .25)
        c.pintar(elipse(420, 872, 28, 40), ":.", (255, 255, 240), crema, .3)
        for x in (392, 448):                                  # patas
            c.pintar(elipse(x, 906, 17, 11), "u" if "u" in IDX else "o", (190, 150, 110), crema, .3)
        hx, hy = 420 + vaiven * 60, 790 + r * .5
        for s in (-1, 1):                                     # orejas
            c.pintar(poligono([(hx + s * 50, hy - 48), (hx + s * 46, hy + 2), (hx + s * 12, hy - 28)]), "^", (250, 190, 110), naranja, .3)
            c.pintar(poligono([(hx + s * 43, hy - 34), (hx + s * 40, hy - 10), (hx + s * 24, hy - 24)]), "x", (255, 190, 180), (226, 140, 130), .35)
        cabeza = elipse(hx, hy, 46, 39)
        c.pintar(cabeza, ":;", (250, 190, 115), (224, 138, 56), .35)
        c.pintar(borde(cabeza), "'", oscuro, None, .3)
        c.pintar(cabeza & (elipse(hx - 24, hy + 17, 22, 18) | elipse(hx + 24, hy + 17, 22, 18) | elipse(hx, hy + 22, 24, 20)),
                 ".:", (255, 255, 245), crema, .42)
        cierra = (t % 5.5) > 5.1
        for s in (-1, 1):
            c.pintar(elipse(hx + s * 14, hy - 12, 6, 5), ".", (255, 250, 235), crema, .5)
            if cierra:
                c.texto(hx + s * 19, hy + 1, "^", (50, 24, 12), .7)
            else:
                c.pintar(elipse(hx + s * 19, hy, 5, 7), " ", bg=(34, 16, 10), em=.5)
                c.poner(hx + s * 19 - 3, hy - 5, '·', (255, 255, 255), 1)
        c.pintar(elipse(hx, hy + 12, 8, 6), " ", bg=(34, 18, 14), em=.4)
        c.texto(hx, hy + 23, "\\_/\\_/", (110, 56, 30), .6)
        if (t % 4) < 2:
            c.pintar(elipse(hx, hy + 33, 6, 7), "u" if "u" in IDX else ".", (255, 190, 190), (232, 90, 110), .5)
        # gorro de Santa
        punta = (hx + 44 + math.sin(t * 3) * 4 + vaiven * 150, hy - 58)
        gorro = poligono([(hx - 30, hy - 32), (hx - 6, hy - 70), (hx + 22, hy - 76), punta, (hx + 26, hy - 56), (hx + 30, hy - 32)])
        c.pintar(gorro, "%#:", (255, 95, 95), (190, 24, 40), .4)
        ala = rect(hx - 34, hy - 38, hx + 34, hy - 26)
        c.pintar(ala, "@o", (255, 255, 255), (232, 232, 240), .5)
        c.pintar(elipse(punta[0], punta[1] + 4, 10, 10), "@*", (255, 255, 255), (238, 238, 246), .55)

    def equipaje(self, c, t):
        # arbolito de viaje y saco de regalos en el otro asiento
        for k, (y, w) in enumerate(((760, 22), (790, 32), (822, 44))):
            hoja = poligono([(76, y - 6), (76 + w, y + 46), (76 - w, y + 46)])
            c.pintar(hoja, "&%*^", (70, 190, 110), (16, 80, 48), .3)
        for i in range(16):
            y = 772 + i * 6
            x = 76 + math.sin(i * 2.3) * (8 + i * 1.8)
            c.poner(x, y, 'o', LUCES[(i + int(t * 3)) % 5], 1)
        c.texto(76, 746, "★", (255, 225, 100), 1)
        c.pintar(rect(56, 868, 96, 896), "=#", (210, 110, 70), (140, 60, 36), .2)
        saco = elipse(172, 868, 44, 40) | poligono([(154, 834), (190, 834), (180, 850), (164, 850)])
        c.pintar(saco, "x%:", (190, 140, 90), (128, 84, 48), .2)
        c.pintar(rect(158, 836, 188, 844), "=", (255, 215, 100), (180, 130, 40), .4)
        c.texto(172, 872, "★", (255, 215, 110), .8)
        for x, y, col in ((150, 826, (60, 130, 220)), (176, 820, (230, 60, 70)), (196, 828, (90, 200, 120))):
            c.pintar(rect(x - 9, y - 8, x + 9, y + 12), "+", (255, 240, 200), col, .35)

    def render(self, t, dt=1 / 30):
        self.km += self.vel * dt
        golpe = (t * self.vel / 62) % 1.5
        salto = 2 if golpe < .07 or .2 < golpe < .27 else 0       # traqueteo
        vaiven = math.sin(t * 2.3) * .06 + math.sin(t * 5.1) * .015
        afuera = self.paisaje.dibujar(t, self.km)
        self.trineo(afuera, t)
        self.titulo(afuera, t)
        self.paisaje.nevar(afuera, t, self.km)
        c = self.vagon.copia()
        m = self.ventana
        for nombre in ("g", "fg", "bg", "em"):
            getattr(c, nombre)[m] = getattr(afuera, nombre)[m]
        brillo = m & (((PX + PY * .6) % 330) < 20) & (c.g == 0)    # reflejo del vidrio
        c.bg[brillo] = c.bg[brillo] * .93 + 16
        self.decoracion(c, t, vaiven)
        self.mesa(c, t, vaiven)
        self.equipaje(c, t)
        self.shiba(c, t, vaiven)
        c.pintar(rect(64, 50, 476, 84), " ", bg=(16, 10, 8), em=1)   # letrero

        # luz cálida del vagón (no afecta lo que brilla)
        calor = np.clip(1.12 - np.hypot((PX - 270) / 560, (PY - 560) / 700), .6, 1.05)[..., None]
        sala = calor * np.array((1.04, .9, .78))
        em = c.em[..., None]
        k = sala * (1 - em) + em
        alfa = self.atlas[c.g].transpose(0, 2, 1, 3).reshape(FILAS * CH, COLS * CW, 1)
        grande = lambda a: np.repeat(np.repeat(a.astype(np.float32), CH, 0), CW, 1)
        img = grande(c.bg * k) * (1 - alfa) + grande(c.fg * k) * alfa
        img *= min(1, t * 1.5)
        lienzo = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).swapaxes(0, 1))
        halo = c.fg * np.where((c.em > .7) & (c.g > 0), c.em, 0)[..., None]
        calido = (c.fg[..., 0] > 200) & (c.fg[..., 2] < 190)
        halo[m & (PY > 338) & ~calido] *= .15                        # la nieve no deslumbra
        halo = pygame.surfarray.make_surface(np.clip(halo, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 75), (5, 100), (12, 110)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            suave = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            suave.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(suave, (0, 0), special_flags=pygame.BLEND_ADD)
        # letrero LED que corre
        ancho = self.led_img.get_width()
        x = 76 - (t * 70) % ancho
        lienzo.set_clip(pygame.Rect(72, 52, 396, 30))
        while x < 468:
            lienzo.blit(self.led_img, (x, 67 - self.led_img.get_height() / 2))
            x += ancho
        for y in range(52, 82, 3):
            pygame.draw.line(lienzo, (16, 10, 8), (72, y), (468, y))
        lienzo.set_clip(None)
        if salto:
            lienzo.scroll(0, salto)
        return lienzo


# ───────────────────────────── sonido ──────────────────────────────────────────
SR = 44100


def musica():
    """We Wish You a Merry Christmas (villancico tradicional, dominio público)."""
    n = dict(d=293.66, e=329.63, f=369.99, G=392.0, A=440.0, B=493.88, C=523.25, D=587.33)
    cancion = ("d1 G1 G.5 A.5 G.5 f.5 e1 e1 e1 A1 A.5 B.5 A.5 G.5 f1 d1 d1 B1 B.5 C.5 B.5 A.5 G1 e1 d.5 d.5 e1 A1 f1 G2 "
               "d1 G1 G1 G1 f2 f1 G1 f1 e1 d2 A1 B1 A1 G1 D1 d1 d.5 d.5 e1 A1 f1 G2 r2").split()
    pulso = .36
    salida = np.zeros(int(SR * (sum(float(s[1:]) for s in cancion) * pulso + 1)))
    pos = 0.0
    for s in cancion:
        dur = float(s[1:]) * pulso
        if s[0] != 'r':
            t = np.arange(int((dur + .6) * SR)) / SR
            onda = sum(v * np.sin(math.tau * n[s[0]] * m * t) * np.exp(-t * k)
                       for m, v, k in ((2, 1, 4.5), (4, .28, 7), (6.02, .1, 10), (1, .45, 3)))
            i = int(pos * SR)
            largo = min(len(onda), len(salida) - i)
            salida[i:i + largo] += onda[:largo] * np.minimum(1, t[:largo] / .005)
        pos += dur
    return salida / np.abs(salida).max() * .34


def traqueteo(seg=6):
    """Rumor del tren y el 'clac-clac' de las juntas de la vía."""
    r = np.random.default_rng(8)
    n = SR * seg
    grave = np.convolve(r.standard_normal(n), np.ones(220) / 220, "same") * .9
    largo = int(.12 * SR)
    t = np.arange(largo) / SR
    clac = (np.convolve(r.standard_normal(largo), np.ones(14) / 14, "same") * 1.3 + np.sin(math.tau * 95 * t)) * np.exp(-t * 45)
    for k in range(int(seg / 1.5)):
        for d, v in ((0, .3), (.2, .22)):
            i = int((k * 1.5 + d) * SR)
            grave[i:i + largo] += clac * v
    return grave * .6


def silbato():
    t = np.arange(int(SR * 1.6)) / SR
    s = sum(np.sin(math.tau * f * t * (1 + .002 * np.sin(math.tau * 5 * t))) for f in (349, 440, 523))
    env = np.minimum(1, t / .08) * np.clip((1.6 - t) / .5, 0, 1)
    return s * env * .1


def a_sonido(onda):
    d = (np.clip(onda, -1, 1) * 30000).astype(np.int16)
    canales = pygame.mixer.get_init()[2]
    if canales > 1:
        d = np.repeat(d[:, None], canales, 1)
    return pygame.sndarray.make_sound(np.ascontiguousarray(d))


def main():
    ap = argparse.ArgumentParser(description="Expreso de Navidad")
    ap.add_argument("--nombre", default="", help="aparece en el letrero del tren")
    args = ap.parse_args()

    pygame.mixer.pre_init(SR, -16, 1, 512)
    pygame.init()
    alto = min(ALTO, pygame.display.Info().current_h - 90)
    tam = (round(ANCHO * alto / ALTO), alto)
    pantalla = pygame.display.set_mode(tam)
    pygame.display.set_caption("Expreso de Navidad")
    escena = Escena(args.nombre)
    sonidos = None
    if pygame.mixer.get_init():
        sonidos = [a_sonido(musica()), a_sonido(traqueteo()), a_sonido(silbato())]
        sonidos[0].play(loops=-1)
        sonidos[1].play(loops=-1)

    reloj, t, pausa, mudo = pygame.time.Clock(), 0.0, False, False
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_SPACE:
                pausa = not pausa
            elif e.key == pygame.K_UP:
                escena.vel = min(160, escena.vel + 20)
            elif e.key == pygame.K_DOWN:
                escena.vel = max(10, escena.vel - 20)
            elif e.key == pygame.K_h and sonidos:
                sonidos[2].play()
            elif e.key == pygame.K_m and sonidos:
                mudo = not mudo
                for s in sonidos:
                    s.set_volume(0 if mudo else 1)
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
