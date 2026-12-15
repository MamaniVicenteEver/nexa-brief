# Identidad visual en Alfred

El MCP publica `v2_get_visual_identity`. La herramienta usa la API de identidad visual de Nexa Brief con los permisos de lectura del cliente. La API reúne los diseños registrados, sus fichas `DESIGN.md`, las recetas de piezas y, cuando se solicitan, los catálogos de componentes existentes. [Contrato de la API](../../nexa-brief/nexa-brief-server/docs/roadmap/identidad-visual-api.md)

## Consultas

| Consulta | Argumentos de `v2_get_visual_identity` |
| --- | --- |
| Todas las categorías y sus plantillas | `{}` |
| Una categoría | `{"category_id":"node_tech"}` |
| Una plantilla | `{"category_id":"node_tech","template_id":"rough"}` |
| Lista de categorías | `{"category_ids":["node_tech","node_atlas"]}` |
| Lista de plantillas | `{"template_ids":["rough","atlas-en-movimiento"]}` |
| Cruce de ambas listas | `{"category_ids":["node_tech","node_atlas"],"template_ids":["rough","atlas-en-movimiento"]}` |
| Un estilo de Atlas con sus componentes | `{"category_id":"node_atlas","template_id":"atlas-en-movimiento","style_id":"v3-cine","format":"16:9","include_components":true}` |
| Receta de banner de Rough | `{"category_id":"node_tech","template_id":"rough","piece":"banner","platform":"youtube","variant":"v4"}` |

En MCP, `include_components=true` añade los componentes. En HTTP, el parámetro equivalente es `componentes=true`. Omitir el parámetro o enviarlo con valor `false` excluye los campos de componentes. En los listados, `detail=true` amplía las fichas sin activar componentes.

## Actualización del 15 de diciembre de 2026

La versión `20261215-v1` actualizó API y MCP. El checkout activo de Alfred tenía cambios locales y aún carecía de `deploy.py`. Las imágenes se construyeron a partir de las que estaban activas, incorporando los archivos de identidad visual y los puntos de integración en ambos servicios. Compose conservó los montajes, los puertos y la configuración efectiva de los servicios. Antes de recrearlos se comprobaron los trabajos de API y MCP, los flujos de agenda, las grabaciones próximas y las tareas editoriales.

| Servicio | Imagen instalada | Etiqueta de reversión |
| --- | --- | --- |
| API de producción, puerto 8002 | `sha256:5913f46e5ad7633d7f090be328914232965415e840f8b7fe3221b173cf315968` | `nexa-visual-api:before-20261215-v1` |
| MCP de producción, puerto 8780 | `sha256:b5be27ec2626dc9f6925a0db9e5f8f9813a62302c4ae86c0c86b941134a773da` | `nexa-visual-mcp:before-20261215-v1` |

Las pruebas directas de producción comprobaron 10 categorías, 70 plantillas, los filtros, el banner V4 de Rough y su receta de miniaturas. Se verificaron los metadatos OAuth y el rechazo de llamadas sin autenticar en el endpoint de MCP. Dentro del contenedor de MCP, un cliente desechable ejecutó llamadas autenticadas por el protocolo MCP contra la API de producción. Probó los filtros de la tabla y obtuvo 388 componentes de Atlas `v3-cine` en 16:9 al solicitarlos. La Web, la API de desarrollo y los cambios locales del checkout conservaron su estado.

## Código y documentación en la rama

La API, el MCP, sus pruebas y las fichas de diseño están en la rama `refactor/mcp-design-skills-flow` de Alfred. El Compose de la API monta el directorio del repositorio `nexa-branding` en `/app/nexa-branding` en modo de solo lectura. Así, la API consulta la fuente de los datos de marca y las recetas del repositorio.

La actualización del 15 de diciembre quedó registrada en este documento. Las etiquetas de imagen de la tabla identifican las imágenes anteriores guardadas en Docker. Antes de reconstruir o recrear servicios, comprueba la configuración Compose activa y los trabajos en curso.
