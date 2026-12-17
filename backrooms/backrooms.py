#!/usr/bin/env python3
"""BACKROOMS · Nivel 0: un recorrido 3D hecho solo con caracteres.

Uso:       python3 backrooms.py
Requiere:  pygame y numpy
Teclas:    W A S D o flechas: caminar tú (si sueltas, la cámara sigue sola)
        SHIFT correr · M sonido · R reiniciar · ESPACIO pausa · ESC salir
"""
import math
from collections import deque

import numpy as np
import pygame

ANCHO, ALTO = 540, 960
CW, CH = 5, 8
COLS, FILAS = ANCHO // CW, ALTO // CH
FOCO = 470.0                      # distancia focal en píxeles
TECHO, OJO = 1.3, .66             # altura del cuarto y de la cámara
N = 48                            # el mapa mide N x N y se repite
PX = np.arange(COLS) * CW + CW / 2
PY = np.arange(FILAS) * CH + CH / 2
GX, GY = np.meshgrid(PX, PY)

GLIFOS = " .,:;'`\"-_=+*~^!|/\\()[]{}<>#%&@$0OoIl1v7Y≡░▒▓█●▶■"
IDX = {c: i for i, c in enumerate(GLIFOS)}
def ids(s):
    return np.array([IDX[c] for c in s], np.uint8)


def azar(a, b):
    """Ruido fijo por posición (mismo sitio, mismo valor)."""
    return np.modf(np.abs(np.sin(a * 127.1 + b * 311.7) * 43758.5453))[0]


# ───────────────────────────── mapa infinito ───────────────────────────────────
def crear_mapa(semilla):
    r = np.random.default_rng(semilla)
    m = np.zeros((N, N), bool)
    for y in range(0, N, 4):
        for x in range(0, N, 4):
            tipo = r.integers(0, 6)
            ox, oy, largo = r.integers(0, 3), r.integers(0, 3), r.integers(2, 5)
            if tipo in (0, 1, 3):                       # muro horizontal
                for i in range(largo):
                    m[(y + oy) % N, (x + i) % N] = True
            if tipo in (2, 3, 4):                       # muro vertical
                for i in range(largo):
                    m[(y + i) % N, (x + ox) % N] = True
            if tipo == 5:                               # columnas sueltas
                m[(y + 1) % N, (x + 1) % N] = m[(y + 3) % N, (x + 3) % N] = True
    return m


def ruta(mapa, origen, destino_min, r):
    """Camino (BFS) desde `origen` hasta una celda lejana al azar."""
    previo = {origen: None}
    cola = deque([origen])
    lejos = []
    while cola:
        x, y = cola.popleft()
        d = math.hypot(x - origen[0], y - origen[1])
        if d > destino_min:
            lejos.append((x, y))
            if len(lejos) > 40:
                break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in previo and not mapa[n[1] % N, n[0] % N]:
                previo[n] = (x, y)
                cola.append(n)
    if not lejos:
        lejos = list(previo)[-1:]
    p = lejos[r.integers(0, len(lejos))]
    camino = []
    while p != origen and p is not None:
        camino.append(p)
        p = previo[p]
    return camino[::-1]


def rayos(mapa, x, y, dx, dy, pasos=48):
    """DDA vectorizado: distancia al muro de cada rayo y qué cara tocó."""
    mx = np.full(dx.shape, math.floor(x))
    my = np.full(dx.shape, math.floor(y))
    ddx, ddy = np.abs(1 / (dx + 1e-9)), np.abs(1 / (dy + 1e-9))
    sx, sy = np.where(dx < 0, -1, 1), np.where(dy < 0, -1, 1)
    lx = np.where(dx < 0, x - mx, mx + 1 - x) * ddx
    ly = np.where(dy < 0, y - my, my + 1 - y) * ddy
    dist = np.full(dx.shape, 40.0)
    cara = np.zeros(dx.shape, int)
    vivo = np.ones(dx.shape, bool)
    for _ in range(pasos):
        enx = lx < ly
        d = np.where(enx, lx, ly)
        mx = mx + np.where(enx, sx, 0)
        my = my + np.where(enx, 0, sy)
        lx = lx + np.where(enx, ddx, 0)
        ly = ly + np.where(enx, 0, ddy)
        toca = vivo & mapa[my % N, mx % N]
        dist[toca] = d[toca]
        cara[toca] = np.where(enx, 0, 1)[toca]
        vivo &= ~toca
        if not vivo.any():
            break
    return dist, cara


