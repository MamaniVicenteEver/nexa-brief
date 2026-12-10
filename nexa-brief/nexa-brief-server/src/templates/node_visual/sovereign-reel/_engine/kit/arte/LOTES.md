# Lotes de arte estándar (molde de 23 planos)

Cada plano del molde pide las mismas piezas con los mismos nombres. Para una nación nueva se copia esta lista en seis
`LOTE.md` (A a F, uno por carpeta, junto con `COMUN.md` y el `ESTILO.md` de la nación) y se cambia solo lo que va entre
corchetes. Los lotes reales de EE. UU. (`sovereign-usa/work/arte/lote-*.md`) son el ejemplo completo, con los prompts
finales en `informe-*.md`.

Regla de capas: `<escena>-full` (composición, solo referencia) → `<escena>-bg` (fondo limpio) → figuras RGBA en el
mismo lienzo. Los objetos sueltos (fichas, aviones, manos) van RGBA y se recortan con `prep_art.py --crop`.

| lote | archivo | plano | qué pedir |
|---|---|---|---|
| A | `medals-<n>` | s01 | FOTOGRÁFICO: dos condecoraciones genéricas de [la nación] sobre seda de [color], cintas con [colores] |
| A | `skyline-<n>-full/-sky/-city` | s02 | capital de [la nación] al atardecer desde lo alto; `-sky` solo cielo, `-city` RGBA sin cielo. Sin banderas ni aviones |
| A | `token-<n>` | s20 | ficha de juego de mesa: medallón de latón con el emblema de [la nación] sobre pedestal, RGBA |
| A | `flagraise-full/-bg/-men` | s19 | cima en guerra con soldados de [la nación] celebrando; hueco vacío en el centro-arriba para el mástil; SIN mástil ni bandera |
| B | `rally-full/-bg/-fg` | s04 | pueblo en blanco y negro ante [monumento nacional] pintado en el color nacional, banderas lisas |
| B | `gi-full/-bg/-soldier` | s05 | soldado de [la nación] disparando hacia arriba a la izquierda; arriba-izquierda VACÍO (ahí va `eagle-bird`) |
| B | `riveter-full/-bg/-worker` | s06 | obrero/a de [industria nacional] estrangulando una serpiente; SIN banderas enemigas |
| B | `beach-bg` | s07 | campo de batalla casi en blanco y negro, sin personas (fondo de la tinta) |
| B | `ink-gi-a`, `ink-gi-b` | s07 | siluetas planas negras de soldados de [la nación] corriendo, RGBA |
| C | `assembly-full/-bg/-workers` | s12 | línea de producción de [arma insignia] con obreros en primer plano |
| C | `battleship-full/-bg/-ship` | s13 | buque insignia disparando una andanada, con su bandera real si es una nación aliada al canal |
| C | `airfield-full/-bg/-fg` | s14 | aeródromo con mecánicos en primer plano; cielo libre para escuadrillas |
| C | `sprite-<avión>` x2 | s09, s14, s22 | bombardero y caza de [la nación], vista lateral, RGBA, sin fondo |
| C | `tanks-<n>` | s15 | fila de tanques de [la nación] de frente, RGBA, polvo en la base |
| D | `carrier-full/-bg/-ship` | s09 | buque grande al atardecer (portaaviones, crucero o acorazado) |
| D | `sub-<n>-full/-fg` | s10 | submarino bajo el agua, haces de luz; `-fg` RGBA |
| D | `hands-<n>` | s11 | dos brazos alzados con [dos objetos simbólicos], RGBA |
| D | `artillery-<n>-full/-bg/-crew/-sandbags` | s17-s18 | dotación de artillería con rayos de cartel en los colores nacionales |
| E | `fin-<n>-full/-bg/-hero/-troops` | s22 | obrero y soldado señalan el horizonte; industria y tropas al fondo |
| E | `night-bg` | s21 | la capital de noche, cielo despejado para reflectores y fuegos |
| F | `landing-full/-bg/-troops` | s16 | desembarco o asalto visto desde atrás de la tropa |
| F | `liberty-full/-bg/-statue` | s23 | monumento nacional para el rótulo final; mitad izquierda libre para el título |

## Reutilizables sin generar (copiar de `sovereign-reel/assets/art/`)

`room-bg`, `prop-radio`, `prop-frame`, `prop-lamp`, `prop-medallion`, `family-photo` (habitación de s03),
`eagle-bird` (rival genérico, teñir con `tint`), `token-eagle` (ficha rival del tablero), `star-skyline`
(siluetas de fábricas para el plano de la insignia), `ocean-waves` (telón de olas).

## Revisión de cada imagen (antes de `prep_art.py`)

1. Hoja de contactos con fondo a cuadros para ver el alfa real.
2. Sin texto, sin números, sin firmas.
3. Sin símbolos prohibidos ni banderas del bando enemigo (revisar los fondos lejanos: ahí se cuelan).
4. Manos y caras sanas; uniformes de la nación correcta.
5. Capas alineadas con su `-full` (mismo lienzo).
6. Si algo falla: regenerar o tapar con un parche de cielo del mismo fondo (guardar el original como `.orig.png`).

## Piezas sobre verde (Codex no entrega alfa)

Las figuras, vehículos y objetos sueltos se piden «sobre verde croma plano #00FF00 uniforme, sin sombras proyectadas, sin
degradados, sin suelo, con bordes limpios». `gen.sh` toma `specs.json` (`chroma: true`) y `prep_art.py --key` las
recorta. Evitar verdes vivos en el sujeto (cabinas, uniformes claros): se vuelven transparentes.
