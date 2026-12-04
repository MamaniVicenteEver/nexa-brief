# Biblioteca Sovereign · qué hay hecho y dónde verlo

Antes de crear un componente o una escena nueva, buscar aquí. Todo lo listado está en el Showcase
(`showcase.html`, índice; `showcase.html?only=<nombre>` aislado) y documentado en `catalog.json`.
Regenerar tras cambios: `python3 tools/build_catalog.py` y
`python3 tools/build_showcase.py ../sovereign-reel/assets/scene.json ../sovereign-usa/assets/scene.json [otros]`.

## Capas (`layers.*`)

| capa | para qué | Showcase |
|---|---|---|
| `image` | láminas en capas con paralaje; `ink` (siluetas de tinta), `mask` (retrato oval) | `layers.image`, `-ink`, `-portrait` |
| `solid` | fondo liso o degradado (agua, noche, tablero) | `layers.solid` |
| `quad` | perspectiva real: foto en un marco (`parent`/`rel`), cartel que se levanta (`cornerKeys`) | `layers.quad`, `-frame` |
| `portal` | un plano dentro de otro (ventana); `fixed` + `fill: screen` | `layers.portal` |
| `text` | titulares y rótulos (Oswald 700, cirílico) | `layers.text`, `layers.text-title` |
| `pillar` | columna oscura o telón | `layers.pillar` |
| `flag` | tela con onda: campo liso, franjas, cantón con estrellas, emblemas; con `anim.r` + `pivot` es un izado | `layers.flag`, `-plain`, `-canton`, `-raise` |
| `sunburst` | rayos de cartel detrás de emblemas y retratos | `layers.sunburst` |
| `rays` | luz volumétrica (ventana, fábrica, agua) | `layers.rays` |
| `searchlight` | reflectores que barren el cielo nocturno | `layers.searchlight` |
| `smoke` | chimeneas, disparos, incendios | `layers.smoke` |
| `particles` | `dust`, `embers`, `sparks`, `bubbles`, `debris`, `fireworks` (estallidos con hora y color) | `layers.particles-*` |
| `flash` | fogonazos en instantes dados | `layers.flash` |
| `star` | estrella biselada de cinco puntas | `layers.star` |
| `roundel` | escarapela o insignia: anillos, estrella, barras, desgaste | `layers.roundel` |
| `squadron` | formaciones de aviones (procedurales o sprite) | `layers.squadron` |
| `mapboard` | tablero de estrategia con países, flechas y fichas que se rompen | `layers.mapboard` |

## Transiciones (`transitions.*`)

`crossfade`, `fade` (a color, también blanco), `ink` (mancha en cualquier color), `whip` (barrido en ángulo),
`zoomflash`, `startear` (desgarro en estrella), `blinds` (franjas de bandera), `iris` (noticiero),
`cover` con capas: tela roja (`cover-cloth`), bandera nacional (`cover-flag`), pilar (`cover-pillar`),
olas (`cover-waves`). Un `cover` admite cualquier capa con `fixed: true` y `anim`.

## Acabados (`finish.*`, `presets/looks.json`)

`poster` (papel + rojo), `poster-rwb` (papel + rojo + azul: banderas tricolores), `red-black`, `noir`, `sepia`,
`trailer`, `clean`. Por plano: `grade: none` para fotos y planos cálidos (medallas, habitación, submarino, noche).

## Paletas y emblemas

- `presets/palettes.json`: `soviet`, `usa`, `empire`, `mono`, `default`. Claves: `red` (acento), `redDark`,
  `blue`, `paper`, `paperLight`, `paperDark`, `ink`, `gold`, `steel`, `sky`, `enemy`.
- `presets/emblems.json`: `hammer-sickle`, `star-outline`; `star` es procedural. Emblemas nuevos: trazos de un SVG
  de dominio público con su fuente en `_source`.

## Sonido (`tools/sfx.py`, sin archivos ni licencias)

