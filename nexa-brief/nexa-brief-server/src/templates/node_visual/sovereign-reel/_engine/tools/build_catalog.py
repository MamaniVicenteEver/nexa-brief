#!/usr/bin/env python3
# Sovereign · genera catalog.json (capas, transiciones, acabados y escena). Fuente única para el Showcase y la IA.
# Uso: python3 tools/build_catalog.py   (después: tools/build_showcase.py)
import json
from pathlib import Path
E = str(Path(__file__).resolve().parents[1])
COMMON = {
  "id": "texto — nombre de la capa (lo usan quad.parent y la depuración)",
  "t0": "s locales — aparece desde (por defecto todo el plano)", "t1": "s locales — desaparece en",
  "fadeIn": "s — fundido de entrada desde t0", "fadeOut": "s — fundido de salida hasta t1", "opacity": "1 — opacidad base",
  "depth": "0 — paralaje: -1 fijo al fondo lejano, 0 escenario, >0 más cerca de cámara",
  "fixed": "false — ignora la cámara (capas de pantalla: telones, cortinas)",
  "anim": "[] — claves {t, x, y, s, r, o, ease, + bright, bias, reveal} en s locales; se interpolan",
  "pivot": "[x, y] — centro para s y r de anim (por defecto x, y de la capa)",
  "sway": "{x, y, r, freq} — balanceo orgánico determinista", "blend": "normal | add | screen | multiply",
  "seed": "0 — semilla de ruido", "enabled": "true — false la apaga sin borrarla", "rotFollow": "1 — cuánto sigue al giro de cámara", "portrait": "{x, y, w, h, rot, enabled...} — valores de la capa que cambian solo en 9:16",
}
IMAGE_LOOK = {
  "bias": "0 — desenfoque (sesgo de mipmap, 0 nítido .. 4 muy borroso); animable con anim.bias",
  "sat": "1 — saturación", "contrast": "1", "bright": "0 — brillo sumado (-1..1); animable con anim.bright",
  "tint": "#ffffff — multiplicador de color (admite @paleta)", "crop": "[x0, y0, x1, y1] en 0..1",
  "ink": "{color, rough, dir, keep} — modo tinta: la figura se vuelve color plano y se revela por ruido (anim.reveal 0..1)",
  "mask": "{cx, cy, rx, ry, soft} — máscara ovalada (retratos)",
}
L = {}
L["image"] = {"category": "base", "label": "Imagen", "summary": "Lámina o figura recortada (PNG/WebP con alfa). Encaje cover/contain con overscan para paneos, o rectángulo explícito.",
  "params": {"asset": "clave en scene.assets", "fit": "cover | contain | rect", "overscan": "1 — margen extra para mover cámara",
             "x": "0", "y": "0", "w": "ancho (rect)", "h": "alto (rect)", "rot": "0 — grados", "flipX": "false — espejo horizontal",
             "anchor": "[0.5, 0.5] — punto de anclaje en la imagen", **IMAGE_LOOK}}
L["forge-workers"] = {'category': 'base',
 'label': 'Forja secuencial',
 'summary': 'Obreros articulados que golpean el yunque por turnos, con cámara en avance y chispas en el '
            'contacto.',
 'params': {'body': 'clave en scene.assets — recorte del obrero de perfil, con alfa, proporcionado para '
                    'el rig',
            'stations': 'lista de estaciones — {x, y, height, impactAt, tempo?, seed?, tint?, bright?}; '
                        'el impacto se mide desde el inicio del plano',
            'sparkCount': '22 — chispas por contacto'}}
L["solid"] = {"category": "base", "label": "Fondo liso", "summary": "Color o degradado vertical a pantalla completa.",
  "params": {"color": "#000", "top": "color arriba (degradado)", "bottom": "color abajo (degradado)"}}
L["quad"] = {"category": "base", "label": "Cuadrilátero", "summary": "Imagen deformada a 4 esquinas con perspectiva real (homografía): fotos dentro de marcos, cartel que se levanta de la mesa.",
  "params": {"asset": "medio", "texture": "textura con nombre (scene.textures)", "shot": "plano renderizado como textura",
             "corners": "[[x,y] TL, TR, BR, BL] en escenario", "cornerKeys": "[{t, c:[4 esquinas], ease}] — esquinas animadas",
             "parent": "id de una capa image; las esquinas se calculan con rel", "rel": "[[u,v] x4] dentro de la imagen padre (hueco del marco)",
             "shadow": "{opacity, offset:[x,y], soft, grow} — sombra proyectada", **IMAGE_LOOK}}