# ───────────────────────────── iluminación ─────────────────────────────────────
def lamparas(t):
    """Intensidad de cada lámpara (una cada 3 m): normales, fallando o fundidas."""
    n = N // 3
    i, j = np.meshgrid(np.arange(n), np.arange(n))
    h = azar(i + 3.0, j + 7.0)
    v = np.ones((n, n))
    falla = h > .82
    pulso = np.sin(t * 23 + h * 90) + np.sin(t * 7.3 + h * 40)
    v[falla] = np.where(pulso[falla] > .2, 1.0, .12)
    v[h < .07] = .05
    return v * (.97 + .03 * math.sin(t * 60))


def luz(wx, wy, lamp):
    n = lamp.shape[0]
    ix, iy = np.floor(wx / 3).astype(int), np.floor(wy / 3).astype(int)
    dx, dy = wx - (ix * 3 + 1.5), wy - (iy * 3 + 1.5)
    return .5 + .12 * lamp[iy % n, ix % n] + .5 * lamp[iy % n, ix % n] * np.exp(-(dx * dx + dy * dy) / 1.7)


FUENTE = {
    'B': "11110 10001 10001 11110 10001 10001 11110", 'A': "01110 10001 10001 11111 10001 10001 10001",
    'C': "01111 10000 10000 10000 10000 10000 01111", 'K': "10001 10010 10100 11000 10100 10010 10001",
    'R': "11110 10001 10001 11110 10100 10010 10001", 'O': "01110 10001 10001 10001 10001 10001 01110",
    'M': "10001 11011 10101 10101 10001 10001 10001", 'S': "01111 10000 10000 01110 00001 00001 11110"}

FRASES = ["¿hay alguien ahí?", "ya pasé por este pasillo...", "el zumbido no para",
          "no corras. te escucha.", "la salida no existe", "no voltees"]


