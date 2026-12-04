# Sovereign · motor de tráileres de naciones e imperios

Motor WebGL2 para videos al estilo «tráiler de juego de estrategia histórica»: láminas pintadas en capas con
paralaje, cámara 2.5D, perspectiva real (homografías), banderas de tela, tablero de mapa con flechas y fichas,
transiciones de cartel (tinta, telón, desgarro en estrella, barridos) y acabado de película con gradación
rojo/negro, blanco/negro o papel. Todo el video es un `scene.json`: componentes, tiempos, cámara, color y sonido.

Nació replicando la referencia «HOI4 No Step Back trailer» (58,64 s, 24 planos). El demo `sovereign-reel`
es esa réplica con la Unión Soviética; `sovereign-usa` (Estados Unidos, 81 s, 23 planos) es la fórmula completa y
el molde por defecto. El mismo motor sirve para cualquier país, imperio o partido cambiando paleta, telas,
emblemas, láminas y música (ver `SKILL.md`; lo ya hecho está en `BIBLIOTECA.md`).

## Dónde vive cada cosa

| qué | dónde |
|---|---|
| motor (solo código y JSON) | `src/templates/sandbox/nodepolitics/_engine/` (servido en `/sandbox/nodepolitics/_engine/`) |
| proyecto de video | perfil: `sandbox/nodepolitics/<proyecto>/` (`index.html`, `assets/`, `work/`) |
| página del proyecto | `<canvas data-sovereign>` + `<audio>` + `../_engine/player.js` (copiar el `index.html` de `sovereign-reel`) |
| escena | `<proyecto>/assets/scene.json` (esquema: `schema/scene.schema.json`) |
| banda sonora | `<proyecto>/assets/song.mp3`, generada por `tools/mix.py` desde `scene.json → audio` |
| medios | `<proyecto>/assets/art/*.webp`, `assets/media/`, `assets/audio/` |

## Archivos del motor

```
player.js            arranque de la página, reloj (audio o pared), contrato de captura, mount() reutilizable
catalog.json         documentación de capas, transiciones, acabados y escena (lo leen el Showcase y la IA)
ENGINE.json          ficha del motor (entradas, contrato, herramientas)
schema/              scene.schema.json
core/                gl.js (WebGL2), mat.js (matrices y homografías), math.js (curvas, ruido), assets.js (texturas por canvas), renderer.js
layers/              basic.js (image, solid, quad, portal, text, pillar), fx.js (flag, sunburst, rays, smoke, particles, flash, star, squadron),
                     nation.js (roundel, searchlight), mapboard.js
fx/                  transitions.js (crossfade, fade, ink, whip, zoomflash, startear, blinds, iris + cover/cut), finish.js (gradación y película)
presets/             palettes.json, looks.json, emblems.json (trazos SVG de dominio público)
fonts/               Oswald-700.ttf (OFL, con cirílico) → familia SovereignDisplay
vendor/              d3-geo, topojson, world-atlas (Natural Earth): mapas offline y deterministas
showcase.html/.js    galería aislada; showcase/components.json + showcase/demos/*.json
tools/               prep_art.py (PNG → WebP, recortes, huecos), contact_sheet.py (revisión de láminas), beats.py (golpes de la música),
                     sfx.py (efectos sintetizados), mix.py (banda sonora),
                     build_catalog.py y build_showcase.py (regeneran catalog.json y el Showcase tras cambiar el motor)
kit/                 molde de escena (build_scene.molde.py) y plantillas de arte (ESTILO, COMUN, LOTES)
BIBLIOTECA.md        índice de capas, transiciones, acabados, sonidos, escenas listas y láminas reutilizables
```

## Modelo de escena

- **Escenario** 16 x 9 unidades, origen al centro, y hacia abajo. Zoom 1 = pantalla 16:9 justa.
  En 9:16 la cámara muestra una franja de 5,06 x 9; cada plano puede correrla con `portrait: {x, y, zoom}`.
- **Planos** (`shots`): `t0`–`t1` en segundos globales; dentro, todo va en segundos locales.
  Si dos planos se solapan, manda el último de la lista; el cambio lo dibuja la transición.
