#!/usr/bin/env python3
"""ECLIPSE VIOLETA: un mundo dark fantasy pintado con caracteres en tiempo real.

Uso:       python3 eclipse_violeta.py
Requiere:  pygame y numpy
Teclas:    E o clic: lanzar hechizo · D: despertar al dragón
        M sonido · ESPACIO pausa · ESC salir
"""
import math

import numpy as np
import pygame

ANCHO, ALTO = 540, 960
CW, CH = 4, 6                                  # celdas finas: más detalle
COLS, FILAS = ANCHO // CW, ALTO // CH          # 135 x 160 caracteres
PX, PY = np.meshgrid(np.arange(COLS, dtype=np.float32) * CW + CW / 2,
                     np.arange(FILAS, dtype=np.float32) * CH + CH / 2)
ORILLA = 612                                   # donde empieza el lago
FILA_ORILLA = ORILLA // CH
SOL = (270.0, 262.0, 92.0)                     # centro y radio del eclipse
rng = np.random.default_rng(13)

GLIFOS = " .·:;-=+*x%#@&oO0|/\\()[]<>^~'`,_!vVwWY✦★♦†"
IDX = {c: i for i, c in enumerate(GLIFOS)}


def rampa(s):
    return np.array([IDX[c] for c in s], np.uint8)


R_CIELO = rampa("   ..··::")
R_LUZ = rampa(" .:-=+*%#@")
R_NUBE = rampa(" .·:-~=+")
R_PIEDRA = rampa("::;|+x%#")
R_AGUA = rampa(" .-~~==*")


def col(r, g, b):
    return np.array((r, g, b), np.float32)


NEGRO = col(7, 3, 14)
VIOLETA = col(132, 58, 214)
LILA = col(190, 130, 255)
MAGENTA = col(232, 80, 210)
PLATA = col(236, 228, 255)
CIAN = col(110, 225, 255)


def suave(v):
    v = np.clip(v, 0, 1)
    return v * v * (3 - 2 * v)


def mezclar(a, b, k):
    return a + (b - a) * k


# ───────────────────────────── ruido (nubes, niebla, roca) ─────────────────────
def _textura(n=256):
    t = np.zeros((n, n), np.float32)
    amp = .5
    for frec in (4, 8, 16, 32, 64):
        base = rng.random((frec, frec)).astype(np.float32)
        x = np.arange(n) * frec / n
        i = x.astype(int)
        f = suave(x - i).astype(np.float32)
        a, b = base[i % frec], base[(i + 1) % frec]
        filas = a + (b - a) * f[:, None]
        t += amp * (filas[:, i % frec] + (filas[:, (i + 1) % frec] - filas[:, i % frec]) * f[None, :])
        amp *= .55
    return (t - t.min()) / (t.max() - t.min())


RUIDO = _textura()


def ruido(x, y):
    return RUIDO[np.asarray(y).astype(np.int32) & 255, np.asarray(x).astype(np.int32) & 255]