L["portal"] = {"category": "base", "label": "Portal", "summary": "Otro plano visto a través de un rectángulo: la vista de la ventana, una pantalla, un cartel vivo. Con fixed:true queda clavado a pantalla (lejos).",
  "params": {"shot": "id del plano fuente", "x": "0", "y": "0", "w": "16", "h": "w*9/16", "rot": "0", "size": "[1280, 720] — resolución interna",
             "zoom": "1 — zoom extra del plano fuente", "fill": "screen — cubre la vista con el plano fuente en la proporción de salida (usar con fixed)", "time": "global | local — reloj del plano fuente", "offset": "0 — s de desfase", **IMAGE_LOOK}}
L["text"] = {"category": "base", "label": "Texto", "summary": "Titular con la fuente del motor (Oswald 700, admite cirílico), trazo y sombra.",
  "params": {"text": "texto", "x": "0", "y": "0", "h": "1 — alto de letra en escenario", "rot": "0", "color": "#fff", "stroke": "#000", "strokeWidth": "0",
             "shadow": "color de sombra o null", "letterSpacing": "0", "anchor": "[0.5, 0.5]"}}
L["pillar"] = {"category": "base", "label": "Pilar", "summary": "Losa oscura en primer plano (columna de fábrica). También sirve de telón que barre la pantalla entre planos.",
  "params": {"x": "0", "y": "0", "w": "3", "h": "14", "rot": "0", "color": "#0b0a09", "edge": "#3a2a1c — luz del canto", "soft": "0.06"}}
L["flag"] = {"category": "fx", "label": "Bandera", "summary": "Tela con onda real (malla 56x28), sombreado de pliegues y mástil. La tela se pinta desde JSON (campo, franjas, emblemas o imagen).",
  "params": {"x": "punta del mástil", "y": "punta del mástil", "w": "6", "h": "w / proporción", "rot": "0", "flipX": "false",
             "cloth": "{field, ratio, stripes:[colores], stripesDir: horizontal | vertical, canton:{color, w, h, stars:{rows, cols, stagger, size, color, id}}, emblems:[{id, x, y, size, color}], image}",
             "pole": "{width, length, color} — length 0 sin mástil", "wind": "{amp .18, freq 1.3, speed .9, skew .8, droop .04, curl .6}",
             "phase": "0", "light": "1 — fuerza del sombreado", "gloss": "0.12 — brillo de la seda"}}
L["sunburst"] = {"category": "fx", "label": "Rayos de cartel", "summary": "Fondo de rayos alternos de cartel soviético/propaganda, con núcleo luminoso y giro lento.",
  "params": {"x": "0", "y": "0", "size": "40", "count": "36", "colorA": "@paper", "colorB": "@paperDark", "core": "#fff8e8", "coreAlpha": "0.8",
             "glow": "0.35", "spin": "0.004 — vueltas por s", "duty": "0.5 — ancho de rayo", "soft": "0.06", "grain": "0.25", "rotation": "0"}}
L["rays"] = {"category": "fx", "label": "Haces de luz", "summary": "Haces volumétricos aditivos (ventana, fábrica, bajo el agua).",
  "params": {"x": "0", "y": "-4.5", "w": "24", "h": "14", "rot": "0", "color": "#fff4dc", "intensity": "0.45", "count": "9", "speed": "0.25", "spread": "0.9", "sharp": "1.5"}}
L["smoke"] = {"category": "fx", "label": "Humo", "summary": "Columnas de humo de chimeneas o disparos (hasta 12 fuentes).",
  "params": {"sources": "[[x, y], ...]", "color": "#3b332c", "alpha": "0.7", "height": "3", "width": "0.35", "drift": "0.3 — viento lateral", "rise": "0.6", "density": "1.2", "scale": "1.4"}}
L["particles"] = {"category": "fx", "label": "Partículas", "summary": "Polvo en suspensión, brasas, burbujas o esquirlas. Calculadas por tiempo: deterministas.",
  "params": {"preset": "dust | embers | sparks | bubbles | debris", "count": "120", "size": "0.05", "alpha": "0.8", "color": "#ffd08a", "color2": "color de mezcla",
             "region": "[x, y, w, h]", "speed": "según preset", "drift": "0.06", "fall": "0.04", "wobble": "0.15",
             "at": "s — instante del estallido (debris)", "origin": "[x, y] (debris)", "angle": "-90 (debris)", "cone": "3.2 (debris)", "gravity": "6 (debris)", "life": "1.6 (debris)"}}
