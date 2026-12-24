"""
OJOS DE ARDILLA - el bosque en primera persona, visto por una ardilla.

    pip install pygame-ce numpy
    python ardilla.py

Las ardillas tienen dos tipos de conos (azul y verde), así que confunden rojos
con verdes, y un campo visual mucho más amplio que el nuestro. La tecla V
alterna entre su mirada y la humana.
"""
import math
import random
import sys

import numpy as np
import pygame

AN, AL = 640, 360            # resolución interna
CX, CY = AN / 2, AL / 2
L = 50.0                     # el mundo se repite cada L metros: no tiene bordes
OJO = 0.15                   # altura de los ojos, en metros
NIEBLA = (206, 220, 214)
VISTA = 26.0
CACHETES = 5
COPA_Z = 6.6                 # hasta dónde se puede trepar
FOCAL_ARDILLA = CX / math.tan(math.radians(118 / 2))
FOCAL_HUMANA = CX / math.tan(math.radians(72 / 2))


def corta(d):
    """Diferencia de posición más corta en el mundo que se repite."""
    return (d + L / 2) % L - L / 2


def ang(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


# ───────────────────────────── Dibujos ─────────────────────────────

def lienzo(w, h):
    return pygame.Surface((w, h), pygame.SRCALPHA)


def mata(rng, tono):
    s = lienzo(128, 128)
    for _ in range(17):
        x = rng.uniform(34, 94)
        punta = x + rng.uniform(-38, 38)
        alto = rng.uniform(45, 124)
        g = rng.uniform(.7, 1.15)
        c = [min(255, int(v * g)) for v in tono]
        izq, der = [], []
        for i in range(9):
            t = i / 8
            px, py = x + (punta - x) * t * t, 128 - alto * t
            a = 4.2 * (1 - t)
            izq.append((px - a, py))
            der.append((px + a, py))
        pygame.draw.polygon(s, c, izq + der[::-1])
        pygame.draw.lines(s, [min(255, int(v * 1.2)) for v in c], False, izq, 1)
    return s


def flor(color):
    s = lienzo(96, 192)
    pygame.draw.lines(s, (70, 125, 50), False, [(46, 192), (50, 120), (48, 48)], 5)
    pygame.draw.ellipse(s, (82, 145, 60), (48, 120, 36, 14))
    for i in range(8):
        a = i * math.pi / 4
        pygame.draw.circle(s, color, (48 + 24 * math.cos(a), 46 + 24 * math.sin(a)), 14)
    pygame.draw.circle(s, (245, 200, 60), (48, 46), 14)
    return s


def hongo():
    s = lienzo(128, 128)
    pygame.draw.polygon(s, (236, 224, 200), [(52, 60), (76, 60), (82, 128), (46, 128)])
    pygame.draw.polygon(s, (208, 194, 170), [(68, 60), (76, 60), (82, 128), (70, 128)])
    pygame.draw.ellipse(s, (150, 30, 25), (8, 14, 112, 66))
    pygame.draw.ellipse(s, (208, 48, 36), (8, 10, 108, 60))
    pygame.draw.ellipse(s, (225, 205, 180), (22, 58, 84, 16))
    for x, y, r in ((36, 36, 7), (62, 22, 8), (88, 38, 7), (60, 46, 6)):
        pygame.draw.circle(s, (250, 240, 225), (x, y), r)
    return s


def bellota():
    s = lienzo(96, 110)
    pygame.draw.ellipse(s, (128, 74, 30), (16, 26, 64, 82))
    pygame.draw.ellipse(s, (176, 108, 46), (20, 28, 50, 74))
    pygame.draw.ellipse(s, (225, 165, 95), (28, 48, 12, 32))
    pygame.draw.ellipse(s, (92, 66, 40), (8, 14, 80, 38))
    for i in range(6):
        pygame.draw.line(s, (128, 96, 62), (16 + i * 12, 20), (24 + i * 11, 44), 3)
    pygame.draw.line(s, (92, 66, 40), (48, 18), (54, 2), 7)
    return s


def monticulo():
    s = lienzo(128, 90)
    pygame.draw.ellipse(s, (96, 66, 42), (4, 46, 120, 70))
    pygame.draw.ellipse(s, (124, 88, 56), (16, 48, 80, 36))
    pygame.draw.line(s, (90, 160, 60), (64, 52), (64, 18), 5)
    pygame.draw.ellipse(s, (110, 185, 70), (36, 8, 30, 15))
    pygame.draw.ellipse(s, (95, 170, 60), (62, 4, 32, 16))
    return s


def copa(rng, tono):
    s = lienzo(512, 420)
    for capa in range(3):
        for _ in range(230):
            a, r = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random())
            x, y = 256 + 215 * r * math.cos(a), 215 + 165 * r * math.sin(a)
            luz = .45 + .2 * capa + .28 * (1 - y / 420) + rng.uniform(-.08, .08)
            c = [min(255, int(v * luz)) for v in tono]
            t = rng.uniform(12, 30 - capa * 6)
            pygame.draw.ellipse(s, c, (x - t, y - t * .6, 2 * t, 1.2 * t))
    for _ in range(26):          # huecos por donde entra el cielo
        x, y = rng.uniform(90, 420), rng.uniform(90, 340)
        pygame.draw.circle(s, (0, 0, 0, 0), (x, y), rng.uniform(3, 9))
    return s


def mariposa(color, abierta):
    s = lienzo(64, 64)
    a = 27 if abierta else 9
    for lado in (-1, 1):
        for y, alto in ((10, 28), (34, 20)):
            x = 32 if lado > 0 else 32 - a
            pygame.draw.ellipse(s, color, (x, y, a, alto))
    pygame.draw.ellipse(s, (40, 32, 30), (29, 10, 6, 42))
    return s


