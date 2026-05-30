"""
Escena Cyberpunk Animada - 3 personajes conversando (VOZ POR IA)
================================================================
Voces neuronales realistas (una distinta por personaje) usando edge-tts,
el servicio de texto-a-voz de Microsoft Edge: es gratis y no necesita clave.

Instalacion:
    pip install pygame edge-tts
    # Respaldo opcional (voz offline si no hay internet):
    pip install pyttsx3

Ejecutar:
    python escena_cyberpunk.py

Reproduccion:
    AVANCE MANUAL: cada personaje dice su frase en voz alta, y la escena
    NO continua sola. Solo pasa al siguiente turno cuando presionas la
    tecla designada (ESPACIO o ENTER), y unicamente despues de que el
    personaje actual termino de hablar.

Controles:
    ESPACIO / ENTER / click  -> continuar al siguiente turno
                                (solo cuando el actual termino de hablar)
    V                        -> activar/desactivar modo video (avance solo)
    R                        -> reiniciar la conversacion
    ESC                      -> salir

Al pasar la ultima linea aparece un panel central de FIN.

Cadena de voz (se usa la primera disponible):
    1) edge-tts  -> voces neuronales por IA (recomendado, requiere internet)
    2) pyttsx3   -> voz offline del sistema
    3) sin voz   -> solo animacion
"""

from __future__ import annotations

import asyncio
import math
import os
import queue
import sys
import tempfile
import threading
from dataclasses import dataclass, field

import pygame

# ----------------------------------------------------------------------
# Deteccion de motores de voz disponibles
# ----------------------------------------------------------------------
try:
    import edge_tts  # voz neuronal por IA (online)

    EDGE_DISPONIBLE = True
except ImportError:
    EDGE_DISPONIBLE = False

try:
    import pyttsx3  # voz offline del sistema (respaldo)

    PYTTSX3_DISPONIBLE = True
except ImportError:
    PYTTSX3_DISPONIBLE = False

VOZ_DISPONIBLE = EDGE_DISPONIBLE or PYTTSX3_DISPONIBLE

if not EDGE_DISPONIBLE:
    print("Aviso: instala edge-tts para voces por IA -> pip install edge-tts")
if not VOZ_DISPONIBLE:
    print("Aviso: sin motor de voz. Instala edge-tts o pyttsx3 para escuchar el dialogo.")


# ----------------------------------------------------------------------
# Configuracion general
# ----------------------------------------------------------------------
ANCHO, ALTO = 960, 600
FPS = 60

# Paleta (estilo cartoon cyberpunk)
CIELO_TOP = (18, 12, 40)
CIELO_BOT = (60, 20, 70)
SUELO = (20, 16, 34)
NEON_CYAN = (0, 230, 240)
NEON_ROSA = (255, 70, 170)
NEON_NARANJA = (255, 150, 40)
BLANCO = (240, 240, 250)
GRIS = (120, 120, 140)
NEGRO = (10, 10, 18)


# ----------------------------------------------------------------------
# Perfil de voz por IA: cada personaje suena distinto
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class PerfilVoz:
    """Configuracion de voz neuronal (edge-tts) para un personaje."""

    edge_voice: str            # nombre de la voz neuronal de Microsoft
    rate: str = "+0%"          # velocidad: ej. "+10%", "-5%"
    pitch: str = "+0Hz"        # tono: ej. "+20Hz", "-30Hz"
    volume: str = "+0%"        # volumen


