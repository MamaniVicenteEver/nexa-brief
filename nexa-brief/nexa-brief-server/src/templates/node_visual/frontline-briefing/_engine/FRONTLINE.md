# Frontline · motor

Motor WebGL2 (three.js 0.187 incluido en `vendor/`) para documentales bélicos de mapas: globo 3D con tinta roja, fichas y flechas de avance, maquetas blancas con telones pintados, ciudad low-poly, montaje de archivo, rótulos de cartel y transiciones de niebla, sangre, barras o tela. Todo el video es JSON y cada cuadro depende solo del tiempo `t`, así que se puede grabar cuadro a cuadro.

Diseño: `frontline-briefing` · categoría NodeVisual · carpeta `src/templates/node_visual/frontline-briefing/`.

## Carpetas

```
frontline-briefing/
  index.html              página del video (canvas data-frontline + _engine/player.js)
  assets/story.json       guion con tiempos absolutos y recetas (lo que se escribe a mano o con IA)
  assets/scene.json       escena compilada que lee el motor (sale de kit/build_scene.py)
  assets/config.json      escena y audio por defecto
  assets/art/             láminas WebP (+ _art.json con medidas)
  assets/song.mp3         banda sonora
  _engine/
    player.js             arranque, reproducción, contrato de captura
    core/                 engine.js (planos, transiciones, acabado, subtítulos), world.js (globo/maqueta/pantalla y cámaras),
                          assets.js, text.js, anim.js (claves y easings), place.js (geo), glsl.js, materials.js
    layers/               objects.js, geo.js, screen.js, particles.js, common.js, index.js (registro type → fábrica)
    fx/post.js            transiciones y acabado de película
    presets/              fonts, looks, emblems, transitions
    emblems/ fonts/ textures/ vendor/
    kit/                  build_scene.py + recipes.py (guion → escena), arte/ (prompts de Codex)
    schema/               story.schema.json y scene.schema.json
    tools/                build_catalog.py, build_schema.py, prep_art.py, capture.cjs, contact_sheet.py, font2typeface.py
    showcase.html/.js     galería de componentes (?only=<id> para uno solo)
    catalog.json          catálogo de componentes (lo genera tools/build_catalog.py)
```

## Flujo

1. `assets/story.json`: escenas con tiempos absolutos de la canción y una receta cada una (ver `BIBLIOTECA.md`).
2. `python3 _engine/kit/build_scene.py assets/story.json` escribe `assets/scene.json` y avisa de huecos, recetas desconocidas e imágenes que faltan (`--check` solo valida).
3. Se abre `index.html`; el motor compila la escena, construye un mundo por plano y dibuja cualquier `t`.

Se puede escribir `scene.json` directamente (esquema `schema/scene.schema.json`), pero las recetas ya traen la gramática del video de referencia: es la vía recomendada para producir en serie.

## Escena (`scene.json`)

```json
{ "engine": "frontline", "version": 1, "id": "…", "duration": 265.9,
  "audio": { "src": "assets/song.mp3", "offset": 0 },
  "assets": { "arc-tanks": "art/arc-tanks.webp" },
  "finish": { "look": "archive" },
  "globe": { … opcional, por defecto para todos los planos de globo … },
  "captions": { "style": { "size": 30, "y": -470 }, "items": [ { "t0": 40, "t1": 43.6, "text": "…" } ] },
  "portraitWidth": 1500,
  "shots": [ { "id": "s01", "world": "globe|stage|screen", "t0": 0, "t1": 4, "in": { "preset": "fog" }, "camera": { "keys": [ … ] }, "layers": [ … ] } ] }
```

- **Tiempos**: `shots[].t0/t1` son absolutos; todo lo de dentro del plano (claves de cámara, `t0/t1` de capas, `in/out`) es local al plano.
- **Claves**: cualquier propiedad animable acepta un valor o `[[t, valor, ease?], …]`. Easings: `linear, in, out, inOut, expoIn, expoOut, backOut`, etc. (`core/anim.js`).
- **Entrada/salida de capa**: `in: {at, dur, ease, from: {opacity, scale, offset, tilt, roll}}`, `out: {at, dur, ease, to: {…}}`, más `t0`, `t1`, `fadeIn`, `fadeOut`.