def halcon(f):
    s = lienzo(256, 128)
    y = 64 - 38 * math.sin(f)
    for lado in (-1, 1):
        pygame.draw.polygon(s, (74, 58, 48), [
            (128, 52), (128 + lado * 60, (52 + y) / 2 - 8), (128 + lado * 122, y),
            (128 + lado * 64, (76 + y) / 2 + 10), (128, 80)])
    pygame.draw.ellipse(s, (92, 72, 56), (114, 38, 28, 60))
    pygame.draw.polygon(s, (110, 74, 50), [(120, 88), (136, 88), (146, 122), (110, 122)])
    return s


def humano(fase):
    """Una persona de perfil: 320 x 720 píxeles son 1,75 m de alto."""
    s = lienzo(320, 720)

    def pierna(f, color):
        muslo = .48 * math.sin(f)
        rod = (160 + 150 * math.sin(muslo), 380 + 150 * math.cos(muslo))
        canilla = muslo - .6 * max(0, math.cos(f))
        pie = (rod[0] + 150 * math.sin(canilla), rod[1] + 150 * math.cos(canilla))
        pygame.draw.line(s, color, (160, 370), rod, 54)
        pygame.draw.circle(s, color, rod, 27)
        pygame.draw.line(s, color, rod, pie, 44)
        x, y = pie
        pygame.draw.rect(s, (112, 66, 36), (x - 27, y - 30, 54, 58), border_radius=10)
        pygame.draw.rect(s, (112, 66, 36), (x - 27, y, 92, 30), border_radius=13)
        pygame.draw.rect(s, (45, 34, 28), (x - 29, y + 24, 96, 11), border_radius=4)

    def brazo(f, color):
        a = -.5 * math.sin(f)
        codo = (160 + 95 * math.sin(a), 185 + 95 * math.cos(a))
        mano = (codo[0] + 85 * math.sin(a + .4), codo[1] + 85 * math.cos(a + .4))
        pygame.draw.line(s, color, (160, 180), codo, 36)
        pygame.draw.circle(s, color, codo, 18)
        pygame.draw.line(s, color, codo, mano, 30)
        pygame.draw.circle(s, (222, 170, 135), mano, 17)

    brazo(fase + math.pi, (140, 38, 36))
    pierna(fase + math.pi, (44, 60, 94))
    pierna(fase, (58, 78, 122))
    pygame.draw.rect(s, (190, 52, 46), (112, 145, 98, 250), border_radius=38)
    brazo(fase, (212, 70, 60))
    pygame.draw.line(s, (222, 170, 135), (162, 150), (164, 110), 32)
    pygame.draw.circle(s, (228, 178, 142), (166, 76), 48)
    pygame.draw.ellipse(s, (74, 48, 34), (112, 22, 98, 62))
    pygame.draw.circle(s, (30, 25, 25), (196, 78), 5)
    return s


def ruido(n, celdas, rng):
    """Ruido suave que se repite sin costuras."""
    g = rng.random((celdas, celdas))
    p = np.arange(n) * celdas / n
    i = p.astype(int)
    t = p - i
    t = t * t * (3 - 2 * t)
    j = (i + 1) % celdas
    a = g[i] * (1 - t)[:, None] + g[j] * t[:, None]
    return a[:, i] * (1 - t) + a[:, j] * t


# ───────────────────────────── Mundo ─────────────────────────────