# ───────────────────────────── mundo ───────────────────────────────────────────
class Mundo:
    def __init__(self, semilla=11):
        self.r = np.random.default_rng(semilla)
        self.mapa = crear_mapa(semilla)
        self.mapa[1:3, 1:3] = False
        self.x, self.y, self.ang = 1.5, 1.5, 0.0
        self.camino = []
        self.paso = 0.0
        self.manual = 0.0
        self.pisada = False
        self.entidad, self.prox_entidad, self.susto = None, 7.0, 0.0
        for _ in range(30):                       # mira hacia donde hay más espacio
            self._nuevo_camino()
            if len(self.camino) > 8:
                break
        p = self.camino[min(2, len(self.camino) - 1)]
        self.ang = math.atan2(p[1] + .5 - self.y, p[0] + .5 - self.x)

    def _nuevo_camino(self):
        self.camino = ruta(self.mapa, (math.floor(self.x), math.floor(self.y)), 11, self.r)

    def libre(self, x, y, m=.18):
        return not any(self.mapa[math.floor(y + b) % N, math.floor(x + a) % N] for a in (-m, m) for b in (-m, m))

    def avanzar(self, dt, teclas=None):
        antes = self.paso
        fw = giro = lat = 0
        if teclas is not None:
            fw = (teclas[pygame.K_w] or teclas[pygame.K_UP]) - (teclas[pygame.K_s] or teclas[pygame.K_DOWN])
            giro = (teclas[pygame.K_d] or teclas[pygame.K_RIGHT]) - (teclas[pygame.K_a] or teclas[pygame.K_LEFT])
        if fw or giro:
            self.manual = 4.0
        if self.manual > 0:
            self.manual -= dt
            v = 2.6 if teclas is not None and teclas[pygame.K_LSHIFT] else 1.4
            self.ang += giro * 2.1 * dt
            nx = self.x + math.cos(self.ang) * fw * v * dt
            ny = self.y + math.sin(self.ang) * fw * v * dt
            if self.libre(nx, self.y):
                self.x = nx
            if self.libre(self.x, ny):
                self.y = ny
            self.paso += abs(fw) * v * dt
            self.camino = []
        else:
            if not self.camino:
                self._nuevo_camino()
            if self.camino:
                tx, ty = self.camino[0][0] + .5, self.camino[0][1] + .5
                d = math.hypot(tx - self.x, ty - self.y)
                v = 1.15 * dt
                if d <= v:
                    self.x, self.y = tx, ty
                    self.camino.pop(0)
                else:
                    self.x += (tx - self.x) / d * v
                    self.y += (ty - self.y) / d * v
                self.paso += v
                if self.camino:                       # la mirada se adelanta suave
                    k = self.camino[min(1, len(self.camino) - 1)]
                    meta = math.atan2(k[1] + .5 - self.y, k[0] + .5 - self.x)
                    dif = (meta - self.ang + math.pi) % math.tau - math.pi
                    self.ang += dif * min(1, dt * 3.2)
        self.pisada = int(antes / .62) != int(self.paso / .62)

    def buscar_entidad(self, t, dt):
        self.susto = max(0, self.susto - dt)
        if self.entidad:
            ex, ey, nacio = self.entidad
            if math.hypot(ex - self.x, ey - self.y) < 2.6 or t - nacio > 3.2:
                self.entidad, self.susto = None, .45
                self.prox_entidad = t + self.r.uniform(6, 10)
        elif t > self.prox_entidad:
            for d in (6.5, 5.5, 4.5, 3.8):            # solo donde se pueda ver
                a = self.ang + self.r.uniform(-.2, .2)
                dist, _ = rayos(self.mapa, self.x, self.y, np.array([math.cos(a)]), np.array([math.sin(a)]))
                if dist[0] > d + .4:
                    self.entidad = (self.x + math.cos(a) * d, self.y + math.sin(a) * d, t)
                    self.susto = .2
                    break