| id | uso |
|---|---|
| `snare` | redoble militar con crescendo y golpe final (apertura, `dur` = largo) |
| `timpani` | timbal grave; `roll` = redoble antes del golpe |
| `cymbal` | platillo de banda; `swell` = crecida antes del choque |
| `bell` | campana de bronce (cierre solemne) |
| `firework` | silbido + estallido + crepitar (el estallido cae en `at` + 0,7 s) |
| `riser`, `whoosh`, `cloth`, `shot`, `impact`, `drone`, `splash`, `tear`, `boom`, `shatter` | subida, barridos, tela, disparo, golpe, motores, agua, desgarro, cañón, ruptura |

Música de dominio público ya probada (Wikimedia Commons): himno soviético y «The Star-Spangled Banner» por la
US Navy Band. Otras para EE. UU.: «Battle Hymn of the Republic» (USAF Band, 114 s), «The Stars and Stripes Forever»
(US Marine Band, 214 s). `tools/beats.py <audio> --offset <o>` da los golpes y los tramos fuertes/suaves.

## Escenas listas (`sets.*`): planos completos para copiar

Cada plano se ve aislado con `showcase.html?only=sets...`. Para reutilizarlo: copiar su bloque de `scene.json`
y cambiar las láminas.

| escena | sovereign-reel (URSS) | sovereign-usa (EE. UU.) |
|---|---|---|
| medallas con foco que entra y sale | `sets.s01-medals` | `sets.sovereign-usa.s01-medals` |
| bandera sobre la capital + escuadrillas | `sets.s02-flag-skyline` | `sets.sovereign-usa.s02-flag-skyline` |
| habitación: ventana viva → radio → foto → retrato → cartel | `sets.s03-room` | `sets.sovereign-usa.s03-room` |
| pueblo ante el monumento | `sets.s04-workers` | `sets.sovereign-usa.s04-rally` |
| soldado contra el águila | `sets.s05-soldier-eagle` | `sets.sovereign-usa.s05-gi-eagle` |
| obrero/a contra la serpiente | `sets.s06-worker-serpent` | `sets.sovereign-usa.s06-riveter-serpent` |
| combate en tinta (uno o dos colores) | `sets.s07-ink-battle` | `sets.sovereign-usa.s07-ink-beach` |
| retrato oval del líder + banderas que suben | `sets.s08-leader` | `sets.sovereign-usa.s08-leader` |
| fábrica con pilar en primer plano | `sets.s09-factory` | `sets.sovereign-usa.s12-assembly` |
| máquina gigante (cañón, acorazado) con sacudida | `sets.s10-railway-gun` | `sets.sovereign-usa.s13-battleship` |
| cielo lleno de bombarderos | `sets.s11-aircraft-crane` | `sets.sovereign-usa.s14-airfield` |
| emblema sobre rayos + tanques | `sets.s12-star-tanks` | `sets.sovereign-usa.s15-roundel-tanks` |
| submarino bajo el agua | `sets.s13-submarine` | `sets.sovereign-usa.s10-submarine` |
| manos con objetos simbólicos | `sets.s14-hands-book` | `sets.sovereign-usa.s11-hands-torch` |
| artillería: dotación y disparo | `sets.s15-artillery`, `sets.s16-artillery-fire` | `sets.sovereign-usa.s17-artillery`, `sets.sovereign-usa.s18-artillery-fire` |
| tablero: contraofensiva | `sets.s17-map-board` | `sets.sovereign-usa.s20-map-board` |
| figura heroica final | `sets.s18-finale` | `sets.sovereign-usa.s22-finale` |
| buque al atardecer con cazas | — | `sets.sovereign-usa.s09-carrier` |
| desembarco desde la lancha | — | `sets.sovereign-usa.s16-landing` |
| izado de bandera en la cima | — | `sets.sovereign-usa.s19-flag-raise` |
| noche de la victoria: reflectores y fuegos | — | `sets.sovereign-usa.s21-victory-night` |
| monumento + rótulo final | — | `sets.sovereign-usa.s23-liberty-title` |

## Láminas que sirven a cualquier nación

En `sovereign-reel/assets/art/`: `room-bg`, `prop-radio`, `prop-frame`, `prop-lamp`, `prop-medallion`,
`family-photo`, `eagle-bird`, `token-eagle`, `star-skyline`, `ocean-waves`. Lista de láminas por plano para una
nación nueva: `kit/arte/LOTES.md`.