class Juego:
    def __init__(self, semilla=7):
        self.rng = random.Random(semilla)
        self.nrng = np.random.default_rng(semilla)
        self.lienzo = pygame.Surface((AN, AL))
        self.cache = {}
        self.t = 0.0
        self.crear_mundo()
        self.crear_dibujos()
        self.crear_suelo()
        self.crear_cielo()
        eje = np.arange(256) / 255
        self.a_lineal = (np.where(eje <= .04045, eje / 12.92,
                                  ((eje + .055) / 1.055) ** 2.4) * 4095).astype(np.int32)
        lin = np.arange(4096) / 4095
        self.a_srgb = (np.where(lin <= .0031308, lin * 12.92,
                                1.055 * lin ** (1 / 2.4) - .055) * 255).astype(np.uint8)
        # La ardilla
        self.x = self.y = 0.0
        self.z = 0.0
        self.yaw, self.pitch = .5, .02
        self.vx = self.vy = self.vz = 0.0
        self.estado = "suelo"
        self.arbol = None
        self.theta = 0.0
        self.yaw_meta = None
        self.espera = 0.0        # tiempo hasta poder volver a agarrarse
        self.paso_fase = 0.0
        self.andar = 0.0
        self.temblor = 0.0
        self.cachetes = self.enterradas = 0
        self.vista_ardilla = True
        self.focal = FOCAL_ARDILLA
        self.mensaje, self.msj_t = "", 0.0
        self.comer_t = 0.0
        self.sonidos = []

    def crear_mundo(self):
        r = self.rng
        self.arboles = []
        intentos = 0
        while len(self.arboles) < 58 and intentos < 20000:
            intentos += 1
            x, y = r.uniform(0, L), r.uniform(0, L)
            if math.hypot(corta(x), corta(y)) < 2.5 or abs(corta(y - self.sendero(x))) < 2:
                continue
            if all(math.hypot(corta(x - a["x"]), corta(y - a["y"])) > 4.2 for a in self.arboles):
                self.arboles.append(dict(x=x, y=y, r=r.uniform(.24, .46), v=r.randrange(4),
                                         copa=r.uniform(5.4, 7.2)))
        self.bellotas = [self.nueva_bellota(i % 4 == 0) for i in range(90)]
        self.bellotas[0] = dict(x=2.2, y=1.3, z=0.0)
        self.monticulos = []
        self.plantas = []
        for _ in range(330):
            tipo = r.choice(["hongo", "roja", "roja", "azul", "blanca"])
            alto = r.uniform(.12, .26) if tipo == "hongo" else r.uniform(.22, .42)
            self.plantas.append((r.uniform(0, L), r.uniform(0, L), tipo, alto))
        self.mariposas = [dict(x=r.uniform(0, L), y=r.uniform(0, L), f=r.uniform(0, 6),
                               c=r.randrange(3)) for _ in range(34)]
        self.hojas = [[r.uniform(0, L), r.uniform(0, L), r.uniform(0, 7), r.uniform(0, 6)]
                      for _ in range(160)]
        self.humanos = [dict(x=9.0, d=1, f=0.0), dict(x=34.0, d=-1, f=2.0)]
        self.matas = {}

    @staticmethod
    def sendero(x):
        return 8 + 3 * math.sin(2 * math.pi * x / L)

    def nueva_bellota(self, alta=False):
        r = self.rng
        if alta:
            a, th = r.choice(self.arboles), r.uniform(0, 2 * math.pi)
            d = a["r"] + .14
            return dict(x=a["x"] + d * math.cos(th), y=a["y"] + d * math.sin(th),
                        z=r.uniform(1.5, 6))
        while True:
            x, y = r.uniform(0, L), r.uniform(0, L)
            if all(math.hypot(corta(x - a["x"]), corta(y - a["y"])) > a["r"] + .3
                   for a in self.arboles):
                return dict(x=x, y=y, z=0.0)

    def crear_dibujos(self):
        r = self.rng
        self.dib = d = {}
        for i in range(6):
            d["mata", i] = mata(r, [(96, 156, 52), (122, 168, 60), (76, 138, 56)][i % 3])
        d["roja"], d["azul"] = flor((226, 48, 52)), flor((92, 96, 232))
        d["blanca"], d["hongo"] = flor((246, 244, 238)), hongo()
        d["bellota"], d["monticulo"] = bellota(), monticulo()
        for i, c in enumerate([(92, 160, 56), (122, 170, 58), (206, 116, 44), (76, 142, 66)]):
            d["copa", i] = copa(r, c)
        for i, c in enumerate([(250, 150, 40), (90, 130, 250), (250, 240, 130)]):
            d["mari", i, 0], d["mari", i, 1] = mariposa(c, True), mariposa(c, False)
        for i in range(8):
            d["halcon", i] = halcon(i * math.pi / 4)
        for i in range(12):
            d["humano", i] = humano(i * math.pi / 6)
        for i in range(12):
            d["humanoI", i] = pygame.transform.flip(d["humano", i], True, False)
        h = lienzo(32, 32)
        pygame.draw.ellipse(h, (216, 130, 48), (2, 9, 28, 14))
        d["hoja"] = h

    def crear_suelo(self):
        n = 1024
        g = self.nrng
        manchas = ruido(n, 12, g) * .6 + ruido(n, 40, g) * .4
        a, b = np.array([104, 146, 62.]), np.array([146, 160, 78.])
        mapa = a + (b - a) * manchas[..., None]
        eje = np.arange(n) * L / n
        X, Y = np.meshgrid(eje, eje, indexing="ij")
        centro = 8 + 3 * np.sin(2 * np.pi * X / L)
        s = np.clip((1.25 - np.abs(Y - centro) + (manchas - .5)) * 1.8, 0, 1)[..., None]
        mapa = mapa * (1 - s) + np.array([186, 156, 112.]) * s
        for t in self.arboles:       # sombra y hojarasca al pie de cada árbol
            D = np.hypot(corta(X - t["x"] - .6), corta(Y - t["y"] - .4))
            mapa *= (1 - .42 * np.clip((2.7 - D) / 1.1, 0, 1))[..., None]
            D = np.hypot(corta(X - t["x"]), corta(Y - t["y"]))
            k = (.65 * np.clip((1.3 - D) / .7, 0, 1))[..., None]
            mapa = mapa * (1 - k) + np.array([110, 82, 54.]) * k
        self.mapa = mapa.astype(np.float32)
        self.verde_medio = self.mapa.mean(axis=(0, 1))
        det = ruido(512, 128, g) * .35 + ruido(512, 256, g) * .45 + ruido(512, 32, g) * .2
        self.detalle = (.62 + .76 * det).astype(np.float32)
        # Corteza: se repite en ambos ejes; [ángulo, altura]
        u = ruido(256, 32, g)
        fibras = np.repeat(u[:, :32], 8, axis=1)
        grano = ruido(256, 64, g)
        surcos = np.abs(np.sin(np.arange(256)[:, None] * 2 * np.pi * 9 / 256
                               + 4 * ruido(256, 6, g)))
        v = .46 + .42 * np.clip(surcos * 1.5, 0, 1) + .2 * fibras * grano + .16 * grano
        self.corteza = (v[..., None] * np.array([150, 112, 78.])).astype(np.float32)

    def crear_cielo(self):
        w, h = 2048, 640            # la última fila es el horizonte
        g = self.nrng
        t = np.linspace(0, 1, h)[None, :, None] ** 1.5
        cielo = np.array([82, 144, 214.]) * (1 - t) + np.array(NIEBLA, float) * t
        cielo = np.repeat(cielo, w, axis=0)
        n = ruido(2048, 14, g) * .55 + ruido(2048, 40, g) * .3 + ruido(2048, 110, g) * .15
        n = n[:, (np.arange(h) * 2.4).astype(int) % 2048]
        k = (np.clip((n - .53) * 5, 0, .9) * np.linspace(1, .5, h))[..., None]
        cielo = cielo * (1 - k) + np.array([252, 252, 250.]) * k
        X, Y = np.meshgrid(np.arange(w), np.arange(h), indexing="ij")
        D = np.hypot(X - 500, Y - 330)
        k = np.clip(1.1 * np.exp(-(D / 46) ** 2) + .5 * np.exp(-D / 90), 0, 1)[..., None]
        cielo = cielo * (1 - k) + np.array([255, 248, 214.]) * k
        for alto, c, cel in ((62, (164, 190, 186), 9), (40, (134, 166, 142), 60),
                             (24, (110, 146, 104), 120)):
            borde = h - alto * (.45 + .8 * ruido(w, cel, g)[:, 0])
            cielo = np.where((Y > borde[:, None])[..., None], np.array(c, float), cielo)
        self.cielo = cielo.astype(np.uint8)

    # ───────────────────────── Simulación ─────────────────────────

    def decir(self, texto, t=2.6):
        self.mensaje, self.msj_t = texto, t

    def paso(self, dt, k):
        """k: conjunto con las acciones activas en este cuadro."""
        self.t += dt
        self.espera = max(0, self.espera - dt)
        self.msj_t = max(0, self.msj_t - dt)
        self.comer_t = max(0, self.comer_t - dt)
        self.temblor *= math.exp(-6 * dt)
        meta = FOCAL_ARDILLA if self.vista_ardilla else FOCAL_HUMANA
        self.focal += (meta - self.focal) * min(1, 6 * dt)

        giro = ("mirar_der" in k) - ("mirar_izq" in k)
        self.yaw += giro * 2.3 * dt
        if giro:
            self.yaw_meta = None
        elif self.yaw_meta is not None:
            falta = ang(self.yaw_meta - self.yaw)
            self.yaw += falta * min(1, 7 * dt)
            if abs(falta) < .02:
                self.yaw_meta = None
        self.pitch += (("mirar_arr" in k) - ("mirar_aba" in k)) * 1.3 * dt
        self.pitch = max(-.95, min(.95, self.pitch))

        ade = ("adelante" in k) - ("atras" in k)
        lat = ("derecha" in k) - ("izquierda" in k)
        rap = 1.8 if "correr" in k else 1.0
        self.andar += (float(bool(ade or lat)) - self.andar) * min(1, 10 * dt)
        if self.estado != "aire":
            self.paso_fase += self.andar * rap * 13 * dt

        c, s = math.cos(self.yaw), math.sin(self.yaw)
        if self.estado == "tronco":
            self.trepar(dt, k, ade, lat, rap)
        else:
            n = math.hypot(ade, lat) or 1
            v = 2.0 * rap
            mx, my = (c * ade - s * lat) / n * v, (s * ade + c * lat) / n * v
            if self.estado == "suelo":
                q = min(1, 12 * dt)
                self.vx += (mx - self.vx) * q
                self.vy += (my - self.vy) * q
                if "saltar" in k:
                    self.vz, self.estado = 2.5, "aire"
                    self.vx *= 1.4
                    self.vy *= 1.4
                    self.sonidos.append("salto")
            else:
                self.vx += mx * .8 * dt
                self.vy += my * .8 * dt
                self.vz -= 6.0 * dt
                self.z += self.vz * dt
                if self.z <= 0 and self.vz < 0:
                    if self.vz < -4:
                        self.temblor = .5
                    self.z = self.vz = 0.0
                    self.estado = "suelo"
            self.x += self.vx * dt
            self.y += self.vy * dt
            self.chocar(ade)
        self.x %= L
        self.y %= L
        self.juntar()
        if "enterrar" in k:
            self.enterrar()
        self.mover_mundo(dt)

    def trepar(self, dt, k, ade, lat, rap):
        a = self.arbol
        d = a["r"] + .17
        self.z += ade * 1.7 * rap * dt
        # Rodear el tronco: la mirada acompaña el giro
        g = -lat * 1.5 * rap / d * dt * .6
        self.theta += g
        self.yaw += g
        if self.yaw_meta is not None:
            self.yaw_meta += g
        if self.z > COPA_Z:
            self.z = COPA_Z
            if ade > 0 and self.msj_t <= 0:
                self.decir("Llegaste a la copa. ¡Espacio para saltar!")
        self.x = a["x"] + d * math.cos(self.theta)
        self.y = a["y"] + d * math.sin(self.theta)
        if self.z <= 0:
            self.z, self.estado, self.espera = 0.0, "suelo", .5
            self.vx = self.vy = self.vz = 0.0
        elif "saltar" in k:
            c, s = math.cos(self.yaw), math.sin(self.yaw)
            # Si está mirando hacia el tronco, se impulsa hacia afuera
            if c * math.cos(self.theta) + s * math.sin(self.theta) < .1:
                c, s = c + 1.2 * math.cos(self.theta), s + 1.2 * math.sin(self.theta)
                n = math.hypot(c, s) or 1
                c, s = c / n, s / n
            self.vx, self.vy, self.vz = c * 5.2, s * 5.2, 2.4
            self.estado, self.espera, self.yaw_meta = "aire", .45, None
            self.sonidos.append("salto")

    def chocar(self, ade):
        for a in self.arboles:
            dx, dy = corta(self.x - a["x"]), corta(self.y - a["y"])
            d, lim = math.hypot(dx, dy) or 1e-6, a["r"] + .17
            if d >= lim:
                continue
            frente = -(dx * math.cos(self.yaw) + dy * math.sin(self.yaw)) / d
            if self.espera <= 0 and (self.estado == "aire" or (ade > 0 and frente > .5)):
                self.estado, self.arbol = "tronco", a
                self.theta = math.atan2(dy, dx)
                self.z = max(self.z, .05)
                # Se cuelga de costado: la corteza queda en el borde de la vista
                lado = 1 if ang(self.yaw - self.theta) >= 0 else -1
                self.yaw_meta = self.theta + lado * 1.75
                self.vx = self.vy = self.vz = 0.0
                self.sonidos.append("agarre")
            else:
                self.x, self.y = a["x"] + dx / d * lim, a["y"] + dy / d * lim
            return

    def juntar(self):
        if self.cachetes >= CACHETES:
            return
        for i, b in enumerate(self.bellotas):
            dx, dy = corta(b["x"] - self.x), corta(b["y"] - self.y)
            if abs(dx) < .5 and abs(dy) < .5 and math.hypot(dx, dy) < .42 \
                    and abs(b["z"] - self.z) < .4:
                self.bellotas[i] = self.nueva_bellota(b["z"] > 0)
                self.cachetes += 1
                self.comer_t = .9
                self.sonidos.append("crunch")
                if self.cachetes == CACHETES:
                    self.decir("¡Cachetes llenos! Enterralas con E", 4)
                return

    def enterrar(self):
        if self.estado != "suelo":
            self.decir("Para enterrar tenés que estar en el suelo")
        elif not self.cachetes:
            self.decir("No tenés bellotas para enterrar")
        else:
            self.monticulos.append((self.x + .45 * math.cos(self.yaw),
                                    self.y + .45 * math.sin(self.yaw)))
            self.enterradas += self.cachetes
            self.decir(f"Enterraste {self.cachetes}. Las que olvides serán árboles", 3.5)
            self.cachetes = 0
            self.sonidos.append("agarre")

    def mover_mundo(self, dt):
        for h in self.humanos:
            antes = math.sin(h["f"])
            h["f"] += 4.4 * dt
            h["x"] = (h["x"] + h["d"] * 1.0 * dt) % L
            h["y"] = self.sendero(h["x"]) + .35 * h["d"]
            if (antes > 0) != (math.sin(h["f"]) > 0):       # cada pisada tiembla
                d = math.hypot(corta(h["x"] - self.x), corta(h["y"] - self.y))
                if d < 7 and self.estado == "suelo":
                    self.temblor = max(self.temblor, 1 - d / 7)
                    self.sonidos.append("pisada")
                    if d < 3 and self.msj_t <= 0:
                        self.decir("¡Un gigante! Mejor trepar a un árbol")
        for h in self.hojas:
            h[2] -= .55 * dt
            h[0] += .35 * math.sin(self.t * 1.3 + h[3]) * dt
            if h[2] < 0:
                h[2] = 7.0

    # ───────────────────────── Dibujo ─────────────────────────

    def sprite(self, clave, px, base, ancho, alto, prof):
        """Dibuja una imagen de 'ancho' px con la base en (px, base)."""
        x0, y0 = px - ancho / 2, base - alto
        if ancho < 1.2 or x0 > AN or x0 + ancho < 0 or y0 > AL or base < 0:
            return
        niebla = min(5, int(max(0, prof - 4) / (VISTA - 4) * 6))
        img = self.teñir(clave, niebla)
        if ancho > 420 or alto > 420:        # muy cerca: escalar sólo lo visible
            sw, sh = img.get_size()
            ex, ey = ancho / sw, alto / sh
            u0, v0 = int(max(0, -x0 / ex)), int(max(0, -y0 / ey))
            u1 = min(sw, int((AN - x0) / ex) + 1)
            v1 = min(sh, int((AL - y0) / ey) + 1)
            if u1 <= u0 or v1 <= v0:
                return
            parte = img.subsurface((u0, v0, u1 - u0, v1 - v0))
            parte = pygame.transform.scale(
                parte, (max(1, int((u1 - u0) * ex)), max(1, int((v1 - v0) * ey))))
            self.lienzo.blit(parte, (x0 + u0 * ex, y0 + v0 * ey))
            return
        # Tamaños en escalones del 5 % para reutilizar imágenes
        paso = round(math.log(ancho) / .05)
        llave = (clave, niebla, paso)
        im = self.cache.get(llave)
        if im is None:
            if len(self.cache) > 5000:
                self.cache.clear()
            w = math.exp(paso * .05)
            im = pygame.transform.smoothscale(
                img, (max(1, round(w)), max(1, round(w * alto / ancho))))
            self.cache[llave] = im
        self.lienzo.blit(im, (px - im.get_width() / 2, base - im.get_height()))

    def teñir(self, clave, n):
        if n == 0:
            return self.dib[clave]
        llave = ("niebla", clave, n)
        if llave not in self.dib:
            f = n / 6.5
            im = self.dib[clave].copy()
            im.fill([int(255 * (1 - f))] * 3, special_flags=pygame.BLEND_RGB_MULT)
            im.fill([int(v * f) for v in NIEBLA], special_flags=pygame.BLEND_RGB_ADD)
            self.dib[llave] = im
        return self.dib[llave]

    def fondo(self, cz, hor):
        f = self.focal
        px = pygame.surfarray.pixels3d(self.lienzo)
        col = np.arange(AN)
        h = max(0, min(AL, int(math.ceil(hor))))
        if h > 0:
            a = self.yaw + np.arctan((col - CX) / f)
            idx = (a / (2 * np.pi) * 2048).astype(int) % 2048
            alto = self.cielo.shape[1]
            fil = np.clip(alto + (np.arange(h) - h) * 300 / f, 0, alto - 1).astype(int)
            px[:, :h] = self.cielo[idx[:, None], fil[None, :]]
        if h < AL:
            fil = np.arange(h, AL)
            prof = np.minimum(cz * f / np.maximum(fil - hor, .05), 400).astype(np.float32)
            lat = ((col - CX) / f).astype(np.float32)
            c, s = math.cos(self.yaw), math.sin(self.yaw)
            X = self.x + (c - s * lat)[:, None] * prof[None]
            Y = self.y + (s + c * lat)[:, None] * prof[None]
            k = 1024 / L
            color = self.mapa[(X * k).astype(np.int32) & 1023, (Y * k).astype(np.int32) & 1023]
            k = 512 / 3.125
            det = self.detalle[(X * k).astype(np.int32) & 511, (Y * k).astype(np.int32) & 511]
            lejos = np.clip((prof - 22) / 25, 0, 1)[None, :, None]
            color = color * (1 - lejos) + self.verde_medio * lejos
            fade = np.clip(1.2 - prof / 9, 0, 1)
            color = color * (1 + (det - 1) * fade)[..., None]
            n = np.clip((prof - 4) / (VISTA - 4), 0, .5)[None, :, None]
            color = color * (1 - n) + np.array(NIEBLA, np.float32) * n
            px[:, h:] = np.minimum(color, 255).astype(np.uint8)

    def tronco(self, a, dx, dy, cz, hor):
        """Cilindro con corteza, calculado columna por columna."""
        f, r = self.focal, a["r"]
        d = math.hypot(dx, dy)
        rumbo = ang(math.atan2(dy, dx) - self.yaw)
        medio = math.asin(min(.999, r / d))
        a0, a1 = max(rumbo - medio, -1.45), min(rumbo + medio, 1.45)
        if a0 >= a1:
            return
        x0 = max(0, int(CX + f * math.tan(a0)))
        x1 = min(AN, int(CX + f * math.tan(a1)) + 1)
        if x1 <= x0:
            return
        fi = np.arctan((np.arange(x0, x1) + .5 - CX) / f)
        dif = np.clip(fi - rumbo, -medio, medio)
        t = d * np.cos(dif) - np.sqrt(np.maximum(0, r * r - (d * np.sin(dif)) ** 2))
        prof = np.maximum(t * np.cos(fi), .02)
        ang_mundo = fi + self.yaw
        normal = np.arctan2(t * np.sin(ang_mundo) - dy, t * np.cos(ang_mundo) - dx)
        alto = a["copa"] + 1.6
        y0 = int(max(0, hor + ((cz - alto) * f / prof).min()))
        y1 = int(min(AL, hor + (cz * f / prof).max() + 1))
        if y1 <= y0:
            return
        z = cz - (np.arange(y0, y1)[None] - hor) * (prof / f)[:, None]
        dentro = (z >= 0) & (z <= alto)
        if not dentro.any():
            return
        u = (normal / (2 * np.pi) * 256 * 2).astype(np.int32) & 255
        v = (z * 110).astype(np.int32) & 255
        luz = .9 + .3 * np.cos(normal - .7)
        color = self.corteza[u[:, None], v] * luz[:, None, None]
        color *= (.72 + .28 * np.clip(z / .5, 0, 1))[..., None]
        n = min(.8, max(0, (d - 4) / (VISTA - 4)))
        color = color * (1 - n) + np.array(NIEBLA, np.float32) * n
        px = pygame.surfarray.pixels3d(self.lienzo)
        zona = px[x0:x1, y0:y1]
        zona[dentro] = np.minimum(color[dentro], 255).astype(np.uint8)

    def matas_cerca(self):
        """Pasto alto sólo alrededor de la ardilla, siempre igual en cada lugar."""
        celda = L / 140
        ix, iy = int(self.x / celda), int(self.y / celda)
        for i in range(ix - 14, ix + 15):
            for j in range(iy - 14, iy + 15):
                k = (i % 140, j % 140)
                m = self.matas.get(k)
                if m is None:
                    r = random.Random(k[0] * 1009 + k[1])
                    x, y = (k[0] + r.random()) * celda, (k[1] + r.random()) * celda
                    ok = abs(corta(y - self.sendero(x))) > 1.3 and r.random() < .8
                    m = (x, y, r.uniform(.1, .25), r.randrange(6)) if ok else ()
                    self.matas[k] = m
                if m:
                    yield m

    def dibujar(self):
        f = self.focal
        trote = abs(math.sin(self.paso_fase)) * .025 * self.andar if self.estado == "suelo" else 0
        cz = self.z + OJO + trote + .012 * math.sin(self.t * 2)
        hor = CY + self.pitch * f + self.temblor * 9 * math.sin(self.t * 55)
        self.fondo(cz, hor)
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        cola = []
        ox, oy = self.x - L / 2, self.y - L / 2

        def poner(clave, x, y, z, ancho, alto, vista=VISTA, cerca=.12):
            dx, dy = (x - ox) % L - L / 2, (y - oy) % L - L / 2
            p = dx * c + dy * s
            if cerca < p < vista:
                e = f / p
                px = CX + (dy * c - dx * s) * e
                if abs(px - CX) < CX + ancho * e:
                    cola.append((p, clave, px, hor + (cz - z) * e, ancho * e, alto * e))

        for a in self.arboles:
            dx, dy = corta(a["x"] - self.x), corta(a["y"] - self.y)
            p = dx * c + dy * s
            if -1 < p < VISTA:
                cola.append((p, None, a, dx, dy, 0))
            # Desde adentro de la copa, las hojas propias no tapan la vista
            poner(("copa", a["v"]), a["x"], a["y"], a["copa"], 5.6, 4.4, cerca=1.6)
        if self.z < 3:
            for x, y, h, v in self.matas_cerca():
                viento = .012 * math.sin(self.t * 2.2 + x * 2)
                poner(("mata", v), x + viento, y, 0, h, h, 5.0)
        for x, y, tipo, h in self.plantas:
            poner(tipo, x, y, 0, h if tipo == "hongo" else h / 2, h, 16)
        for x, y in self.monticulos:
            poner("monticulo", x, y, 0, .3, .21, 16)
        for b in self.bellotas:
            poner("bellota", b["x"], b["y"], b["z"], .12, .137, 18)
        for m in self.mariposas:
            q = self.t * .5 + m["f"]
            poner(("mari", m["c"], int(self.t * 11 + m["f"] * 5) % 2),
                  m["x"] + 1.6 * math.sin(q), m["y"] + 1.6 * math.cos(q * 1.3),
                  .45 + .25 * math.sin(q * 3.1), .11, .11, 14)
        for h in self.hojas:
            poner("hoja", h[0], h[1], h[2], .1, .1, 13)
        for h in self.humanos:
            # De perfil: se espeja según hacia dónde camine en pantalla
            lado = "humano" if -s * h["d"] > 0 else "humanoI"
            poner((lado, int(h["f"] / (math.pi / 6)) % 12), h["x"], h.get("y", 8), 0, .78, 1.75)
        q = self.t * .22
        poner(("halcon", int(self.t * 5) % 8 if math.sin(self.t * .7) > .3 else 0),
              self.x + 11 * math.cos(q), self.y + 11 * math.sin(q), 10.5, 2.4, 1.2)

        cola.sort(key=lambda o: -o[0])
        for o in cola:
            if o[1] is None:
                self.tronco(o[2], o[3], o[4], cz, hor)
            else:
                self.sprite(o[1], o[2], o[3], o[4], o[5], o[0])
                if o[1] == "bellota" and self.vista_ardilla and o[0] < 10:
                    self.aroma(o[2], o[3] - o[5], f / o[0])
        if self.vista_ardilla:
            self.cuerpo()
        if self.focal < (FOCAL_ARDILLA + FOCAL_HUMANA) / 2:
            self.colores_de_ardilla()
        return self.lienzo

    def aroma(self, x, y, e):
        """El olfato de la ardilla: motas que suben desde cada bellota."""
        for i in range(5):
            t = (self.t * .45 + i / 5) % 1
            px = x + math.sin(t * 7 + i + self.t) * .05 * e
            r = max(1, int(.016 * e * (1 - t)))
            if -9 < px < AN + 9:
                pygame.draw.circle(self.lienzo, (255, 240, 150), (px, y - t * .4 * e), min(r, 7))

    def colores_de_ardilla(self):
        """Visión dicromática: sin cono rojo, rojo y verde dan el mismo tono.
        Pesos de Viénot et al. (1999) para protanopia, en luz lineal."""
        px = pygame.surfarray.pixels3d(self.lienzo)
        y = (self.a_lineal[px[..., 0]] * 460 + self.a_lineal[px[..., 1]] * 3636) >> 12
        y = self.a_srgb[y]
        px[..., 0] = y
        px[..., 1] = y

    def cuerpo(self):
        """Lo que la ardilla ve de sí misma: hocico, bigotes y patitas."""
        s = self.lienzo
        pelo, oscuro, claro = (172, 116, 72), (126, 82, 52), (216, 176, 136)
        cerca = self.comer_t > 0
        for lado in (-1, 1):
            if cerca:
                x, y = CX + lado * 34, 322 + 3 * math.sin(self.t * 38)
            else:
                g = math.sin(self.paso_fase + (0 if lado > 0 else 1.1))
                x, y = CX + lado * 104, 366 - 32 * g * self.andar
                if self.estado == "aire":
                    x, y = CX + lado * 122, 322
            pygame.draw.line(s, oscuro, (x + lado * 34, AL + 40), (x + 2, y + 4), 31)
            pygame.draw.line(s, pelo, (x + lado * 34, AL + 40), (x, y), 24)
            pygame.draw.ellipse(s, pelo, (x - 16, y - 13, 32, 24))
            for d in range(4):
                px = x - 12 + d * 8
                pygame.draw.line(s, claro, (px, y - 5), (px - lado * 2, y - 17), 6)
                pygame.draw.line(s, (48, 46, 36), (px - lado * 2, y - 17),
                                 (px - lado * 4, y - 24), 2)
        if cerca:
            b = pygame.transform.smoothscale(self.dib["bellota"], (54, 62))
            s.blit(b, (CX - 27, 284 + 3 * math.sin(self.t * 38)))
        olfateo = 1.5 * math.sin(self.t * 17) * (math.sin(self.t * 1.7) > .2)
        for lado in (-1, 1):
            for i in range(4):
                p = [(CX + lado * (16 + 130 * q),
                      350 + i * 4 + olfateo - q * (46 - i * 17) + 26 * q * q) for q in
                     (0, .25, .5, .75, 1)]
                pygame.draw.aalines(s, (238, 236, 214), False, p)
        ancho = 78 + 9 * self.cachetes       # los cachetes se inflan
        pygame.draw.ellipse(s, oscuro, (CX - ancho / 2 - 2, 341 + olfateo, ancho + 4, 60))
        pygame.draw.ellipse(s, pelo, (CX - ancho / 2, 344 + olfateo, ancho, 60))
        pygame.draw.ellipse(s, (58, 54, 50), (CX - 11, 338 + olfateo, 22, 13))
        pygame.draw.ellipse(s, (118, 112, 104), (CX - 6, 340 + olfateo, 8, 4))

    def piloto(self):
        """Paseo automático mientras nadie toca el teclado."""
        k = set()
        if self.estado == "tronco":
            if self.z < 3.6:
                k.add("adelante")
            elif self.yaw_meta is None:
                k.add("saltar")
            return k
        if self.estado == "aire":
            return k
        if self.cachetes >= CACHETES:
            return {"enterrar"}
        b = min((b for b in self.bellotas if b["z"] == 0),
                key=lambda b: math.hypot(corta(b["x"] - self.x), corta(b["y"] - self.y)))
        falta = ang(math.atan2(corta(b["y"] - self.y), corta(b["x"] - self.x)) - self.yaw)
        if abs(falta) > .1:
            k.add("mirar_der" if falta > 0 else "mirar_izq")
        if abs(falta) < .8:
            k.add("adelante")
        return k