# ───────────────────────────── render ──────────────────────────────────────────
class Render:
    def __init__(self):
        ruta_f = pygame.font.match_font("dejavusansmono,liberationmono,consolas,menlo", bold=True)
        fuente = pygame.font.Font(ruta_f, 9)
        self.atlas = np.zeros((len(GLIFOS), CH, CW), np.float32)
        for i, c in enumerate(GLIFOS):
            s = fuente.render(c, True, (255, 255, 255), (0, 0, 0))
            celda = pygame.Surface((CW, CH))
            celda.blit(s, ((CW - s.get_width()) // 2, (CH - s.get_height()) // 2))
            self.atlas[i] = pygame.surfarray.array3d(celda)[:, :, 0].T / 255
        self.atlas = np.clip(self.atlas * 1.3, 0, 1)
        self.f_osd = pygame.font.Font(ruta_f, 22)
        self.f_sub = pygame.font.Font(ruta_f, 19)
        self.f_term = pygame.font.Font(ruta_f, 18)
        yy, xx = np.mgrid[0:ALTO, 0:ANCHO]
        d = ((xx / ANCHO - .5) * 1.5) ** 2 + ((yy / ALTO - .5) * 1.25) ** 2
        lineas = np.where(yy % 3 == 0, .87, 1.0)
        self.viñeta = (np.clip(1.18 - d * .9, .14, 1) * lineas * 128)[..., None].astype(np.int16)
        self.r = np.random.default_rng(5)

    def mundo(self, w, t):
        lamp = lamparas(t)
        bob = math.sin(w.paso * math.tau / .62) * 5
        hor = ALTO * .47 + bob
        ang = w.ang + math.sin(t * .7) * .025
        ca, sa = math.cos(ang), math.sin(ang)
        k = (PX - ANCHO / 2) / FOCO
        dx, dy = ca - sa * k, sa + ca * k            # rayos por columna
        dist, cara = rayos(w.mapa, w.x, w.y, dx, dy)

        D = np.broadcast_to(dist, (FILAS, COLS))
        arriba = hor - (TECHO - OJO) * FOCO / D
        abajo = hor + OJO * FOCO / D
        muro = (GY >= arriba) & (GY < abajo)
        piso = GY >= abajo
        techo = GY < arriba

        g = np.zeros((FILAS, COLS), np.uint8)
        col = np.zeros((FILAS, COLS, 3), np.float32)
        lejos = np.full((FILAS, COLS), 40.0)
        emite = np.zeros((FILAS, COLS), bool)

        # ── muros: papel tapiz amarillo ──
        hx, hy = w.x + dx * dist, w.y + dy * dist
        u = np.broadcast_to(np.where(cara == 0, hy, hx), (FILAS, COLS))[muro]
        v = (OJO - (GY - hor) * D / FOCO)[muro]                  # altura en metros
        dm = D[muro]
        Lm = np.broadcast_to(luz(hx - dx * .05, hy - dy * .05, lamp) * np.where(cara == 0, 1.0, .8), (FILAS, COLS))[muro]
        franja = np.mod(u * 5, 1)
        chevron = np.mod(v * 7 + np.abs(franja - .5) * 1.6, 1) < .2
        base = np.tile((206., 178., 78.), (u.size, 1))
        gm = np.full(u.size, IDX[':'], np.uint8)
        gm[franja < .5] = IDX['.']
        gm[chevron] = IDX['^']
        base[chevron] *= .8
        raya = (franja < .09) | (franja > .93)
        gm[raya] = IDX['|']
        base[raya] *= .72
        mancha = azar(np.floor(u * 2.3), np.floor(v * 3.1))
        hum = (mancha > .9) & (v < .75)
        base[hum] *= (.72, .66, .6)
        gm[hum] = IDX['%']
        zoclo = v < .1
        base[zoclo] = (96, 70, 34)
        gm[zoclo] = IDX['=']
        base[v > TECHO - .05] *= .55
        esquina = (np.mod(u, 1) < .018 * dm) | (np.mod(u, 1) > 1 - .018 * dm)
        base[esquina] *= .86
        # contacto electrico
        toma = (azar(np.floor(u), 9.0) > .86) & (np.abs(np.mod(u, 1) - .5) < .045) & (np.abs(v - .28) < .06)
        base[toma] = (225, 215, 170)
        gm[toma] = IDX['0']
        col[muro] = base * Lm[:, None]
        g[muro] = gm
        lejos[muro] = dm

        # ── piso y techo ──
        for zona, altura, es_techo in ((piso, OJO, False), (techo, TECHO - OJO, True)):
            dif = np.abs(GY - hor)[zona]
            d = altura * FOCO / np.maximum(dif, 1)
            kk = ((GX - ANCHO / 2) / FOCO)[zona]
            wx, wy = w.x + (ca - sa * kk) * d, w.y + (sa + ca * kk) * d
            L = luz(wx, wy, lamp)
            if es_techo:                                        # plafón con lámparas
                base = np.tile((188., 172., 112.), (d.size, 1))
                gz = ids(".. '")[(azar(np.floor(wx * 14), np.floor(wy * 14)) * 4).astype(int)]
                ancho = np.minimum(.012 * d + .025, .12)
                linea = (np.mod(wx * 2, 1) < ancho) | (np.mod(wy * 2, 1) < ancho)
                gz[linea] = IDX['+']
                base[linea] *= .58
                n = lamp.shape[0]
                panel = (np.abs(np.mod(wx, 3) - 1.5) < .5) & (np.abs(np.mod(wy, 3) - 1.5) < .25)
                f = lamp[np.floor(wy[panel] / 3).astype(int) % n, np.floor(wx[panel] / 3).astype(int) % n]
                base[panel] = np.array((255., 250., 205.)) * (.22 + .85 * f)[:, None]
                gz[panel] = np.where(np.mod(wx[panel] * 9, 1) < .5, IDX['≡'], IDX['#'])
                L = np.where(panel, 1.15, L)
                e = np.zeros(d.size, bool)
                e[panel] = f > .5
                emite[zona] = e
            else:                                               # alfombra húmeda
                base = np.tile((158., 128., 62.), (d.size, 1))
                h = azar(np.floor(wx * 22), np.floor(wy * 22))
                gz = ids(",.;:'\",.")[(h * 8).astype(int)]
                base *= (.84 + .3 * h)[:, None]
                charco = np.sin(wx * 1.9 + np.sin(wy * 1.3) * 2) + np.sin(wy * 2.3 + wx * .7) > 1.35
                base[charco] *= (.62, .58, .55)
                gz[charco] = IDX['~']
                pie = np.minimum(np.abs(np.mod(wx, 1) - .5), np.abs(np.mod(wy, 1) - .5))
            col[zona] = base * L[:, None]
            g[zona] = gz
            lejos[zona] = d

        # niebla: lo lejano se hunde en un ocre oscuro
        nb = np.exp(-lejos * .085)[..., None]
        col = col * nb + np.array((46., 36., 12.)) * (1 - nb)
        self.entidad(w, t, g, col, dist, hor, ca, sa, emite)
        return g, col, emite

    def entidad(self, w, t, g, col, dist, hor, ca, sa, emite):
        if not w.entidad:
            return
        ex, ey, _ = w.entidad
        rx, ry = ex - w.x, ey - w.y
        z = rx * ca + ry * sa
        lado = -rx * sa + ry * ca
        if z < .4:
            return
        esc = FOCO / z
        cx = ANCHO / 2 + lado * esc + math.sin(t * 13) * 1.5
        # coordenadas del cuerpo en metros
        X = (GX - cx) / esc
        Y = OJO - (GY - hor) / esc
        ondula = np.sin(Y * 23 + t * 9) * .012
        def hueso(x1, y1, x2, y2, gr):
            vx, vy = x2 - x1, y2 - y1
            k = np.clip(((X - x1) * vx + (Y - y1) * vy) / (vx * vx + vy * vy), 0, 1)
            return np.hypot(X + ondula - x1 - vx * k, Y - y1 - vy * k) < gr
        m = hueso(0, .55, .02, .98, .07) | (np.hypot(X - .04, (Y - 1.11) * .85) < .085)
        for s in (-1, 1):
            m |= hueso(0, .56, s * .13, .0, .032) | hueso(0, .94, s * .2, .66, .028) | hueso(s * .2, .66, s * .23, .24, .022)
            for d in (-.03, 0, .03):
                m |= hueso(s * .23, .24, s * .23 + d * 1.5, .14, .008)
        m &= z < dist[None, :]
        g[m] = ids("#%&@")[self.r.integers(0, 4, int(m.sum()))]
        col[m] = (16, 11, 6)
        for s in (-1, 1):
            ojo = (np.hypot(X - .04 - s * .03, Y - 1.12) < max(.012, 3.6 / esc)) & (z < dist[None, :])
            g[ojo] = IDX['●']
            col[ojo] = (255, 255, 235)
            emite[ojo] = True

    def titulo(self, g, col, emite, t):
        if not 3.0 < t < 7.2:
            return
        sale = max(0, (t - 6.4) / .8)
        col[24:66] *= .3
        n = 0
        for palabra, fila in (("BACK", 28), ("ROOMS", 46)):
            x0 = (COLS - (len(palabra) * 6 - 1) * 3) // 2
            for li, letra in enumerate(palabra):
                n += 1
                for j, ren in enumerate(FUENTE[letra].split()):
                    salto = int(self.r.integers(-4, 5)) if self.r.random() < .025 + sale * .6 else 0
                    for i, bit in enumerate(ren):
                        if bit != '1' or t < 3.0 + n * .07 or self.r.random() < sale:
                            continue
                        for q in (0, 1, 2):
                            for f in (0, 1):
                                c, y = x0 + li * 18 + i * 3 + q + salto, fila + j * 2 + f
                                if 0 <= c < COLS:
                                    g[y, c] = IDX['@' if f == 0 else '#']
                                    col[y, c] = (255, 244, 170) if j < 4 else (236, 196, 70)
                                    emite[y, c] = True

    def componer(self, g, col, emite):
        alfa = self.atlas[g].transpose(0, 2, 1, 3).reshape(FILAS * CH, COLS * CW, 1)
        grande = np.repeat(np.repeat(col, CH, 0), CW, 1)
        img = grande * (.64 + alfa) * np.array((1.06, 1.03, .94), np.float32)                 # fondo sólido + letra encima
        lienzo = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).swapaxes(0, 1))
        halo = np.where(emite[..., None], col, 0)
        halo = pygame.surfarray.make_surface(np.clip(halo, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 80), (6, 150), (15, 130)):
            chico = pygame.transform.smoothscale(halo, (COLS // escala, FILAS // escala))
            suave = pygame.transform.smoothscale(chico, (ANCHO, ALTO))
            suave.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(suave, (0, 0), special_flags=pygame.BLEND_ADD)
        return lienzo

    def vhs(self, lienzo, t, fuerza):
        """Cinta vieja: color desfasado, saltos, ruido, líneas y viñeta."""
        a = pygame.surfarray.array3d(lienzo).swapaxes(0, 1).astype(np.int16)
        corr = 2 + int(fuerza * 14)
        a[:, :, 0] = np.roll(a[:, :, 0], corr, 1)
        a[:, :, 2] = np.roll(a[:, :, 2], -corr, 1)
        banda = int((t * 130) % (ALTO + 200)) - 100
        if 0 <= banda < ALTO - 26:
            a[banda:banda + 26] = np.roll(a[banda:banda + 26], 5, 1) + 14
        for _ in range(int(fuerza * 16)):
            y = int(self.r.integers(0, ALTO - 30))
            h = int(self.r.integers(3, 28))
            a[y:y + h] = np.roll(a[y:y + h], int(self.r.integers(-60, 60) * fuerza), 1)
        ruido = self.r.integers(-9, 10, (ALTO // 2, ANCHO // 2), dtype=np.int16) * np.int16(1 + fuerza * 5)
        a += np.repeat(np.repeat(ruido, 2, 0), 2, 1)[..., None]
        a = (np.clip(a, 0, 255) * self.viñeta) >> 7
        return pygame.surfarray.make_surface(np.clip(a, 0, 255).astype(np.uint8).swapaxes(0, 1))

    def texto(self, s, fuente, t, x, y, color=(235, 235, 225), centro=False):
        sombra = fuente.render(t, True, (0, 0, 0))
        im = fuente.render(t, True, color)
        r = im.get_rect(center=(x, y)) if centro else im.get_rect(topleft=(x, y))
        s.blit(sombra, r.move(2, 2))
        s.blit(im, r)

    def pantalla_noclip(self, t):
        s = pygame.Surface((ANCHO, ALTO))
        s.fill((4, 4, 3))
        lineas = ["> C:\\realidad\\sistema", "> verificando colisiones...", "> ERROR 0x00: piso no encontrado",
                  "> NOCLIP activado", "> cargando nivel 0 ████████"]
        total = int(t * 62)
        for i, linea in enumerate(lineas):
            if total > 0:
                self.texto(s, self.f_term, linea[:total], 34, 330 + i * 44,
                           (255, 90, 70) if "ERROR" in linea else (220, 210, 150))
            total -= len(linea) + 6
        return s

    def cuadro(self, w, t):
        if t < 2.5:
            return self.vhs(self.pantalla_noclip(t), t, max(0, t - 2.0) * 2)
        g, col, emite = self.mundo(w, t)
        self.titulo(g, col, emite, t)
        lienzo = self.componer(g, col, emite)
        fuerza = max(0, 1 - (t - 2.5) * 2) + w.susto * 1.6
        if self.r.random() < .012:
            fuerza += .3
        lienzo = self.vhs(lienzo, t, min(1, fuerza))
        # datos de la cámara
        if int(t * 2) % 2 == 0:
            pygame.draw.circle(lienzo, (235, 40, 40), (42, 74), 8)
        self.texto(lienzo, self.f_osd, "REC", 58, 61)
        seg = int(t) + 17
        self.texto(lienzo, self.f_osd, f"0:{seg // 60:02d}:{seg % 60:02d}", 390, 61)
        pygame.draw.rect(lienzo, (235, 235, 225), (428, 104, 62, 24), 2)
        pygame.draw.rect(lienzo, (235, 235, 225), (490, 110, 5, 12))
        pygame.draw.rect(lienzo, (235, 60, 50), (432, 108, 12, 16))
        self.texto(lienzo, self.f_osd, "PLAY ▶", 34, 100)
        self.texto(lienzo, self.f_osd, "SEP 23 1996", 34, 872)
        self.texto(lienzo, self.f_osd, "NIVEL 0", 34, 902, (255, 224, 110))
        if t > 8:
            fase = (t - 8) % 4.6
            if fase < 2.8:
                frase = FRASES[int((t - 8) / 4.6) % len(FRASES)]
                self.texto(lienzo, self.f_sub, frase[:int(fase * 24)], ANCHO // 2, 790, (255, 252, 220), True)
        return lienzo


# ───────────────────────────── sonido ──────────────────────────────────────────
SR = 44100


def zumbido(seg=8):
    """Zumbido de lámparas fluorescentes (ciclo perfecto)."""
    t = np.arange(SR * seg) / SR
    s = sum(a * np.sin(math.tau * f * t) for f, a in ((60, .5), (120, 1), (180, .25), (240, .35), (360, .12), (960, .03)))
    s *= .85 + .15 * np.sin(math.tau * .25 * t)
    r = np.random.default_rng(2)
    siseo = np.diff(r.standard_normal(len(t) + 1))
    return s * .09 + siseo * .006 * (1 + .5 * np.sin(math.tau * 3 * t))


def pisada():
    r = np.random.default_rng(9)
    t = np.arange(int(SR * .18)) / SR
    ruido = np.convolve(r.standard_normal(len(t)), np.ones(40) / 40, "same")
    return (ruido * 1.3 + np.sin(math.tau * 70 * t) * .5) * np.exp(-t * 28) * .5


def golpe():
    t = np.arange(int(SR * 1.4)) / SR
    r = np.random.default_rng(4)
    s = np.sin(math.tau * 46 * t) + .6 * np.sin(math.tau * 49 * t) + .25 * np.sin(math.tau * 466 * t * (1 - t * .05))
    s = s * np.exp(-t * 2.6) + r.standard_normal(len(t)) * np.exp(-t * 18) * .5
    return s * .4 * np.minimum(1, t / .01)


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
    pygame.display.set_caption("BACKROOMS · Nivel 0")
    mundo, render = Mundo(), Render()
    sonidos = None
    if pygame.mixer.get_init():
        sonidos = [a_sonido(zumbido()), a_sonido(pisada()), a_sonido(golpe())]
        sonidos[0].play(loops=-1)

    reloj, t, pausa, mudo, habia = pygame.time.Clock(), 0.0, False, False, False
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_SPACE:
                    pausa = not pausa
                elif e.key == pygame.K_r:
                    mundo, t = Mundo(int(pygame.time.get_ticks()) % 9973), 0.0
                elif e.key == pygame.K_m and sonidos:
                    mudo = not mudo
                    for s in sonidos:
                        s.set_volume(0 if mudo else 1)
        dt = min(reloj.tick(30) / 1000, .1)
        if pausa:
            continue
        t += dt
        if t > 2.5:
            mundo.avanzar(dt, pygame.key.get_pressed())
            mundo.buscar_entidad(t, dt)
            if sonidos and mundo.pisada:
                sonidos[1].play()
            if sonidos and mundo.entidad and not habia:
                sonidos[2].play()
            habia = bool(mundo.entidad)
        lienzo = render.cuadro(mundo, t)
        if tam != (ANCHO, ALTO):
            lienzo = pygame.transform.smoothscale(lienzo, tam)
        pantalla.blit(lienzo, (0, 0))
        pygame.display.flip()


if __name__ == "__main__":
    main()
