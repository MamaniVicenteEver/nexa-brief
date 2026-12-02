# Producción de videos y ediciones por MCP

Este es el recorrido operativo compartido. Las instrucciones específicas llegan desde el paquete del diseño; no fijes aquí límites editoriales propios de una categoría.

## Crear un video original

1. **Descubrir:** usa v2_list_categories y v2_list_designs. Comprueba que el diseño esté habilitado y revisa personaje requerido, estilos, voces, formatos y duración. No deduzcas capacidades por el nombre.
2. **Crear:** envía tema, detalles y selecciones declaradas a v2_create_video. Conserva el job_id devuelto. Si se corta la conexión, consulta el estado antes de volver a crear.
3. Sigue `next_tool` y consulta `v2_get_stage_instructions`. Entrega investigación, guion, medios y escenas con sus herramientas `v2_submit_*`. Las escenas usan el esquema y catálogo del diseño.
4. Cuando el estado sea `processing`, consulta `v2_get_job_status`. La voz, la transcripción, la revisión de escenas y la generación de miniaturas pueden ejecutarse en segundo plano.
5. Si el diseño solicita `v2_submit_publication`, entrega el paquete editorial completo con títulos, descripción, capítulos, etiquetas, comentario fijado y las variantes de miniatura que pide el diseño. El servidor valida el paquete y prepara las miniaturas. Sigue el estado después de entregar los textos.
6. Si una entrega tiene errores, corrige esa etapa. Si falla una tarea recuperable, usa `v2_retry_job` con el mismo `job_id` y sigue `next_tool`.
7. Confirma la entrega con `v2_get_result` cuando el trabajo llegue a `completed`. La respuesta `ready_to_record: true` confirma que el video está listo en Plantillas. Comprueba los metadatos y las miniaturas en la ficha. La grabación y la publicación se inician por separado.

Web y productor directo usan servicios comunes. Para producción directa, las rutas /api/v1/explainer/productions administran producciones sin crear un motor por diseño.

## Adaptar un video existente a otro idioma

El agente que conversa con MCP hace la adaptación editorial; el servidor conserva el original y realiza las etapas mecánicas:

1. **Buscar un video propio:** llama a v2_find_videos por título o job_id y continúa con next_offset. La respuesta incluye categoría, diseño, idioma original y estado por idioma.
2. **Consultar el estado:** usa v2_get_language_edition. Interpreta next_action: wait significa seguir el trabajo activo; review, inspeccionar la revisión; ready, reutilizarla; resume, recuperar el trabajo compatible; create, iniciar una edición.
3. **Obtener contexto:** para un locale admitido llama a v2_get_language_context. Usa investigación, hechos, guion, escenas, identidad, estrategias, publicación, fuentes, créditos e instrucciones. No repitas la investigación ni accedas a rutas del servidor.
4. **Adaptar el paquete completo:** preserva hechos, cifras, certeza, atribuciones, IDs de segmentos y componentes. Adapta el diálogo al mercado y longitud del audio; también los rótulos, anclas, capítulos, títulos, descripciones, miniaturas y metadatos. No inventes segundos.
5. **Entregar:** envía el JSON completo mediante v2_submit_language_edition junto con source_revision y source_hash del contexto. El servidor valida esquema, IDs, cifras, anclas y atribuciones.
6. **Seguir la revisión:** consulta v2_get_language_edition hasta job_status completed o failed. Conserva job_id y revision; no dupliques una entrega activa.
7. **Revisar antes de aprobar:** inspecciona voz, subtítulos, sincronización, escenas en 16:9 y 9:16, títulos, descripción, créditos y miniaturas. needs_review requiere resolver observaciones. La aprobación es humana.

Las herramientas externas de idiomas aceptan actualmente en-US y pt-BR. v2_create_language_edition conserva el flujo histórico que puede ejecutar un agente en el servidor; no lo confundas con el flujo externo de contexto y entrega. Otros locales requieren contrato, perfil de mercado y pruebas antes de declararse soportados.

## Recuperación y límites

- Espera trabajos activos. No crees otro para la misma solicitud.
- Reanuda solo cuando el estado permita recuperar; los checkpoints válidos preservan etapas completadas.
- Si source_revision cambia, solicita contexto nuevo.
- No alteres checkpoints, active.json o datos del perfil para aparentar éxito.
- El servidor no graba ni publica al generar una edición.
- Una voz generada o una transcripción técnicamente válida no sustituye la revisión humana.

Consulta [datos de videos y ediciones por idioma](../data/video-productions-and-language-editions.md) y [arquitectura del sistema](../architecture/video-production-system-architecture.md).