L["flash"] = {"category": "fx", "label": "Fogonazo", "summary": "Destello de disparo en estrella, aditivo, en una lista de instantes.",
  "params": {"x": "0", "y": "0", "at": "[s, ...]", "size": "2", "dur": "0.35", "rot": "0", "stretch": "1.4", "color": "#fff4dc"}}
L["star"] = {"category": "fx", "label": "Estrella biselada", "summary": "Estrella de cinco puntas con diez facetas de luz y sombra.",
  "params": {"x": "0", "y": "0", "size": "6", "rot": "0", "light": "@red", "dark": "@redDark", "stroke": "contorno opcional"}}
L["squadron"] = {"category": "fx", "label": "Escuadrilla", "summary": "Formaciones de aviones (en V, filas o lista) que cruzan el plano. Silueta procedural o sprite.",
  "params": {"asset": "sprite (opcional; sin él, silueta procedural)", "color": "#1a1512", "tint": "#ffffff", "bias": "0", "size": "0.5", "bob": "0.05", "dur": "6",
             "groups": "[{shape: v | rows | planes, count, cols, spacing, from:[x,y], to:[x,y], dur, size, rot, flipX, delay, planes:[[x,y]]}]"}}
L["mapboard"] = {"category": "map", "label": "Tablero de mapa", "summary": "Mapa de juego de estrategia sobre una mesa inclinada: territorios agrupados con relieve y cuadrícula, flechas que avanzan y fichas de pie que se rompen.",
  "params": {"bbox": "[[lon0, lat0], [lon1, lat1]]", "projection": "conic | mercator", "angle": "0 — giro del mapa (grados)",
             "sea": "#0c0d10", "land": "#3a3733", "landShadow": "#1b1a18", "border": "#0a0908", "borderWidth": "2", "extrude": "0.012",
             "groups": "[{id, countries:[nombres Natural Earth], color, side, highlight, grid:{color, alpha, size, width}}]",
             "arrows": "[{path:[[lon,lat]...], t0, t1, width .022, head 2.4, color @red, side, ease}]",
             "tokens": "[{asset, at:[lon,lat], height 2, anchorY .92, rise:{at, dur}, break:{at, dur, color}}]",
             "corners": "[4 esquinas del tablero]", "cornerKeys": "esquinas animadas", "bias": "0.3", "texW": "2048", "texH": "1024"}}
L["roundel"] = {"category": "nation", "label": "Escarapela / insignia", "summary": "Insignia redonda 100 % JSON: anillos concéntricos, estrella central y barras laterales opcionales (escarapelas de aviación, sellos, fichas). Con desgaste de pintura.",
  "params": {"x": "0", "y": "0", "size": "4 — alto en escenario (el ancho crece con las barras)", "rot": "0",
             "rings": "[{r, color}] de afuera hacia adentro (r 0..1)", "star": "{r .95, inner .382, points 5, rot -90, color}",
             "bars": "{w 1, h .42, color, outline, outlineWidth} — barras laterales", "outline": "{color, width} — aro exterior", "wear": "0 — desgaste 0..1", **IMAGE_LOOK}}
L["searchlight"] = {"category": "nation", "label": "Reflectores", "summary": "Haces de reflectores antiaéreos que barren el cielo nocturno (aditivos, con bruma). Celebración de victoria o defensa de una ciudad.",
  "params": {"beams": "[{x, y, angle (0 = vertical), sweep:{amp 12, freq .35, phase}, length 14, width 3.2}]", "color": "#fff6dc", "intensity": "0.55",
             "soft": "0.7 — borde del haz", "falloff": "0.9", "core": "0.6 — brillo del eje", "haze": "0.12 — bruma granulada"}}
L["particles"]["params"]["preset"] = "dust | embers | sparks | bubbles | debris | fireworks"
L["particles"]["params"]["bursts"] = "[{at, x, y, color, color2, count 140, speed 3.2, life 2.2, rise .7, from 4.8, size}] — fireworks: cohete que sube y estalla"
for v in L.values(): v["defaults"] = {}

