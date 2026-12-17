#!/usr/bin/env python3
"""La Noche Carmesí: castillo gótico bajo la luna de sangre, hecho con caracteres.

Uso:       python3 noche_carmesi.py
Requiere:  pygame y numpy
Teclas:    L o clic: relámpago · B murciélagos · M sonido · ESPACIO pausa · ESC salir
"""
import math

import numpy as np
import pygame

ANCHO, ALTO = 540, 960
CW, CH = 5, 8
COLS, FILAS = ANCHO // CW, ALTO // CH
PX, PY = np.meshgrid(np.arange(COLS) * CW + 2.5, np.arange(FILAS) * CH + 4.0)
rng = np.random.default_rng(66)

GLIFOS = (" .,:;'`-_=+*x%#@&$oO0|/\\()[]{}<>^~!?vVwWzZ✦★♥·•†"
        "ABCDEFGHIJKLMNPQRSTUXYabcdefghijklmnpqrstuy123456789")
GLIFOS = "".join(dict.fromkeys(GLIFOS))
IDX = {c: i for i, c in enumerate(GLIFOS)}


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


# paleta: negro tinta, índigo, violeta, carmesí, hueso y oro viejo
TINTA_N = (7, 5, 14)
CARMESI = (170, 16, 40)
SANGRE = (235, 45, 55)
HUESO = (228, 214, 196)
ORO = (255, 176, 70)
ESPECTRO = (130, 225, 235)

LUNA = (270, 318, 128)


def campo(x, y, a, b):
    """Ruido suave para nubes y niebla."""
    return (np.sin(x / a + np.sin(y / b) * 2.1) + np.sin(y / (b * .6) - x / (a * 1.7))
            + .6 * np.sin((x + y * 2.3) / (a * .43))) / 2.6


