# Escenas · Sovereign

Entrega la escena con el contrato de componentes (`component_schema: sovereign-components-v1`): el servidor la valida, la convierte a la escena nativa y la compila. Consulta el detalle y el ejemplo de cada componente antes de usarlo; si falta uno que necesitas, informa la brecha.

## Escenario y tiempos

- Escenario de 16 x 9 unidades, origen en el centro, y hacia abajo. En vertical (9:16) se ve una franja de unas 5 unidades de ancho: ajusta `portrait` por plano (`x`, `zoom`) y por capa (`x`, `y`, `h`) para que titulares y figuras entren.
- Plano: `t0`/`t1` globales; capas, `anim`, cámara y efectos en segundos locales del plano. Los planos se solapan durante su transición.
- Cámara: `camera.keys` con `x`, `y` (punto mirado), `zoom`, `rot`; `camera.shake` para golpes; `drift` para el vaivén de mano. Cada plano se mueve siempre (empuje lento de 1,03 a 1,12, o travelling).
- `anim` en cualquier capa: claves con `t` y las mismas propiedades en todas (`x`, `y`, `s`, `r`, `o`, `bias`, `bright`, `reveal`). `sway` para vaivén. `depth` da parallax: fondo negativo, figuras positivo.

## Componentes por función

- Base: `layers.image` (fit cover para fondos; fit rect con x, y, h para piezas recortadas; mask, flipX, tint, sat), `layers.image-portrait` (foto de archivo con viñeta), `layers.solid`, `layers.flag` (cloth con emblems hammer-sickle o star-outline), `layers.text`, `layers.text-title`.
- Titulares en relieve: `layers.extrude` (text con \n para dos líneas, font SovereignCJK para chino y japonés, SovereignDisplay para latín y cirílico; color, side, depth, dir, wear). Entrada típica: anim de s 1.25 y o 0 a s 1 y o 1 en 0,35 s, con sacudida de cámara.
- Atmósfera: `layers.sunburst` (fondo de rayos de cartel, x, y en el foco), `layers.rays` (haces de luz), `layers.smoke` (columnas), `layers.particles` (dust, embers con blend add, debris, sparks, bubbles, fireworks), `layers.flash` (fogonazos en instantes), `layers.searchlight`, `layers.water` (mar o puerto con brillos, horizonte en el borde superior del rectángulo).
- Acción: `layers.squadron` (formaciones con asset de avión; groups con from, to, dur, size; planes [[0, 0, 1]] para un solo avión grande), `layers.bombs` (mismos from, to y dur que el avión, con at y count), `layers.flames` (hasta 8 focos [x, y, ancho, alto] sobre la pieza que arde), `layers.crumble` (la pieza se parte en trozos desde at, con region y dir).
- Óptica: `layers.lens` con `shot` (otro plano, `time: local`) o `asset`; lenses con x, y, r del cristal medidos sobre la imagen. Empieza con zoom 4 en el cristal y abre a 1,1.
- Mapa: `layers.mapboard` con bbox en longitud y latitud, groups por nombre de país de Natural Earth (Russia, China, Japan, North Korea...), arrows con path en lon/lat y t0/t1 (pinza: dos o tres flechas hacia el mismo punto), tokens con asset, at, rise y break, y corners para inclinar el tablero.
- Transiciones: `crossfade` (con from o to en null funde desde o hacia un color), `fade` (destello blanco), `whip`, `zoomflash`, `ink`, `startear`, `blinds`, `iris`, `glitch` (fallo de señal, ease linear, 0,25–0,35 s), `cut` (corte seco: t0 y t1 a 0,02 s del golpe), `cover-flag` y `cover-cloth` (telón rojo).
- Acabado: `finish.cortometraje` (película antigua: esquinas de ventanilla, grano, polvo, rayas, temblor y fuga de luz) o `poster`, `noir`, `sepia`; un plano puede corregir su acabado con `finish` (saturation, warmth, contrast, vignette).

## Ritmo

Corta en los golpes de la música. Planos de 2 a 6 s en la parte narrativa y de 0,5 s en el montaje final; entre bloques usa fallo de señal o destello. Varía las transiciones; no repitas la misma dos veces seguidas.

## Revisión

Valida tiempos, solapes y recursos. Inspecciona el centro de cada plano y cada transición en 16:9 y 9:16: titulares completos, piezas sin cortar, ningún texto encima de rostros. Revisa símbolos, banderas y licencias; escucha la música. Personas reales solo con fotografías de archivo de dominio público; sin símbolos extremistas ni banderas del enemigo.
