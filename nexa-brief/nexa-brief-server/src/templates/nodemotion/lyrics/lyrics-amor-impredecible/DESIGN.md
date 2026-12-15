# lyrics-amor-impredecible · diseño reproducible

Composición romántica y lectura pausada. Serif de contraste y caligrafía según la plantilla; fondos oscuros, cámara suave, desenfoque, bokeh y latidos contenidos.

Esta ficha se complementa con la [guía común de NodeMotion](../../DESIGN.md). Código del video: `index.html`; configuración: `assets/config.json`. Fuente editable del motor: `index.html`.

## Tipografía y color

Miniatura A: **Bodoni Moda 800**. B: **Bodoni Moda 800**. Estilo: `normal`. Las fuentes y combinaciones del video se conservan en el config y CSS originales:

```json
{}
```

Paleta declarada por el video:

```json
{}
```

Los tokens complementarios de miniaturas se consultan en `../../design-tokens.json` → `templates.lyrics-amor-impredecible`. No sustituir estos colores por la paleta de otra plantilla. Los campos dependientes del medio (filtro, contraste, mezcla) pertenecen al config del video; en miniaturas, ajustar el oscurecimiento del fondo sin perder su motivo.

## Composición y miniaturas

A ocupa el centro con hasta cinco palabras en una o dos filas. B admite una frase más larga en hasta cuatro filas. Mantener la paleta en ambas. Fondo independiente de imagen propia o del medio existente, con recorte a sangre y encuadre ajustable. Sin artista; «LETRAS» siempre debajo de la última fila, alineada a su extremo derecho, con el color principal de la plantilla a opacidad completa, al 24,3% en A y al 34,5% en B, con el hueco al 25,2% del original en A y al 28% en B. NODEMOTION queda discreta en la esquina inferior derecha.

![Miniaturas A y B de lyrics-amor-impredecible](../../docs/previews/lyrics-amor-impredecible.jpg)

## Movimiento, transiciones y componentes

Composición romántica y lectura pausada. Serif de contraste y caligrafía según la plantilla; fondos oscuros, cámara suave, desenfoque, bokeh y latidos contenidos.

Funciones disponibles en el motor (nombres reales para localizar el comportamiento):

`escapeHTML`, `icon`, `addDoodles`, `wordSpan`, `row`, `chooseWords`, `render`, `clock`, `boot`

Las funciones `loadDB/loadConfig` cargan datos; `loadLyrics` y las funciones `group/buildPlan/buildTimeline` organizan la letra; las funciones `place/build/make` construyen piezas; `frame/render/draw` actualizan el estado. Los nombres que no aparezcan arriba no forman parte de este motor. Conservar su separación al replicarlo.

Keyframes CSS declarados: `arrive`, `doodle-in`, `bob`, `grain`, `fade`.

Transiciones y animaciones CSS registradas en el código:

- `grain .7s steps(2) infinite`
- `arrive .48s cubic-bezier(.14,.86,.25,1.25) forwards`
- `opacity 1s,filter 1s,transform 1.1s`
- `none`
- `opacity .45s`
- `doodle-in .5s ease-out forwards,bob var(--bob,4s) ease-in-out .5s infinite`
- `opacity .7s ease`
- `fade 1.8s ease-in-out infinite`

## Receta para replicar

1. Cargar el config activo y los medios relativos; mantener paleta y familias tipográficas anteriores.
2. Seguir la descripción de composición y las funciones de escena. Conservar la semilla para que las elecciones aleatorias se repitan al buscar un tiempo.
3. Mantener los tiempos de transición indicados y los del timeline del código cuando no hay CSS. La entrada de cada palabra sigue `lyrics.json` y el reloj del audio.
4. Adaptar a 16:9 y 9:16 con las reglas originales de viewport; comprobar que la palabra dominante cabe completa.
5. Para miniaturas, usar el renderer compartido y las reglas A/B. Capturar ambas y comparar a tamaño pequeño; verificar también el JPEG final de la opción elegida.

## Miniaturas: revisión de fidelidad

Fuente: Bodoni Moda 800 normal. Fondo de respaldo #010101; título #FFFDF8; «LETRAS» #FFFDF8. Sin imagen o video de fondo predeterminado: se conserva el color de la plantilla. Las dos opciones comparten estilo y paleta y permiten cambiar imagen o fotograma. Las fuentes de color fijo provienen del CSS original; los colores configurables siguen el config activo.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-amor-impredecible`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Bodoni Moda | Bodoni Moda |
| Peso | 800 | 800 |
| Estilo tipográfico | normal | normal |
- **Colores de respaldo:** `{"background": "#010101", "foreground": "#FFFDF8", "accent": "#DF1633"}`.
- **Estilo del renderer:** `romantic`.
- **Tratamiento propio:** [thumbnail-style.json](thumbnail-style.json).
- **Dirección A/B:** Tipografía y paleta originales; texto sólido para preservar lectura sobre la imagen o fotograma..
- **Tratamiento de filas:** `{"A": ["solid"], "B": ["solid"]}`.
- **Referencia visual existente:** [miniaturas](../../docs/previews/lyrics-amor-impredecible.jpg).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"outro": {"leadSec": 8}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