# ----------------------------------------------------------------------
# Motor de voz en hilo aparte (para no congelar la animacion)
#   - Sintetiza con edge-tts y reproduce con pygame.mixer
#   - Si edge-tts falla (sin internet), cae a pyttsx3
# ----------------------------------------------------------------------
class MotorVoz:
    """Reproduce frases en voz alta sin bloquear el bucle de animacion."""

    def __init__(self) -> None:
        self.cola: "queue.Queue[tuple[str, PerfilVoz] | None]" = queue.Queue()
        self.activo = VOZ_DISPONIBLE
        self.hablando = False
        self._usar_edge = EDGE_DISPONIBLE
        self._tmp_dir = tempfile.mkdtemp(prefix="voz_cyberpunk_")
        self._engine_offline = None

        if self.activo:
            pygame.mixer.init()
            self.hilo = threading.Thread(target=self._bucle, daemon=True)
            self.hilo.start()

    # -- sintesis con edge-tts (voz por IA) -----------------------------
    async def _sintetizar_edge(self, texto: str, perfil: PerfilVoz, ruta: str) -> None:
        comunicador = edge_tts.Communicate(
            texto,
            voice=perfil.edge_voice,
            rate=perfil.rate,
            pitch=perfil.pitch,
            volume=perfil.volume,
        )
        await comunicador.save(ruta)

    def _reproducir_edge(self, texto: str, perfil: PerfilVoz) -> bool:
        """Devuelve True si logro generar y reproducir el audio por IA."""
        ruta = os.path.join(self._tmp_dir, "frase.mp3")
        try:
            asyncio.run(self._sintetizar_edge(texto, perfil, ruta))
        except Exception as exc:  # sin internet u otro fallo -> respaldo
            print(f"[voz] edge-tts fallo, uso respaldo offline: {exc}")
            self._usar_edge = False
            return False

        pygame.mixer.music.load(ruta)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(50)
        pygame.mixer.music.unload()
        return True

    # -- sintesis offline con pyttsx3 (respaldo) ------------------------
    def _reproducir_offline(self, texto: str, perfil: PerfilVoz) -> None:
        if not PYTTSX3_DISPONIBLE:
            return
        if self._engine_offline is None:
            self._engine_offline = pyttsx3.init()
            self._engine_offline.setProperty("rate", 165)
            self._engine_offline.setProperty("volume", 1.0)
            for v in self._engine_offline.getProperty("voices"):
                datos = (v.id + " " + getattr(v, "name", "")).lower()
                if any(k in datos for k in ("spanish", "espan", "helena", "sabina")):
                    self._engine_offline.setProperty("voice", v.id)
                    break
        self._engine_offline.say(texto)
        self._engine_offline.runAndWait()

    def _bucle(self) -> None:
        while True:
            item = self.cola.get()
            if item is None:
                break
            texto, perfil = item
            self.hablando = True
            try:
                if self._usar_edge and self._reproducir_edge(texto, perfil):
                    pass
                else:
                    self._reproducir_offline(texto, perfil)
            finally:
                self.hablando = False

    def decir(self, texto: str, perfil: PerfilVoz) -> None:
        if not self.activo:
            return
        # detiene cualquier audio en curso y limpia frases pendientes
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass
        try:
            while True:
                self.cola.get_nowait()
        except queue.Empty:
            pass
        self.cola.put((texto, perfil))

    def apagar(self) -> None:
        self.cola.put(None)