# ───────────────────────────── Ventana ─────────────────────────────

TECLAS = {
    pygame.K_w: "adelante", pygame.K_s: "atras", pygame.K_a: "izquierda", pygame.K_d: "derecha",
    pygame.K_LEFT: "mirar_izq", pygame.K_RIGHT: "mirar_der",
    pygame.K_UP: "mirar_arr", pygame.K_DOWN: "mirar_aba",
    pygame.K_LSHIFT: "correr", pygame.K_RSHIFT: "correr",
}
AYUDA = ["W A S D   moverte, trepar", "Flechas   mirar", "Espacio   saltar",
         "Shift   correr", "E   enterrar bellotas", "V   ojos de ardilla / humanos",
         "F   pantalla completa", "H   mostrar u ocultar esto", "Esc   salir"]


def crear_sonidos():
    try:
        pygame.mixer.init(22050, -16, 1, 512)
        canales = pygame.mixer.get_init()[2]
        g = np.random.default_rng(1)

        def hacer(dur, fn, vol):
            t = np.arange(int(22050 * dur)) / 22050
            o = (np.clip(fn(t) * vol, -1, 1) * 32000).astype(np.int16)
            if canales > 1:
                o = np.repeat(o[:, None], canales, axis=1).copy(order="C")
            return pygame.mixer.Sound(o)

        return {
            "crunch": hacer(.4, lambda t: g.uniform(-1, 1, t.size) * np.exp(-(t % .1) * 60), .35),
            "salto": hacer(.14, lambda t: np.sin(2 * np.pi * (500 + 3500 * t) * t)
                           * np.exp(-t * 18), .18),
            "agarre": hacer(.16, lambda t: g.uniform(-1, 1, t.size) * np.exp(-t * 32), .2),
            "pisada": hacer(.3, lambda t: np.sin(2 * np.pi * 52 * t) * np.exp(-t * 13), .7),
        }
    except (pygame.error, ValueError):
        return {}                # sin placa de sonido se juega igual


