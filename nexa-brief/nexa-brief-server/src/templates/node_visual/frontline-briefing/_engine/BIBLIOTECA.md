# Frontline · biblioteca de recetas, beats y arte

Un video es `assets/story.json`: una lista de escenas con tiempos absolutos de la canción. Cada escena elige una **receta** (`kit/recipes.py`) que la convierte en planos del motor. Las recetas 3D (`globe_sequence`, `stage_sequence`) reciben **beats**: acontecimientos con su tiempo absoluto `t` (y `until` opcional para quitarlos).

```json
{ "id": "berlin-1945", "title": "…", "duration": 265.9,
  "audio": { "src": "assets/song.mp3", "offset": 0 }, "art": "art/",
  "sides": { "own": { "name": "RED ARMY" }, "enemy": { "name": "WEHRMACHT" } },
  "finish": { "look": "archive" },
  "captions": { "style": { "size": 30, "y": -470 }, "items": [ { "t0": 40, "t1": 43.6, "text": "…" } ] },
  "scenes": [ { "id": "barbarossa", "recipe": "globe_sequence", "t0": 6.9, "t1": 24.1, "in": { "preset": "cloth" }, "data": { … } } ] }
```

- Las escenas deben ir seguidas, sin huecos (`build_scene.py` avisa).
- `in` va en el primer plano de la escena (transición de entrada, ver FRONTLINE.md).
- `portrait` ajusta la escena en vertical 9:16: `{"width": 2100}` en recetas de pantalla (ancho de diseño visible) o `{"fovScale": 2.4}` en globo y maqueta (abre el campo de visión). Usarlo cuando un rótulo lateral se corta en vertical.
- `sides` define cada bando: `emblem`, `roundelFill`, `emblemColor`, `territory` (color de la tinta) y `flag` (ver [Banderas](FRONTLINE.md#banderas-layersflag) para imagen completa, franjas, disco o logo). Por defecto, `own` = hoz y martillo y `enemy` = cruz de borde blanco. Para otra guerra basta cambiar `sides`.
- Las imágenes se nombran por su clave en `assets/art/_art.json` (`arc-*` fotos de archivo, `cut-*` recortes con alfa, `dio-*` maquetas, `bg-*` fondos).

## Recetas de pantalla (2D)

| receta | qué hace | `data` |
|---|---|---|
| `insignia` | tela roja ondeando + insignia + nombre; empuje final | `cloth`, `badge`, `badgeW` (440), `name`, `nameSize` (50), `punch` (zoom final 2.4) |
| `footage` | montaje de archivo con cortes secos | `clips: [{t0, image, zoom:[a,b], pan:[[x,y],[x,y]], rot, ink, brightness, contrast, flicker, shake, ease, in, finish, layers}]` (t0 absoluto; `layers` en tiempos absolutos) |
| `stencil_collage` | palabras en placas sobre maqueta de papel (PUSH TOWARDS REICHSTAG) | `words: [{text, size, color, bg, at (s locales en que golpea), dx, font}]`, `cutout`, `paper`, `x`, `y`, `roll` |
| `emblem_stamp` | sello del año con águila y emblema | `year`, `caption`, `emblem` (recorte), `mark` (emblema del centro), `color`, `paper` |
| `cutout_collage` | THE OLD / THE YOUNG / THE WEAK → marco de cruz → sangre | `parts: [{t (local), image, word, w}]`, `frameAt`, `bloodAt`, `stamp`, `stampSub`, `splats`, `bloodW`, `bloodScale`, `slots` |
| `banner` | estandarte rojo con rayos y emblema + tren en franja + cifra | `kicker`, `big`, `small`, `emblem`, `train`, `trainW`, `trainH`, `trainY`, `trainAt`, `ground` |
| `bars_title` | barras diagonales sobre archivo con palabra | `image`, `word`, `kicker`, `size`, `font`, `color`, `x`, `count`, `thickness`, `angle`, `colors` |
| `sunburst_title` | rayos detrás de un rótulo de varias líneas | `image`, `brightness`, `rays`, `duty`, `rayColor`, `center`, `inner`, `lines: [{text, font, size, color, dx}]`, `x`, `y`, `cutout`, `cutoutW`, `cutoutAt` |
| `run_to` | flecha roja con riel dorado hacia la maqueta + rótulo | `kicker`, `word`, `cutout`, `fromX`, `toX` |
| `photo_cards` | fotos con coordenadas y flechas de contorno en paneo | `cards: [{image, coords, w, y, t, dx, roll}]`, `arrows: [{path, t, width}]`, `paper`, `cutout`, `cutoutW`, `cutoutAt`, `x0`, `fromX`, `toX` |
| `diary` | cuaderno de campaña con título manuscrito | `title`, `years`, `badge`, `cutout`, `flyAt` |
| `city_plan` | plano de calles que se inclina y acerca | `streetMap`, `darkness` (0.65), `label`, `res` (4096). [Preparación y ejemplos](MAPAS.md) |
| `finale` | archivo con empuje lento y fundido a negro | `image`, `fadeAt`, `fadeDur`, `finish` |
| `screen` | composición libre: capas del motor tal cual | `bg`, `camera`, `layers` (tiempos absolutos), `finish` |

## `globe_sequence`

`data`: `camera` (claves con `t` absoluto: `lon, lat, dist, tilt, heading, roll, fov, ox, oy, clouds, dim, ease`), `beats`, `globe` (colores y texturas del plano), `finish`, `spline`, `shake`.

| beat | campos |
|---|---|
| `territory` | `side`, `countries`, `polygons`, `holes`, `origin`, `clip`, `dur`, `from` (0..1), `ease`, `color`, `alpha`, `rough` |
| `roundel` | `at [lon,lat]`, `side`, `radius`, `fill`, `emblem`, `emblemColor`, `emblemSize`, `ring`, `heading`, `tilt` (-90 acostado), `face`, `alt` |
| `tag` | `at`, una plantilla: `rows` \| `battle: [título, fecha, año]` \| `date: [mes, año]` \| `pointer: "BERLIN"` \| `stencil` + `sub` \| `front: [código, lugar]` \| `ribbon` + `sub`; `size`, `height`, `face` (yaw), `heading`, `tilt`, `roll`, `pivot` |
| `label` | `text`, `at`, `height`, `font`, `color`, `tilt` (-90 acostado), `heading`, `face`, `distress` |
| `title` | título 3D: `text`, `at`, `size`, `color`, `heading`, `tilt`, `face`, `stagger`, `rise`, `font` |
| `panels` | `items: [{t, image, at, w, heading, tilt, lift, pan, battle, coords, tagPos, tagGrounded, tagGroundAlt, fromTilt, dur, until}]` |
| `arrows` | `items: [{path, delay, width, fill, rail, head, dur}]`, `width`, `fill`, `rail`, `railWidth`, `head: {len, width}`, `style`, `dash`, `flow`, `stagger`, `dur`, `ease`, `alt` |
| `front` | `path`, `spacing`, `size`, `color`, `dur` |
| `flags` | `side`, `w`, `items: [{at, side, w, heading, tilt, delay, …opciones de bandera}]` |
| `tokens` | fichas rectangulares: `items: [[lon,lat]]`, `w`, `h`, `color`, `heading` |
| `clouds` | `at`, `alt`, `count`, `spread`, `size`, `opacity`, `nearFade`, `fadeIn`, `fadeOut`, `seed` |
| `sprite` | `image`, `at`, `w`, `face`, `heading`, `gray` |
| comunes | ver abajo |

En un panel de globo con `battle`, `tagGrounded: true` corrige la altura solo cuando la punta de la ficha queda por debajo del mapa. La ficha conserva su orden de dibujo. Si la tinta tiene altura, usa su `alt` como `tagGroundAlt` (0 por defecto).

## `stage_sequence`

`data`: `backdrops: [{image, t0, t1, kb0, kb1, ease, gray, brightness, contrast, fadeIn, fadeOut, flicker}]` (kb = [zoom, dx, dy]), `camera` (claves `pos`, `target`, `fov`, `roll`), `beats`, `bg`, `fog: {color, near, far}`, `finish`, `spline`, `shake`.

| beat | campos |
|---|---|
| `title` | `text`, `at [x,y,z]`, `size`, `color`, `heading`, `tilt`, `face`, `rise`, `font` |
| `panels` | `items: [{t, image, at, w, heading, lift, coords, date: [mes, año] o ribbon + sub, tagSide, tagH, until}]` |
| `flags` | `side`, `w`, `items: [{at, side, w, heading, delay, …opciones de bandera}]` |
| `tags` | `items: [{at, height, pivot, heading, roll, tilt, delay, until, …plantilla de tag}]` |
| `label` | `text`, `at`, `height`, `tilt` (-90 sobre el suelo), `heading`, `roll`, `color`, `bg`, `pad` |
| `rockets` | `at`, `dir`, `count`, `window`, `spread`, `size` |
| `snow` | `at`, `rate`, `spread` (cae desde 6 s antes) |
| `sprites` | `items: [{image, w, at (claves con t absoluto), pivot, gray, t, until, …}]` |
| `city` | `spec: {size, block, street, heights, density, ruin, banners, seed, color, ground, windows, landmarks}` |
| `arrow` | `path`, `width`, `head`, `fill`, `rail`, `railWidth`, `dur`, `alt` |
| `emblem` | `emblem`, `at`, `w`, `color`, `heading`, `tilt` |
| `roundel` | `at`, `size`, `side`, `fill`, `emblem`, `emblemColor`, `tilt`, `heading` |

En ambos mundos, `flags` elige una bandera por su ID (`flag: "eeuu"`, `"urss"` o `"alemania-demo"`). También acepta `h`, `windMps`, `pole`, `poleColor`, `wave`, `speed`, `phase` y `design` en el beat o en cada elemento. El elemento tiene prioridad. Un `design` junto al ID permite ajustar ese diseño; un `design` solo define una bandera propia. Las llamadas anteriores con `side` mantienen la bandera del bando, definida por un ID o un diseño.

## Beats comunes (globo y maqueta)

| beat | campos |
|---|---|
| `hud` | rótulo blanco tecleado en pantalla: `text`, `sub`, `x`, `y`, `size`, `subSize`, `font`, `color`, `typeDur`, `roll`, `until` |
| `counter` | contador que cambia: `texts: [[t, texto]]`, `pos`, `size`, `until` |
| `rays` | rayos en pantalla: `count`, `color`, `duty`, `pos`, `inner`, `opacity`, `until` |
| `streaks` | nubes que cruzan la pantalla rápido (vuelo entre nubes): `until`, `opacity`, `rate`, `dir`, `pos`, `spread`, `size`, `color`, `shade`, `stretch`, `seed` |
| `smoke` | `items: [{at, n, preset (smoke/dark), spread, size, rise, delay, alt}]` |
| `layers` | capas del motor tal cual, desplazadas a `t` (para cualquier cosa que no tenga beat) |

## Arte

- Estilos y lotes en `kit/arte/`: `ESTILO-archive.txt` (foto de archivo 1940), `ESTILO-cutout.txt` (recorte con alfa), `ESTILO-diorama.txt` (maqueta blanca de arcilla con banderas rojas lisas) y `LOTES.json` (asunto y tamaño de cada imagen del demo).
- Generación: `kit/arte/gen.sh <id>` usa Codex local (`gpt-6.1-terra`, esfuerzo xhigh, image_gen nativo), una imagen por sesión; después `tools/prep_art.py` pasa PNG → WebP y escribe `_art.json`. En el servidor el image_gen de Codex está bloqueado: generar en la máquina local.
- Reglas del arte: personas inventadas, sin texto ni marcas de agua, sin esvásticas, runas SS, águilas ni símbolos extremistas reales; las banderas de las maquetas son rojas lisas. Los emblemas de bando salen de `emblems/` (SVG propios).
- Las 39 láminas del demo sirven para cualquier video del frente oriental 1941-1945. Para otras guerras: nuevos lotes con los mismos estilos.

## Escenarios del Pacífico (réplica «Japan 1941»)

Veintiún escenarios reutilizables salen del guion de muestra `showcase/japan-1941.story.json`, una copia del video `japan-1941` hecha solo con arte de la plantilla. Se usan como cualquier escenario: `{"recipe": "sets.<nombre>", "t0", "t1", "data": {}}`. Con `data` vacío se reproduce el plano. `data.replace` (`{texto actual: texto nuevo}`) cambia rótulos, `data.images` (`{id actual: id nuevo}`) cambia fotos y recortes, y cualquier clave de su `data` (`camera`, `beats`, `layers`, `clips`, `bg`…) se sustituye entera. Los tiempos internos son relativos al inicio del plano y se escalan con su duración.

| escenario | mundo | qué hace |
|---|---|---|
| `paint-emblem` | globo | relieve oscuro, emblema pintado a pincel, aro de tinta y tinta roja que se expande |
| `axis-map` | globo | mapa claro con bloque de países en carmesí, insignia y águila |
| `flight-east` | globo | vuelo rasante hasta el horizonte curvo con neblina (`bg` = cielo) |
| `rising-sun` | globo | sol rojo que sale en el horizonte y letras 3D de pie sobre el terreno |
| `bands` | globo | cinco bandas curvas que convergen sobre un punto; la cámara pasa a cenital |
| `asia-ink` | globo | tinta sobre países recortados (`clip`), rayos del sol naciente y aviones que salen |
| `leader-card` | pantalla | tarjeta del dirigente: rojo con rayos y luego papel, kanji, cargo, nombre y país |
| `place-stamp` | archivo | montaje de archivo con sello carmesí «año / LUGAR» abajo a la izquierda |
| `year-blots` | pantalla | manchas de tinta en forma de árbol y un año que cambia a otro |
| `embargo-board` | pantalla | cielo, bandera que flamea, retrato en tinta, frases que entran girando y caída de cámara |
| `oil-embargo` | maqueta | bandera que se tiende como suelo, franjas que se vuelven oleoductos, «L●SES», 90 % → 0, filas de bombas de petróleo y aviones |
| `zeros-attack` | maqueta | cazas entre nubes, pasada cercana y suelta de una bomba |
| `newspaper` | pantalla | periódico compuesto que entra girando sobre otra hoja |
| `film-gate` | archivo | plano visto a través de un visor de esquinas redondeadas |
| `production-drive` | pantalla | fondo teal con motor de avión, esquirlas con archivo y titular de cinco líneas |
| `military-mfg` | pantalla | destello, estarcido que se quema sobre rayado y bombas 3D que caen |
| `ordnance-table` | maqueta | bombas, proyectiles y fuselaje 3D sobre suelo rayado |
| `aviation-counter` | pantalla | avión que se acerca, rótulo estarcido, esfera, iconos y contador |
| `production-levels` | pantalla | cadena de montaje con vehículos y cifra que sube |
| `line-chart` | pantalla | titular en tres líneas y gráfica de línea que se dibuja |
| `soldier-sheet` | pantalla | soldado dibujado que gira en cinco poses, sello diagonal, ficha y fundido a blanco |

Arte que trae la plantilla para estos escenarios: `cut-zero-side`, `cut-zero-34`, `cut-corsair`, `cut-sherman`, `cut-soldier-1` a `cut-soldier-5`, `cut-hirohito`, `cut-fdr`, `bg-clouds`, `bg-cloudbank` y fotos de archivo de dominio público (`arc-*`), con su licencia en `licencias.json`.
