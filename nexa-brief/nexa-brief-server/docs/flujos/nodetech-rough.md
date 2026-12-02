# NodeTech · Prototipo Rough

El ID público del diseño es rough y su categoría es nodetech. El paquete vive en src/designs/nodetech/prototype-rough/ y reutiliza el motor Explainer Kit. No requiere personaje; el adaptador declara un perfil narrativo fijo. El paquete conserva instrucciones, catálogo Showcase, registro de idioma y reglas de escena sin copiar el motor.

El flujo editorial original cubre investigación y fuentes, guion, medios, voz y transcripción mecánicas, escenas, revisión y publicación. Sus límites, formatos y dependencias se declaran en agent-flow/flow.json y el adaptador separa configuración, investigación, guion, escenas y publicación. Los medios y algunas etapas posteriores pueden procesarse en segundo plano y recuperarse mediante el mismo trabajo.

El contrato declara es-419 como original y ediciones en en-US y pt-BR. La adaptación externa reutiliza la investigación, los medios y los componentes del video; el agente cliente adapta el contenido y entrega la revisión de origen. El servidor valida y genera voz, transcripción, sincronización, escenas y miniaturas. La declaración de idioma no implica que la voz o la edición estén aprobadas.

Para crear una edición externa, el MCP usa v2_find_videos, v2_get_language_context, v2_submit_language_edition y v2_get_language_edition. v2_create_language_edition es el flujo histórico con agente dentro del servidor. La generación no graba ni publica; cada revisión necesita revisión humana.

- [Arquitectura del sistema de videos](../architecture/video-production-system-architecture.md)
- [Datos de videos y ediciones por idioma](../data/video-productions-and-language-editions.md)
- [Producción y ediciones por MCP](../workflows/video-production-and-multilingual-mcp.md)
- [Crear una categoría o un diseño de video](../workflows/create-new-video-category-or-design.md)
