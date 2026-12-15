# lyrics-night-journey · diseño reproducible

Viaje nocturno con Figtree, Noto Serif Display, Alegreya Sans y Newsreader. Luna, túnel, papel y rutas; asignación de escenas, entradas y salidas calculadas sobre el audio.

Esta ficha se complementa con la [guía común de NodeMotion](../../DESIGN.md). Código del video: `index.html`; configuración: `assets/config.json`. Fuente editable del motor: `index.html`.

## Tipografía y color

Miniatura A: **Noto Serif Display 800**. B: **Noto Serif Display 800**. Estilo: `normal`. Las fuentes y combinaciones del video se conservan en el config y CSS originales:

```json
{
  "googleUrl": "https://fonts.googleapis.com/css2?family=Figtree:wght@500;600;800;900&family=Noto+Serif+Display:wdth,wght@62.5..100,300..800&family=Alegreya+Sans:wght@400;500;700&family=Newsreader:opsz,wght@6..72,400..500&display=swap",
  "ui": "\"Figtree\", system-ui, sans-serif",
  "display": "\"Noto Serif Display\", \"Times New Roman\", serif",
  "humanist": "\"Alegreya Sans\", \"Gill Sans\", sans-serif",
  "book": "\"Newsreader\", Georgia, serif"
}
```

Paleta declarada por el video:

```json
{}
```

Los tokens complementarios de miniaturas se consultan en `../../design-tokens.json` → `templates.lyrics-night-journey`. No sustituir estos colores por la paleta de otra plantilla. Los campos dependientes del medio (filtro, contraste, mezcla) pertenecen al config del video; en miniaturas, ajustar el oscurecimiento del fondo sin perder su motivo.

## Composición y miniaturas

A ocupa el centro con hasta cinco palabras en una o dos filas. B admite una frase más larga en hasta cuatro filas. Mantener la paleta en ambas. Fondo independiente de imagen propia o del medio existente, con recorte a sangre y encuadre ajustable. Sin artista; «LETRAS» siempre debajo de la última fila, alineada a su extremo derecho, con el color principal de la plantilla a opacidad completa, al 24,3% en A y al 34,5% en B, con el hueco al 25,2% del original en A y al 28% en B. NODEMOTION queda discreta en la esquina inferior derecha.

![Miniaturas A y B de lyrics-night-journey](../../docs/previews/lyrics-night-journey.jpg)

## Movimiento, transiciones y componentes

Viaje nocturno con Figtree, Noto Serif Display, Alegreya Sans y Newsreader. Luna, túnel, papel y rutas; asignación de escenas, entradas y salidas calculadas sobre el audio.

Funciones disponibles en el motor (nombres reales para localizar el comportamiento):

`loadDB`, `applyTheme`, `mulberry32`, `pickWeighted`, `rgba`, `el`, `setS`, `setV`, `applyFrame`, `buildScreen`, `splitInto`, `loadLines`, `allocate`, `sceneShell`, `makeCard`, `layout`, `render`, `makePath`, `enter`, `exit`, `makeMoon`, `makeTunnel`, `makePaper`, `wavy`, `begin`, `maybeOutro`, `init`, `frame`

Las funciones `loadDB/loadConfig` cargan datos; `loadLyrics` y las funciones `group/buildPlan/buildTimeline` organizan la letra; las funciones `place/build/make` construyen piezas; `frame/render/draw` actualizan el estado. Los nombres que no aparezcan arriba no forman parte de este motor. Conservar su separación al replicarlo.

Keyframes CSS declarados: `grainShift`, `hintPulse`.

Transiciones y animaciones CSS registradas en el código:

- `filter 1.8s ease, opacity 1.8s ease`
- `none`
- `grainShift 0.9s steps(5) infinite`
- `opacity 1.2s ease, filter 1.2s ease`
- `opacity .35s ease !important`
- `hintPulse 2s ease infinite`

## Receta para replicar

1. Cargar el config activo y los medios relativos; mantener paleta y familias tipográficas anteriores.
2. Seguir la descripción de composición y las funciones de escena. Conservar la semilla para que las elecciones aleatorias se repitan al buscar un tiempo.
3. Mantener los tiempos de transición indicados y los del timeline del código cuando no hay CSS. La entrada de cada palabra sigue `lyrics.json` y el reloj del audio.
4. Adaptar a 16:9 y 9:16 con las reglas originales de viewport; comprobar que la palabra dominante cabe completa.
5. Para miniaturas, usar el renderer compartido y las reglas A/B. Capturar ambas y comparar a tamaño pequeño; verificar también el JPEG final de la opción elegida.

## Miniaturas: revisión de fidelidad

Fuente: Noto Serif Display 800 normal. Fondo de respaldo #0B2B4F; título #FFF3DC; «LETRAS» #F0955A. Medio original por defecto: `assets/path.mp4`; se conserva el medio con una capa negra del 20%. Las dos opciones comparten estilo y paleta y permiten cambiar imagen o fotograma. Las fuentes de color fijo provienen del CSS original; los colores configurables siguen el config activo.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-night-journey`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Noto Serif Display | Noto Serif Display |
| Peso | 800 | 800 |
| Estilo tipográfico | normal | normal |
- **Roles compartidos:** `{"background": "night", "foreground": "texttop", "accent": "textbottom", "subtitle": "textbottom"}`.
- **Colores de respaldo:** `{"background": "#0B2B4F", "foreground": "#FFF3DC", "accent": "#F0955A"}`.
- **Estilo del renderer:** `night`.
- **Tratamiento propio:** [thumbnail-style.json](thumbnail-style.json).
- **Dirección A/B:** A: fondo liso del color oscuro de B, con título, artista y LETRAS. B: tarjeta de letra del video con el texto del campo y LETRAS..
- **Tratamiento de filas:** `{"A": ["solid"], "B": ["solid"]}`.
- **Captura:** `{"settleMs": 900, "photoOptions": ["A"], "artistOptions": ["A"], "frames": {"B": {"seconds": 5}}, "label": {"B": {"x": 1180, "y": 640, "color": "#FFFFFF"}}, "phraseMode": "lyrics"}`.
- **Fondos:** `{"A": {"kind": "solid"}}`.
- **Paletas por opción:** `{"A": {"background": "#0B0605"}}`.
- **Referencia visual existente:** [miniaturas](../../docs/previews/lyrics-night-journey.jpg).

La referencia anterior muestra una fotografía de fondo en A, mientras `thumbnail-style.json` declara actualmente `backgrounds.A.kind: solid` y `palettes.A.background: #0B0605`. Tratar esa imagen como referencia histórica y comprobar la salida vigente del renderer antes de aprobar una miniatura nueva.

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"outro": {"leadSec": 8}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
