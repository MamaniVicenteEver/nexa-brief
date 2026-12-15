# subject-spotlight · diseño reproducible

Montserrat sobre degradado azul oscuro. Figura central y palabra gigante de fondo; piedras, aura, chispas, levitación y pulsos de energía vinculados al audio.

Esta ficha se complementa con la [guía común de NodeMotion](../../DESIGN.md). Código del video: `index.html`; configuración: `assets/config.json`. Fuente editable del motor: `index.html`.

## Tipografía y color

Miniatura A: **Montserrat 800**. B: **Montserrat 800**. Estilo: `normal`. Las fuentes y combinaciones del video se conservan en el config y CSS originales:

```json
{}
```

Paleta declarada por el video:

```json
{}
```

La configuración `assets/config.json` sí declara el fondo radial `#5189c4`, `#112339` y `#030712`, palabra gigante `#ffffff` al 30 %, partículas `#b2b8c2`, partículas oscuras `rgba(33,38,46,.85)` y resplandor blanco. La figura se centra a escala 0,70 con escala de grises 1,0. Esos valores son de la configuración predeterminada; la paleta y su encuadre pueden cambiar en otra instancia.

Los tokens complementarios de miniaturas se consultan en `../../design-tokens.json` → `templates.subject-spotlight`. No sustituir estos colores por la paleta de otra plantilla. Los campos dependientes del medio (filtro, contraste, mezcla) pertenecen al config del video; en miniaturas, ajustar el oscurecimiento del fondo sin perder su motivo.

## Composición y miniaturas

A ocupa el centro con hasta cinco palabras en una o dos filas. B admite una frase más larga en hasta cuatro filas. Mantener la paleta en ambas. Fondo independiente de imagen propia o del medio existente, con recorte a sangre y encuadre ajustable. Sin artista; «LETRAS» siempre debajo de la última fila, alineada a su extremo derecho, con el color principal de la plantilla a opacidad completa, al 24,3% en A y al 34,5% en B, con el hueco al 25,2% del original en A y al 28% en B. NODEMOTION queda discreta en la esquina inferior derecha.

![Miniaturas A y B de subject-spotlight](../../docs/previews/subject-spotlight.jpg)

## Movimiento, transiciones y componentes

Montserrat sobre degradado azul oscuro. Figura central y palabra gigante de fondo; piedras, aura, chispas, levitación y pulsos de energía vinculados al audio.

Funciones disponibles en el motor (nombres reales para localizar el comportamiento):

`loadConfiguration`, `hexToRgba`, `fitGiantTitle`, `resolveConfigAsset`, `applyConfiguration`, `initStones`, `drawStones`, `initAuraCanvas`, `updateAndDrawAura`, `loop`

Las funciones `loadDB/loadConfig` cargan datos; `loadLyrics` y las funciones `group/buildPlan/buildTimeline` organizan la letra; las funciones `place/build/make` construyen piezas; `frame/render/draw` actualizan el estado. Los nombres que no aparezcan arriba no forman parte de este motor. Conservar su separación al replicarlo.

Keyframes CSS declarados: `charLevitate`, `pulseEnergy`, `energyRise`.

Transiciones y animaciones CSS registradas en el código:

- `background 0.5s ease`
- `opacity 0.3s ease, color 0.3s ease`
- `charLevitate 4.5s ease-in-out infinite alternate`
- `pulseEnergy 0.3s ease-in-out infinite alternate`
- `energyRise 2s linear infinite`

## Receta para replicar

1. Cargar el config activo y los medios relativos; mantener paleta y familias tipográficas anteriores.
2. Seguir la descripción de composición y las funciones de escena. Conservar la semilla para que las elecciones aleatorias se repitan al buscar un tiempo.
3. Mantener los tiempos de transición indicados y los del timeline del código cuando no hay CSS. La entrada de cada palabra sigue `lyrics.json` y el reloj del audio.
4. Adaptar a 16:9 y 9:16 con las reglas originales de viewport; comprobar que la palabra dominante cabe completa.
5. Para miniaturas, usar el renderer compartido y las reglas A/B. Capturar ambas y comparar a tamaño pequeño; verificar también el JPEG final de la opción elegida.

## Identidad aplicada a miniaturas y promoción

Ficha para `subject-spotlight`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Montserrat | Montserrat |
| Peso | 800 | 800 |
| Estilo tipográfico | normal | normal |
- **Estilo del renderer:** `spotlight`.
- **Referencia visual existente:** [miniaturas](../../docs/previews/subject-spotlight.jpg).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"outro": {"leadSec": 6}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