class Estampa:
    """Una capa fija: solo se pega donde se dibujó algo."""

    def __init__(self):
        self.c = Capa()
        self.m = np.zeros(PX.shape, bool)

    def forma(self, m, chars, fg, bg, em=0.0):
        self.c.pintar(m, chars, fg, bg, em)
        self.m |= m

    def punto(self, x, y, ch, fg, em=0.0, bg=TINTA_N):
        col, fila = int(x // CW), int(y // CH)
        if 0 <= col < COLS and 0 <= fila < FILAS:
            self.c.poner(x, y, ch, fg, em, None if self.m[fila, col] else bg)
            self.m[fila, col] = True

    def pegar(self, destino):
        for n in ("g", "fg", "bg", "em"):
            getattr(destino, n)[self.m] = getattr(self.c, n)[self.m]


def linea(x1, y1, x2, y2, g1, g2):
    """Trazo que se adelgaza (para ramas)."""
    dx, dy = x2 - x1, y2 - y1
    d = math.hypot(dx, dy) or 1
    nx, ny = -dy / d, dx / d
    g1, g2 = max(g1, 2.6), max(g2, 2.6)
    return poligono([(x1 + nx * g1, y1 + ny * g1), (x2 + nx * g2, y2 + ny * g2),
                     (x2 - nx * g2, y2 - ny * g2), (x1 - nx * g1, y1 - ny * g1)])


# ───────────────────────────── cielo y luna ────────────────────────────────────
def crear_cielo():
    c = Capa()
    ys = np.arange(FILAS) * CH + 4
    paradas = [(0, (4, 3, 14)), (170, (20, 9, 42)), (330, (58, 12, 58)), (470, (122, 18, 50)), (600, (60, 10, 34)), (960, (8, 4, 12))]
    for k in range(3):
        c.bg[:, :, k] = np.interp(ys, [p[0] for p in paradas], [p[1][k] for p in paradas])[:, None]
    c.em[:] = 1
    for _ in range(210):
        v = rng.uniform(.35, 1)
        c.poner(rng.uniform(0, 540), rng.uniform(0, 420), rng.choice(list("··..+")), tuple(v * k for k in (215, 200, 255)), 1)
    cx, cy, r = LUNA
    d = np.hypot(PX - cx, PY - cy)
    halo = np.exp(-((np.maximum(d - r, 0)) / 75) ** 2)[..., None]
    c.bg += halo * np.array((95, 8, 26))
    disco = d < r
    tex = campo(PX, PY, 23, 17) + .7 * campo(PY + 90, PX, 9, 11)
    borde_k = np.clip((d / r) ** 3, 0, 1)
    base = np.array((236, 62, 56)) - borde_k[..., None] * np.array((80, 40, 20))
    base = base - np.clip(tex, 0, 1)[..., None] * np.array((95, 30, 22))
    c.bg[disco] = base[disco]
    c.fg[disco] = np.minimum(base[disco] * 1.22 + 14, 255)
    n = np.clip(((tex + 1.2) * 2.2).astype(int), 0, 5)
    c.g[disco] = np.array([IDX[s] for s in " .:o0@"], np.uint8)[n][disco]
    return c


# ───────────────────────────── montañas y castillo ─────────────────────────────
def crear_montes():
    e = Estampa()
    for base, a, b, tono, filo in ((500, 61, 19, (44, 16, 58), (135, 44, 92)), (545, 43, 14, (27, 10, 40), (92, 28, 66))):
        h = base + 34 * np.sin(PX / a + base) + 17 * np.sin(PX / b) + 7 * np.sin(PX / 6.3)
        e.forma(PY > h, " .  ", mezcla(tono, filo, .35), tono, .8)
        e.forma((PY > h) & (PY <= h + 9), "^", filo, tono, .8)
    return e


VENTANAS = []      # (x, y, alto, fase)


def crear_castillo():
    e = Estampa()
    piedra, luzp = (16, 8, 24), (52, 24, 56)

    def bloque(m):
        e.forma(m, "  . _ |", luzp, piedra, .7)
        e.forma(borde(m), "|", (178, 50, 78), (34, 12, 36), .85)      # filo de luz de luna

    def torre(x, base, alto, ancho, aguja, cruz=False):
        bloque(rect(x - ancho / 2, base - alto, x + ancho / 2, base))
        top = base - alto
        e.forma(rect(x - ancho / 2 - 5, top - 6, x + ancho / 2 + 5, top + 6), "=", (150, 44, 76), (26, 10, 32), .85)
        techo = poligono([(x - ancho / 2 - 5, top - 4), (x, top - aguja), (x + ancho / 2 + 5, top - 4)])
        e.forma(techo, "/\\", (64, 26, 66), (12, 6, 20), .75)
        e.forma(borde(techo) & (PX < x), "/", (190, 56, 82), (24, 8, 28), .85)
        e.forma(borde(techo) & (PX >= x), "\\", (190, 56, 82), (24, 8, 28), .85)
        e.punto(x, top - aguja - 5, '†' if cruz else '^', (210, 110, 130), .9)
        if cruz:
            e.punto(x, top - aguja - 13, '|', (210, 110, 130), .9)
        for dx in (-ancho / 2 - 3, ancho / 2 + 3):                    # pináculos
            e.forma(poligono([(x + dx - 4, top - 4), (x + dx, top - 24), (x + dx + 4, top - 4)]), "^", (160, 50, 80), (16, 8, 24), .8)
        for k in range(max(1, int(alto // 46))):
            if (k + int(x)) % 4 != 3:
                VENTANAS.append((x, top + 24 + k * 42, 18, x * .7 + k * 2.3))

    # peñasco
    roca = poligono([(62, 700), (96, 636), (118, 600), (158, 566), (380, 562), (416, 596), (440, 634), (488, 700)])
    e.forma(roca, " .:/\\  ", (48, 22, 50), (14, 7, 20), .7)
    e.forma(borde(roca) & (PY < 680), "^", (128, 34, 66), (26, 10, 30), .85)
    # muralla y torres, de atrás hacia delante
    torre(214, 566, 150, 34, 76)
    torre(330, 566, 166, 32, 82)
    bloque(rect(140, 492, 400, 572))
    for x in range(142, 398, 18):
        e.forma(rect(x, 481, x + 10, 493), "#", (140, 40, 70), (20, 9, 28), .8)
    torre(150, 576, 118, 38, 70)
    torre(392, 576, 128, 40, 74)
    torre(270, 540, 138, 66, 108, cruz=True)                          # torreón central
    torre(236, 540, 108, 22, 56)
    torre(306, 540, 96, 22, 52)
    nave = poligono([(228, 576), (228, 502), (270, 462), (312, 502), (312, 576)])
    bloque(nave)
    # rosetón y portón
    e.forma(elipse(270, 500, 17, 17), " ", (255, 170, 80), (255, 112, 46), 1)
    for a in range(8):
        for r in (6, 12):
            e.punto(270 + math.cos(a * math.pi / 4) * r, 500 + math.sin(a * math.pi / 4) * r, '+', (80, 14, 24), 1, (170, 34, 40))
    porton = rect(255, 546, 285, 576) | elipse(270, 546, 15, 19)
    e.forma(porton, "|", (255, 150, 60), (120, 40, 18), 1)
    for x in (172, 196, 344, 368):
        VENTANAS.append((x, 522, 18, x * .31))
    # puente y camino
    camino = poligono([(261, 576), (279, 576), (296, 620), (262, 660), (318, 712), (392, 800), (470, 960),
                       (150, 960), (214, 800), (268, 718), (226, 662), (268, 618)])
    e.forma(camino, " .:_ ", (96, 58, 82), (30, 17, 32), .55)
    return e


def crear_pinos(base, altura, paso, tono, filo, semilla, hueco=0):
    e = Estampa()
    r = np.random.default_rng(semilla)
    x = -10.0
    while x < 550:
        lado = abs(x - 270) / 270
        if not hueco or abs(x - 270) > hueco:
            h = altura * r.uniform(.65, 1.25) * (.55 + .65 * lado)
            y = base + r.uniform(-8, 10) - 22 * lado
            for k in range(5):
                yy = y - h + k * h * .17
                w = 6 + k * h * .058
                hoja = poligono([(x, yy), (x + w, yy + h * .3), (x + 3, yy + h * .24), (x - 3, yy + h * .24), (x - w, yy + h * .3)])
                e.forma(hoja, " ^*", mezcla(tono, filo, .45), tono, .7)
                e.forma(borde(hoja) & (PY < yy + h * .2), "^", filo, tono, .75)
            e.forma(rect(x - 3, y - h * .2, x + 3, y + 12), "|", filo, tono, .7)
        x += paso * r.uniform(.7, 1.3)
    piso = base + 4 + 8 * np.sin(PX / 37 + semilla) - np.abs(PX - 270) * .08
    suelo = PY > piso
    if hueco:
        suelo &= np.abs(PX - 270) > hueco * .55 + (PY - base) * .35
    e.forma(suelo, "  .,; ", mezcla(tono, filo, .5), tono, .6)
    return e


# ───────────────────────────── primer plano ────────────────────────────────────
def crear_frente():
    e = Estampa()
    negro, filo = (6, 3, 10), (96, 26, 52)
    r = np.random.default_rng(13)

    def rama(x, y, ang, largo, grueso, nivel):
        x2, y2 = x + math.cos(ang) * largo, y + math.sin(ang) * largo
        m = linea(x, y, x2, y2, grueso, grueso * .65)
        e.forma(m, " . |", (44, 16, 34), negro, .75)
        if nivel > 0:
            for giro in (-.75, .55) if nivel % 2 else (-.45, .8):
                rama(x2, y2, ang + giro + r.uniform(-.25, .25), largo * r.uniform(.64, .8), grueso * .6, nivel - 1)
        else:
            e.punto(x2, y2, "'", filo, .8)

    # árboles muertos que enmarcan
    for x, sentido in ((18, 1), (522, -1)):
        tronco = poligono([(x - 30, 960), (x - 15, 700), (x - 19, 500), (x - 4, 380), (x + 10, 500), (x + 16, 720), (x + 40, 960)])
        e.forma(tronco, " | (  )", (58, 20, 40), negro, .7)
        e.forma(borde(tronco) & (sentido * (PX - x) > 0), "|", (150, 36, 62), (18, 6, 18), .85)
        rama(x, 420, -math.pi / 2 + sentido * .28, 82, 11, 4)
        rama(x + sentido * 6, 560, -math.pi / 2 + sentido * 1.05, 70, 8, 3)
        rama(x + sentido * 4, 690, -math.pi / 2 + sentido * 1.3, 48, 6, 2)
    suelo = PY > 884 + 14 * np.sin(PX / 47) + 6 * np.sin(PX / 13) - np.abs(PX - 270) * .09
    e.forma(suelo, "  .,;\" ", (78, 30, 52), negro, .65)
    # lápidas y cruces
    for x, y, w, h, tipo in ((70, 892, 34, 54, 0), (132, 918, 26, 36, 1), (428, 912, 30, 42, 0), (486, 880, 24, 52, 1), (36, 930, 24, 30, 0)):
        if tipo:
            m = rect(x - 4, y - h, x + 4, y) | rect(x - w / 2, y - h * .74, x + w / 2, y - h * .56)
        else:
            m = rect(x - w / 2, y - h + w / 2, x + w / 2, y) | elipse(x, y - h + w / 2, w / 2, w / 2)
        e.forma(m, " .:", (130, 100, 130), (38, 26, 48), .6)
        e.forma(borde(m), "|", (200, 130, 160), (50, 30, 56), .7)
        if not tipo:
            e.punto(x, y - h * .55, '†', HUESO, .7)
    # roca del caballero
    roca = poligono([(150, 960), (172, 902), (214, 870), (282, 866), (326, 892), (356, 960)])
    e.forma(roca, " .:/\\ ", (86, 38, 66), (14, 7, 19), .65)
    e.forma(borde(roca) & (PY < 930), "^", (190, 66, 96), (30, 12, 30), .8)
    # lirios rojos
    for _ in range(70):
        x = r.uniform(30, 510)
        if 190 < x < 320:
            continue
        y = r.uniform(893, 956)
        e.punto(x, y, '|', (50, 90, 60), .5)
        for dx, ch in ((-5, '\\'), (0, '*'), (5, '/')):
            e.punto(x + dx, y - 8, ch, (255, 36, 58), .85)
    return e


# ───────────────────────────── escena ──────────────────────────────────────────
class Escena:
    FRASES = ["la luna sangra sobre el valle", "nadie regresa del castillo", "las campanas suenan para ti",
              "el bosque recuerda tu nombre", "aún queda una vela encendida"]

    def __init__(self):
        self.atlas = self._atlas()
        self.cielo = crear_cielo()
        self.montes = crear_montes()
        VENTANAS.clear()
        self.castillo = crear_castillo()
        self.bosque1 = crear_pinos(628, 72, 17, (22, 9, 34), (86, 28, 66), 3, 62)
        self.bosque2 = crear_pinos(716, 122, 29, (13, 6, 23), (68, 22, 56), 4, 108)
        self.bosque3 = crear_pinos(826, 160, 44, (8, 4, 15), (60, 18, 44), 5, 160)
        self.frente = crear_frente()
        self.titulo_m = self._titulo("La Noche Carmesí")
        self.letra = pygame.font.SysFont("dejavuserif,liberationserif,serif", 19, italic=True)
        self.rayo, self.prox_rayo, self.trueno = 0.0, 5.0, False
        self.forma_rayo = []
        self.murcielagos, self.prox_murc = [], 2.5
        self.cenizas = [(rng.uniform(0, 540), rng.uniform(0, 960), rng.uniform(8, 30), rng.uniform(0, 6), rng.random()) for _ in range(110)]
        self.almas = [(rng.uniform(40, 500), rng.uniform(640, 860), rng.uniform(0, 6), rng.uniform(.25, .7)) for _ in range(12)]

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

    def _titulo(self, texto):
        """Escribe el título con una fuente serif y lo convierte en celdas."""
        ruta = pygame.font.match_font("dejavuserif,liberationserif,timesnewroman", bold=True)
        tam = 70
        while True:
            s = pygame.font.Font(ruta, tam).render(texto, True, (255, 255, 255), (0, 0, 0))
            if s.get_width() <= 500:
                break
            tam -= 2
        lienzo = pygame.Surface((ANCHO, ALTO))
        lienzo.blit(s, s.get_rect(center=(270, 100)))
        a = pygame.surfarray.array3d(lienzo)[:, :, 0].T.astype(np.float32) / 255
        return a.reshape(FILAS, CH, COLS, CW).mean((1, 3))

    # — eventos —
    def relampago(self, t):
        self.rayo, self.trueno = 1.0, True
        x, y = rng.choice([rng.uniform(40, 150), rng.uniform(390, 500)]), 130
        self.forma_rayo = [(x, y)]
        while y < 520:
            x += rng.uniform(-24, 24)
            y += rng.uniform(16, 34)
            self.forma_rayo.append((x, y))
        self.prox_rayo = t + rng.uniform(7, 13)

    def bandada(self, t):
        for _ in range(16):
            self.murcielagos.append([270 + rng.uniform(-60, 60), rng.uniform(380, 460), rng.uniform(-95, 95),
                                     rng.uniform(-80, -14), rng.uniform(0, 6), 0.0])
        self.prox_murc = t + rng.uniform(9, 14)

    # — capas animadas —
    def nubes(self, c, t):
        for alto, grosor, vel, umbral, tono in ((235, 62, 9, .18, (34, 8, 38)), (398, 56, -15, .26, (50, 9, 40))):
            v = campo(PX + t * vel, PY * 3.1, 58, 41)
            k = np.clip((v - umbral) * 2.6, 0, 1) * np.exp(-((PY - alto) / grosor) ** 2) * 1.25
            k = np.clip(k, 0, .93)[..., None]
            c.bg = c.bg * (1 - k) + np.array(tono) * k
            c.fg = c.fg * (1 - k) + np.array(mezcla(tono, (190, 70, 100), .4)) * k
            denso = k[..., 0] > .35
            c.g[denso] = np.where(k[..., 0][denso] > .65, IDX['~'], IDX['-'])

    def ventanas(self, c, t):
        for x, y, h, fase in VENTANAS:
            f = .82 + .12 * math.sin(t * 7 + fase * 3) + .06 * math.sin(t * 17 + fase)
            if math.sin(t * .37 + fase * 5) < -.93:
                f = .15
            col = tuple(v * f for v in ORO)
            c.poner(x - 1, y - h / 2, '^', col, f, tuple(v * .25 for v in col))
            for yy in (y - h / 2 + 8, y - h / 2 + 16):
                c.poner(x - 1, yy, '#', col, f, tuple(v * .62 for v in col))

    def volar(self, c, t, dt):
        for m in self.murcielagos:
            m[5] += dt
            m[0] += m[2] * dt + math.sin(t * 4 + m[4]) * .9
            m[1] += m[3] * dt + math.cos(t * 5 + m[4]) * .8
            ala = math.sin(t * 15 + m[4])
            forma = "\\v/" if ala > .3 else "~v~" if ala > -.3 else "/v\\"
            for i, ch in enumerate(forma):
                c.poner(m[0] + (i - 1) * CW, m[1] + (-3 if ala > .3 and i != 1 else 3 if ala < -.3 and i != 1 else 0), ch, (4, 0, 8), 1)
        self.murcielagos = [m for m in self.murcielagos if m[5] < 7 and -20 < m[0] < 560 and m[1] > 40]

    def niebla(self, c, t, alto, grosor, vel, fuerza, tono):
        v = campo(PX + t * vel, PY * 4 + t * 3, 47, 29)
        k = (np.clip(.55 + v, 0, 1) * np.exp(-((PY - alto) / grosor) ** 2) * fuerza)[..., None]
        c.bg = c.bg * (1 - k) + np.array(tono) * k
        c.fg = c.fg * (1 - k * .8) + np.array(tono) * 1.35 * k * .8

    def caballero(self, c, t):
        x, y = 244, 872
        viento = math.sin(t * 2.3) * 5 + math.sin(t * 5.1) * 2
        capa = poligono([(x - 15, y - 92), (x + 12, y - 92), (x + 30, y - 52), (x + 62 + viento * 2, y - 26 + viento),
                         (x + 46 + viento, y - 14), (x + 66 + viento * 1.6, y + 2), (x + 22, y - 6), (x + 10, y + 4),
                         (x - 6, y - 6), (x - 30, y + 2), (x - 25, y - 52)])
        c.pintar(capa, " |/ ", (150, 22, 44), (58, 6, 20), .75)
        c.pintar(borde(capa), "/", (255, 66, 80), (96, 10, 30), .9)
        pliegue = capa & (np.sin((PX - (PY - y) * viento * .02) / 5) > .7)
        c.pintar(pliegue, "|", (190, 36, 54), (82, 10, 26), .8)
        casco = elipse(x - 1, y - 104, 12, 14)
        c.pintar(casco, ":", (132, 124, 160), (34, 28, 52), .75)
        c.pintar(borde(casco), "'", (255, 140, 140), (60, 30, 56), .9)
        for dx in (-1, 1):                                             # cuernos
            c.pintar(linea(x - 1 + dx * 9, y - 111, x - 1 + dx * 23, y - 130, 4, 2), "^", (200, 180, 190), (84, 66, 86), .8)
        for dx in (-16, 14):                                           # hombreras
            c.pintar(elipse(x + dx, y - 87, 10, 9), "=", (180, 170, 200), (48, 40, 66), .75)
        # espadón clavado, con filo espectral
        bx = x - 46
        brillo = .75 + .25 * math.sin(t * 3)
        hoja = rect(bx - 4, y - 72, bx + 6, y + 2)
        c.pintar(hoja, "|", tuple(v * brillo for v in ESPECTRO), (26, 76, 96), 1)
        c.pintar(rect(bx - 15, y - 78, bx + 17, y - 70), "=", (255, 196, 90), (110, 68, 30), .9)
        c.pintar(rect(bx - 2, y - 98, bx + 4, y - 78), "%", (190, 130, 80), (60, 36, 30), .8)
        c.poner(bx, y - 102, '@', SANGRE, 1)
        c.pintar(linea(x - 14, y - 82, bx + 2, y - 86, 4, 3), "=", (140, 128, 166), (36, 30, 54), .75)

    def cuervo(self, c, t):
        x, y = 428, 858
        m = elipse(x, y, 17, 11) | elipse(x - 13, y - 11, 9, 8) | poligono([(x + 9, y - 4), (x + 38, y + 9), (x + 8, y + 9)])
        c.pintar(m, "%", (130, 92, 170), (30, 16, 46), .85)
        c.pintar(borde(m), "'", (255, 120, 170), (60, 24, 58), .9)
        c.poner(x - 24, y - 10, '<', (220, 190, 150), .85)
        if (t % 4.3) > .18:
            c.poner(x - 13, y - 14, '•', (255, 40, 40), 1)
        for dx in (-4, 7):
            c.poner(x + dx, y + 15, 'Y' if "Y" in IDX else '|', (150, 100, 90), .7)

    def ojos(self, c, t):
        for i, (x, y) in enumerate(((66, 750), (462, 728), (104, 806), (420, 790), (52, 660))):
            ciclo = (t * .23 + i * .37) % 1
            if .2 < ciclo < .72 and not .44 < ciclo < .47:
                for dx in (0, 10):
                    c.poner(x + dx, y, '•', (255, 42, 36), 1)

    def flotantes(self, c, t):
        for x, y, v, fase, z in self.cenizas:
            yy = (y + t * v) % 960
            xx = (x + math.sin(t * .8 + fase) * 22 - t * 6) % 540
            if z > .82:
                c.poner(xx, yy, '*' if z > .94 else '·', (255, 70, 66), 1)        # brasas
            else:
                c.poner(xx, yy, '·' if z > .45 else '.', (150, 120, 160), .8)
        for x, y, fase, v in self.almas:
            for cola in range(6):
                tt = t - cola * .14
                px = x + math.sin(tt * v + fase) * 34
                py = y + math.cos(tt * v * 1.7 + fase * 2) * 20
                k = 1 - cola / 6
                c.poner(px, py, '@' if cola == 0 else '*' if cola < 3 else '·', tuple(a * k for a in ESPECTRO), k)

    def rotular(self, c, t):
        m = (self.titulo_m > .28) & (PY < 170)
        sombra = np.roll(np.roll(m, 1, 0), 1, 1) & ~m
        aparece = PX < (t - .6) * 260
        sombra &= aparece
        m &= aparece
        c.pintar(sombra, " ", bg=(2, 0, 6), em=1)
        k = np.clip((PY - 72) / 58, 0, 1)[..., None]
        col = np.array((252, 236, 214)) * (1 - k) + np.array((214, 40, 56)) * k
        barrido = ((PX + PY * .6 - t * 210) % 1100 < 34)[..., None]
        col = np.where(barrido, 255, col)
        denso = self.titulo_m > .6
        c.g[m] = np.where(denso, IDX['#'], IDX['+'])[m]
        c.fg[m] = col[m]
        c.bg[m] = col[m] * np.where(denso, .5, .22)[m][:, None]
        c.em[m] = 1
        if t > 2.6:                                                    # filigrana
            for i in range(-26, 27):
                ch = '†' if i == 0 else '✦' if abs(i) == 26 else '=' if abs(i) < 12 else '-'
                c.poner(270 + i * CW, 160, ch, (255, 190, 90), 1)

    # — composición —
    def render(self, t, dt=1 / 30):
        if t > self.prox_rayo:
            self.relampago(t)
        if t > self.prox_murc:
            self.bandada(t)
        self.rayo = max(0, self.rayo - dt * 2.2)
        destello = self.rayo * (1 if math.sin(self.rayo * 34) > -.2 else .25)

        c = self.cielo.copia()
        for i in range(12):                                            # estrellas que titilan
            if math.sin(t * 2.4 + i * 1.9) > .6:
                c.poner((i * 137 + 31) % 540, (i * 53) % 210 + 12, '✦', (255, 235, 245), 1)
        self.nubes(c, t)
        c.bg += destello * np.array((120, 104, 190))
        if self.rayo > .45:
            for (x1, y1), (x2, y2) in zip(self.forma_rayo, self.forma_rayo[1:]):
                for u in np.linspace(0, 1, 6):
                    c.poner(x1 + (x2 - x1) * u, y1 + (y2 - y1) * u, '/' if x2 < x1 else '\\', (235, 225, 255), 1, (110, 90, 190))
        self.montes.pegar(c)
        self.niebla(c, t, 575, 48, 7, .65, (86, 22, 66))
        self.castillo.pegar(c)
        self.ventanas(c, t)
        self.volar(c, t, dt)
        self.niebla(c, t, 618, 30, -11, .72, (84, 26, 70))
        self.bosque1.pegar(c)
        self.niebla(c, t, 672, 30, 14, .62, (66, 26, 72))
        self.bosque2.pegar(c)
        self.niebla(c, t, 764, 36, -18, .55, (54, 28, 76))
        self.bosque3.pegar(c)
        self.ojos(c, t)
        self.niebla(c, t, 856, 38, 22, .5, (58, 34, 82))
        self.frente.pegar(c)
        self.caballero(c, t)
        self.cuervo(c, t)
        self.flotantes(c, t)
        self.rotular(c, t)

        em = c.em[..., None]
        sombra = np.array((.92, .86, 1.0)) + destello * np.array((1.1, 1.0, 1.5))
        k = sombra * (1 - em) + em
        fg, bg = (c.fg * k).astype(np.float32), (c.bg * k).astype(np.float32)
        alfa = self.atlas[c.g].transpose(0, 2, 1, 3).reshape(FILAS * CH, COLS * CW, 1)
        grande = lambda a: np.repeat(np.repeat(a, CH, 0), CW, 1)
        img = grande(bg) * (1 - alfa) + grande(fg) * alfa
        img *= min(1, t * .8)
        lienzo = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).swapaxes(0, 1))
        # resplandor de luces: ventanas, ojos, almas, espada y título
        brilla = (c.em > .95) & (c.g > 0) & ((PY > 440) | (PY < 165))
        halo = np.where(brilla[..., None], c.fg, 0)
        halo[PY < 150] *= .3                                         # título nítido
        halo = pygame.surfarray.make_surface(np.clip(halo, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 90), (5, 140), (12, 160)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            suave = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            suave.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(suave, (0, 0), special_flags=pygame.BLEND_ADD)
        if t > 4:
            fase = (t - 4) % 5.5
            frase = self.FRASES[int((t - 4) / 5.5) % len(self.FRASES)]
            alfa_t = max(0, min(1, fase, (4.6 - fase)))
            for color, d in (((0, 0, 0), 2), (HUESO, 0)):
                s = self.letra.render(frase, True, color)
                s.set_alpha(int(alfa_t * 255))
                lienzo.blit(s, s.get_rect(center=(270 + d, 938 + d)))
        return lienzo


# ───────────────────────────── sonido ──────────────────────────────────────────
SR = 44100


def ambiente(seg=32):
    """Viento, órgano grave en re menor y campanadas. Ciclo de 32 s."""
    n = SR * seg
    t = np.arange(n) / SR
    r = np.random.default_rng(6)
    ruido = np.convolve(r.standard_normal(n), np.ones(90) / 90, "same")
    viento = ruido * (.55 + .45 * np.sin(math.tau * t / 8)) * .55
    salida = viento
    acordes = [(73.42, 87.31, 110.0), (58.27, 73.42, 87.31), (65.41, 82.41, 98.0), (55.0, 69.3, 82.41)]
    for i, acorde in enumerate(acordes):
        a, b = i * n // 4, (i + 1) * n // 4
        tt = t[a:b]
        env = np.sin(np.linspace(0, math.pi, b - a)) ** .6
        for f in acorde:
            for m, v in ((1, 1), (2, .5), (3, .22), (4, .12)):
                salida[a:b] += v * .035 * env * np.sin(math.tau * round(f * m * 8) / 8 * tt
                                                       + .6 * np.sin(math.tau * 4.5 * tt) / m)
    # melodía lenta en campanas de cristal
    for k, f in enumerate((587.33, 698.46, 659.25, 440.0, 466.16, 587.33, 523.25, 440.0,
                           523.25, 659.25, 783.99, 659.25, 554.37, 659.25, 440.0, 554.37)):
        i = int((k * 2 + .3) * SR)
        tt = np.arange(int(SR * 2.4)) / SR
        onda = (np.sin(math.tau * f * tt) + .3 * np.sin(math.tau * f * 2.76 * tt) * np.exp(-tt * 3)) * np.exp(-tt * 2) * .07
        largo = min(len(onda), n - i)
        salida[i:i + largo] += onda[:largo] * np.minimum(1, tt[:largo] / .02)
    for golpe in (1.0, 17.0):                                  # campana de la torre
        i = int(golpe * SR)
        tt = np.arange(SR * 6) / SR
        onda = sum(v * np.sin(math.tau * 146.8 * m * tt) * np.exp(-tt * d)
                   for m, v, d in ((.5, .5, .5), (1, 1, .8), (1.19, .6, 1), (2, .35, 1.3), (2.74, .25, 2)))
        salida[i:i + len(onda)] += onda * .09 * np.minimum(1, tt / .005)
    return np.clip(salida * .9, -1, 1)


def trueno():
    r = np.random.default_rng(3)
    n = int(SR * 3.2)
    t = np.arange(n) / SR
    s = np.convolve(r.standard_normal(n), np.ones(130) / 130, "same") * 4 * np.exp(-t * 1.2)
    s *= .7 + .3 * np.sin(math.tau * 5 * t) * np.sin(math.tau * 1.7 * t)
    s[:SR // 6] += r.standard_normal(SR // 6) * np.exp(-t[:SR // 6] * 30) * .4
    return np.clip(s * np.minimum(1, t / .02) * .8, -1, 1)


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
    pygame.display.set_caption("La Noche Carmesí")
    escena = Escena()
    sonidos = None
    if pygame.mixer.get_init():
        sonidos = [a_sonido(ambiente()), a_sonido(trueno())]
        sonidos[0].play(loops=-1)

    reloj, t, pausa, mudo = pygame.time.Clock(), 0.0, False, False
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.MOUSEBUTTONDOWN or (e.type == pygame.KEYDOWN and e.key == pygame.K_l):
                escena.relampago(t)
            elif e.type == pygame.KEYDOWN and e.key == pygame.K_b:
                escena.bandada(t)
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
        lienzo = escena.render(t, dt)
        if escena.trueno:
            escena.trueno = False
            if sonidos:
                sonidos[1].play()
        if tam != (ANCHO, ALTO):
            lienzo = pygame.transform.smoothscale(lienzo, tam)
        pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    main()
