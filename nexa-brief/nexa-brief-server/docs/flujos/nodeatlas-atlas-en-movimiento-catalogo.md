# Atlas en Movimiento: componentes por estilo

## Fuente y alcance

La selección se construye en cada consulta desde el catálogo de Showcase para el estilo y formato pedidos. Solo se publican entradas de componente cuyo `data.native_name`, `id` y `name` coinciden. Esa identidad señala un contrato canónico del registro nativo de Atlas; alias, demos independientes y componentes de otros motores quedan fuera.

El registro local inspeccionado tiene 118 componentes con esquema y demo JSON. En la consulta del 28 de noviembre de 2026, `v4-atlas`, `v2-mando` y `v3-cine` exponen los 118; `clasico` expone 111 porque Showcase oculta `header.date`, `label.country`, `label.landunit`, `legend.front`, `statement.jump`, `statement.title` y `year.big`. En los cuatro estilos, las listas coinciden entre 9:16 y 16:9. Showcase parte de 379 entradas y, al incorporar el registro nativo, devuelve hasta 388 filas; el número mayor incluye aliases y otros contratos, no 388 componentes Atlas canónicos.

Esta cuenta confirma registro, esquema, ejemplo JSON y disponibilidad declarada por estilo. No equivale a una prueba visual de cada componente ni a una promesa de que todos sean apropiados para cualquier historia. La revisión de escena y la validación del motor siguen siendo necesarias.

## Interfaz del adaptador

`catalog_index(service, style_id, orientation=..., query=..., family=..., offset=..., limit=...)` devuelve una página breve con tipo, familia y resumen. `limit` acepta de 1 a 50 y por defecto es 24; `offset` comienza en cero. La búsqueda no distingue mayúsculas y busca en el tipo y resumen. El índice no incluye campos ni ejemplos.

`catalog_detail(service, style_id, component_type, orientation=...)` devuelve el contrato completo de una sola identidad disponible, con campos, tipos, opciones, límites y descripciones seguras. Los nombres de argumentos anteriores siguen aceptándose por compatibilidad; las respuestas conservan las claves del contrato existente. Rechaza aliases, tipos no registrados y componentes ocultos por el estilo o formato. La entrega de escena valida con el mismo catálogo de Showcase; para `src`, acepta solo IDs de medios entregados, y para campos `place`, coordenadas válidas o nombres declarados en `lugares`.

El brief de escena mantiene el catálogo de contratos completo para los clientes existentes. Las herramientas de búsqueda y detalle están implementadas en la copia de revisión y permiten consultarlo bajo demanda; no se debe retirar el catálogo del brief hasta verificar que todos los clientes usen las herramientas nuevas.

## Contrato de API y MCP

En esta copia aislada, las funciones de página y detalle están conectadas al router interno protegido y a las dos superficies MCP. El cliente solo puede consultarlas cuando el trabajo propio está en la etapa `escenas` esperando entrada. El brief sigue incluyendo todos los esquemas para compatibilidad.

```text
GET /agente/jobs/{production_id}/catalogo-piezas?query=&familia=&offset=0&limit=24
GET /agente/jobs/{production_id}/catalogo-piezas/{tipo}
```

Ambas rutas deben:

1. Resolver el trabajo con la misma comprobación de propiedad (`origin == "agente"`) que las demás rutas de producción.
2. Usar el diseño, `estilo` y `style_revision` guardados en el registro. Consultar cada catálogo una sola vez para `9x16` y `16x9`, e informar en la página solo la intersección de tipos para que el plan valga para ambos formatos de revisión. El detalle devuelve el contrato público de la pieza por formato.
3. Comparar la revisión actual con `style_revision` del trabajo; si cambió, devolver el error de estilo existente y pedir una nueva selección.
4. Llamar a `catalog_index` en la ruta de página y a `catalog_detail` en la ruta de detalle. Limitar `query` a 100 caracteres, `offset` a un entero no negativo y `limit` a 1–50. Nunca aceptar `tipo` que no exista en el estilo elegido.
5. Devolver únicamente los objetos públicos del adaptador; no devolver datos `data`, rutas, URLs de vista previa ni ejemplos con hechos de demos.

La pasarela MCP expone dos lecturas pequeñas en v1: `buscar_componentes_atlas(job_id, query?, familia?, offset?, limit?)` y `consultar_componente_atlas(job_id, tipo)`. En v2 están disponibles `v2_search_atlas_components(job_id, query?, family?, offset?, limit?)` y `v2_get_atlas_component(job_id, component_type)`. Las respuestas mantienen la estructura JSON de las rutas; v2 traduce los nombres públicos conocidos y conserva los contratos por formato anidados. En las instrucciones de `escenas`, el modelo debe primero buscar familias o palabras, consultar el detalle de los tipos elegidos y entregar después el plan habitual. No se requiere cambiar el formato del plan ni la validación de escena.

Las rutas y herramientas pasaron pruebas en la copia de revisión y aún no están desplegadas. Se conservan los esquemas en `brief(..., "escenas")` por compatibilidad. El endpoint de Showcase público no sustituye estas lecturas: no aplica la propiedad del trabajo ni revisa que su revisión de estilo siga vigente.