def texto(sup, fuente, t, x, y, color=(255, 255, 255), centro=False):
    im = fuente.render(t, True, color)
    if centro:
        x -= im.get_width() / 2
    sup.blit(fuente.render(t, True, (20, 26, 20)), (x + 2, y + 2))
    sup.blit(im, (x, y))


def interfaz(sup, j, fuentes, ayuda, intro):
    w, h = sup.get_size()
    chica, media, grande = fuentes
    texto(sup, media, f"Cachetes {j.cachetes}/{CACHETES}   Enterradas {j.enterradas}", 20, 14)
    modo = "Ojos de ardilla" if j.vista_ardilla else "Ojos humanos"
    texto(sup, media, modo, w - 20 - media.size(modo)[0], 14)
    if j.z > .5:
        texto(sup, chica, f"Altura {j.z:.1f} m", 20, 48)
    if intro:
        texto(sup, grande, "OJOS DE ARDILLA", w / 2, h * .17, (255, 240, 170), True)
        texto(sup, media, "Apretá cualquier tecla para tomar el control", w / 2, h * .29,
              centro=True)
    elif j.msj_t > 0:
        texto(sup, media, j.mensaje, w / 2, h * .2, (255, 240, 170), True)
    if ayuda:
        for i, l in enumerate(AYUDA):
            texto(sup, chica, l, 20, h - 26 * (len(AYUDA) - i) - 12)


