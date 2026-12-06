# Licencias · frontline-briefing

Todos los medios del video, con su origen y licencia. La ficha de la demo incluye la atribución de los dos planos urbanos.

| archivo | uso | origen | licencia |
|---|---|---|---|
| `assets/song.mp3` | música del demo | Soviet March Extended (pista del video de referencia) (archivo local entregado con la referencia) · terceros (banda sonora de videojuego) | SIN LICENCIA: derechos de terceros. Solo demo interno por pedido expreso; no publicar con esta pista |
| `assets/art/*.webp (39)` | archivo, recortes y maquetas | Láminas generadas para este proyecto (generado; estilos y lotes en _engine/kit/arte/) · Codex image_gen (gpt-6.1-terra, xhigh) | propio (generado con IA para el proyecto) |
| `assets/art/cut-bomb.png` | recorte animado para el plano bombers | imagen adjunta por el usuario, recortada, rotada y reflejada con código | procedencia y licencia de la imagen original sin indicar |
| `_engine/showcase/street-maps/berlin-acercamiento.webp` | cartografía actual de apoyo para el acercamiento al Reichstag | [OpenStreetMap](https://www.openstreetmap.org/copyright), recorte y estilo Frontline | ODbL, © OpenStreetMap contributors |
| `_engine/showcase/street-maps/berlin-spree.webp` | cartografía actual de apoyo en la transición 1941–1945 | [OpenStreetMap](https://www.openstreetmap.org/copyright), recorte y estilo Frontline | ODbL, © OpenStreetMap contributors |
| `_engine/presets/flag-motion.js` y `_engine/tools/bake_flag_motion.mjs` | movimiento de la tela | [FlagWaver](https://github.com/krikienoid/flagwaver), adaptado para precalcular el movimiento | MIT (_engine/tools/flagwaver.LICENSE) |
| `_engine/flags/eeuu.svg` | bandera de EE. UU. | [Wikimedia Commons, Flag of the United States](https://commons.wikimedia.org/wiki/File:Flag_of_the_United_States.svg) | dominio público, según la ficha |
| `_engine/emblems/*.svg` | emblemas de bando (estrella, hoz y martillo, cruz de borde blanco, Cruz de Hierro, corona) | Emblemas SVG (dibujado para el motor) · propio | propio, sin terceros |
| `_engine/vendor/three.module.js, three.core.js, FontLoader.js, TextGeometry.js` | motor 3D | [three.js 0.187](https://github.com/mrdoob/three.js) · three.js authors | MIT (_engine/vendor/three.LICENSE) |
| `_engine/vendor/topojson-client.min.js` | lectura de países | [topojson-client](https://github.com/topojson/topojson-client) · Mike Bostock | ISC |
| `_engine/vendor/countries-50m.js` | países del globo y tinta de territorio | [world-atlas (Natural Earth 1:50m)](https://github.com/topojson/world-atlas) · Mike Bostock / Natural Earth | ISC; datos Natural Earth en dominio público |
| `_engine/textures/earth-8k.jpg, earth-europe.jpg` | relieve del globo | [Gray Earth with Shaded Relief, Hypsography, Ocean Bottom and Drainages 1:10m](https://www.naturalearthdata.com/downloads/10m-raster-data/10m-gray-earth/) · Natural Earth | Dominio público |
| `_engine/fonts/AlfaSlabOne-400.ttf` | rótulos y títulos | [Alfa Slab One](https://fonts.google.com/specimen/Alfa+Slab+One) · JM Solé | SIL Open Font License 1.1 |
| `_engine/fonts/BarlowCondensed-700.ttf` | rótulos y títulos | [Barlow Condensed](https://fonts.google.com/specimen/Barlow+Condensed) · Jeremy Tribby | SIL Open Font License 1.1 |
| `_engine/fonts/BigShoulders-900.ttf` | rótulos y títulos | [Big Shoulders](https://fonts.google.com/specimen/Big+Shoulders) · Patric King | SIL Open Font License 1.1 |
| `_engine/fonts/BlackOpsOne-400.ttf` | rótulos y títulos | [Black Ops One](https://fonts.google.com/specimen/Black+Ops+One) · James Grieshaber, Eben Sorkin | SIL Open Font License 1.1 |
| `_engine/fonts/OpenSans-700.ttf` | rótulos y títulos | [Open Sans](https://fonts.google.com/specimen/Open+Sans) · Steve Matteson | SIL Open Font License 1.1 |
| `_engine/fonts/Oswald-700.ttf` | rótulos y títulos | [Oswald](https://fonts.google.com/specimen/Oswald) · Vernon Adams y colaboradores | SIL Open Font License 1.1 |
| `_engine/fonts/PermanentMarker-400.ttf` | rótulos y títulos | [Permanent Marker](https://fonts.google.com/specimen/Permanent+Marker) · Font Diner | Apache License 2.0 |
| `_engine/fonts/SpecialElite-400.ttf` | rótulos y títulos | [Special Elite](https://fonts.google.com/specimen/Special+Elite) · Astigmatic | Apache License 2.0 |

## Música

La pista es la del video de referencia y se usa porque se pidió así para el demo. Es música de videojuego con derechos de terceros y no tiene licencia. El demo no se puede publicar con esta pista. Para publicar, cambiar `assets/song.mp3` por música con licencia (por ejemplo, la interpretación de dominio público de la US Navy Band que usa sovereign-reel) y volver a ajustar los tiempos de `assets/story.json` a sus golpes.

## Láminas generadas

39 imágenes en `assets/art/`, generadas con Codex (image_gen, gpt-6.1-terra, esfuerzo xhigh) para este proyecto, una sesión por imagen. Personas inventadas, sin texto ni marcas de agua, sin esvásticas, runas ni águilas reales. Los estilos y el asunto de cada lámina están en `_engine/kit/arte/` (`ESTILO-*.txt`, `LOTES.json`), y el registro de sesiones en `work/arte/sesiones.txt`.

## Emblemas

Los emblemas de bando son SVG propios en `_engine/emblems/`. El bando enemigo usa la cruz de borde blanco y la Cruz de Hierro; no hay esvásticas en el video, a diferencia de la referencia.
