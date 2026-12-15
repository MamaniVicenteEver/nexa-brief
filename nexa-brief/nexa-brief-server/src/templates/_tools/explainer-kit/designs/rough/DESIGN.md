# Diseño `rough` · canal **PROTOTIPO** (nombre provisional)

> Tecnología, innovación y creación, dibujadas a mano.

Rough explica inventos, software y decisiones de ingeniería con la apariencia de un cuaderno técnico. Los diagramas, comparaciones y anotaciones convierten procesos difíciles de ver en una secuencia fácil de seguir. Una foto tratada ayuda a reconocer el objeto y el acento lima señala el dato o paso decisivo.

## Identidad

- **Todo se dibuja trazo a trazo** con rough.js (líneas temblorosas de marcador), con "hervor"
  (las líneas vibran a 6 fps como animación en papel). Fondo negro con cuadrícula de puntos.
- **Paleta**: negro `#0a0a0b`, blanco hueso `#ededea`, gris `#90918d` y **lima `#c8ff2e` SOLO para lo
  importante** (el dato, la opción elegida, la alarma). Si todo es lima, nada es importante.
- Tipografía: Inter 900 (títulos y letras grandes), JetBrains Mono (rótulos técnicos), Caveat
  (notas manuscritas en lima: comentarios, nombres, "¡aquí!").
- Fotos: B/N (o viradas a lima) dentro de un marco a mano con cintas, con zoom lento.

## Ritmo

- Cada plano se dibuja en 0,6–1,5 s y se borra con un fundido corto: planos de 3–6 s.
- Impacto: `common.punch` / `common.lyric` en lima, `rough.dsky`, `rough.choice` con ✓ en la palabra exacta.
- Bajos: un solo boceto en el centro, nota manuscrita.

## Componentes (líneas)

| archivo | línea | componentes |
|---|---|---|
| `shapes.js` | base | title, icon, photo, annotate (overlay) |
| `ui.js` | diagramas y dispositivos | flow, compare, stack, dsky, rope, gauge, descent, tally, choice, timeline |
| `extra.js` | revisados (IA / videos) | load, network, note, browser, counter… |
| `outro.js` | cierre | outro (automático) |
| `sketches.js` | bocetos para `icon:` | 85+ (ver CATALOG.md) |

## Qué funciona / qué no

- ✓ Diagramas de causa→efecto, comparaciones de escala, dispositivos dibujados.
- ✓ Texto dentro de cajas sin rayado; el rayado lima va detrás y tenue.
- ✗ Texto encima de un rayado fuerte. ✗ Más de un elemento lima por plano.

## Reglas automáticas del diseño (design.json → defaults)

- **Clips**: `clip.layout = "frame"`, `clip.size = 0.92` → centrados, un poco más grandes que las fotos, rótulo
  debajo. En el storyboard no se pone `layout` ni `size`.
- **Duración mínima**: `minDur = {"common.clip": 6}` → el motor alarga el clip a 6 s y corre los beats siguientes.
  Bajar clips de 6–8 s.
- **Overlays**: `overlay = {"endWithScene": true, "min": 2.5, "max": 8}` → una marca sin `dur`/`until` desaparece
  cuando cambia la escena de debajo.
- **Bordes**: El fondo (`#0a0a0b` + puntos) se degrada a `#000` en el 6% de cada borde (`components/_rough.js → frame`).
- Si hay que cambiar uno de estos criterios, se cambia aquí (design.json), nunca video por video.

## Miniaturas estáticas y promoción

El paquete registra A `rough.thumbnailV1`, B `rough.thumbnailV2` y C `rough.thumbnailTabloid` en `src/designs/nodetech/prototype-rough/design.json`. Las intros relacionadas son componentes separados. Las miniaturas se calculan en un lienzo de 1280 × 720; las cajas `[x, y, ancho, alto]` usan píxeles desde la esquina superior izquierda. Los valores efectivos combinan `designs/common/thumbnails.json` con `components/thumbnails.json` de Rough.

| Opción | Idea | Caja de texto | Máximo inicial | Líneas heredadas |
|---|---|---|---|---|
| A | Cartel a mano | `[86, 163, 1108, 410]` | 156 px | 4 |
| B | Texto y foto protagonista | `[62, 157, 600, 412]` | 124 px | 5 |
| C | Dato de impacto y fotografía monocroma | `[52, 168, 766, 495]` | 112 px heredado | 5 |

C declara además `badge_box: [873, 32, 369, 159]`. Los datos editoriales y la paleta efectiva pueden cambiar por episodio; consulta `src/core/explainer/static_thumbnails.py` y `native_covers.py` para la resolución. En una portada promocional propuesta conserva el fondo oscuro, trazo manual, Inter 900 y el lima como acento limitado. Las medidas verticales de esa portada necesitan revisión visual propia.

## Valores predeterminados del motor

Los siguientes valores proceden de [design.json](design.json) → `defaults`. La configuración del episodio puede sustituirlos; confirma los valores efectivos antes de crear la pieza.

- **Paleta por rol:** `bg` #0a0a0b · `bg2` #121314 · `ink` #ededea · `muted` #90918d · `accent` #c8ff2e · `accentInk` #10120b.
- **Fuente principal declarada:** Inter.
- **Fuentes preparadas para medición:** `900 40px Inter`, `800 40px Inter`, `600 20px 'JetBrains Mono'`, `700 30px Caveat`. Los tamaños de carga no definen el tamaño final del titular.
- **Aplicación promocional:** usar los rasgos, contrastes y tratamiento de imágenes de esta ficha. La caja de texto, tamaños, formato y una muestra revisada deben definirse para cada pieza concreta.

## Referencia de demo registrada

[póster de demo](../../../../nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/render/poster.jpg). La pieza refleja el tema y la configuración de esa demo. Para una nueva portada, conserva el lenguaje visual del diseño y ajusta los contenidos y el encuadre al encargo.