`film` fija mínimos de proyección para todo el video (`grain`, `scratches`, `dust`, `flicker`). Se aplica en el acabado existente. Los colores y los valores más intensos de cada plano se conservan.

## Mundos y cámaras

| world | unidades | cámara (`camera.keys`) |
|---|---|---|
| `globe` | radio 100; capas en `at: {lon, lat, alt}` con marco local X este, Y arriba, Z sur | `lon, lat, dist` (o `logDist`), `tilt` 0 cenital … 90 rasante, `heading`, `roll`, `fov`, `ox/oy` (desplaza el encuadre sin mover la cámara), `clouds` (0..1), `dim` (oscurece el globo) |
| `stage` | metros de maqueta; `at: [x, y, z]` | `pos`, `target`, `roll`, `fov`; `near/far` en `camera` |
| `screen` | píxeles de un plano de diseño 1920x1080 | `zoom, x, y, rot, yaw, pitch` |

Comunes: `camera.spline: true` (interpolación suave), `camera.shake: [{at, amp, dur, freq}]`.

- Globo: `shot.globe` cambia texturas y colores (`ocean`, `land`, `detail`, `relief`, `haze`, `atmosphere`, `clouds`, `space`) y `scene.globe` fija los valores por defecto. `tilt: -90` en una capa la acuesta sobre el suelo con el borde superior al norte; `face: "yaw"` la gira hacia la cámara sobre la vertical y `face: "camera"` la vuelve un cartel que siempre mira a cámara.
- HUD: una capa con `space: "screen"` dentro de un plano 3D se dibuja encima, en píxeles de pantalla (rótulos tecleados, contadores, rayos, emblemas).
- Vertical (9:16): los planos 3D abren el campo de visión (x1,35 por defecto; `camera.portraitFovScale` cambia el factor y `camera.portraitFov` lo fija) y el plano 2D muestra un ancho seguro de `portraitWidth` px de diseño (1500 por defecto). Las imágenes con `fit: "cover"` y las formas con `fit: "cover"` llenan siempre toda la pantalla. Conviene dejar textos importantes entre x = ±650.

## Capas

`type` → fábrica en `layers/index.js`. Parámetros completos y una demo de cada una en el Showcase (`showcase.html`) y en `catalog.json`.

| type | uso |
|---|---|
| `image` | foto o lámina a pantalla completa (`fit: cover`) con Ken Burns `kb: [[t,[zoom,dx,dy,zoomY?]]]`, `gray`, `ink`, `flicker` |
| `sprite` | recorte con alfa (maquetas, aviones, figuras) |
| `label` / `text` | texto en canvas, una o varias líneas, placa, tecleo (`reveal: type`) o barrido |
| `tag` | pila de placas (fecha, operación, batalla, frente, puntero, estarcido) |
| `panel` | foto de archivo enmarcada que se levanta del suelo, con coordenadas y ficha |
| `backdrop` | lámina que cubre la vista detrás de la maqueta |
| `title3d` | letras extruidas que se levantan una a una |
| `roundel` | disco con emblema de bando |
| `flag` | bandera de tela con diseño en JSON |
| `territory` | tinta roja que se extiende por países y polígonos (solo globo) |
| `arrow` | flecha que crece (relleno, rieles, punta, rayado, contorno `outline`) |
| `front` | línea de chevrones |
| `smoke`, `clouds`, `rockets`, `snow`, `embers` | partículas deterministas; `style` sobrescribe el preset |
| `shape` | `kind`: rect, circle, ring, rays, crossframe, splat, emblem, streets, … |
| `bars` | franjas diagonales unidas rojo/negro, con opacidad de 0.75 por defecto |
| `city` | ciudad low-poly con ventanas, ruinas y estandartes |

