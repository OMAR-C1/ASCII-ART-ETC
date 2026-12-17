#!/usr/bin/env python3
"""Árbol de Navidad en 3D hecho con caracteres.
"""
import math

import numpy as np
import pygame

FONDO = (2, 4, 10)
FPS = 30

_semilla = 7


def R():
    global _semilla
    _semilla = (_semilla * 16807) % 2147483647
    return _semilla / 2147483647


def U(a, b):
    return a + R() * (b - a)

GLIFOS = [" ", "·", "2", "0", "7"]
TONOS, RAMPAS, BRILLOS, COLORES_MAT = [], [], [], []


def material(rgb, chars, brillo=0.0):
    """Diez tonos del color y sus caracteres, de oscuro a claro."""
    tonos = []
    for i in range(10):
        k = .22 + i / 9 * .95
        tonos.append([int(min(255, v * k + max(0, k - 1) * 600)) for v in rgb])
    for c in chars:
        if c not in GLIFOS:
            GLIFOS.append(c)
    rampa = []
    for i in range(10):
        l = i / 9
        rampa.append(GLIFOS.index(chars[int(l * (len(chars) - 1) + .5)]))
    TONOS.append(tonos)
    RAMPAS.append(rampa)
    BRILLOS.append(brillo)
    COLORES_MAT.append(rgb)
    return len(TONOS) - 1


HOJA = material((34, 190, 105), ".,:;+*%&#")
HOJA2 = material((16, 140, 110), ".':;+x%&#")
ESCARCHA = material((200, 230, 255), ".:+**%#")
TRONCO = material((150, 96, 56), ":|||[]#")
ORO = material((255, 200, 60), "~~-=≈=$$", .35)
ESTRELLA = material((255, 224, 90), "+*#$@@", 1)
NIEVE = material((150, 175, 235), "..·:~-=")
COPO = material((215, 230, 255), "..·+*")
MONO = material((255, 235, 190), "=+##")
COLS_NAVIDAD = [(255, 50, 75), (255, 205, 60), (60, 190, 255), (255, 100, 210), (255, 140, 40), (170, 120, 255)]
ESFERA = [material(c, ":;oO0@@", .3) for c in COLS_NAVIDAD]
FOCO = [material(c, "o*✦✦@", 1) for c in COLS_NAVIDAD]
CAJA = [material(c, ":-=%##") for c in COLS_NAVIDAD]
FOCO_CALIDO = material((255, 230, 170), "o*✦✦@", 1)
FOCO_HIELO = material((140, 210, 255), "o*✦✦@", 1)

TONOS_A = np.array(TONOS, np.float32)
RAMPAS_A = np.array(RAMPAS, np.uint8)
BRILLOS_A = np.array(BRILLOS, np.float32)
COLORES_A = np.array(COLORES_MAT, np.float32)

def radio(y):
    return 3.5 * max(0, 1 - (y - 1.1) / 7.6) ** .92 + .12


