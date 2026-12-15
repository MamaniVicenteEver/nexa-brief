# lyrics-caution · diseño reproducible

Señalética roja, negra y blanca. Anton condensada con Archivo extendida y Oswald. Barras, cruces, etiquetas y mosaicos; entradas por carácter y barridos horizontales.

Esta ficha se complementa con la [guía común de NodeMotion](../../DESIGN.md). Código del video: `index.html`; configuración: `assets/config.json`. Fuente editable del motor: `index.html`.

## Tipografía y color

Miniatura A: **Anton 400**. B: **Anton 400**. Estilo: `normal`. Las fuentes y combinaciones del video se conservan en el config y CSS originales:

```json
{
  "googleUrl": "https://fonts.googleapis.com/css2?family=Anton&family=Archivo:wdth,wght@62..125,100..900&family=Oswald:wght@500;600;700&display=swap",
  "extended": "\"Archivo\", sans-serif",
  "condensed": "\"Anton\", sans-serif",
  "condensedAlt": "\"Oswald\", sans-serif"
}
```

Paleta declarada por el video:

```json
{
  "colors": {
    "primary": "#C80202",
    "dark": "#000000",
    "light": "#FFFFFF"
  }
}
```

Los tokens complementarios de miniaturas se consultan en `../../design-tokens.json` → `templates.lyrics-caution`. No sustituir estos colores por la paleta de otra plantilla. Los campos dependientes del medio (filtro, contraste, mezcla) pertenecen al config del video; en miniaturas, ajustar el oscurecimiento del fondo sin perder su motivo.

## Composición y miniaturas

A ocupa el centro con hasta cinco palabras en una o dos filas. B admite una frase más larga en hasta cuatro filas. Mantener la paleta en ambas. Fondo independiente de imagen propia o del medio existente, con recorte a sangre y encuadre ajustable. Sin artista; «LETRAS» siempre debajo de la última fila, alineada a su extremo derecho, con el color principal de la plantilla a opacidad completa, al 24,3% en A y al 34,5% en B, con el hueco al 25,2% del original en A y al 28% en B. NODEMOTION queda discreta en la esquina inferior derecha.

![Miniaturas A y B de lyrics-caution](../../docs/previews/lyrics-caution.jpg)

## Movimiento, transiciones y componentes

Señalética roja, negra y blanca. Anton condensada con Archivo extendida y Oswald. Barras, cruces, etiquetas y mosaicos; entradas por carácter y barridos horizontales.

Funciones disponibles en el motor (nombres reales para localizar el comportamiento):

`loadDB`, `applyTheme`, `mulberry32`, `valueNoise`, `makeTile`, `speckle`, `xgridImg`, `measure`, `fit`, `typeChars`, `wipeX`, `div`, `T`, `label`, `xgrid`, `bar`, `decorate`, `buildScene`, `buildMosaic`, `loadLyrics`, `groupScenes`, `pickHero`, `buildTimeline`, `begin`, `sceneAt`, `mount`, `render`, `frame`

Las funciones `loadDB/loadConfig` cargan datos; `loadLyrics` y las funciones `group/buildPlan/buildTimeline` organizan la letra; las funciones `place/build/make` construyen piezas; `frame/render/draw` actualizan el estado. Los nombres que no aparezcan arriba no forman parte de este motor. Conservar su separación al replicarlo.

Keyframes CSS declarados: `hintPulse`.

Transiciones y animaciones CSS registradas en el código:

- `hintPulse 2s ease infinite`

## Receta para replicar

1. Cargar el config activo y los medios relativos; mantener paleta y familias tipográficas anteriores.
2. Seguir la descripción de composición y las funciones de escena. Conservar la semilla para que las elecciones aleatorias se repitan al buscar un tiempo.
3. Mantener los tiempos de transición indicados y los del timeline del código cuando no hay CSS. La entrada de cada palabra sigue `lyrics.json` y el reloj del audio.
4. Adaptar a 16:9 y 9:16 con las reglas originales de viewport; comprobar que la palabra dominante cabe completa.
5. Para miniaturas, usar el renderer compartido y las reglas A/B. Capturar ambas y comparar a tamaño pequeño; verificar también el JPEG final de la opción elegida.

## Miniaturas: revisión de fidelidad

Fuente: Anton 400 normal. Fondo de respaldo #000000; título #FFFFFF; «LETRAS» #C80202. Sin imagen o video de fondo predeterminado: se conserva el color de la plantilla. Las dos opciones comparten estilo y paleta y permiten cambiar imagen o fotograma. Las fuentes de color fijo provienen del CSS original; los colores configurables siguen el config activo.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-caution`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Anton | Anton |
| Peso | 400 | 400 |
| Estilo tipográfico | normal | normal |
- **Roles compartidos:** `{"background": "dark", "foreground": "light", "accent": "primary", "subtitle": "primary"}`.
- **Estilo del renderer:** `caution`.
- **Tratamiento propio:** [thumbnail-style.json](thumbnail-style.json).
- **Dirección A/B:** Tipografía y paleta originales; texto sólido para preservar lectura sobre la imagen o fotograma..
- **Tratamiento de filas:** `{"A": ["solid"], "B": ["solid"]}`.
- **Captura:** `{"phraseMode": "lyrics", "phraseLayout": "build", "phraseBg": "black", "seekApi": "__caution", "settleMs": 900, "frames": {"A": {"seconds": 0.6}, "B": {"seconds": 5.0}}, "label": {"A": {"x": 1180, "y": 640, "color": "#FFFFFF"}, "B": {"x": 1180, "y": 640, "color": "#C80202"}}}`.
- **Referencia visual existente:** [miniaturas](../../docs/previews/lyrics-caution.jpg).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"outro": {"enabled": true, "leadSec": 3}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