## Banderas (layers.flag)

Tela animada a partir de FlagWaver (MIT). El movimiento se precalcula, se repite en bucle y se puede consultar en cualquier segundo. No se simula en vivo. El viento se ajusta con `windMps` entre 5 y 10 m/s (7 por defecto).

```json
{
  "type": "flag", "at": [0, 0, 0],
  "w": 2.4, "h": 1.2, "windMps": 7, "pole": 2.8, "poleColor": "#171819",
  "design": {
    "stripes": ["#162c60", "#f2ecda", "#a3191b"], "stripeDirection": "vertical",
    "logo": "flag-logo", "logoPos": [0.5, 0.5], "logoSize": 0.46
  }
}
```

Para reutilizar banderas entre videos, elige un ID de `presets/flags.json`: `eeuu`, `urss` o `alemania-demo` (diseño estilizado que conserva el demo). No es necesario declarar un bando. En `story.json`:

```json
{"beat": "flags", "flag": "eeuu", "w": 1.2, "items": [{"at": [0, 0, 0]}]}
```

El ejemplo usa coordenadas de maqueta; en globo usa `at: [lon, lat, alt?]`. En una capa de `scene.json` usa `{"type": "flag", "flag": "eeuu", "at": [0, 0, 0]}`.

- **Tamaño:** `w` es el ancho y `h` el alto (por defecto usa la proporción del catálogo si existe, o `0.66 × w`). Se miden en las unidades del plano, o en píxeles en `screen`. `pole` es la altura del mástil; por defecto `2.6 × h` y `0` o `false` lo ocultan.
- **Imagen propia de un país:** usa `"design": {"image": "flag-pais"}` con la referencia PNG o SVG de `scene.assets`. En un guion, registra el archivo en `assets/art/_art.json`. Ajusta `w/h` a la proporción de la bandera.
- **Diseño propio:** usa `bg` o `stripes` con `stripeDirection` (`horizontal` o `vertical`). Agrega un `logo` PNG con alfa o SVG. `logoPos` mide el centro de izquierda a derecha y de arriba abajo, de 0 a 1. `logoSize` mide el lado mayor como fracción de la altura, y `logoColor` aplica un tinte opcional. Siguen disponibles `disc`, `discSize`, `discPos`, `emblem`, `emblemPos`, `emblemSize` y `emblemColor`.
- **Movimiento:** `phase` desfasa la animación en segundos. `speed` cambia el ritmo de reproducción (5 es normal y 0 congela), y `wave` modifica cuánto se deforma la tela (0.12 es normal y 0 queda plano). El viento se expresa por separado en `windMps`.
- **Banderas del guion:** un `flag` en un elemento tiene prioridad sobre el del grupo. Puedes combinar `flag` y `design` en el mismo nivel para sobrescribir atributos de esa instancia. Si solo das `design`, define una bandera propia. Las llamadas con `side` conservan su comportamiento y consultan `sides.<bando>.flag`, que admite un diseño o un ID del catálogo.

## Transiciones

Se piden en el plano que entra: `"in": {"preset": "fog"}` o `{"type": "dip", "dur": 0.8, "align": 1, "color": "#111"}`. `align` 0 empieza en el corte, 0.5 lo centra, 1 termina en el corte. Presets (`presets/transitions.json`): `fog, fog-quick, clouds, blood, bars, cloth, flash, dip, whip, ink, zoom, crossfade`. El barrido `bars` mezcla las franjas con la imagen al 75 % de opacidad. Sin `in` se usa corte directo.

## Acabado

`finish.look` (`presets/looks.json`): `archive` (blanco y negro con grano, viñeta y rayas), `archive-heavy`, `color`, `clean`, `sepia`. Un plano puede llevar su propio `finish` (look + valores sueltos); en las transiciones se mezclan los dos acabados.

## Subtítulos y audio