- **Capas**: se dibujan en orden. `depth` da paralaje (fondo -0,1 a -0,35; figuras 0,1 a 0,2; primer
  plano 0,3 a 0,7). `fixed: true` ignora la cámara. `anim` interpola `x, y, s, r, o` y además
  `bright`, `bias` (desenfoque) y `reveal` (tinta).
- **Cámara**: `keys` con `ease`, `shake` en instantes, `drift` orgánico. El zoom de cada capa es
  `1 + (zoom - 1) * (1 + depth)`.
- **Transiciones**: shaders entre dos planos (`crossfade`, `fade`, `ink`, `whip`, `zoomflash`, `startear`) o
  telones (`cover`/`cut` con capas propias que cruzan la pantalla y el corte escondido en `switch`).
- **Acabado** (`finish`): `look` de `presets/looks.json` + lo que pise la escena y cada plano. `grade: poster`
  convierte a papel y tinta (`paper`, `ink` de la paleta) conservando solo el rojo verdadero (`blueKeep` 1 conserva
  también el azul: look `poster-rwb`); `saturation` decide cuánto color original sobrevive. Entre planos el acabado
  se interpola.
- **Texturas con nombre** (`textures`): carteles, telas, estrellas y titulares generados desde JSON
  (el cartel «НИ ШАГУ НАЗАД!» del demo es `type: poster` con dos láminas, emblema y titular).
- **Colores**: `#rrggbb` o `@clave` de la paleta (`@red`, `@paper`, `@ink`, `@gold`...).

Parámetros y valores por defecto de cada componente: `catalog.json`. Ejemplos aislados: `showcase/demos/`.

## Componentes del demo (los de la referencia)

| componente | uso en la referencia |
|---|---|
| `image` + `depth` + cámara | todas las láminas en capas (fondo, figuras, primer plano) |
| `image` con `ink` | combate en ruinas: siluetas en tinta roja que se revelan |
| `image` con `mask` | retrato de archivo ovalado del líder |
| `quad` (`parent`/`rel`, `cornerKeys`, `shadow`) | foto dentro del marco y del medallón; cartel que se levanta de la mesa |
| `portal` (`fixed`) | la ciudad vista por la ventana: el plano anterior sigue vivo detrás del marco |
| `flag` | bandera con mástil sobre la ciudad, banderas lisas del retrato, telón de tela roja |
| `sunburst` + `star` | estrella roja con rayos de cartel; manos con martillo y libro |
| `rays`, `smoke`, `particles`, `flash` | luz de ventana y submarino, chimeneas, polvo/brasas/burbujas/esquirlas, fogonazos |
| `squadron` | escuadrillas en V (procedurales) y bombarderos (sprite) |
| `pillar` | columna de fábrica y telones oscuros entre planos |
| `mapboard` | tablero final: territorios, cuadrícula enemiga, flechas, ficha que se rompe |
| transiciones | fundidos, zoom con destello, telón de tela, barridos, tinta roja, pilares, olas, desgarro en estrella |
| `finish` | `poster` (papel + rojo), planos cálidos con `grade: none` (medallas, habitación, submarino) |

## Componentes agregados con `sovereign-usa`

| componente | uso |
|---|---|
| `roundel` | insignia de la estrella con barras sobre rayos de cartel (s15) |
| `searchlight` | reflectores sobre la capital de noche (s21) |
| `particles` `fireworks` | fuegos sincronizados con el acorde final (s21) |
| `flag` con `anim.r` + `pivot` | izado de la bandera en la cima (s19) |
| `text` en tres capas | rótulo final (s23) |
| `blinds`, `iris` | franjas de bandera (s04 → s05) e iris de noticiero (s14 → s15) |
| `cover` con bandera nacional | telón con la bandera de la nación (s08 → s09) |
| `poster-rwb` | acabado papel + rojo + azul |
| `snare`, `timpani`, `cymbal`, `bell`, `firework` | apertura con redoble, cierre con campana, fuegos |

## Reglas de calidad

