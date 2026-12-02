# Arquitectura del sistema de publicaciones de imagen

## Alcance

Image Posts crea piezas estáticas, carruseles y Reels a partir de planes y fuentes verificables. La web presenta y revisa el resultado. El servicio valida planes, coordina el render, conserva versiones y registra entregas a redes.

Hay dos entradas editoriales que desembocan en el mismo servicio y repositorio:

1. La interfaz trabaja desde un video fuente ya existente y el editor de planes.
2. El gateway de agentes ejecuta un paquete de diseño por etapas; el agente entrega investigación y textos, y el servidor valida, convierte a una publicación, renderiza y solicita revisión.

El motor de imágenes es compartido. Los paquetes describen diseño, estilo, instrucciones y formato; no contienen una copia del renderizador.

## Mapa de componentes

~~~mermaid
flowchart LR
    W["Web · features/image-posts"] --> R["Router image_posts"]
    A["Agente externo"] --> G["Router agent_image_catalog"]
    G --> D["Catálogo de diseños + flow.json"]
    G --> J["ImageAgentJobs · etapas validadas"]
    J --> S["ImagePostService"]
    R --> S
    S --> V["validación, revisión y versiones"]
    S --> E["image-kit · render compartido"]
    E --> M["MediaStoragePort · JPEG/MP4"]
    S --> P["ImagePostRepository"]
    P --> RP["PublicationRepository"]
    RP --> AD["JSON v3 / proveedor configurado"]
    S --> Q["scheduler + publisher"]
    Q --> N["Meta / TikTok"]
    W -->|preview autenticado| R
~~~

La API devuelve referencias de medios; el navegador obtiene los bytes mediante rutas protegidas. El agente recibe la guía y el esquema de la siguiente etapa, envía su salida y consulta el trabajo hasta que el render esté listo para revisión.

## Responsabilidades

| Capa | Ubicación principal | Responsabilidad |
|---|---|---|
| Interfaz | **nexa-brief-web/src/features/image-posts/** | Editor, biblioteca, revisión, formatos, programación y vista de publicaciones. |
| API de la interfaz | **src/presentation/api/routers/image_posts.py** | Sesión, permisos por categoría/cuenta y contratos de publicación. |
| API del agente | **src/presentation/api/routers/agent_image_catalog.py** | Catálogo, instrucciones por etapa, trabajos, entrega de etapas, render y recursos privados. |
| Dominio | **src/core/image_posts/** | Modelos, servicio, repositorio, validación, planes, render, agente, calendario, licencias y borrado. |
| Ensamblaje de datos | **src/adapters/data/publication_factory.py** | Selecciona repositorio, almacenamiento de medios, caché y catálogos. |
| Persistencia | **src/adapters/data/** + puertos de **src/core/ports/** | JSON transaccional, proveedor configurado y objetos multimedia. |
| Diseño | **src/designs/*_img/*/** | Manifiesto, guía, perfil visual, flujo y prompts. |
| Motor compartido | **src/templates/_tools/image-kit/** | Layout, tipografía, bloques, render y control técnico de salida. |
| Catálogos editoriales | **src/core/image_posts/strategies/** y **src/skills/image_posts/** | Estrategias, límites editoriales, estilos y reglas de categoría. |

## Ejemplo de diseño: NodeTech / Rough

La ruta que corresponde a publicaciones de imagen es:

~~~text
src/designs/nodetech_img/rough/
├── design.json
├── SKILL.md
├── carousel_styles.json
├── profiles/
│   └── style.json
└── agent-flow/
    ├── flow.json
    └── prompts/
        ├── research.md
        ├── copy.md
        ├── media.md
        ├── slides.md
        ├── publication.md
        └── carousel/
            ├── copy.md
            ├── media.md
            ├── slides.md
            └── publication.md
~~~

**design.json** fija el ID **image-nodetech-rough**, categoría **node_tech**, motor **image-kit**, perfil de estilo y formatos. **flow.json** ordena **research → copy → media → slides → publication** y declara dependencias. El cargador rechaza dependencias adelantadas o duplicadas, prompts ausentes, enlaces simbólicos y manifiestos que no respeten el esquema.

Este paquete está en estado **development**. Sus capacidades reales se consultan en el manifiesto y en el catálogo; el nombre Rough por sí solo no indica qué funciones están aprobadas para producción.

El diseño de video con nombre parecido está en **src/designs/nodetech/prototype-rough/** y usa el Explainer Kit. No forma parte de esta arquitectura de imágenes.

## Dos recorridos, un servicio

### Interfaz desde video fuente

La interfaz obtiene estilos, estrategias y capacidades. Envía un plan con categoría, video fuente, plantilla, estilo y formato. El servicio guarda un plan versionado y sus referencias de hechos. La persona puede corregirlo con control de concurrencia; después se renderizan JPEG y se sirven por API con autorización.

### Agente externo desde paquete

**/api/v1/agente/images** autentica al agente con el gateway existente. El agente crea un trabajo idempotente, pide instrucciones de la etapa siguiente y entrega únicamente esa etapa. **ImageAgentJobs** valida el esquema, el orden, las referencias a hechos, las cifras y la huella del diseño; rechaza salidas fuera de orden o para un diseño que cambió.

Al completar las etapas, el servicio convierte el resultado a los mismos modelos de plan/publicación, usa el mismo renderer y conserva el mismo control de revisión. El gateway es una API de agente: este documento no presupone una integración MCP adicional.

## Fronteras de seguridad

- La interfaz requiere sesión y autorización por categoría; cada lectura o mutación de una publicación verifica el acceso correspondiente.
- La programación y entrega comprueban la autorización de la cuenta destino.
- La API del agente depende de la credencial del gateway común; no expone credenciales de plataformas en los trabajos.
- Los bytes se localizan con claves lógicas y se comprueba el hash. La resolución física limita rutas al perfil/almacenamiento configurado y rechaza traversal y symlinks.
- La revisión humana es una frontera editorial. Renderizar con éxito no publica ni aprueba una pieza.

## Cambios que exigen actualizar esta guía

Actualiza este mapa si se mueve una responsabilidad, cambia el contrato de alguno de los dos routers, se agrega una capa de almacenamiento, cambia el motor compartido o Rough adopta un flujo/capacidad distinto. La fuente ejecutable de cada contrato está enlazada en la tabla de responsabilidades.