def construir():
    """Cada punto: x, y, z, material, luz, normal x, normal z, número de foco."""
    P = []
    sube = .45

    def add(x, y, z, m, l, nx=0, nz=0, k=-1):
        P.append((x, y + sube, z, m, l, nx, nz, k))

    for piso in range(30):                                   
        y0 = 1.45 + piso * .242
        r = radio(y0)
        n = int(6 + r * 3.2 + .5)
        for b in range(n):
            a = (b + U(-.3, .3)) / n * 6.2832 + piso * .7
            largo = r * U(.82, 1.12)
            ca, sa = math.cos(a), math.sin(a)
            for _ in range(int(14 + largo * 34 + .5)):
                s = R()
                lado = U(-1, 1) * (.06 + .3 * largo * (1 - s) * .35 + .05)
                d = s * largo
                y = y0 + .35 - s * .62 + s ** 4 * .28 + U(-.07, .07)
                m = ESCARCHA if (s > .86 and R() < .16) else (HOJA if piso % 3 else HOJA2)
                add(ca * d - sa * lado, y, sa * d + ca * lado, m, .12 + .6 * s * s + U(0, .14), ca, sa)
    sube = 0
    for _ in range(900):                                     
        a, y = U(0, 6.283), U(0, 2.2)
        add(math.cos(a) * .42, y, math.sin(a) * .42, TRONCO, .55, math.cos(a), math.sin(a))
    sube = .45
    for i in range(1500):                                    
        s = i / 1500
        y, a = 1.6 + s * 6.2, s * 6.283 * 3.2
        r = radio(y) * 1.02 + .06
        add(math.cos(a) * r, y - .12 * math.sin(s * 90) + U(-.045, .045), math.sin(a) * r, ORO,
            .6 + .4 * math.sin(s * 260), math.cos(a), math.sin(a))
    for i in range(85):                                      
        s = i / 85
        y, a = 1.35 + s * 6.6, -s * 6.283 * 7.3 + 1
        r = radio(y) * 1.05 + .05
        for _ in range(5):
            x_, y_, z_ = U(-.045, .045), U(-.05, .05), U(-.045, .045)
            add(math.cos(a) * r + x_, y + y_, math.sin(a) * r + z_, FOCO[0], 1, 0, 0, i)
    for i in range(46):                                      
        s = (i + .5) / 46
        y, a = 1.55 + (1 - math.sqrt(1 - s * .97)) * 6.4, i * 2.39996
        r, c = radio(y), i % 6
        cx, cz, q = math.cos(a) * r, math.sin(a) * r, .19 + .07 * (1 - s)
        for _ in range(240):
            u, t = U(-1, 1), U(0, 6.283)
            h = math.sqrt(1 - u * u)
            nx, nz = h * math.cos(t), h * math.sin(t)
            add(cx + nx * q, y - .2 + u * q, cz + nz * q, ESFERA[c], .45 + .3 * u, nx * 1.4, nz * 1.4)
    sube = 0

    def regalo(cx, cz, w, h, color, giro):
        C, S = math.cos(giro), math.sin(giro)

        def poner(u, v, d, nu, nd, l, cinta):
            add(cx + u * C - d * S, v, cz + u * S + d * C, MONO if cinta else CAJA[color], l,
                nu * C - nd * S, nu * S + nd * C)

        for i in range(1400):
            u, v, cara = U(-w, w), U(0, h), i % 4
            cinta = abs(u) < w * .16
            if cara < 2:
                s = 1 if cara else -1
                poner(u, v, s * w, 0, s, .5, cinta)
            else:
                s = 1 if cara == 2 else -1
                poner(s * w, v, u, s, 0, .4, cinta)
            tu, td = U(-w, w), U(-w, w)
            if i % 2:
                poner(tu, h, td, 0, 0, .75, abs(tu) < w * .16 or abs(td) < w * .16)
        for i in range(260):
            t, s = U(0, 6.283), 1 if i % 2 else -1
            poner(s * w * .3 * (1 + math.cos(t)), h + .05 + abs(math.sin(t)) * w * .38,
                  w * .12 * math.sin(t), 0, 0, .85, True)

    for datos in ((3.3, 1.7, .6, 1.05, 0, .4), (-3.2, 2.2, .5, .85, 2, -.3), (-2.5, -2.9, .65, 1.1, 3, .8),
                (2.3, -3, .48, .75, 5, .2), (.4, 3.8, .45, .65, 1, -.6), (-4, -.5, .4, 1, 4, .3)):
        regalo(*datos)
    for _ in range(3800):                                    
        a, r = U(0, 6.283), math.sqrt(R()) * 4.7
        add(math.cos(a) * r, U(-.08, .02) - r * r * .008, math.sin(a) * r, NIEVE, .75 - r * .11 + U(0, .2))
    return np.array(P, np.float32).T


def construir_estrella():
    puntas = []
    for i in range(10):
        a, r = i * math.pi / 5 + math.pi / 2, .34 if i % 2 else .82
        puntas.append((math.cos(a) * r, math.sin(a) * r))
    pts = []
    while len(pts) < 900:
        u, v = U(-.82, .82), U(-.82, .82)
        dentro = False
        for i in range(10):
            (a, b), (c, d) = puntas[i], puntas[i - 1]
            if (b > v) != (d > v) and u < (c - a) * (v - b) / (d - b) + a:
                dentro = not dentro
        if dentro:
            pts.append((u, v, U(-.12, .12)))
    return np.array(pts, np.float32).T