# ----------------------------------------------------------------------
# Personajes
# ----------------------------------------------------------------------
@dataclass
class Personaje:
    nombre: str
    x: int                      # centro horizontal
    color: tuple[int, int, int]   # color principal
    color2: tuple[int, int, int]  # acento
    voz: PerfilVoz
    base_y: int = 430           # linea de pies aprox.
    hablando: bool = False

    def dibujar(self, surf: pygame.Surface, t: float) -> None:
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
        pygame.draw.rect(surf, self.color2, cuerpo, width=3, border_radius=16)
        pygame.draw.line(surf, self.color2, (cx, y - 4), (cx, y + 64), 3)

        # cabeza
        pygame.draw.circle(surf, (235, 215, 200), (cx, y - 40), 26)
        pygame.draw.circle(surf, self.color2, (cx, y - 50), 26)
        pygame.draw.rect(surf, (235, 215, 200), (cx - 26, y - 44, 52, 28), border_radius=12)

        # ojos (visor neon)
        ojo_y = y - 38
        pygame.draw.line(surf, self.color2, (cx - 16, ojo_y), (cx + 16, ojo_y), 5)
        pygame.draw.circle(surf, BLANCO, (cx - 9, ojo_y), 3)
        pygame.draw.circle(surf, BLANCO, (cx + 9, ojo_y), 3)

        # boca animada al hablar
        if self.hablando:
            abertura = 4 + abs(math.sin(t * 12)) * 7
            pygame.draw.ellipse(surf, NEGRO, (cx - 7, y - 26, 14, abertura))
        else:
            pygame.draw.line(surf, NEGRO, (cx - 7, y - 22), (cx + 7, y - 22), 3)

        # brazos
        pygame.draw.line(surf, self.color, (cx - 30, y + 6), (cx - 44, y + 36), 9)
        pygame.draw.line(surf, self.color, (cx + 30, y + 6), (cx + 44, y + 36), 9)

        # nombre
        fuente = pygame.font.SysFont("arial", 18, bold=True)
        etiqueta = fuente.render(self.nombre, True, self.color2)
        surf.blit(etiqueta, (cx - etiqueta.get_width() // 2, self.base_y + 84))


# ----------------------------------------------------------------------
# Burbuja de dialogo
# ----------------------------------------------------------------------
def dibujar_burbuja(
    surf: pygame.Surface,
    texto: str,
    personaje: Personaje,
    color: tuple[int, int, int],
    escala: float,
) -> None:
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

    surf_bub = pygame.Surface((w, h + 14), pygame.SRCALPHA)
    rect = pygame.Rect(0, 0, w, h)
    pygame.draw.rect(surf_bub, (245, 245, 255, 240), rect, border_radius=16)
    pygame.draw.rect(surf_bub, color, rect, width=3, border_radius=16)
    pygame.draw.polygon(
        surf_bub,
        (245, 245, 255, 240),
        [(w // 2 - 12, h - 2), (w // 2 + 12, h - 2), (w // 2, h + 12)],
    )

    for i, l in enumerate(lineas):
        render = fuente.render(l, True, NEGRO)
        surf_bub.blit(render, (16, 12 + i * alto_linea))

    bx = personaje.x - w // 2
    by = personaje.base_y - 150 - h
    if escala < 1:
        nw = max(1, int(w * escala))
        nh = max(1, int((h + 14) * escala))
        surf_bub = pygame.transform.smoothscale(surf_bub, (nw, nh))
        bx = personaje.x - nw // 2
        by = personaje.base_y - 150 - nh

    surf.blit(surf_bub, (bx, by))


# ----------------------------------------------------------------------
# Fondo: ciudad cyberpunk dibujada con rectangulos
# ----------------------------------------------------------------------
def dibujar_fondo(surf: pygame.Surface, t: float) -> None:
    for y in range(ALTO):
        f = y / ALTO
        c = (
            int(CIELO_TOP[0] + (CIELO_BOT[0] - CIELO_TOP[0]) * f),
            int(CIELO_TOP[1] + (CIELO_BOT[1] - CIELO_TOP[1]) * f),
            int(CIELO_TOP[2] + (CIELO_BOT[2] - CIELO_TOP[2]) * f),
        )
        pygame.draw.line(surf, c, (0, y), (ANCHO, y))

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
        for wy in range(top + 14, 470, 26):
            for wx in range(ex + 10, ex + ancho_ed - 8, 22):
                parpadeo = (math.sin(t * 3 + wx * 0.3 + wy * 0.2) + 1) / 2
                if parpadeo > 0.55:
                    pygame.draw.rect(surf, neon, (wx, wy, 8, 10))

    pygame.draw.rect(surf, SUELO, (0, 470, ANCHO, ALTO - 470))
    for i, neon in enumerate([NEON_CYAN, NEON_ROSA, NEON_NARANJA]):
        rx = 160 + i * 300 + math.sin(t + i) * 6
        refl = pygame.Surface((120, 90), pygame.SRCALPHA)
        for k in range(90):
            a = max(0, 70 - k)
            pygame.draw.line(refl, (*neon, a), (0, k), (120, k))
        surf.blit(refl, (rx, 480))


# ----------------------------------------------------------------------
# Linea de dialogo
# ----------------------------------------------------------------------
@dataclass
class Linea:
    personaje: Personaje
    texto: str
    color: tuple[int, int, int]


# ----------------------------------------------------------------------
# Panel central de fin
# ----------------------------------------------------------------------
def dibujar_panel_fin(surf: pygame.Surface, t: float) -> None:
    """Oscurece la escena y muestra un cartel central de fin."""
    # capa oscura semitransparente sobre toda la pantalla
    velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    velo.fill((6, 4, 16, 200))
    surf.blit(velo, (0, 0))

    # tarjeta central con borde neon parpadeante
    pw, ph = 520, 240
    px = ANCHO // 2 - pw // 2
    py = ALTO // 2 - ph // 2
    pulso = (math.sin(t * 4) + 1) / 2
    borde = (
        int(NEON_CYAN[0] * (0.5 + 0.5 * pulso)),
        int(NEON_CYAN[1] * (0.5 + 0.5 * pulso)),
        int(NEON_CYAN[2] * (0.5 + 0.5 * pulso)),
    )
    panel = pygame.Rect(px, py, pw, ph)
    pygame.draw.rect(surf, (16, 14, 34), panel, border_radius=22)
    pygame.draw.rect(surf, borde, panel, width=4, border_radius=22)

    # titulo
    f_titulo = pygame.font.SysFont("arial", 52, bold=True)
    titulo = f_titulo.render("FIN", True, NEON_ROSA)
    surf.blit(titulo, (ANCHO // 2 - titulo.get_width() // 2, py + 36))

    # mensaje
    f_msg = pygame.font.SysFont("arial", 22)
    msg = f_msg.render("La conversacion ha terminado", True, BLANCO)
    surf.blit(msg, (ANCHO // 2 - msg.get_width() // 2, py + 116))

    # instruccion
    f_sub = pygame.font.SysFont("arial", 17)
    sub = f_sub.render("R: reiniciar          ESC: salir", True, NEON_CYAN)
    surf.blit(sub, (ANCHO // 2 - sub.get_width() // 2, py + 170))


# ----------------------------------------------------------------------
# Programa principal
# ----------------------------------------------------------------------
def main() -> None:
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption("Escena Cyberpunk - 3 personajes (voz por IA)")
    reloj = pygame.time.Clock()

    voz = MotorVoz()

    # Voces neuronales en espanol, una distinta por personaje.
    # Mira la lista completa con:  edge-tts --list-voices | grep es-
    nyx = Personaje(
        "NYX", 220, NEON_CYAN, (0, 180, 200),
        voz=PerfilVoz(edge_voice="es-MX-DaliaNeural", pitch="+25Hz", rate="+5%"),
    )
    orbit = Personaje(
        "ORBIT", 480, (230, 230, 240), NEON_NARANJA,
        voz=PerfilVoz(edge_voice="es-ES-AlvaroNeural", pitch="+0Hz", rate="+0%"),
    )
    rook = Personaje(
        "ROOK", 740, NEON_ROSA, (200, 40, 130),
        voz=PerfilVoz(edge_voice="es-MX-JorgeNeural", pitch="-30Hz", rate="-5%"),
    )
    personajes = [nyx, orbit, rook]

    guion = [
        Linea(nyx, "Detecte una senal extrana saliendo de la torre central.", NEON_CYAN),
        Linea(orbit, "Confirmado. Mis sensores marcan actividad cifrada nivel nueve.", NEON_NARANJA),
        Linea(rook, "Nivel nueve. Eso solo lo usa la corporacion. Algo traman.", NEON_ROSA),
        Linea(nyx, "Puedo entrar al sistema, pero necesito que me cubran.", NEON_CYAN),
        Linea(orbit, "Yo bloqueo las camaras del sector. Tienen sesenta segundos.", NEON_NARANJA),
        Linea(rook, "Entonces dejemos de hablar. La noche es nuestra.", NEON_ROSA),
    ]

    idx = 0
    terminado = False    # True cuando ya paso la ultima linea
    modo_video = False    # False: avance MANUAL, solo pasa al presionar la tecla
    voz_detectada = False  # True cuando se confirmo que la voz empezo a sonar
    fin_voz_t = 0         # momento en que la voz termino (para la pausa entre frases)
    t0 = pygame.time.get_ticks()
    burbuja_t = pygame.time.get_ticks()

    def reproducir_actual() -> None:
        nonlocal burbuja_t, voz_detectada, fin_voz_t
        burbuja_t = pygame.time.get_ticks()
        voz_detectada = False
        fin_voz_t = 0
        linea = guion[idx]
        voz.decir(linea.texto, linea.personaje.voz)

    def avanzar() -> None:
        """Pasa al siguiente turno SOLO si el actual ya termino de hablar.

        Al llegar al final muestra el panel central de fin.
        """
        nonlocal idx, terminado
        if terminado:
            return
        if voz.hablando:  # espera a que termine la voz actual
            return
        if idx >= len(guion) - 1:
            terminado = True
            return
        idx += 1
        reproducir_actual()

    def reiniciar() -> None:
        nonlocal idx, terminado
        idx = 0
        terminado = False
        reproducir_actual()

    reproducir_actual()

    while True:
        reloj.tick(FPS)
        t = (pygame.time.get_ticks() - t0) / 1000.0

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                voz.apagar()
                pygame.quit()
                sys.exit()
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    voz.apagar()
                    pygame.quit()
                    sys.exit()
                # tecla designada para continuar: ESPACIO o ENTER
                if e.key in (pygame.K_SPACE, pygame.K_RETURN):
                    avanzar()
                if e.key == pygame.K_r:
                    reiniciar()
                # V: pausar / reanudar el modo video (reproduccion automatica)
                if e.key == pygame.K_v:
                    modo_video = not modo_video
            if e.type == pygame.MOUSEBUTTONDOWN:
                avanzar()

        # ---- modo video: dice cada frase y avanza solo al terminar ----
        if voz.hablando:
            voz_detectada = True
        elif voz_detectada and fin_voz_t == 0:
            fin_voz_t = pygame.time.get_ticks()  # marca el fin de la voz

        if modo_video and not terminado:
            # avanza cuando la voz termino y paso una breve pausa (~0.7 s)
            voz_lista = (not voz.hablando) and (voz_detectada or not VOZ_DISPONIBLE)
            tiempo_ok = (
                fin_voz_t != 0 and pygame.time.get_ticks() - fin_voz_t > 700
            ) or not VOZ_DISPONIBLE
            if voz_lista and tiempo_ok:
                avanzar()

        linea = guion[idx]
        # la boca se mueve mientras el motor de voz esta hablando
        for p in personajes:
            p.hablando = (
                (not terminado)
                and (p is linea.personaje)
                and (voz.hablando or not VOZ_DISPONIBLE)
            )

        dibujar_fondo(pantalla, t)
        for p in personajes:
            p.dibujar(pantalla, t)

        if not terminado:
            escala = min(1.0, (pygame.time.get_ticks() - burbuja_t) / 250.0)
            dibujar_burbuja(pantalla, linea.texto, linea.personaje, linea.color, escala)

        f = pygame.font.SysFont("arial", 15)
        # el texto de ayuda cambia segun el estado del turno
        estado_video = "ON" if modo_video else "OFF"
        if terminado:
            ayuda_txt = "R: reiniciar   ESC: salir"
        elif voz.hablando:
            ayuda_txt = f"hablando...   V: modo video [{estado_video}]   ESC: salir"
        else:
            ayuda_txt = (
                f"ESPACIO/ENTER/click: siguiente   V: modo video [{estado_video}]"
                "   R: reiniciar   ESC: salir"
            )
        ayuda = f.render(ayuda_txt, True, GRIS)
        pantalla.blit(ayuda, (ANCHO // 2 - ayuda.get_width() // 2, ALTO - 26))

        if EDGE_DISPONIBLE:
            etiqueta_voz = f.render("voz por IA: edge-tts", True, NEON_CYAN)
        elif PYTTSX3_DISPONIBLE:
            etiqueta_voz = f.render("voz offline: pyttsx3 (instala edge-tts para IA)", True, NEON_NARANJA)
        else:
            etiqueta_voz = f.render("sin voz: instala edge-tts", True, NEON_ROSA)
        pantalla.blit(etiqueta_voz, (12, 12))

        # panel central de fin cuando termina la conversacion
        if terminado:
            dibujar_panel_fin(pantalla, t)

        pygame.display.flip()


if __name__ == "__main__":
    main()
