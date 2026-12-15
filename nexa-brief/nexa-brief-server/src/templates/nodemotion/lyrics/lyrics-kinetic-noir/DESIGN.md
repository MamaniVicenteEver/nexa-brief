# lyrics-kinetic-noir · diseño reproducible

Cinético Noir: tipografía cinética en blanco sobre azul casi negro. Cada frase de la letra ocupa una composición propia, con trazos finos de luz que derivan en el fondo y humo gris ocasional abajo. Se complementa con la [guía común de NodeMotion](../../DESIGN.md).

Referencia visual: video de Klickpin «Vision Journal Ideas Everyone Is Loving» (pin 810999845419237013). Se tomó el lenguaje (tipos pesados, recuadros, barras, inversiones, cortes en bandas), no el audio, el texto ni el fondo.

## Tipografía y color

| Uso | Fuente | Licencia |
|---|---|---|
| `expanded` (pila, marco, caja, intro) | Archivo Expanded Black | OFL |
| `condensed` (barra, cita, resaltado) | Anton | OFL |
| `slab` (eco, subtítulo, outro v1) | Alfa Slab One | OFL |
| `sans` (subtítulos pequeños espaciados) | Archivo variable, peso 800 | OFL |
| `script` (crédito de la cita) | Kaushan Script | OFL |

Colores (`config.colors`): fondo `#05070C`, resplandor `#111726`, tinta `#FFFFFF`, gris de entrada `#7D8698`, cursor `#E5332A`, crédito `#7FD3FF`, humo `#9DA3AE`.

## Cómo se arma el video

1. La letra Whisper se divide en versos (cambio de segmento, mayúscula inicial o silencio) y cada verso largo se reparte en partes equilibradas (`phrase.maxWords`, `maxChars`, `maxSec`).
2. Cada frase elige una composición por peso (`layouts.deck`) entre las que admiten su tamaño, sin repetir las dos últimas. La semilla fija el resultado.
3. Cada palabra entra en su tiempo cantado. Los huecos largos muestran una pausa. Hay intro si la letra empieza después de `intro.minSec` y outro al final.
4. El reloj es `audio.currentTime`. Cada cuadro se dibuja desde el tiempo, sin estado acumulado, así que el seek es exacto.

| Composición | Capacidad | Movimiento |
|---|---|---|
| `bar` | 1-5 palabras, ≤ 26 letras | barra que se abre; texto en diferencia sobre la barra; sale encogiendo |
| `stack` | ≥ 3 palabras | renglones cortos con sangrías alternas; tecleo con mezcla de caracteres |
| `quote` | ≥ 3 palabras | palabras en gris que se encienden; crédito manuscrito |
| `ghost` | 1-2 palabras, ≤ 16 letras | entrada inclinada; dos copias tenues desplazadas |
| `subtitle` | 2-7 palabras | slab tecleada con cursor rojo; resto pequeño espaciado |
| `frame` | 1-4 palabras, ≤ 26 letras | recuadro que se traza; sale borrando letras de derecha a izquierda |
| `box` | ≥ 4 palabras | primer renglón en caja blanca invertida |
| `highlight` | ≥ 4 palabras | palabra cantada en bloque blanco |

Efectos comunes: corte en bandas al entrar cada palabra (0,07 s) y al cerrar la escena (`effects.glitchSec`, 0,18 s). En 9:16 las composiciones reparten el texto en más renglones.

## Vista previa y piezas

Para una miniatura o portada promocional, como propuesta, usar un titular corto en Archivo Expanded Black o Anton sobre el fondo `#05070C`, con tinta blanca, recuadro o barra y el cursor rojo reservado para un detalle. Mantener la jerarquía de las composiciones de la tabla y adaptar los saltos a la orientación. La caja de texto, tamaños y tratamiento final deben comprobarse visualmente; esta propuesta no declara una composición A/B implementada.

`showcase/index.html?only=noir.<pieza>&aspect=16:9|9:16&t=<s>&p=<json>` muestra una pieza suelta. El catálogo de piezas está en `showcase/components.json`. En el video completo, `?t=<s>` congela un instante y `?debug=1` muestra la escena activa.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-kinetic-noir`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

- **Fuente de miniatura:** no hay una entrada propia en design-tokens.json; el constructor usa sus valores de respaldo. Verificar el resultado con el renderer antes de trasladar una fuente de video a la miniatura.
- **Referencia visual existente:** [tarjeta de la demo](assets/card-poster.webp).
- **Piezas e intros:** [catálogo de componentes](showcase/components.json).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"outro": {"leadSec": 0.4, "minSec": 2.8}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
