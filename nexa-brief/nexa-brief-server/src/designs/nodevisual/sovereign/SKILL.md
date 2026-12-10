# Sovereign · producción por MCP

Identidad prevista: categoría `node_visual`, diseño `sovereign`, esquema candidato `sovereign-scene-v1`. Tráiler 2.5D por planos y capas, con cámara, transiciones, acabados y música. Los sets de ejemplo son composiciones, no tipos de capa independientes.
Este paquete es una propuesta de flujo; su existencia no demuestra que el catálogo, el adaptador o la creación MCP estén habilitados. Confirma capacidades reales en `v2_list_categories` y `v2_list_designs`; si no están disponibles, informa el bloqueo sin simular un trabajo.

## Recorrido

1. Con el diseño habilitado, consulta las capacidades y restricciones devueltas. Usa las herramientas de catálogo que anuncie el MCP para buscar componentes y recursos, paginar y obtener detalles y contratos de los elegidos. Distingue recursos de componentes y conserva sus IDs, procedencia y licencia. Si el MCP no expone un catálogo o esquema necesario, informa la brecha; no inventes herramientas, parámetros ni accedas a rutas privadas del servidor.
2. Crea con `v2_create_video` y conserva `job_id`; antes de repetir consulta su estado. Sigue `next_tool` y `v2_get_stage_instructions` para investigación, guion, medios y escenas; entrega solo el contrato devuelto. La descripción de etapas y dependencias está en [flow.json](agent-flow/flow.json).
3. Antes del montaje prepara un plan por escena: propósito, duración o anclas, componente/capa, parámetros, recurso y licencia, transición, audio y adaptación por formato. Introducción y cierre son opcionales y se incluyen solo si el encargo los pide o si la historia los necesita; no inventes bloques automáticos.
4. En `processing`, consulta `v2_get_job_status`. Corrige errores en la etapa indicada y usa `v2_retry_job` solo para trabajo recuperable con el mismo ID. Entrega publicación con `v2_submit_publication` cuando el servicio lo solicite.
5. Valida la escena contra su esquema, recursos, solapes y tiempos; inspecciona el centro de cada plano y las transiciones, consola, legibilidad y composición en ambos formatos. Revisa símbolos, banderas y licencias; escucha música y efectos. Personas reales solo con fotografías de archivo de dominio público; evita símbolos extremistas reales y banderas enemigas conforme al motor. La revisión técnica no sustituye la revisión humana. Consulta `v2_get_result` solo al completar y verifica `ready_to_record`, ficha y miniaturas. Grabar y publicar son acciones separadas.

No se declaran idiomas en este paquete. Para una edición, usa el flujo compartido por MCP solo cuando el diseño y locale estén habilitados; conserva hechos, IDs, fuentes y revisión humana. Consulta `CALIDAD.md` y el flujo de producción MCP compartido.

## Capacidades del contrato de componentes

El adaptador `sovereign_external` acepta escenas con `component_schema: sovereign-components-v1`. Además de imagen, texto, bandera, portal y transiciones básicas, expone las capas de cartel y frente: `sunburst`, `rays`, `smoke`, `particles`, `flash`, `star`, `squadron`, `searchlight`, `mapboard` (mapa con flechas en lon/lat y fichas), `extrude` (titular 3D, con fuente china y japonesa `SovereignCJK`), `flames`, `bombs`, `water`, `lens` (prismáticos que muestran otro plano) y `crumble` (derrumbe en trozos); las transiciones `glitch` y `cut`; el acabado `cortometraje`; y en todas las capas `anim`, `sway`, `pivot`, `blend` y ajuste `portrait`. Un video completo de 25 planos y 27 transiciones con estas piezas está cubierto por las pruebas del adaptador.

Las piezas recortables se generan sobre verde croma #00FF00: al subirlas en la etapa de medios el servidor detecta el borde verde y las convierte a transparencia. Las instrucciones de cada etapa (medios, guion, escenas) describen el estilo, la plantilla de petición de imágenes y la fórmula de montaje.

La música es opcional y sale de la biblioteca compartida (`music.asset_id`); sin ella la escena queda muda. Los segundos de `flow.json` son un rango de revisión, no una promesa de duración. Grabar y publicar siguen siendo acciones separadas con revisión humana.
