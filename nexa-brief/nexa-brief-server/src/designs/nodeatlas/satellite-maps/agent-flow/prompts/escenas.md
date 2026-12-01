# Escenas MCP

## 1. Plan por segmento

Entrega un segmento por cada segmento del guion, en el mismo orden. Puedes usar el identificador original o `s01`, `s02` y siguientes. Cada uno contiene una lista de movimientos de cámara y una lista de capas. Cada movimiento y capa empieza en una frase exacta de la transcripción, precedida por `@`; puedes indicar la salida con otra frase exacta.

## 2. Piezas y campos

El catálogo adjunto para el estilo elegido define las piezas disponibles, sus campos, tipos, valores permitidos y ejemplos. Usa el identificador de pieza tal como aparece. El servidor rechazará campos desconocidos, tipos incorrectos y piezas que el estilo no admita. No inventes parámetros.

## 3. Geografía

Declara lugares nuevos como nombre y coordenadas `[longitud, latitud]`. Declara regiones nuevas con las formas permitidas por `map.region`; puedes usar un polígono, una unión o una región base recortada. Prefiere lugares y países ya reconocidos por el diseño.

## 4. Estilo visual

Hereda el estilo seleccionado. Conserva legibles los rótulos, evita llenar el cuadro de capas y limita los cambios de encuadre a lo que acompaña el relato. Cada capa debe representar un hecho concreto del segmento.

## 5. Apertura y subtítulos

La apertura y los subtítulos son opcionales. Si los incluyes, elige `proto.intro` o `proto.captions` del catálogo y entrega únicamente sus parámetros declarados. La identidad del canal y las etiquetas de publicación las determina la categoría del video.

## 6. Medios, ventanas y satélite

Una capa fotográfica usa el identificador de una imagen aceptada con crédito y licencia permitida. Para recortes satelitales, usa `satelites` con `pieza: map.satellite`, el id aceptado y `bounds: [longitud oeste, longitud este, latitud sur, latitud norte]`. El mundo ya aparece como fondo; agrega recortes solo cuando ayuden al relato.

Las ventanas son opcionales. Usa `ventanas` con `pieza: proto.media-window`; cada `items` contiene un id aceptado, una frase exacta `at`, una duración de 0.5 a 30 segundos y, si hace falta, una proporción (`16:9`, `4:5`, `9:16`, `1:1`, `3:2` o `2:3`) y un pie corto. Solo se admiten fotos. El servidor construye la ruta y el crédito con los datos de licencia registrados; no incluyas rutas, URLs, créditos manuales ni clips.

## 7. Comprobación

Usa solo anclas que aparezcan en la transcripción. Cada movimiento de cámara y capa debe tener una función narrativa. El servidor valida el plan con el catálogo del estilo antes de iniciar la revisión y comprueba licencias, límites geográficos y medios.
