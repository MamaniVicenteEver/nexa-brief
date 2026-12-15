# lyrics-ceniza · diseño reproducible

Carbón, hueso y brasa con Playfair Display e IBM Plex Mono. Texto que se revela, cae, se deshace o se evapora; ceniza, motas y viñeta. Movimiento pausado.

Esta ficha se complementa con la [guía común de NodeMotion](../../DESIGN.md). Código del video: `index.html`; configuración: `assets/config.json`. Fuente editable del motor: `../../_tools/lyrics-sad/build/ (sad-common.js + estilo)`.

## Tipografía y color

Miniatura A: **Playfair Display 700**. B: **Playfair Display 700**. Estilo: `normal`. Las fuentes y combinaciones del video se conservan en el config y CSS originales:

```json
{
  "googleUrl": "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@300&family=Playfair+Display:ital,wght@0,700;1,400&display=swap"
}
```

Paleta declarada por el video:

```json
{
  "palette": {
    "charcoal": "#0E0C0B",
    "bone": "#E6E1DA",
    "ashText": "#9A948E",
    "emberText": "#E07A48",
    "ember": "#D9602F"
  }
}
```

Los tokens complementarios de miniaturas se consultan en `../../design-tokens.json` → `templates.lyrics-ceniza`. No sustituir estos colores por la paleta de otra plantilla. Los campos dependientes del medio (filtro, contraste, mezcla) pertenecen al config del video; en miniaturas, ajustar el oscurecimiento del fondo sin perder su motivo.

## Composición y miniaturas

A ocupa el centro con hasta cinco palabras en una o dos filas. B admite una frase más larga en hasta cuatro filas. Mantener la paleta en ambas. Fondo independiente de imagen propia o del medio existente, con recorte a sangre y encuadre ajustable. Sin artista; «LETRAS» siempre debajo de la última fila, alineada a su extremo derecho, con el color principal de la plantilla a opacidad completa, al 24,3% en A y al 34,5% en B, con el hueco al 25,2% del original en A y al 28% en B. NODEMOTION queda discreta en la esquina inferior derecha.

![Miniaturas A y B de lyrics-ceniza](../../docs/previews/lyrics-ceniza.jpg)

## Movimiento, transiciones y componentes

Carbón, hueso y brasa con Playfair Display e IBM Plex Mono. Texto que se revela, cae, se deshace o se evapora; ceniza, motas y viñeta. Movimiento pausado.

Funciones disponibles en el motor (nombres reales para localizar el comportamiento):

`loadDB`, `deepMerge`, `mulberry32`, `lerpStr`, `easeFn`, `div`, `measure`, `canvasText`, `tx`, `duoFilter`, `asStill`, `blurPass`, `noiseTile`, `loadScript`, `linesOf`, `buildTimeline`, `lyricPhrases`, `lyricTimeline`, `enterFx`, `pickTrans`, `preloadMedia`, `mediaSpec`, `mbox`, `kenBurns`, `syncVideos`, `buildScene`, `begin`, `sceneAt`, `mount`, `render`, `frame`, `boot`, `rows`, `footage`, `vignette`, `tint`, `fog`, `letterbox`, `rainFx`, `motes`, `word`, `line`, `lineNested`, `reveal`, `drip`, `crumble`, `smokeOut`, `burnChars`, `typeErase`, `later`, `leave`, `heartbeat`, `ashLayer`, `dark`, `makeTimeline`

Las funciones `loadDB/loadConfig` cargan datos; `loadLyrics` y las funciones `group/buildPlan/buildTimeline` organizan la letra; las funciones `place/build/make` construyen piezas; `frame/render/draw` actualizan el estado. Los nombres que no aparezcan arriba no forman parte de este motor. Conservar su separación al replicarlo.

Keyframes CSS declarados: no declara keyframes CSS; el movimiento se calcula en JavaScript/timeline.

Transiciones y animaciones CSS registradas en el código:

El timeline de JavaScript define los tiempos y las curvas. Usar las funciones de escena y `render/frame`, con el audio como reloj; no convertirlas en animaciones CSS independientes.

## Receta para replicar

1. Cargar el config activo y los medios relativos; mantener paleta y familias tipográficas anteriores.
2. Seguir la descripción de composición y las funciones de escena. Conservar la semilla para que las elecciones aleatorias se repitan al buscar un tiempo.
3. Mantener los tiempos de transición indicados y los del timeline del código cuando no hay CSS. La entrada de cada palabra sigue `lyrics.json` y el reloj del audio.
4. Adaptar a 16:9 y 9:16 con las reglas originales de viewport; comprobar que la palabra dominante cabe completa.
5. Para miniaturas, usar el renderer compartido y las reglas A/B. Capturar ambas y comparar a tamaño pequeño; verificar también el JPEG final de la opción elegida.

## Miniaturas: revisión de fidelidad

Fuente: Playfair Display 700 normal. Fondo de respaldo #0E0C0B; título #E6E1DA; «LETRAS» #E07A48. Medio original por defecto: `assets/media/flames.mp4`; se conserva el medio con una capa negra del 20%. Las dos opciones comparten estilo y paleta y permiten cambiar imagen o fotograma. Las fuentes de color fijo provienen del CSS original; los colores configurables siguen el config activo.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-ceniza`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Playfair Display | Playfair Display |
| Peso | 700 | 700 |
| Estilo tipográfico | normal | normal |
- **Roles compartidos:** `{"background": "charcoal", "foreground": "bone", "accent": "ember", "subtitle": "embertext"}`.
- **Colores de respaldo:** `{"background": "#0E0C0B", "foreground": "#E6E1DA", "accent": "#D9602F"}`.
- **Estilo del renderer:** `ash`.
- **Tratamiento propio:** [thumbnail-style.json](thumbnail-style.json).
- **Dirección A/B:** Tipografía y paleta originales; texto sólido para preservar lectura sobre la imagen o fotograma..
- **Tratamiento de filas:** `{"A": ["solid"], "B": ["solid"]}`.
- **Referencia visual existente:** [miniaturas](../../docs/previews/lyrics-ceniza.jpg).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"outro": {"enabled": true, "sec": 4.0}, "transition": {"overlapSec": 0.7, "weights": {"burn": 3, "blur": 1.5, "fade": 1.2, "ink": 1.2, "flash": 0.8}}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
