# Contrato de flujos del MCP

Cada entrada del catálogo representa un diseño; sus estilos son variantes del mismo diseño y sus personajes y voces son capacidades independientes. Los adaptadores declaran exclusivamente las capacidades que tienen implementadas y validadas. El backend debe validar cualquier selección y conservarla en la producción; nunca aceptar silenciosamente una opción desconocida. Agregar un estilo o voz a un motor existente debe reflejarse desde el catálogo fuente, sin duplicar la lista en el MCP. La ausencia de una función de capacidad significa que no se admiten selecciones explícitas de ese tipo.

Para añadir un mercado a cualquier plantilla, usa [Incorporar un idioma a un diseño](create-new-idioma-diseno.md).

Los contratos específicos y sus documentos de etapas están aquí:

- [NodeAtlas: noticiero](nodeatlas-noticiero.md).
- [NodeAtlas: Atlas en Movimiento](../../src/templates/nodeatlas/atlas-en-movimiento/FLUJO-MCP.md) y [catálogo de componentes por estilo](nodeatlas-atlas-en-movimiento-catalogo.md).
- [NodeAtlas: mapas satelitales](../../src/templates/nodeatlas/mapas-satelitales/_mapas/FLUJO-MCP.md).
- [NodeAtlas: Atlas Cinemático](nodeatlas-atlas-cinematico.md).
- [NodeNews: Cara a Cara](nodenews-cara-a-cara.md).
- [NodeTech: Rough](nodetech-rough.md).

## Atlas · Neón Geopolítica

El quinto diseño `atlas` tiene un adaptador propio y utiliza el catálogo y el ensamblador del motor compartido. Sus pruebas aisladas cubren el catálogo, creación y contrato de escenas; sigue pendiente una producción real con voz y revisión visual. Consulta [su flujo](nodeatlas-atlas-neon.md).

El flujo común administra la propiedad del trabajo, las etapas, la recuperación y los errores; el adaptador implementa las reglas específicas, la composición y sus límites. La selección de idioma para ediciones posteriores es una capacidad distinta de elegir el idioma del guion original. Solo se anuncia como operación disponible si está realmente conectada y probada en el MCP.

Actualizar estos documentos al cambiar el adaptador, sus capacidades, sus etapas, sus validaciones o sus dependencias. Validar contratos y regresiones, además de una producción real supervisada por diseño antes de declarar el recorrido completo listo.

Las reglas editoriales de publicación se resuelven desde la categoría efectiva del video. En la inspección del servidor, la estrategia activa de títulos de `node_atlas` es `title_alarmista_v1`; este trabajo no cambia esa decisión editorial. Las reglas vigentes se deben consultar al producir, en lugar de fijar ejemplos o hashtags de una categoría en el código del adaptador.