TR = {
  "crossfade": {"label": "Fundido", "summary": "Mezcla A→B; con from/to null funde desde/hacia color.", "params": {"color": "#000000"}},
  "fade": {"label": "Fundido a color", "summary": "A→color→B con un respiro.", "params": {"color": "#000000", "hold": "0.1"}},
  "ink": {"label": "Mancha de tinta", "summary": "Una mancha de tinta (roja por defecto) invade A y revela B.", "params": {"ink": "@red", "inkAlpha": "1", "scale": "3.2", "edge": "0.045", "dir": "[0.8, 0.2]"}},
  "whip": {"label": "Barrido", "summary": "Paneo rápido con desenfoque de movimiento en un ángulo.", "params": {"angle": "0 — grados", "length": "0.35"}},
  "zoomflash": {"label": "Zoom con destello", "summary": "Zoom radial con destello blanco en el corte.", "params": {"length": "0.5", "flash": "1", "center": "[0.5, 0.5]"}},
  "startear": {"label": "Desgarro en estrella", "summary": "El papel de A se rasga en estrella y deja ver B.", "params": {"center": "[0.5, 0.5]", "points": "5", "rotation": "0.25", "rough": "0.18", "rim": "0.035", "paper": "@paper"}},
  "blinds": {"label": "Franjas de bandera", "summary": "Bandas alternas (rojo y blanco por defecto) tapan A banda por banda y se retiran sobre B.", "params": {"count": "13", "stagger": "0.6", "vertical": "false", "color1": "@red", "color2": "@paperLight"}},
  "iris": {"label": "Iris de noticiero", "summary": "Círculo que se cierra sobre A hasta el color y se abre sobre B (noticiero de época).", "params": {"center": "[0.5, 0.5]", "color": "#000000", "rim": "0.012", "rimColor": "@paper", "rimAlpha": "0.9"}},
  "cover": {"label": "Telón", "summary": "Capas que cruzan la pantalla (tela roja, pilar, olas); el corte ocurre en switch, tapado.", "params": {"switch": "0.5 — fracción del corte", "layers": "[capas con fixed:true y anim]"}},
  "cut": {"label": "Corte", "summary": "Corte seco en switch, con capas opcionales encima.", "params": {"switch": "0.5", "layers": "[]"}},
}
FINISH = {"look": "trailer | poster | poster-rwb | red-black | noir | sepia | clean (presets/looks.json)",
  "grade": "none | sepia | redblack | bw | poster", "saturation": "1", "redKeep": "1 — cuánto rojo se salva en redblack/bw/poster", "blueKeep": "0 — cuánto azul se salva en poster (1 en poster-rwb: banderas de tres colores)",
  "contrast": "1", "brightness": "0", "warmth": "0", "tint": "color", "tintAmount": "0", "paper": "@paper", "ink": "@ink",
  "vignette": "0.5", "vignetteSoft": "0.55", "grain": "0.08", "grainSize": "1.5", "flicker": "0.04", "dust": "0.5", "scratches": "0.15",
  "weave": "1.2 — vaivén de proyector (px)", "letterbox": "0 — relación de bandas (ej. 2.39)", "aberration": "0", "fade": "0"}
SCENE = {"engine": "sovereign", "duration": "s", "fps": "30", "palette": "soviet | usa | empire | mono | default (presets/palettes.json)", "paletteOverrides": "{clave: color}",
  "finish": "acabado global (ver finish)", "assets": "{clave: ruta relativa a assets/}", "textures": "{nombre: {type: poster | flag | star | text, ...}}",
  "shots": "[{id, label, t0, t1, layers, camera:{keys:[{t,x,y,zoom,rot,ease}], shake:[{at,amp,dur}], drift:{x,y,rot}}, portrait:{x,y,zoom}, finish, bg}]",
  "transitions": "[{type, t0, t1, from, to, ease, ...}]", "audio": "{out, music:{src, offset, gain_db, fade_in, fade_out}, sfx:[{id, at, gain_db}]}"}
cat = {"engine": "sovereign", "version": 1, "title": "Sovereign",
  "summary": "Motor WebGL2 de tráileres de estrategia histórica: láminas pintadas en capas con paralaje, cámara 2.5D, perspectiva real, banderas de tela, tablero de mapa, transiciones de cartel y acabado de película. Todo se describe en scene.json.",
  "stage": {"width": 16, "height": 9, "origin": "centro", "y": "hacia abajo", "units": "unidades de escenario (16 x 9 = pantalla 16:9 con zoom 1)"},
  "common": COMMON, "layers": L, "transitions": TR, "finish": FINISH, "scene": SCENE,
  "textures": {"poster": "{width, height, paper, age, frame:[x,y,w,h], layers:[{image, ax, ay}], emblems:[...], headline:{text, size, y, rot, color, letterSpacing}}",
               "flag": "{field, ratio, stripes, emblems, image}", "star": "{size, light, dark}", "text": "{text, color, stroke, ...}"},
  "emblems": "presets/emblems.json (hammer-sickle, star-outline) + 'star' procedural", "fonts": {"SovereignDisplay": "fonts/Oswald-700.ttf (OFL)"}}
json.dump(cat, open(E + '/catalog.json', 'w'), ensure_ascii=False, indent=1)
print(len(L), 'capas', len(TR), 'transiciones')