1. **Cortes con la música.** Los cambios fuertes caen en golpes de la música (en el demo: 19,77 / 29,83 /
   44,43 / 55,94 s con `music.offset` 5,35). Si se cambia la música, medir sus golpes y mover `t0/t1`,
   no al revés.
2. **Cada plano se mueve.** Ninguna lámina queda quieta: empuje o paneo lento (zoom 1,02 → 1,12) más
   paralaje por capas; los momentos de acción llevan `shake`, `flash` o `debris`.
3. **Ventana = exterior fijo.** Cuando la cámara se aleja de un plano hacia una habitación, el exterior
   queda clavado a pantalla (`portal` con `fixed: true`, `w: 16`) y solo se mueve el marco: así lo hace la
   referencia y el corte no se nota.
4. **Color de cartel.** Papel crema, tinta negra y rojo señal. El rojo es el único color «vivo»; si una
   lámina trae cielos naranjas, `grade: poster` los pasa a papel. Planos fotográficos o cálidos van con
   `grade: none` y `saturation` 0,8–0,9.
5. **Personas reales** solo con fotos de archivo de dominio público (máscara oval, sin color), nunca generadas.
   Figuras pintadas: anónimas e inventadas.
6. **Símbolos**: sin esvásticas ni símbolos extremistas reales. El enemigo se representa con un águila
   genérica gris oscuro, sin insignias reales.
7. **Determinismo**: un cuadro depende solo del tiempo. Nada de `Math.random` ni `Date`; el ruido sale de
   `seed`. Partículas y humo se calculan por tiempo.
8. **Sin texto en las láminas generadas**; los textos son capas `text` o titulares de `textures`
   (fuente con cirílico).
9. **Licencias**: cada proyecto lleva `licencias.json` + `LICENCIAS.md` con todo medio usado.

## Revisión sin grabar

```bash
# servir el proyecto (desde la carpeta que contiene sandbox/) y abrir:
#   /sandbox/nodepolitics/<proyecto>/index.html?paused&t=12.6       cuadro congelado
#   /sandbox/nodepolitics/<proyecto>/index.html?aspect=9x16           vertical
#   /sandbox/nodepolitics/_engine/showcase.html                        índice de componentes
#   /sandbox/nodepolitics/_engine/showcase.html?only=sets.s03-room     un plano aislado
python3 _engine/tools/mix.py <proyecto>          # banda sonora desde scene.json
```

En consola: `__sovereign.render(t)` dibuja un cuadro; `__promo.seek(t)` mueve el reloj; `__sovereign.scene.warnings`.
Para comparar con una referencia: sacar cuadros con ffmpeg en los mismos tiempos y ponerlos lado a lado.

## Trampas conocidas

- Un plano renderizado a textura (portal, quad con `shot`) llega invertido en vertical: `imageUniforms`
  lo corrige con el recorte; no volver a invertirlo a mano.
- `fitExtent` de d3 con un polígono lon/lat puede tomar el complemento (anillo al revés) y encuadrar el
  mundo entero: el tablero encuadra con los puntos del borde (`MultiPoint`).
- Uniformes de arreglo `vec2[]` se pasan como `{v2: [...]}` en `GL.use`.
- Capas sin `anim` usan una clave neutra fija; nunca `{}` (da NaN en la matriz y la capa sale negra).
- Navegador sin GPU (SwiftShader): 1–3 s por cuadro a 1280x720. Es normal en QA, no en uso real.
- El tablero con `countries-50m` tarda varios segundos en prepararse la primera vez (dibuja el mundo entero
  en un canvas de 2048 px).
- Una textura que se redibuja por cuadro (flechas del tablero) debe regenerar mipmaps (`g.update(tex, canvas, true)`):
  si no, al alejar la cámara se muestrean niveles viejos y lo dibujado se apaga o desaparece.
- En el disparo, el humo (`debris`) nace en el mismo punto que el `flash`: ponerlo antes en la lista de capas.
- Codex dibuja lo que se le pide aunque sea «genérico»: pedir una bandera enemiga dio un tricolor negro-blanco-rojo.
  Nunca pedir banderas del bando enemigo; revisar los fondos lejanos de cada lámina.