# ───────────────────────────── formas ──────────────────────────────────────────
def zona(x0, y0, x1, y1):
    return (slice(max(0, int(y0 // CH) - 1), max(0, min(FILAS, int(y1 // CH) + 2))),
            slice(max(0, int(x0 // CW) - 1), max(0, min(COLS, int(x1 // CW) + 2))))


def poli(m, pts):
    """Suma un polígono a la máscara m (solo calcula su recuadro)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    z = zona(min(xs), min(ys), max(xs), max(ys))
    x, y = PX[z], PY[z]
    d = np.zeros(x.shape, bool)
    for (a, b), (c, e) in zip(pts, pts[-1:] + pts[:-1]):
        if b != e:
            d ^= ((b > y) != (e > y)) & (x < (c - a) * (y - b) / (e - b) + a)
    m[z] |= d
    return m


def caja(m, x0, y0, x1, y1):
    z = zona(x0, y0, x1, y1)
    m[z] |= (PX[z] >= x0) & (PX[z] < x1) & (PY[z] >= y0) & (PY[z] < y1)
    return m


def disco(m, cx, cy, rx, ry):
    z = zona(cx - rx, cy - ry, cx + rx, cy + ry)
    m[z] |= ((PX[z] - cx) / rx) ** 2 + ((PY[z] - cy) / ry) ** 2 <= 1
    return m


def vacio():
    return np.zeros(PX.shape, bool)


def trazo(m, x1, y1, x2, y2, g1, g2):
    dx, dy = x2 - x1, y2 - y1
    d = math.hypot(dx, dy) or 1
    nx, ny = -dy / d, dx / d
    g1, g2 = max(g1, 2.2), max(g2, 2.2)
    return poli(m, [(x1 + nx * g1, y1 + ny * g1), (x2 + nx * g2, y2 + ny * g2),
                    (x2 - nx * g2, y2 - ny * g2), (x1 - nx * g1, y1 - ny * g1)])


def filo(m, dx=0, dy=1):
    """Celdas del borde de una forma que miran hacia (-dx, -dy)."""
    return m & ~np.roll(np.roll(m, dy, 0), dx, 1)


class Lienzo:
    def __init__(self):
        self.c = np.zeros((FILAS, COLS, 3), np.float32)
        self.g = np.zeros((FILAS, COLS), np.uint8)

    def pintar(self, m, color, glifos=None, tono=None):
        self.c[m] = color[m] if getattr(color, "ndim", 1) == 3 else color
        if glifos is not None:
            if tono is None:
                self.g[m] = glifos[-1]
            else:
                self.g[m] = glifos[(np.clip(tono[m], 0, .999) * len(glifos)).astype(np.int32)]

    def punto(self, x, y, ch, color):
        c, f = int(x // CW), int(y // CH)
        if 0 <= c < COLS and 0 <= f < FILAS:
            self.g[f, c] = IDX[ch]
            self.c[f, c] = color

    def luz(self, cx, cy, radio, color, fuerza=1.0):
        z = zona(cx - radio * 2, cy - radio * 2, cx + radio * 2, cy + radio * 2)
        d2 = (PX[z] - cx) ** 2 + (PY[z] - cy) ** 2
        self.c[z] += np.exp(-d2 / (radio * radio))[..., None] * color * fuerza


# ───────────────────────────── piezas fijas ────────────────────────────────────
def arbol_espinas():
    m = vacio()
    r = np.random.default_rng(5)

    def rama(x, y, ang, largo, g, n):
        x2, y2 = x + math.cos(ang) * largo, y + math.sin(ang) * largo
        trazo(m, x, y, x2, y2, g, g * .62)
        if n:
            for giro in (-.62, .7):
                rama(x2, y2, ang + giro + r.uniform(-.3, .3), largo * r.uniform(.6, .8), g * .6, n - 1)

    rama(-8, 40, .25, 68, 9, 4)
    rama(548, 24, 2.85, 72, 9, 4)
    rama(-6, 250, -.35, 40, 6, 3)
    rama(546, 232, 3.55, 44, 6, 3)
    return m


class Catedral:
    """Silueta gótica sobre un peñasco, con sus ventanas."""

    def __init__(self):
        m = vacio()
        self.ventanas = []

        def torre(x, base, alto, ancho, aguja):
            top = base - alto
            caja(m, x - ancho / 2, top, x + ancho / 2, base)
            caja(m, x - ancho / 2 - 4, top - 4, x + ancho / 2 + 4, top + 5)
            poli(m, [(x - ancho / 2 - 2, top), (x, top - aguja), (x + ancho / 2 + 2, top)])
            trazo(m, x, top - aguja + 8, x, top - aguja - 14, 2, 2)
            caja(m, x - 6, top - aguja - 8, x + 6, top - aguja - 4)
            for dx in (-ancho / 2 - 2, ancho / 2 + 2):
                poli(m, [(x + dx - 4, top), (x + dx, top - 26), (x + dx + 4, top)])
            for k in range(int((alto - 16) // 40)):
                self.ventanas.append((x, top + 16 + k * 40, 22))

        # arbotantes
        for s in (-1, 1):
            for x, y in ((118, 470), (96, 510)):
                trazo(m, 270 + s * (270 - x), 560, 270 + s * (270 - x), y, 5, 5)
                poli(m, [(270 + s * (265 - x), y), (270 + s * (270 - x), y - 30), (270 + s * (275 - x), y)])
                trazo(m, 270 + s * (270 - x), y + 6, 270 + s * 56, y - 34, 3, 3)
        torre(152, 566, 92, 30, 62)
        torre(388, 566, 92, 30, 62)
        torre(194, 562, 150, 38, 92)
        torre(346, 562, 150, 38, 92)
        torre(234, 520, 128, 22, 66)
        torre(306, 520, 128, 22, 66)
        torre(270, 468, 112, 36, 124)                                   # aguja mayor
        poli(m, [(214, 568), (214, 476), (270, 414), (326, 476), (326, 568)])  # nave
        caja(m, 138, 520, 402, 568)
        for x in range(140, 398, 17):
            poli(m, [(x, 522), (x + 5, 508), (x + 10, 522)])
        for x in (164, 182, 358, 376):
            self.ventanas.append((x, 532, 22))
        for x in (232, 308):
            self.ventanas.append((x, 508, 36))
        self.m = m
        # peñasco del que nace
        r = vacio()
        poli(r, [(46, 616), (74, 590), (96, 572), (134, 556), (200, 564), (340, 562), (410, 554),
                 (450, 576), (470, 594), (502, 616)])
        poli(r, [(248, 560), (292, 560), (306, 616), (234, 616)])
        self.roca = r
        self.puerta = poli(vacio(), [(253, 566), (253, 534), (270, 512), (287, 534), (287, 566)])
        self.escalera = poli(vacio(), [(258, 566), (282, 566), (300, 616), (240, 616)])


def crear_montes():
    capas = []
    for base, amp, color, semilla in ((500, 92, col(46, 20, 88), 7), (548, 74, col(30, 12, 60), 101), (590, 46, col(17, 7, 36), 190)):
        x = PX[0]
        alto = base - amp * (ruido(x * .42 + semilla, np.full(COLS, semilla)) * 1.5 - .45) - 13 * ruido(x * 2.1, np.full(COLS, semilla + 9))
        lateral = np.abs(x - 270) / 270
        alto = alto - 38 * lateral ** 2
        capas.append(((PY > alto[None, :]) & (PY < ORILLA), color))
    return capas


# ───────────────────────────── escena ──────────────────────────────────────────
class Escena:
    FRASES = ["cuando el sol muere, ellos despiertan", "el dragón recuerda tu nombre",
              "la catedral lleva mil años esperando", "toda magia tiene un precio"]

    def __init__(self):
        self.atlas = self._atlas()
        self.catedral = Catedral()
        self.montes = crear_montes()
        self.espinas = arbol_espinas()
        self.grano = ruido(PX * 1.7, PY * 1.3).astype(np.float32)
        dx, dy = PX - SOL[0], PY - SOL[1]
        self.dist = np.hypot(dx, dy)
        self.ang = np.arctan2(dy, dx)
        estrellas = rng.integers(0, FILA_ORILLA - 12, 420), rng.integers(0, COLS, 420)
        self.estrellas = estrellas
        self.fase = rng.uniform(0, 6.3, 420).astype(np.float32)
        self.titulo1 = self._rotulo("ECLIPSE", 82, 76)
        self.titulo2 = self._rotulo("V I O L E T A", 32, 126)
        self.cursiva = pygame.font.SysFont("dejavuserif,liberationserif,serif", 18, italic=True)
        self.particulas = rng.uniform(0, 1, (170, 4)).astype(np.float32)
        vy, vx = np.mgrid[0:ALTO // 2, 0:ANCHO // 2].astype(np.float32)
        d = ((vx / (ANCHO / 2) - .5) * 1.35) ** 2 + ((vy / (ALTO / 2) - .5) * 1.1) ** 2
        v = (np.clip(1.14 - d * .85, .22, 1) * 255).astype(np.uint8)
        self.viñeta = pygame.surfarray.make_surface(np.repeat(v.T[..., None], 3, 2))
        self.viñeta = pygame.transform.smoothscale(self.viñeta, (ANCHO, ALTO))
        self.hechizo, self.dragon_t, self.rugido = -9.0, 1.5, False

    def _atlas(self):
        ruta = pygame.font.match_font("dejavusansmono,liberationmono,consolas,menlo", bold=True)
        fuente = pygame.font.Font(ruta, 7)
        atlas = np.zeros((len(GLIFOS), CH, CW), np.float32)
        for i, c in enumerate(GLIFOS):
            s = fuente.render(c, True, (255, 255, 255), (0, 0, 0))
            celda = pygame.Surface((CW, CH))
            celda.blit(s, ((CW - s.get_width()) // 2, (CH - s.get_height()) // 2))
            atlas[i] = pygame.surfarray.array3d(celda)[:, :, 0].T / 255
        return np.clip(atlas * 1.4, 0, 1)

    def _rotulo(self, texto, tam, y):
        ruta = pygame.font.match_font("dejavuserif,liberationserif,timesnewroman", bold=True)
        while True:
            s = pygame.font.Font(ruta, tam).render(texto, True, (255, 255, 255), (0, 0, 0))
            if s.get_width() <= 492:
                break
            tam -= 2
        base = pygame.Surface((ANCHO, ALTO))
        base.blit(s, s.get_rect(center=(270, y)))
        a = pygame.surfarray.array3d(base)[:, :, 0].T.astype(np.float32) / 255
        return a.reshape(FILAS, CH, COLS, CW).mean((1, 3))

    # — eventos —
    def lanzar(self, t):
        self.hechizo = t

    def despertar(self, t):
        self.dragon_t, self.rugido = t, True

    # — capas —
    def cielo(self, L, t):
        ys = PY[:, 0]
        paradas = [0, 170, 330, 470, 612, 960]
        colores = [(5, 2, 16), (18, 7, 44), (50, 16, 92), (98, 34, 128), (168, 74, 160), (168, 74, 160)]
        for k in range(3):
            L.c[:, :, k] = np.interp(ys, paradas, [c[k] for c in colores])[:, None]
        L.g[:] = IDX[' ']
        # aurora
        onda = ruido(PX * .55 + t * 7, PY * .12) * 90
        cortina = np.exp(-((PY - 190 - onda) / 55) ** 2) * ruido(PX * 1.9 - t * 5, PY * .2 + t * 2) ** 2
        L.c += cortina[..., None] * col(60, 70, 190) * 1.1
        # estrellas que titilan
        brillo = (.55 + .45 * np.sin(t * 2.1 + self.fase))
        f, c = self.estrellas
        L.c[f, c] += brillo[:, None] * col(170, 160, 215)
        L.g[f, c] = np.where(brillo > .93, IDX['✦'], np.where(brillo > .6, IDX['·'], IDX['.']))

    def eclipse(self, L, t):
        d, a = self.dist, self.ang
        r = SOL[2]
        fuera = np.maximum(d - r, 0)
        u = (a / math.tau + .5) * 256
        rayos = ruido(u * 2 + t * 6, fuera * .22 - t * 9) * .7 + ruido(u * 5 - t * 11, fuera * .1) * .6
        corona = np.exp(-fuera / (26 + rayos ** 3 * 120)) * (d >= r)
        L.c += (corona ** 1.3)[..., None] * col(175, 70, 255) * 1.05
        L.c += (np.exp(-fuera / 10) * (d >= r))[..., None] * col(215, 130, 235)
        # haces de luz que bajan por el cielo
        haz = ruido(u * 3 + t * 3, np.full_like(u, 40)) ** 3 * np.exp(-fuera / 260)
        L.c += haz[..., None] * col(105, 52, 170) * .85
        m = corona > .14
        L.g[m] = R_LUZ[(np.clip(corona[m] * rayos[m] * 1.5, 0, .99) * len(R_LUZ)).astype(np.int32)]
        aro = np.abs(d - r) < 4.2
        L.pintar(aro, PLATA * 1.1, R_LUZ)
        nucleo = d < r - 3
        tex = ruido(PX * 1.4 + t * 1.5, PY * 1.4)
        L.c[nucleo] = (col(3, 1, 8) + (tex * suave((d - r * .55) / (r * .45)))[..., None] * col(34, 12, 56))[nucleo]
        L.g[nucleo] = R_NUBE[(np.clip(tex[nucleo] - .25, 0, .99) * 6).astype(np.int32)]
        # destello de diamante
        dx, dy = SOL[0] + r * math.cos(-.75), SOL[1] + r * math.sin(-.75)
        pulso = 1 + .18 * math.sin(t * 2.7)
        L.luz(dx, dy, 17 * pulso, col(255, 235, 255), 1.3)
        cruz = (np.exp(-((PY - dy) / 2.6) ** 2) * np.exp(-np.abs(PX - dx) / (48 * pulso))
                + np.exp(-((PX - dx) / 2.2) ** 2) * np.exp(-np.abs(PY - dy) / (36 * pulso)))
        L.c += cruz[..., None] * col(215, 195, 255)

    def nubes(self, L, t):
        for centro, ancho, vel, color, umbral in ((330, 42, 5, col(34, 12, 66), .50), (424, 58, -8, col(70, 28, 110), .48)):
            v = ruido(PX * .5 + t * vel, PY * 1.9) * .75 + ruido(PX * 1.6 + t * vel * 2, PY * 4) * .25
            k = suave((v - umbral) * 4.5) * np.exp(-((PY - centro) / ancho) ** 2)
            luz = np.clip((v - ruido(PX * .5 + t * vel, (PY - 14) * 1.9) * .75 - .12) * 4, 0, 1)
            L.c += (color + luz[..., None] * col(110, 50, 140) - L.c) * (k * .92)[..., None]
            m = k > .35
            L.g[m] = R_NUBE[(np.clip(k[m] * .6 + luz[m] * .5, 0, .99) * len(R_NUBE)).astype(np.int32)]

    def dragon(self, L, t):
        p = (t - self.dragon_t) / 11.0
        if p > 1.6:
            self.dragon_t, p = t, 0.0
        if not 0 <= p <= 1:
            return
        ida = -1 if int(self.dragon_t) % 2 == 0 and self.dragon_t > 2 else 1
        cx = 270 - ida * 390 + ida * p * 780
        cy = 404 - math.sin(p * math.pi) * 72 + math.sin(t * 4.4) * 7
        aleteo = math.sin(t * 4.4)
        e = 1.3
        P = lambda pts: [(cx + ida * x * e, cy + y * e) for x, y in pts]
        lejos, cerca = vacio(), vacio()

        def ala(m, sx, a):
            h = .92 + .38 * a                                  # cuánto se levanta
            W = lambda x, y: (sx + x, y * h - 4)
            hombro, codo, muneca = W(14, 0), W(30, -56), W(10, -86)
            puntas = [W(-66, -132), W(-112, -84), W(-108, -30), W(-70, 4)]
            huecos = [W(-44, -78), W(-52, -46), W(-46, -16)]
            borde_ala = [hombro, codo, muneca]
            for i, punta in enumerate(puntas):                 # garras con muescas profundas
                borde_ala.append(punta)
                if i < 3:
                    borde_ala.append(huecos[i])
            borde_ala.append(W(-22, 10))
            poli(m, P(borde_ala))
            for ini, fin in [(hombro, codo), (codo, muneca)] + [(muneca, q) for q in puntas]:
                (a1, b1), (a2, b2) = P([ini, fin])
                trazo(m, a1, b1, a2, b2, 2.6, 2)
                if fin != codo and fin != muneca:
                    huesos.append((a1, b1, a2, b2))

        huesos = []
        ala(lejos, 44, aleteo * .7)
        # cuerpo, cola, cuello y cabeza
        col_pts = []
        for i in range(17):
            u = i / 16
            col_pts.append((-112 + u * 190, math.sin(u * 6 - t * 4.4) * 9 * (1 - u) + (-22 if u > .82 else 0) * (u - .82) * 5))
        for i, ((x1, y1), (x2, y2)) in enumerate(zip(col_pts, col_pts[1:])):
            u = i / 16
            g = (2 + 13 * math.sin(min(1, u * 1.45) * math.pi / 2)) * (1 - .62 * max(0, u - .68) / .32)
            (a1, b1), (a2, b2) = P([(x1, y1), (x2, y2)])
            trazo(cerca, a1, b1, a2, b2, g, g)
            if i % 2 and 2 < i < 13:
                poli(cerca, P([(x1 - 4, y1 - g), (x1 - 9, y1 - g - 10), (x1 + 6, y1 - g)]))
        hx, hy = col_pts[-1]
        poli(cerca, P([(hx - 6, hy - 9), (hx + 14, hy - 8), (hx + 36, hy + 1), (hx + 14, hy + 3), (hx - 4, hy + 8)]))
        poli(cerca, P([(hx + 4, hy + 5), (hx + 30, hy + 10), (hx + 2, hy + 13)]))
        poli(cerca, P([(hx - 2, hy - 8), (hx - 30, hy - 24), (hx + 8, hy - 10)]))
        poli(cerca, P([(-112, col_pts[0][1]), (-132, col_pts[0][1] - 10), (-126, col_pts[0][1]), (-132, col_pts[0][1] + 10)]))
        ala(cerca, 14, aleteo)
        # membranas a contraluz, huesos oscuros y contorno encendido
        def contorno(m):
            return filo(m, 0, 1) | filo(m, 0, -1) | filo(m, 1, 0) | filo(m, -1, 0)

        pliegue = (np.sin(np.hypot(PX - cx, PY - cy + 20) / 7) * .5 + .5)[..., None]
        L.pintar(lejos, mezclar(col(44, 8, 86), col(76, 22, 128), pliegue), R_PIEDRA, self.grano * .5 + .3)
        L.pintar(contorno(lejos), col(150, 82, 220), rampa("+"))
        L.pintar(cerca, mezclar(col(70, 14, 108), col(132, 38, 164), pliegue), R_PIEDRA, self.grano * .5 + .3)
        nervios = vacio()
        for a1, b1, a2, b2 in huesos[-4:]:                       # huesos del ala cercana
            trazo(nervios, a1, b1, a2, b2, 2.2, 2.2)
        L.pintar(nervios, col(226, 140, 250), rampa("+"))
        cuerpo = vacio()
        for (x1, y1), (x2, y2) in zip(col_pts, col_pts[1:]):
            (a1, b1), (a2, b2) = P([(x1, y1), (x2, y2)])
            u = (x1 + 112) / 190
            g = (4 + 17 * math.sin(min(1, u * 1.45) * math.pi / 2)) * (1 - .55 * max(0, u - .68) / .32)
            trazo(cuerpo, a1, b1, a2, b2, g, g)
        L.pintar(cuerpo, col(24, 6, 46) + (self.grano * 30)[..., None], R_PIEDRA, self.grano * .7)
        L.pintar(contorno(cerca), col(255, 190, 255), R_LUZ, self.grano * .3 + .6)
        ox, oy = P([(hx + 12, hy - 3)])[0]
        L.punto(ox, oy, '@', col(255, 245, 170))
        L.luz(ox, oy, 6, col(255, 190, 90), .8)
        if .38 < p < .66:                                           # aliento violeta
            bx, by = P([(hx + 34, hy + 6)])[0]
            for i in range(230):
                u = (i * .618 + t * 2.6) % 1
                abre = ((i * .377) % 1 - .5) * (8 + u * 74)
                color = mezclar(col(255, 225, 255), col(150, 50, 230), u)
                L.punto(bx + ida * u * 135, by + u * 62 + abre, '@*+·'[min(3, int(u * 4))], color)
            L.luz(bx + ida * 40, by + 20, 46, col(160, 70, 220), .55)

    def paisaje(self, L, t):
        for i, (m, color) in enumerate(self.montes):
            L.pintar(m, color + (self.grano * 13)[..., None], R_PIEDRA, self.grano * .7)
            L.pintar(filo(m), mezclar(color, col(200, 110, 230), .55 - i * .12), rampa("^"))
            niebla = np.exp(-((PY - (548 + i * 30)) / 26) ** 2) * ruido(PX * .7 + t * (6 - i * 5), PY * 2)
            L.c += (col(118, 56, 164) - L.c) * np.clip(niebla * .85, 0, .8)[..., None]

    def castillo(self, L, t):
        k = self.catedral
        L.pintar(k.roca, col(16, 7, 32) + (self.grano * 26)[..., None] * col(1, .5, 1.5), R_PIEDRA, self.grano)
        L.pintar(filo(k.roca), col(150, 80, 190), R_PIEDRA, self.grano)
        sombra = suave((PX - 150) / 240)
        cuerpo = mezclar(col(30, 12, 54), col(11, 4, 24), sombra[..., None]) + (self.grano * 12)[..., None]
        ladrillo = ((PY.astype(int) // 12) % 2 == 0)
        L.pintar(k.m, cuerpo, R_PIEDRA, self.grano * .55 + ladrillo * .15)
        L.pintar(filo(k.m, 1, 0), col(190, 104, 236), rampa("|"))          # contraluz
        L.pintar(filo(k.m, -1, 0), col(104, 52, 158), rampa("|"))
        L.pintar(filo(k.m, 0, 1), col(226, 150, 255), rampa("^"))
        L.pintar(k.escalera, col(60, 34, 92) + ((PY.astype(int) // 6) % 2 * 34)[..., None], rampa("="))
        for i, (x, y, h) in enumerate(k.ventanas):
            f = .8 + .14 * math.sin(t * 5 + i * 2.1) + .06 * math.sin(t * 17 + i)
            color = (col(196, 120, 255) if i % 4 else col(120, 220, 255)) * f
            L.punto(x, y - 4, '^', color)
            for yy in range(int(y) + 2, int(y + h), 6):
                L.punto(x - 2, yy, '#', color * 1.05)
                L.punto(x + 2, yy, '#', color * .8)
        # puerta y rosetón
        L.pintar(k.puerta, col(150, 70, 235) + (np.exp(-((PX - 270) / 9) ** 2) * 100)[..., None], rampa("|"))
        d = np.hypot(PX - 270, PY - 466)
        a = np.arctan2(PY - 466, PX - 270)
        rosa = d < 22
        petalo = .5 + .5 * np.cos(a * 8 + t * .9)
        color = mezclar(col(110, 40, 210), col(255, 150, 240), (petalo * (d / 22))[..., None])
        L.pintar(rosa, color, R_LUZ, petalo * .6 + .35)
        L.pintar(rosa & ((np.abs(d - 11) < 2.6) | (d > 19)), col(30, 8, 50), rampa("o"))
        L.luz(270, 466, 30, col(120, 50, 190), .5)
        L.luz(270, 548, 26, col(140, 70, 220), .55)

    def rocas_flotantes(self, L, t):
        for i, (x, y, s) in enumerate(((66, 398, 1.0), (478, 372, .85), (500, 472, .5), (44, 478, .45))):
            y += math.sin(t * .9 + i * 2) * 7
            m = poli(vacio(), [(x - 36 * s, y), (x - 12 * s, y - 9 * s), (x + 34 * s, y - 3 * s), (x + 22 * s, y + 16 * s),
                               (x + 8 * s, y + 19 * s), (x - 2 * s, y + 46 * s), (x - 12 * s, y + 20 * s), (x - 27 * s, y + 14 * s)])
            L.pintar(m, col(20, 8, 40) + (self.grano * 26)[..., None], R_PIEDRA, self.grano)
            L.pintar(filo(m), col(196, 120, 240), rampa("^"))
            brilla = .75 + .25 * math.sin(t * 3 + i)
            for dx, h in ((-13, 22), (0, 34), (13, 17)):
                c = poli(vacio(), [(x + (dx - 5) * s, y - 5 * s), (x + (dx + 1) * s, y - h * s - 5), (x + (dx + 6) * s, y - 5 * s)])
                L.pintar(c, mezclar(col(120, 50, 220), CIAN, .35) * brilla, rampa("/"))
            L.luz(x, y - 14 * s, 24 * s, col(110, 70, 220), .6 * brilla)

    def lago(self, L, t):
        n = FILAS - FILA_ORILLA
        k = np.arange(n, dtype=np.float32)
        origen = np.clip(FILA_ORILLA - 1 - (k * 1.12).astype(int), 0, FILA_ORILLA - 1)
        hondo = (k / n)[:, None]
        ys = PY[FILA_ORILLA:, :]
        xs = PX[FILA_ORILLA:, :]
        onda = (np.sin(ys * .23 - t * 2.6 + ruido(xs * .6, ys * 2) * 5) * (.4 + hondo * 4.2)
                + np.sin(ys * .071 + t * 1.3) * hondo * 2.6)
        columnas = np.clip(np.arange(COLS)[None, :] + onda.astype(int), 0, COLS - 1)
        reflejo = L.c[origen[:, None], columnas]
        rizo = (.82 + .18 * np.sin(ys * .9 + ruido(xs * 1.2 + t * 9, ys * 3) * 6))[..., None]
        agua = reflejo * (.7 - .48 * hondo[..., None]) * rizo * col(.88, .82, 1.06) + col(5, 2, 17)
        L.c[FILA_ORILLA:] = agua
        luz = agua.sum(axis=2) / 390
        L.g[FILA_ORILLA:] = R_AGUA[(np.clip(luz + .12, 0, .99) * len(R_AGUA)).astype(np.int32)]
        # destellos bajo el eclipse
        ancho = 26 + (ys - ORILLA) * .42
        camino = np.exp(-((xs - 270) / ancho) ** 2)
        chispa = (ruido(xs * 2.3 + t * 17, ys * 5 - t * 8) > .66) & (camino > .35)
        L.c[FILA_ORILLA:][chispa] += col(150, 96, 210) * .55
        L.g[FILA_ORILLA:][chispa] = IDX['~']
        L.c[FILA_ORILLA] = col(180, 120, 230)

    def hechicera(self, L, t):
        x, y = 236, 896
        E = 1.35
        Q = lambda pts: [(x + (a - x) * E, y + (b - y) * E) for a, b in pts]
        v = math.sin(t * 2.1) * 6 + math.sin(t * 4.7) * 2.5
        roca = poli(vacio(), [(78, 960), (120, 918), (178, 894), (262, 886), (318, 900), (378, 930), (430, 960)])
        L.pintar(roca, col(9, 4, 20) + (self.grano * 24)[..., None], R_PIEDRA, self.grano)
        L.pintar(filo(roca), col(152, 80, 200), rampa("^"))
        # círculo de runas
        for anillo, rx, giro in ((0, 92, .5), (1, 68, -.8)):
            for i in range(64 - anillo * 16):
                a = i / (64 - anillo * 16) * math.tau + t * giro
                ch = "†♦✦x"[i // 4 % 4] if i % 4 == 0 else '·'
                L.punto(x + math.cos(a) * rx, y + 6 + math.sin(a) * rx * .24, ch,
                        mezclar(VIOLETA, col(255, 185, 255), .5 + .5 * math.sin(a * 3 - t * 4)))
        capa = poli(vacio(), Q([(x - 11, y - 76), (x + 11, y - 76), (x + 22, y - 44), (x + 40 + v * 2.4, y - 22 + v),
                              (x + 30 + v, y - 10), (x + 52 + v * 2, y + 6 + v * .5), (x + 16, y - 1), (x + 4, y + 8),
                              (x - 12, y), (x - 30, y + 6), (x - 20, y - 42)]))
        sombrero = poli(vacio(), Q([(x - 28, y - 88), (x - 10, y - 95), (x - 2, y - 114), (x + 18 + v * .7, y - 134 + v),
                                  (x + 10, y - 112), (x + 11, y - 95), (x + 30, y - 87)]))
        cabeza = disco(vacio(), x, y - 84 * E, 10 * E, 11 * E)
        pliegues = np.sin((PX - x + (PY - y) * (.2 - v * .012)) / 3.6)
        tela = mezclar(col(32, 10, 62), col(92, 36, 150), suave(pliegues * .8 + .3)[..., None])
        # penumbra para recortar la silueta
        L.c *= 1 - .55 * np.exp(-(((PX - x - 4) / 62) ** 2 + ((PY - y + 70) / 100) ** 2))[..., None]
        L.pintar(capa, tela, R_PIEDRA, self.grano * .5 + .3)
        L.pintar(cabeza, col(20, 8, 36), R_PIEDRA, self.grano)
        L.pintar(sombrero, col(26, 8, 52), R_PIEDRA, self.grano)
        todo = capa | sombrero | cabeza
        L.pintar(filo(todo, -1, 0), col(226, 150, 255), rampa("|"))
        L.pintar(filo(todo, 0, 1), col(200, 130, 245), rampa("^"))
        caja_m = caja(vacio(), x - 14 * E, y - 96 * E, x + 14 * E, y - 90 * E)
        L.pintar(caja_m, col(214, 170, 90), rampa("="))
        # brazo, báculo y orbe
        brazo = trazo(vacio(), x - 11, y - 84, x - 52, y - 76, 8, 5)
        L.pintar(brazo, col(60, 22, 100), R_PIEDRA, self.grano)
        palo = trazo(vacio(), x - 54, y - 6, x - 54, y - 150, 3, 3)
        L.pintar(palo, col(166, 120, 150), rampa("|"))
        ox, oy = x - 54, y - 166
        pulso = 1 + .2 * math.sin(t * 3.4) + max(0, 1 - (t - self.hechizo)) * 1.4
        L.luz(ox, oy, 25 * pulso, col(175, 80, 255), .95)
        orbe = disco(vacio(), ox, oy, 9, 9)
        L.pintar(orbe, col(232, 200, 255), R_LUZ, self.grano * .3 + .7)
        for i in range(14):
            a = t * 2.6 + i * .449
            r = (16 + 7 * math.sin(t * 3 + i)) * min(pulso, 1.5)
            L.punto(ox + math.cos(a) * r, oy + math.sin(a) * r * .75, '✦' if i % 3 == 0 else '·', col(220, 180, 255))

    def cristales(self, L, t):
        grupos = ((26, 956, ((-16, 62, -10), (2, 108, 4), (22, 76, 16), (40, 40, 14))),
                  (512, 958, ((14, 70, 12), (-4, 124, -6), (-28, 80, -18), (-48, 42, -16))))
        for n, (x, y, puntas) in enumerate(grupos):
            latido = .78 + .22 * math.sin(t * 2 + n * 2.4)
            L.luz(x, y - 46, 48, col(120, 45, 200), .55 * latido)
            for dx, h, inc in puntas:
                izq = poli(vacio(), [(x + dx - 11, y), (x + dx - 9 + inc * .7, y - h * .72), (x + dx + inc, y - h), (x + dx, y)])
                der = poli(vacio(), [(x + dx, y), (x + dx + inc, y - h), (x + dx + 10 + inc * .7, y - h * .72), (x + dx + 11, y)])
                alto = np.clip((y - PY) / h, 0, 1)[..., None]
                L.pintar(izq, mezclar(col(52, 14, 110), col(196, 130, 255), alto) * latido, rampa("/|"), self.grano)
                L.pintar(der, mezclar(col(28, 6, 66), col(120, 70, 210), alto) * latido, rampa("|\\"), self.grano)
                L.punto(x + dx + inc, y - h - 3, '✦', PLATA * latido)

    def aire(self, L, t):
        for i, (u, v, w, z) in enumerate(self.particulas):
            y = (v * ALTO - t * (9 + w * 30)) % ALTO
            x = (u * ANCHO + math.sin(t * (.4 + w) + i) * 20) % ANCHO
            brillo = .5 + .5 * math.sin(t * 3 + i * 1.7)
            if z > .9:                                       # luciérnagas cian
                L.punto(x, y, '*', CIAN * (.4 + .6 * brillo))
                L.luz(x, y, 6, col(30, 110, 160), brillo * .7)
            elif y > 330 or z > .5:
                L.punto(x, y, '·' if z > .3 else '.', mezclar(VIOLETA, PLATA, z) * (.45 + .5 * brillo))
        # estrella fugaz
        p = (t % 7.5) / .9
        if p < 1:
            n = int(t // 7.5)
            x0, y0 = 60 + (n * 197) % 380, 30 + (n * 53) % 90
            for j in range(22):
                q = p * 150 - j * 4
                if q > 0:
                    L.punto(x0 + q, y0 + q * .45, '✦' if j == 0 else '-', PLATA * (1 - j / 22))

    def onda_hechizo(self, L, t):
        u = t - self.hechizo
        if not 0 <= u < 1.6:
            return
        ox, oy = 182, 730
        d = np.hypot(PX - ox, PY - oy)
        r = u * 640
        aro = np.exp(-((d - r) / 15) ** 2) * (1 - u / 1.6)
        L.c += aro[..., None] * col(225, 140, 255) * 1.3
        L.g[aro > .3] = IDX['✦']
        L.c += col(90, 40, 140) * max(0, 1 - u * 3)
        ang = np.arctan2(PY - oy, PX - ox)
        rayo = (np.abs(np.sin(ang * 6 + ruido(d * 1.4, ang * 40 + t * 90) * 5)) < .09) & (d < min(r, 190))
        if u < .5:
            L.c[rayo] += col(190, 140, 255) * (1 - u * 2)
            L.g[rayo] = IDX['+']

    def titulos(self, L, t):
        y = PY
        for mascara, arriba, abajo, inicio in ((self.titulo1, col(255, 250, 255), col(172, 96, 255), .5),
                                               (self.titulo2, col(255, 214, 250), col(226, 100, 224), 1.6)):
            ve = PX < (t - inicio) * 330
            m = (mascara > .3) & ve
            if not m.any():
                continue
            sombra = np.roll(np.roll(m, 2, 0), 1, 1) & ~m
            L.pintar(sombra, col(10, 2, 22), rampa(" "))
            filas = np.nonzero(m.any(axis=1))[0]
            k = np.clip((y - PY[filas[0], 0]) / max(1, (filas[-1] - filas[0]) * CH), 0, 1)[..., None]
            color = mezclar(arriba, abajo, k)
            barrido = np.exp(-((PX + PY * .7 - (t * 190) % 1200 + 100) / 16) ** 2)[..., None]
            color = color + barrido * (255 - color)
            L.pintar(m, color, rampa("+*#@"), np.clip((mascara - .3) * 1.5, 0, 1))
        if t > 2.4:
            for i in range(-44, 45):
                ch = '♦' if i == 0 else '✦' if abs(i) == 44 else '=' if abs(i) < 14 else '-'
                L.punto(270 + i * CW, 152, ch, mezclar(PLATA, VIOLETA, abs(i) / 46))

    # — composición —
    def render(self, t):
        L = Lienzo()
        self.cielo(L, t)
        self.eclipse(L, t)
        self.nubes(L, t)
        self.paisaje(L, t)
        self.rocas_flotantes(L, t)
        self.castillo(L, t)
        self.dragon(L, t)
        self.lago(L, t)
        L.pintar(self.espinas, col(6, 2, 13), R_PIEDRA, self.grano * .4)
        L.pintar(filo(self.espinas), col(112, 58, 160), rampa("'"))
        self.cristales(L, t)
        self.hechicera(L, t)
        self.aire(L, t)
        self.onda_hechizo(L, t)
        self.titulos(L, t)

        color = np.clip(L.c, 0, 255)
        fondo = color * .74
        letra = np.minimum(color * 1.38 + 7, 255)
        alfa = self.atlas[L.g].transpose(0, 2, 1, 3).reshape(ALTO, ANCHO, 1)
        grande = lambda a: np.repeat(np.repeat(a, CH, 0), CW, 1)
        base = grande(fondo)
        img = base + (grande(letra) - base) * alfa
        img *= min(1, t * .7)
        lienzo = pygame.surfarray.make_surface(img.astype(np.uint8).swapaxes(0, 1))
        # resplandor: todo lo muy luminoso se desborda
        halo = np.clip((color - 142) * 1.6, 0, 255) * min(1, t * .7)
        halo[(PY[:, 0] > 40) & (PY[:, 0] < 150)] *= .3
        halo = pygame.surfarray.make_surface(halo.astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 70), (5, 95), (13, 110)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            difuso = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            difuso.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(difuso, (0, 0), special_flags=pygame.BLEND_ADD)
        lienzo.blit(self.viñeta, (0, 0), special_flags=pygame.BLEND_MULT)
        if t > 4:
            fase = (t - 4) % 6
            a = max(0, min(1, fase, 5 - fase))
            frase = self.FRASES[int((t - 4) / 6) % len(self.FRASES)]
            for c, d in (((0, 0, 0), 2), ((222, 205, 255), 0)):
                s = self.cursiva.render(frase, True, c)
                s.set_alpha(int(a * 255))
                lienzo.blit(s, s.get_rect(center=(270 + d, 944 + d)))
        # temblor al rugir o lanzar hechizo
        u = t - self.hechizo
        if 0 <= u < .35:
            lienzo.scroll(int(math.sin(u * 90) * 6 * (1 - u / .35)), 0)
        return lienzo


# ───────────────────────────── sonido ──────────────────────────────────────────
SR = 44100


def musica(seg=32):
    """Coro y campanas originales en mi menor, con tambor profundo (ciclo de 32 s)."""
    n = SR * seg
    salida = np.zeros(n)
    t4 = np.arange(SR * 9) / SR
    env = np.minimum(1, t4 / 1.8) * np.clip((9 - t4) / 1.8, 0, 1)

    def sumar(i, onda):
        idx = (np.arange(len(onda)) + i) % n                   # el final empata con el inicio
        np.add.at(salida, idx, onda)

    for k, acorde in enumerate(((82.41, 164.81, 196.0, 246.94), (65.41, 130.81, 196.0, 261.63),
                                (55.0, 110.0, 164.81, 220.0), (61.74, 123.47, 185.0, 246.94))):
        voz = np.zeros(len(t4))
        for f in acorde:
            for det in (-.6, .7):
                fase = math.tau * (f + det) * t4 + 1.4 * np.sin(math.tau * 4.8 * t4) * f / 320
                for m, v in ((1, 1), (2, .55), (3, .34), (4, .14), (5, .1)):
                    voz += v * np.sin(fase * m)
        sumar(k * 8 * SR, voz * env * .016)
    for k, f in enumerate((659.25, 987.77, 783.99, 739.99, 659.25, 523.25, 783.99, 659.25,
                           880.0, 659.25, 523.25, 587.33, 739.99, 987.77, 932.33, 739.99)):
        tt = np.arange(int(SR * 3)) / SR
        c = (np.sin(math.tau * f * tt) + .4 * np.sin(math.tau * f * 2.76 * tt) * np.exp(-tt * 3)
             + .25 * np.sin(math.tau * f * .5 * tt)) * np.exp(-tt * 1.7) * np.minimum(1, tt / .01)
        sumar(k * 2 * SR, c * .06)
        sumar(k * 2 * SR + int(.42 * SR), c * .02)                  # eco
    tt = np.arange(int(SR * 1.6)) / SR
    tambor = np.sin(math.tau * (38 + 30 * np.exp(-tt * 14)) * tt) * np.exp(-tt * 3.4)
    for k in range(seg // 4):
        sumar(k * 4 * SR, tambor * .34)
        sumar(k * 4 * SR + int(.55 * SR), tambor * .15)
    r = np.random.default_rng(4)
    viento = np.convolve(r.standard_normal(n), np.ones(120) / 120, "same")
    salida += viento * (.5 + .5 * np.sin(math.tau * np.arange(n) / SR / 8)) * .34
    return np.clip(salida, -1, 1)


def rugido():
    r = np.random.default_rng(8)
    n = int(SR * 2.2)
    t = np.arange(n) / SR
    f = 92 - 34 * t / 2.2 + 9 * np.sin(math.tau * 7 * t)
    fase = np.cumsum(f) * math.tau / SR
    s = sum(np.sin(fase * m) / m for m in range(1, 11))
    s += np.convolve(r.standard_normal(n), np.ones(22) / 22, "same") * 5
    env = np.minimum(1, t / .25) * np.exp(-t * 1.1) * np.clip((2.2 - t) / .4, 0, 1)
    return np.tanh(s * env * .9) * .5


def hechizo():
    t = np.arange(int(SR * 1.8)) / SR
    s = sum(np.sin(math.tau * f * t * (1 + .25 * t)) for f in (523.25, 783.99, 1046.5, 1318.5))
    s = s * np.exp(-t * 2.6) * .09 + np.sin(math.tau * 55 * t) * np.exp(-t * 4) * .5
    return s * np.minimum(1, t / .008)


def a_sonido(onda):
    d = (np.clip(onda, -1, 1) * 30000).astype(np.int16)
    canales = pygame.mixer.get_init()[2]
    if canales > 1:
        d = np.repeat(d[:, None], canales, 1)
    return pygame.sndarray.make_sound(np.ascontiguousarray(d))


def main():
    pygame.mixer.pre_init(SR, -16, 1, 512)
    pygame.init()
    alto = min(ALTO, pygame.display.Info().current_h - 90)
    tam = (round(ANCHO * alto / ALTO), alto)
    pantalla = pygame.display.set_mode(tam)
    pygame.display.set_caption("Eclipse Violeta")
    pantalla.fill((8, 3, 18))
    pygame.display.flip()
    escena = Escena()
    sonidos = None
    if pygame.mixer.get_init():
        sonidos = [a_sonido(musica()), a_sonido(rugido()), a_sonido(hechizo())]
        sonidos[0].play(loops=-1)

    reloj, t, pausa, mudo = pygame.time.Clock(), 0.0, False, False
    reloj.tick()
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.MOUSEBUTTONDOWN or (e.type == pygame.KEYDOWN and e.key == pygame.K_e):
                escena.lanzar(t)
                if sonidos:
                    sonidos[2].play()
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_d:
                escena.despertar(t)
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                pausa = not pausa
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_m and sonidos:
                mudo = not mudo
                for s in sonidos:
                    s.set_volume(0 if mudo else 1)
        dt = min(reloj.tick(30) / 1000, .1)
        if pausa:
            continue
        t += dt
        lienzo = escena.render(t)
        if escena.rugido:
            escena.rugido = False
            if sonidos:
                sonidos[1].play()
        if tam != (ANCHO, ALTO):
            lienzo = pygame.transform.smoothscale(lienzo, tam)
        pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    main()
