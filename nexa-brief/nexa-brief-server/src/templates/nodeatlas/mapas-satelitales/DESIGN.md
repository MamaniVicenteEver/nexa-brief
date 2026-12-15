# Mapas Satelitales · identidad visual

ID `mapas-satelitales` · NodeAtlas, compartido con NodeAtlas_BOL. El mapa es la base de la composición y recibe rótulos, fechas, marcadores, rutas y medios de apoyo. El estilo se selecciona con `estilo` en la escena/configuración; el índice declara `dynamic` por defecto. [Índice de estilos](_mapas/estilos/index.json).

## Estilos

| ID | Intención | Fuente principal | Acento declarado | Formatos |
|---|---|---|---|---|
| `dynamic` | Titulares grandes, banderas con asta y rutas luminosas | Archivo 900 | `#ffd21a` | móvil y escritorio |
| `documentary` | Rótulos contenidos, fechas, fotos y documentos | Montserrat 700 | `#ffd21a` | móvil y escritorio |

Fuentes reales: [dynamic](_mapas/estilos/dynamic.json), [documentary](_mapas/estilos/documentary.json). En ambos, el texto general se declara blanco sobre fondo oscuro; `dynamic` usa `rgba(5,8,12,.85)` y `documentary` `rgba(8,8,10,.92)`. Consultar el JSON para tamaño, color y comportamiento de cada capa.

Las configuraciones declaran estos tamaños de capa antes de las adaptaciones de formato y excepciones. En `dynamic`, `label.size=46`, `year.size=76` y `big.size=230`; en `documentary`, son 30, 58 y 126 respectivamente. Ambos declaran el año rojo `#e3122a`. La unidad es la del renderer; no asumir que equivale a píxeles finales en cualquier resolución.

## Crear una pieza

- **Miniatura o portada, propuesta:** seleccionar una región y un titular breve; conservar la familia tipográfica y jerarquía del estilo elegido. Usar el acento amarillo solo donde corresponda al elemento. Reencuadrar el mapa para conservar contexto geográfico y legibilidad.
- **Intro o promoción:** consultar los componentes disponibles mediante la guía de producción y reproducir sus entradas con el estilo elegido. La composición y los tiempos dependen de las piezas y del episodio; no hay una única duración universal documentada aquí.
- **Formato:** ambos estilos declaran móvil y escritorio. La disposición efectiva depende del formato, de las capas y de sus parámetros. Comprobar las etiquetas y el mapa en cada encuadre.

La precedencia del preset, configuración, escena, formato y parámetros de capa se explica en [estilos de producción](../../../../docs/estilos-produccion.md). Allí también se describe cómo consultar `production-guide` y el contrato de cada componente. Las recetas de portada son propuestas y requieren muestras revisadas; tamaños concretos y tiempos deben obtenerse del componente seleccionado.

## Referencia de demo registrada

[póster de demo](../fronteras-demo/assets/thumbnails/poster.jpg). La pieza refleja el tema y la configuración de esa demo. Para una nueva portada, conserva el lenguaje visual del diseño y ajusta los contenidos y el encuadre al encargo.
