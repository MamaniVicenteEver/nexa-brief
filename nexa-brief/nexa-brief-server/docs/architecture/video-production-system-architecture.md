# Arquitectura del sistema de videos

Este documento describe el recorrido vigente para producir videos explicativos con diseños reutilizables. No cubre publicaciones de imagen: sus paquetes y contratos están separados. Los manifiestos, adaptadores, routers y motores ejecutables son la fuente de verdad.

## Vista general

~~~mermaid
flowchart LR
    User[Persona] -->|pedido| MCP[Agente cliente MCP]
    MCP -->|herramientas v2| Gateway[Pasarela MCP]
    Gateway -->|API privada /agente| API[API Nexa Brief]
    User -->|web o productor directo| API
    API --> Catalog[Catálogo de video]
    Catalog --> Adapter[Adaptador del diseño]
    Adapter --> Orchestrator[Orquestador común]
    Orchestrator --> Producer[Productor común]
    Producer --> Engine[Explainer Kit compartido]
    Producer --> Profile[Producciones del perfil]
    Showcase[Showcase] --> Registry[Registro de paquetes]
    API --> Registry
    Registry --> Package[Paquete de diseño]
    Package --> Adapter
    Package --> CatalogView[Catálogo Showcase]
    Package --> Localization[Contratos de idioma opcionales]
    MCP -->|contexto y entrega editorial| Editions[Servicio común de ediciones]
    Editions --> Registry
    Editions --> Profile
~~~

El agente que conversa con MCP realiza el trabajo editorial solicitado. El servidor valida las entregas, administra el estado y ejecuta las etapas mecánicas. En la adaptación externa, el contexto llega al agente cliente; el servidor no necesita lanzar un agente editorial.

## Límites de cada parte

| Parte | Responsabilidad |
| --- | --- |
| Paquete en src/designs/<categoría>/<slug>/ | Definición estable, adaptador, flujo, instrucciones, capacidades, catálogo Showcase y localización opcional. |
| Registro y orquestador en src/core/agent/ | Descubrir paquetes, validar manifiestos y etapas, y resolver adaptadores. |
| Adaptador | Conectar reglas y capacidades propias al contrato común; no duplicar productor ni motor. |
| Productor y Explainer Kit | Preparar y validar los datos, generar voz y transcripción, ensamblar escenas y dejar recursos para revisión. |
| MCP y API /agente | Contrato autenticado para consultar catálogo, crear trabajos y entregar etapas. |
| Showcase | Mostrar definición, catálogo y vistas previas mediante el registro compartido. |
| Servicio de ediciones | Congelar identidad de mercado, validar adaptación y generar una revisión localizada. |

El registro de paquetes de video busca design.json en src/designs/<categoría>/<slug>/. Las definiciones heredadas siguen resolviéndose durante la migración. Los paquetes con content_kind igual a image_post no se registran como diseños de video.

## Una definición, varias entradas

El ID público del diseño debe permanecer estable. MCP, Showcase y productor consumen la misma definición; sus catálogos no deben mantener copias editables de capacidades o componentes. Una capacidad solo se anuncia si el adaptador y su contrato la implementan.

Los componentes de escena y su apariencia pertenecen al motor o catálogo registrado. Al crear una variante o añadir idioma, conserva componentes, parámetros, IDs, medios, formatos y reglas visuales. La localización adapta textos y sincronización al nuevo audio; no requiere copiar el motor.

Estilos, personajes, voces e idiomas son capacidades distintas. La ausencia de una capacidad significa que no debe anunciarse.

## Recorridos

**Video original:** el MCP o la interfaz crea un trabajo y entrega etapas editoriales a la API. El productor común genera voz/transcripción cuando corresponde y valida escenas con el esquema del diseño. Preparar el video no lo graba ni publica.

**Edición de idioma:** se identifica un video terminado, se recupera su contexto auditado y un agente externo entrega la adaptación con la revisión de origen. El servicio valida y ejecuta voz, transcripción, alineación, escenas, miniaturas y revisión. Componentes y medios se reutilizan por referencia. La aprobación editorial es humana y separada.

Consulta [producción y ediciones por MCP](../workflows/video-production-and-multilingual-mcp.md), [datos de video](../data/video-productions-and-language-editions.md) y [guía para crear categorías y diseños](../workflows/create-new-video-category-or-design.md).
