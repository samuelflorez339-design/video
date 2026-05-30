"""
Escena Cyberpunk Animada - 3 personajes conversando
====================================================
Requisitos:
    pip install pygame
Ejecutar:
    python escena_cyberpunk.py

Controles:
    ESPACIO / click  -> avanzar el dialogo
    R                -> reiniciar la conversacion
    ESC              -> salir
"""

import math
import sys
import pygame

# ----------------------------------------------------------------------
# Configuracion general
# ----------------------------------------------------------------------
ANCHO, ALTO = 960, 600
FPS = 60

# Paleta (estilo cartoon cyberpunk)
CIELO_TOP    = (18, 12, 40)
CIELO_BOT    = (60, 20, 70)
SUELO        = (20, 16, 34)
NEON_CYAN    = (0, 230, 240)
NEON_ROSA    = (255, 70, 170)
NEON_NARANJA = (255, 150, 40)
BLANCO       = (240, 240, 250)
GRIS         = (120, 120, 140)
NEGRO        = (10, 10, 18)


# ----------------------------------------------------------------------
# Personajes
# ----------------------------------------------------------------------
class Personaje:
    def __init__(self, nombre, x, color, color2):
        self.nombre = nombre
        self.x = x            # centro horizontal
        self.base_y = 430     # linea de pies aprox.
        self.color = color    # color principal
        self.color2 = color2  # acento
        self.hablando = False

    def dibujar(self, surf, t):
        # rebote suave; si esta hablando rebota mas fuerte
        amp = 9 if self.hablando else 4
        vel = 7.0 if self.hablando else 2.8
        offset = math.sin(t * vel) * amp
        y = self.base_y + offset

        cx = self.x

        # sombra
        sombra = pygame.Surface((90, 24), pygame.SRCALPHA)
        pygame.draw.ellipse(sombra, (0, 0, 0, 90), sombra.get_rect())
        surf.blit(sombra, (cx - 45, self.base_y + 70))

        # cuerpo (abrigo / torso)
        cuerpo = pygame.Rect(cx - 32, y - 10, 64, 80)
        pygame.draw.rect(surf, self.color, cuerpo, border_radius=16)
        # detalle neon en el cuerpo
        pygame.draw.rect(surf, self.color2, cuerpo, width=3, border_radius=16)
        pygame.draw.line(surf, self.color2, (cx, y - 4), (cx, y + 64), 3)

        # cabeza
        pygame.draw.circle(surf, (235, 215, 200), (cx, y - 40), 26)
        # pelo / casco con color de acento
        pygame.draw.circle(surf, self.color2, (cx, y - 50), 26)
        pygame.draw.rect(surf, (235, 215, 200),
                         (cx - 26, y - 44, 52, 28), border_radius=12)

        # ojos (visor neon)
        ojo_y = y - 38
        pygame.draw.line(surf, self.color2, (cx - 16, ojo_y), (cx + 16, ojo_y), 5)
        pygame.draw.circle(surf, BLANCO, (cx - 9, ojo_y), 3)
        pygame.draw.circle(surf, BLANCO, (cx + 9, ojo_y), 3)

        # boca animada al hablar
        if self.hablando:
            abertura = 4 + abs(math.sin(t * 12)) * 7
            pygame.draw.ellipse(surf, NEGRO,
                                (cx - 7, y - 26, 14, abertura))
        else:
            pygame.draw.line(surf, NEGRO, (cx - 7, y - 22), (cx + 7, y - 22), 3)

        # brazos
        pygame.draw.line(surf, self.color, (cx - 30, y + 6), (cx - 44, y + 36), 9)
        pygame.draw.line(surf, self.color, (cx + 30, y + 6), (cx + 44, y + 36), 9)

        # nombre
        fuente = pygame.font.SysFont("arialroundedmtbold,arial", 18, bold=True)
        etiqueta = fuente.render(self.nombre, True, self.color2)
        surf.blit(etiqueta, (cx - etiqueta.get_width() // 2, self.base_y + 84))


# ----------------------------------------------------------------------
# Burbuja de dialogo
# ----------------------------------------------------------------------
def dibujar_burbuja(surf, texto, personaje, color, escala):
    fuente = pygame.font.SysFont("arial", 19)
    palabras = texto.split(" ")
    lineas, actual = [], ""
    max_ancho = 260
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if fuente.size(prueba)[0] > max_ancho:
            lineas.append(actual)
            actual = p
        else:
            actual = prueba
    if actual:
        lineas.append(actual)

    alto_linea = fuente.get_height()
    w = max(fuente.size(l)[0] for l in lineas) + 32
    h = alto_linea * len(lineas) + 24

    # posicion: encima del personaje
    bx = personaje.x - w // 2
    by = personaje.base_y - 150 - h

    # animacion de entrada (escala 0->1)
    surf_bub = pygame.Surface((w, h + 14), pygame.SRCALPHA)
    rect = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(surf_bub, (245, 245, 255, 240), rect, border_radius=16)
    pygame.draw.rect(surf_bub, color, rect, width=3, border_radius=16)
    # pico de la burbuja
    pygame.draw.polygon(surf_bub, (245, 245, 255, 240),
                        [(w // 2 - 12, h - 2), (w // 2 + 12, h - 2), (w // 2, h + 12)])

    for i, l in enumerate(lineas):
        render = fuente.render(l, True, NEGRO)
        surf_bub.blit(render, (16, 12 + i * alto_linea))

    if escala < 1:
        nw = max(1, int((w) * escala))
        nh = max(1, int((h + 14) * escala))
        surf_bub = pygame.transform.smoothscale(surf_bub, (nw, nh))
        bx = personaje.x - nw // 2
        by = personaje.base_y - 150 - nh

    surf.blit(surf_bub, (bx, by))


# ----------------------------------------------------------------------
# Fondo: ciudad cyberpunk dibujada con rectangulos
# ----------------------------------------------------------------------
def dibujar_fondo(surf, t):
    # degradado de cielo
    for y in range(ALTO):
        f = y / ALTO
        c = (
            int(CIELO_TOP[0] + (CIELO_BOT[0] - CIELO_TOP[0]) * f),
            int(CIELO_TOP[1] + (CIELO_BOT[1] - CIELO_TOP[1]) * f),
            int(CIELO_TOP[2] + (CIELO_BOT[2] - CIELO_TOP[2]) * f),
        )
        pygame.draw.line(surf, c, (0, y), (ANCHO, y))

    # edificios al fondo
    edificios = [
        (40, 200, 120, NEON_CYAN),
        (180, 120, 90, NEON_ROSA),
        (300, 260, 110, NEON_NARANJA),
        (430, 150, 80, NEON_CYAN),
        (540, 230, 130, NEON_ROSA),
        (700, 130, 100, NEON_NARANJA),
        (820, 210, 110, NEON_CYAN),
    ]
    for ex, alto_ed, ancho_ed, neon in edificios:
        top = 470 - alto_ed
        pygame.draw.rect(surf, (24, 20, 44), (ex, top, ancho_ed, alto_ed))
        # ventanas neon parpadeantes
        for wy in range(top + 14, 470, 26):
            for wx in range(ex + 10, ex + ancho_ed - 8, 22):
                parpadeo = (math.sin(t * 3 + wx * 0.3 + wy * 0.2) + 1) / 2
                if parpadeo > 0.55:
                    pygame.draw.rect(surf, neon, (wx, wy, 8, 10))

    # suelo mojado
    pygame.draw.rect(surf, SUELO, (0, 470, ANCHO, ALTO - 470))
    # reflejos neon en el suelo
    for i, neon in enumerate([NEON_CYAN, NEON_ROSA, NEON_NARANJA]):
        rx = 160 + i * 300 + math.sin(t + i) * 6
        refl = pygame.Surface((120, 90), pygame.SRCALPHA)
        for k in range(90):
            a = max(0, 70 - k)
            pygame.draw.line(refl, (*neon, a), (0, k), (120, k))
        surf.blit(refl, (rx, 480))


# ----------------------------------------------------------------------
# Programa principal
# ----------------------------------------------------------------------
def main():
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption("Escena Cyberpunk - 3 personajes")
    reloj = pygame.time.Clock()

    # personajes
    nyx   = Personaje("NYX",   220, NEON_CYAN,    (0, 180, 200))
    orbit = Personaje("ORBIT", 480, (230, 230, 240), NEON_NARANJA)
    rook  = Personaje("ROOK",  740, NEON_ROSA,    (200, 40, 130))
    personajes = [nyx, orbit, rook]

    # guion: (personaje, texto, color del borde)
    dialogo = [
        (nyx,   "Detecte una senal extrana saliendo de la torre central.", NEON_CYAN),
        (orbit, "Confirmado. Mis sensores marcan actividad cifrada nivel 9.", NEON_NARANJA),
        (rook,  "Nivel 9... eso solo lo usa la corporacion. Algo traman.", NEON_ROSA),
        (nyx,   "Puedo entrar al sistema, pero necesito que me cubran.", NEON_CYAN),
        (orbit, "Yo bloqueo las camaras del sector. Tienen 60 segundos.", NEON_NARANJA),
        (rook,  "Entonces dejemos de hablar. La noche es nuestra.", NEON_ROSA),
    ]

    idx = 0
    t0 = pygame.time.get_ticks()
    burbuja_t = pygame.time.get_ticks()

    while True:
        dt = reloj.tick(FPS)
        t = (pygame.time.get_ticks() - t0) / 1000.0

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()
                if e.key == pygame.K_SPACE:
                    idx = (idx + 1) % len(dialogo)
                    burbuja_t = pygame.time.get_ticks()
                if e.key == pygame.K_r:
                    idx = 0
                    burbuja_t = pygame.time.get_ticks()
            if e.type == pygame.MOUSEBUTTONDOWN:
                idx = (idx + 1) % len(dialogo)
                burbuja_t = pygame.time.get_ticks()

        hablante, texto, color = dialogo[idx]
        for p in personajes:
            p.hablando = (p is hablante)

        # render
        dibujar_fondo(pantalla, t)
        for p in personajes:
            p.dibujar(pantalla, t)

        # burbuja con animacion de entrada
        escala = min(1.0, (pygame.time.get_ticks() - burbuja_t) / 250.0)
        dibujar_burbuja(pantalla, texto, hablante, color, escala)

        # instrucciones
        f = pygame.font.SysFont("arial", 15)
        ayuda = f.render("ESPACIO / click: siguiente   R: reiniciar   ESC: salir",
                         True, GRIS)
        pantalla.blit(ayuda, (ANCHO // 2 - ayuda.get_width() // 2, ALTO - 26))

        pygame.display.flip()


if __name__ == "__main__":
    main()