def crear_fuentes():
    return [pygame.font.Font(None, t) for t in (25, 32, 78)]


def main():
    pygame.init()
    pygame.display.set_caption("Ojos de ardilla")
    pantalla = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
    fuentes = crear_fuentes()
    texto(pantalla, fuentes[1], "Creciendo el bosque...", 640, 340, centro=True)
    pygame.display.flip()
    j = Juego()
    sonidos = crear_sonidos()
    reloj = pygame.time.Clock()
    intro, ayuda, completa = True, True, False
    while True:
        dt = min(.05, reloj.tick(60) / 1000)
        una_vez = set()
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return
            if e.type != pygame.KEYDOWN:
                continue
            if e.key == pygame.K_ESCAPE:
                pygame.quit()
                return
            if e.key == pygame.K_f:
                completa = not completa
                pantalla = (pygame.display.set_mode((0, 0), pygame.FULLSCREEN) if completa else
                            pygame.display.set_mode((1280, 720), pygame.RESIZABLE))
                continue
            if intro:
                intro = False
                j.pitch = .02
            elif e.key == pygame.K_v:
                j.vista_ardilla = not j.vista_ardilla
            elif e.key == pygame.K_h:
                ayuda = not ayuda
            elif e.key == pygame.K_SPACE:
                una_vez.add("saltar")
            elif e.key == pygame.K_e:
                una_vez.add("enterrar")
        if intro:
            acciones = j.piloto()
        else:
            t = pygame.key.get_pressed()
            acciones = {a for tecla, a in TECLAS.items() if t[tecla]} | una_vez
        j.paso(dt, acciones)
        for n in j.sonidos:
            if n in sonidos:
                sonidos[n].play()
        j.sonidos.clear()
        pantalla = pygame.display.get_surface()
        # Mantener la proporción 16:9 en cualquier ventana
        w, h = pantalla.get_size()
        e = min(w / AN, h / AL)
        nw, nh = max(1, int(AN * e)), max(1, int(AL * e))
        pantalla.fill((0, 0, 0))
        vista = pantalla.subsurface(((w - nw) // 2, (h - nh) // 2, nw, nh))
        pygame.transform.smoothscale(j.dibujar(), (nw, nh), vista)
        interfaz(vista, j, fuentes, ayuda, intro)
        pygame.display.flip()


if __name__ == "__main__":
    sys.exit(main())