# ───────────────────────────── escena ──────────────────────────────────────────
class Escena:
    def __init__(self):
        self.puntos = construir()
        self.estrella = construir_estrella()
        self.copos = np.array([(U(-9, 9), U(0, 12), U(-6, 6), U(.012, .035), U(0, 6)) for _ in range(260)],
                            np.float32).T
        self.t, self.angulo, self.giro, self.modo = 0, 0.0, .014, 0
        self.tam = None

    def ajustar(self, ancho, alto):
        """Recalcula la rejilla de texto según el tamaño de la ventana."""
        self.tam = (ancho, alto)
        self.cw = max(4, min(6, round(min(ancho / 80, alto / 140))))
        self.ch = round(self.cw * 1.5)
        self.cols, self.filas = math.ceil(ancho / self.cw), math.ceil(alto / self.ch)
        abajo = 11 * self.ch                                 
        u = min((alto - abajo) / 12.1, ancho / 9.6)
        self.F = u * 22
        self.oy = (alto - abajo - 12.1 * u) / 2 + 11 * u
        ruta = pygame.font.match_font("dejavusansmono,menlo,consolas,liberationmono", bold=True)
        fuente = pygame.font.Font(ruta, round(self.cw / .6 * 1.12))
        self.atlas = np.zeros((len(GLIFOS), self.ch, self.cw), np.float32)
        for i, c in enumerate(GLIFOS):
            s = fuente.render(c, True, (255, 255, 255), (0, 0, 0))
            celda = pygame.Surface((self.cw, self.ch))
            celda.blit(s, ((self.cw - s.get_width()) // 2, (self.ch - s.get_height()) // 2))
            self.atlas[i] = pygame.surfarray.array3d(celda)[:, :, 0].T / 255
        self.atlas = np.clip(self.atlas * 1.2, 0, 1)

    def proyectar(self, x, y, z):
        zz = 22 + z
        c = np.floor((self.tam[0] / 2 + x * self.F / zz) / self.cw).astype(np.int32)
        r = np.floor((self.oy - (y * .985 + z * .17) * self.F / zz) / self.ch).astype(np.int32)
        return c, r, zz

    def avanzar(self, arrastrando):
        self.t += 1
        if not arrastrando:
            self.angulo += self.giro
            self.giro += (.014 - self.giro) * .03
        x, y, z, v, fase = self.copos
        y -= v
        x += np.sin(self.t * .03 + fase) * .008
        y[y < 0] = 12

    def dibujar(self):
        t = self.t
        x, y, z, m, l, nx, nz, k = self.puntos
        C, S = math.cos(self.angulo), math.sin(self.angulo)
        X, Z = x * C - z * S, x * S + z * C
        M = m.astype(np.int32)
        L = l + np.maximum(0, -.55 * (nx * C - nz * S) - .75 * (nx * S + nz * C)) * .34 \
            - np.where(Z > 0, Z * .045, 0)
        es = k >= 0                                          
        n = k[es].astype(np.int32)
        if self.modo == 0:
            M[es] = np.array(FOCO)[(n + (t >> 5)) % 6]
        else:
            M[es] = FOCO_CALIDO if self.modo == 1 else FOCO_HIELO
        L[es] = np.where(((t >> 3) + n * 5) % 11 > 2, 1, .12)

        u, v, w = self.estrella
        a = t * .035
        sc, ss, pulso = math.cos(a), math.sin(a), 1 + .05 * math.sin(t * .12)
        X = np.concatenate((X, (u * sc - w * ss) * pulso))
        Y = np.concatenate((y, 9.5 + v * pulso))
        Z = np.concatenate((Z, (u * ss + w * sc) * pulso - .2))
        M = np.concatenate((M, np.full(u.size, ESTRELLA)))
        L = np.concatenate((L, .6 + .4 * np.sin(u * 5 + v * 5 - t * .15)))

        fx, fy, fz = self.copos[0], self.copos[1], self.copos[2]
        X, Y, Z = np.concatenate((X, fx)), np.concatenate((Y, fy)), np.concatenate((Z, fz))
        M = np.concatenate((M, np.full(fx.size, COPO)))
        L = np.concatenate((L, np.where(fz < -2, 1.0, .55)))

        c, r, zz = self.proyectar(X, Y, Z)
        ok = (c >= 0) & (c < self.cols) & (r >= 0) & (r < self.filas)
        orden = np.argsort(-zz[ok], kind="stable")            
        c, r, M, L = c[ok][orden], r[ok][orden], M[ok][orden], np.clip(L[ok][orden], 0, 1)
        nivel = (L * 9).astype(np.int32)

        g = np.zeros((self.filas, self.cols), np.uint8)
        color = np.zeros((self.filas, self.cols, 3), np.float32)
        luz = np.zeros((self.filas, self.cols, 3), np.float32)
        g[r, c] = RAMPAS_A[M, nivel]
        color[r, c] = TONOS_A[M, nivel]
        luz[r, c] = COLORES_A[M] * (BRILLOS_A[M] * np.where(L > .5, L, 0))[:, None]
        self.anio(g, color, luz)

        alfa = self.atlas[g].transpose(0, 2, 1, 3).reshape(self.filas * self.ch, self.cols * self.cw, 1)
        grande = np.repeat(np.repeat(color, self.ch, 0), self.cw, 1)
        fondo = np.array(FONDO, np.float32)
        img = (fondo + (grande - fondo) * alfa).astype(np.uint8)
        lienzo = pygame.surfarray.make_surface(img.swapaxes(0, 1))

        halo = pygame.surfarray.make_surface(np.clip(luz, 0, 255).astype(np.uint8).swapaxes(0, 1))
        for escala, fuerza in ((2, 102), (5, 140)):           
            chico = pygame.transform.smoothscale(halo, (max(1, self.cols // escala), max(1, self.filas // escala)))
            difuso = pygame.transform.smoothscale(chico, lienzo.get_size())
            difuso.fill((fuerza,) * 3, special_flags=pygame.BLEND_MULT)
            lienzo.blit(difuso, (0, 0), special_flags=pygame.BLEND_ADD)
        return lienzo

    def anio(self, g, color, luz):
        texto = "· 2027 ·"
        fila = min(int(self.oy / self.ch) + 11, self.filas - 9)
        col = (int(self.tam[0] / self.cw) - len(texto)) // 2
        if not 0 <= fila < self.filas:
            return
        for i, c in enumerate(texto):
            if c != " ":
                g[fila, col + i] = GLIFOS.index(c)
                color[fila, col + i] = (255, 213, 74)
                luz[fila, col + i] = (90, 70, 20)

def crear_musica(sr=44100):
    """Jingle Bells (James Pierpont, 1857, dominio público)."""
    notas = dict(C=523.25, D=587.33, E=659.25, F=698.46, G=783.99)
    cancion = ("E1 E1 E2 E1 E1 E2 E1 G1 C1.5 D.5 E4 F1 F1 F1.5 F.5 F1 E1 E1 E.5 E.5 E1 D1 D1 E1 D2 G2 "
            "E1 E1 E2 E1 E1 E2 E1 G1 C1.5 D.5 E4 F1 F1 F1.5 F.5 F1 E1 E1 E.5 E.5 G1 G1 F1 D1 C4").split()
    partes = []
    for nota in cancion:
        f, dur = notas[nota[0]], float(nota[1:]) * .28
        t = np.arange(int(dur * sr)) / sr
        k = np.minimum(t / (dur * .95), 1)
        onda = np.zeros(t.size)
        for multiplo, vol, triangular in ((1, .09, True), (2, .02, False)):
            fase = f * multiplo * t
            forma = 2 * np.abs(2 * ((fase + .75) % 1) - 1) - 1 if triangular else np.sin(math.tau * fase)
            onda += forma * vol * (.001 / vol) ** k
        onda *= np.minimum(1, t / .003)
        partes.append(onda)
    return (np.concatenate(partes) * 2.2 * 32767).clip(-32767, 32767).astype(np.int16)

class Controles:
    """Una sola cápsula flotante; se atenúa cuando no mueves el mouse."""

    def __init__(self):
        ruta = pygame.font.match_font("dejavusans,segoeuisymbol,arial")
        self.fuente = pygame.font.Font(ruta, 14)
        self.zonas, self.visibles, self.alfa, self.quieto = [], True, 1.0, 0

    def textos(self, musica, modo, pausa):
        return (("musica", "♪  Música", musica),
                ("luces", "✦  " + ("Arcoíris", "Cálidas", "Hielo")[modo], False),
                ("pausa", "▶  Seguir" if pausa else "❚❚  Pausar", pausa))

    def dibujar(self, pantalla, musica, modo, pausa):
        self.zonas = []
        if not self.visibles:
            return
        raton = pygame.mouse.get_pos()
        ancho, alto = pantalla.get_size()
        anchos = (112, 112, 112)
        total, h = sum(anchos) + 12, 38
        x0, y0 = (ancho - total) // 2, alto - h - 16
        encima = pygame.Rect(x0 - 20, y0 - 20, total + 40, h + 40).collidepoint(raton)
        self.quieto += 1
        meta = 1.0 if encima or self.quieto < FPS * 2 else .4
        self.alfa += (meta - self.alfa) * .15
        capa = pygame.Surface((total, h), pygame.SRCALPHA)
        pygame.draw.rect(capa, (150, 170, 230, 30), capa.get_rect(), border_radius=h // 2)
        pygame.draw.rect(capa, (190, 205, 255, 60), capa.get_rect(), 1, border_radius=h // 2)
        x = 6
        for (clave, texto, activo), w in zip(self.textos(musica, modo, pausa), anchos):
            zona = pygame.Rect(x0 + x, y0 + 5, w, h - 10)
            self.zonas.append((clave, zona))
            if zona.collidepoint(raton):
                pygame.draw.rect(capa, (255, 255, 255, 34), (x, 5, w, h - 10), border_radius=(h - 10) // 2)
            letra = self.fuente.render(texto, True, (255, 213, 74) if activo else (226, 234, 255))
            capa.blit(letra, letra.get_rect(center=(x + w // 2, h // 2)))
            x += w
        capa.set_alpha(int(self.alfa * 255))
        pantalla.blit(capa, (x0, y0))

    def pulsado(self, pos):
        for clave, zona in self.zonas:
            if zona.collidepoint(pos):
                return clave
        return None


def main():
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    alto = min(860, pygame.display.Info().current_h - 90)
    pantalla = pygame.display.set_mode((640, alto), pygame.RESIZABLE)
    pygame.display.set_caption("Árbol")
    escena, controles = Escena(), Controles()
    escena.ajustar(*pantalla.get_size())

    sonido = None
    if pygame.mixer.get_init():
        onda = crear_musica()
        canales = pygame.mixer.get_init()[2]
        if canales > 1:
            onda = np.repeat(onda[:, None], canales, 1)
        sonido = pygame.sndarray.make_sound(np.ascontiguousarray(onda))

    reloj = pygame.time.Clock()
    musica, pausa, arrastre, lienzo = False, False, None, None

    def accion(clave):
        nonlocal musica, pausa, lienzo
        if clave == "musica" and sonido:
            musica = not musica
            sonido.play(loops=-1) if musica else sonido.stop()
        elif clave == "luces":
            escena.modo = (escena.modo + 1) % 3
            lienzo = None
        elif clave == "pausa":
            pausa = not pausa

    teclas = {pygame.K_m: "musica", pygame.K_l: "luces", pygame.K_SPACE: "pausa"}
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                pygame.quit()
                return
            if e.type == pygame.VIDEORESIZE:
                pantalla = pygame.display.get_surface()
                escena.ajustar(*pantalla.get_size())
                lienzo = None
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_h:
                    controles.visibles = not controles.visibles
                elif e.key in teclas:
                    accion(teclas[e.key])
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                clave = controles.pulsado(e.pos)
                if clave:
                    accion(clave)
                else:
                    arrastre = e.pos[0]
            elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                arrastre = None
            elif e.type == pygame.MOUSEMOTION:
                controles.quieto = 0
                if arrastre is not None:
                    d = (e.pos[0] - arrastre) * -.008
                    escena.angulo += d
                    escena.giro = max(-.12, min(.12, d))
                    arrastre = e.pos[0]
                    lienzo = None
        if not pausa:
            escena.avanzar(arrastre is not None)
            lienzo = None
        if lienzo is None:
            lienzo = escena.dibujar()
        pantalla.blit(lienzo, (0, 0))
        controles.dibujar(pantalla, musica, escena.modo, pausa)
        pygame.display.flip()
        reloj.tick(FPS)


if __name__ == "__main__":
    main()
