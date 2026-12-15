# Holograma Mundos · diseño

La configuración activa en `assets/config.json` declara `void #08090C`, `night #14151B`, `white #F4F2FB`, `ink #0E0C18`, rojo `#EE0A2B`, violeta `#46108A`, pálido `#E6E6EC` y luces `h1 #9A8AF4`, `h2 #A4E8F2`, `h3 #B69EF4`, `h4 #6C76F0`, `h5 #DDE7FF`. La misma configuración declara Anton para los roles `condensed` y `wide`, y carga Noto Sans KR 700/900. Cada escena puede alterar su apariencia; revisar su composición antes de trasladarla a una portada.

Variante de Holograma. Misma materia (seda holográfica, relleno holo dentro de las letras, contornos gigantes, barras, siluetas) con **mundos** de fondo y una línea de tiempo explícita que replica la referencia escena por escena.

## Mundos (bg)
void (negro azulado) · holo (seda holográfica animada con pliegues en diagonal, WebGL con respaldo 2D) · red (radial) · redflat (rojo plano #EE0A2B) · purple (degradado #10011E a #460B89) · violet · pale · ice (blanco hielo) · split (negro y rojo, parámetro cut) · media.

## Tipografía
Anton para la condensada y, con inclinación sintética, para la «extendida» (fw, scaleY 1,5 y relleno protegido contra el recorte del itálico). Noto Sans KR 900 para el coreano (fk).

## Línea de tiempo
`config.timeline[]`: { t0, t1?, type, bg, trans, p } por escena. Tipos: `intro`, `compose`, `outro` (v1/v2 según `config.outro.version` o `?outro=`).
Tiempos de corte medidos a 30 fps sobre la referencia (`work/tools/cuts.json`). El estribillo 2 (89,3 a 115,2 s) y el verso 2 (141,5 a 152,8 s) se generan repitiendo el estribillo 1 y el verso 1 con el desfase medido, como en el original. La Demo conserva esta coreografía y sus frases estáticas en `assets/config.json`. Al crear un prototipo, el servidor copia esa configuración y sustituye en el JSON del proyecto los textos de cada escena por palabras temporizadas de la transcripción elegida; ajusta el cierre a la duración del audio y omite texto cuando no hay palabras para ese instante. El motor compartido normaliza y reproduce ambas líneas de tiempo sin alterar el JSON fuente de la Demo.
`compose` dibuja `p.els` (text, rep, col, box, img, media, shape, orn, lab, ring, diag, dots, flash) con posición normalizada, relleno, entrada, tiempo (`at`, `to`) y movimiento (`mv`, `zm`, `rv`). Contrato completo en el comentario de components/worlds.js.
Tamaño del texto por **ancho** (`maxw`): fracción del ancho del cuadro que ocupa en la referencia.

## Arte
`img` usa las imágenes propias de assets/media/art como máscara (relleno holo, white, ink, color o gold) o tal cual (raw). `tone: "gold"` tiñe un objeto plateado. Medios en video: `look: "tint"` (escala de grises multiplicada por un color) o duotono holográfico.

## Movimiento
Entradas: cut, slide, stamp, glitch, spread, scatter (letras salteadas), words (palabra por palabra con tiempos `wt`), fade, wipeL/R/U/D, pop, rise. `sweep` rellena un contorno con un barrido. Cortes secos entre escenas, como la referencia; los glitches van en los elementos.
Reloj del motor (seek determinista). Sin Date.now ni azar sin semilla.

## Intro, cierres y miniatura
Intro = apertura real (emblema, silueta de perfil en seda, título y artista). Outro v1 = palabra gigante holográfica y tarjeta de marca (160 a 163 s). Outro v2 = tarjeta y seda final hasta el corte a negro (161 a 175 s). Miniatura: fotograma de 12 s («THE BADDEST» sobre la fila de siluetas).

## Límites conocidos
Sin arte de personajes ni logotipos (siluetas y emblemas propios). Objetos 3D y efectos finos aproximados. Vertical 9:16 legible pero sin recomponer. Coreano leído de los fotogramas.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-hologram-worlds`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Anton | Anton |
| Peso | 400 | 400 |
| Estilo tipográfico | normal | normal |
- **Roles compartidos:** `{"background": "void", "foreground": "white", "accent": "h1"}`.
- **Estilo del renderer:** `lyrics-hologram`.
- **Tratamiento propio:** [thumbnail-style.json](thumbnail-style.json).
- **Dirección A/B:** Renderer de Holograma (layout hologram). A: título en la condensada con relleno holográfico y ecos en contorno, como «THE BADDEST» sobre la fila de siluetas (12 s del video). B: fotograma del video en la ventana con marco iridiscente. Fondo: fotograma del video con la capa negra común al 20 %..
- **Tratamiento de filas:** `{"A": ["solid", "outline"], "B": ["outline", "solid"]}`.
- **Contorno declarado:** `0.014`.
- **Referencia visual existente:** [tarjeta de la demo](assets/card-poster.webp).
- **Piezas e intros:** [catálogo de componentes](showcase/components.json).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"intro": {"enabled": true}, "outro": {"enabled": true, "version": "v1", "sec": 4.0}, "transition": {"overlapSec": 0.3, "duration": 0.3, "weights": {"cut": 4, "glitch": 2, "holoWipe": 1.5, "flashWhite": 0.8, "shutter": 0.8, "slice": 0.6}}, "anim": {"textIn": "slide", "speed": 1, "intensity": 1}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
