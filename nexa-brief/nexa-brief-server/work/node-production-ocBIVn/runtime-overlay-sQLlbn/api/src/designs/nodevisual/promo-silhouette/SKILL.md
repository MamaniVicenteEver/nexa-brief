# Silhouette Sequence · producción por MCP

Identidad prevista: categoría `node_visual`, diseño `promo-silhouette`, esquema candidato `stencil-timeline-v1`. Secuencia gráfica Stencil de siluetas y créditos, normalmente sincronizada con música; la pista de créditos es independiente de escenas.
Este paquete es una propuesta de flujo; su existencia no demuestra que el catálogo, el adaptador o la creación MCP estén habilitados. Confirma capacidades reales en `v2_list_categories` y `v2_list_designs`; si no están disponibles, informa el bloqueo sin simular un trabajo.

## Recorrido

1. Con el diseño habilitado, consulta las capacidades y restricciones devueltas. Usa las herramientas de catálogo que anuncie el MCP para buscar componentes y recursos, paginar y obtener detalles y contratos de los elegidos. Distingue recursos de componentes y conserva sus IDs, procedencia y licencia. Si el MCP no expone un catálogo o esquema necesario, informa la brecha; no inventes herramientas, parámetros ni accedas a rutas privadas del servidor.
2. Crea con `v2_create_video` y conserva `job_id`; antes de repetir consulta su estado. Sigue `next_tool` y `v2_get_stage_instructions` para investigación, guion, medios y escenas; entrega solo el contrato devuelto. La descripción de etapas y dependencias está en [flow.json](agent-flow/flow.json).
3. Antes del montaje prepara un plan por escena: propósito, duración o anclas, componente/capa, parámetros, recurso y licencia, transición, audio y adaptación por formato. Introducción y cierre son opcionales y se incluyen solo si el encargo los pide o si la historia los necesita; no inventes bloques automáticos.
4. En `processing`, consulta `v2_get_job_status`. Corrige errores en la etapa indicada y usa `v2_retry_job` solo para trabajo recuperable con el mismo ID. Entrega publicación con `v2_submit_publication` cuando el servicio lo solicite.
5. Revisa cada escena y transición, extremos y golpes de música, tipografía, contraste y créditos completos. 16:9 es el formato validado del motor; 9:16 es experimental y requiere composición y escalas de créditos propias. No declares vertical aprobado sin revisar visualmente y resolver colisiones. La revisión técnica no sustituye la revisión humana. Consulta `v2_get_result` solo al completar y verifica `ready_to_record`, ficha y miniaturas. Grabar y publicar son acciones separadas.

No se declaran idiomas en este paquete. Para una edición, usa el flujo compartido por MCP solo cuando el diseño y locale estén habilitados; conserva hechos, IDs, fuentes y revisión humana. Consulta `CALIDAD.md` y el flujo de producción MCP compartido.

Los segundos fijados en `flow.json` son valores de revisión redondeados de muestras existentes, no una promesa de duración disponible; la creación permanece deshabilitada hasta validar el productor nativo. Los límites numéricos del flujo son candidatos de integración, no una certificación del motor.