`captions.items[]` con `t0, t1, text` (salto de línea con `\n`), estilo en `captions.style` (`size`, `y`, `portraitY`, `font`, `color`). `audio.offset` desplaza la música respecto del video.

## Contrato de captura

- URL: `?t=<s>` congela el cuadro, `?aspect=9x16|16x9`, `?res=<lado largo>`, `?paused`, `?mute`, `?controls=1` (barra del reproductor de la app), `?scene=<url>`.
- `window.__promo`: `total, scenes(), prepare(), seek(t), release(), missingAnchors(), missingAssets(), play(), pause()`.
- `window.__nexaProtoControl`: `setTime(t, freeze)`, `release()`; `window.__frontline`: `engine, scene, render(t), warnings`.
- `document.documentElement.dataset.ready === "true"` cuando todo está cargado (la escena demo tarda unos 25 s con SwiftShader; un cuadro, 0,2 a 1,3 s).

## Notas de motor

- Color sin gestión (`ColorManagement` apagado, salida lineal): los hex del JSON son los que se ven.
- Cada capa se monta dentro de un grupo para que el orden de dibujo respete `order` (three.js ordena por el grupo padre).
- El color de `fill` no admite alfa (THREE.Color la ignora): para una flecha solo de contorno usar `outline: true`.
- La opacidad de partículas va en `style.opacity`; `opacity` de la capa es la propiedad animable común.

## Componentes añadidos con la réplica «Japan 1941»

- **Clips de video**: una imagen cuyo archivo es `.mp4`/`.webm` (IDs `vid-*`) se reproduce dentro del motor. En `image`/`sprite`: `videoStart` (segundo del clip al entrar la capa), `videoAt` (instante local en que arranca), `videoRate`, `videoLoop`. En `footage` los clips aceptan `videoStart`, `videoRate` y `videoLoop`. Antes de cada cuadro exacto (`?t=`, pausa, grabación) el motor lleva cada clip visible a su instante y espera la búsqueda (`engine.prepare(t)`); en reproducción los clips corren solos y se corrigen si se desvían más de 0,25 s. El compilador indexa `.mp4` y `.webm` del `art`.
- **Máscaras de revelado** en cualquier imagen, rótulo, forma o emblema: `reveal: brush | ink | burn` con `progress` (0..1), `revealDir`, `revealSoft`, `revealSeed`, `revealEdge`.
- **Capas nuevas** (`layers/props.js`): `pumpjack` (bomba de petróleo animada en filas), `pipes` (oleoductos que se levantan desde franjas), `ordnance` (bomba, proyectil o fuselaje torneado), `flagplane` (bandera plana para suelos), `newspaper` (portada compuesta) y `shards` (esquirlas con archivo dentro).
- **Formas nuevas** (`shape kind`): `hatch` (rayado), `gate` (visor de proyector), `dial` (esfera), `line` (gráfica con `points`, se dibuja con `reveal: wipe`) y `blots` (manchas de tinta).
- **Fuentes**: `impact` (Anton, grotesca pesada de cartel, también en 3D) y `jp` (subconjunto de Noto Sans JP Black para kanji y kana). Licencias OFL en `fonts/`.
- **Emblema y bandera**: `sun-disc` (disco solar liso), `star` (estrella genérica) y bandera `japon`.
- **Acabados**: `pacific` (blanco y negro contrastado con carmesí y viñeta fuerte) y `teal`.
- **Globo**: `globe_sequence` acepta `bg` para el color del cielo en vuelos rasantes con horizonte.
- **Escenarios**: cualquier `sets.<nombre>` registrado en `presets/set-demos.json` funciona sin tocar `RECIPES`; `data.replace` cambia textos. Los veintiún escenarios del Pacífico están en `BIBLIOTECA.md`.
- **Orden de dibujo**: dentro de una capa, los contenedores intermedios deben ser `Object3D` y no `Group`; un `Group` anidado reinicia el orden de la capa y la dibuja detrás de las anteriores.
