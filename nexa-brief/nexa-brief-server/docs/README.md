# Documentación del servidor Nexa Brief

Esta carpeta separa decisiones y guías por función para que una persona pueda orientarse sin leer el historial completo. Para publicaciones de imagen, estos documentos son la referencia de mantenimiento:

- [Arquitectura](architecture/image-posts-system-architecture.md): componentes, límites y ejemplo NodeTech / Rough.
- [Datos y permisos](data/image-posts-storage-and-container-permissions.md): entidades, rutas lógicas, perfil, caché y contenedores.
- [Flujo de trabajo](workflows/image-posts-creation-review-publication-deletion-flow.md): creación, revisión, entrega y purga.
- [Reglas para mantener esta documentación](SKILL.md).

## Videos explicativos

- [Arquitectura del sistema de videos](architecture/video-production-system-architecture.md): paquetes, adaptadores, registro, productor y motor compartidos.
- [Datos de videos y ediciones por idioma](data/video-productions-and-language-editions.md): IDs, perfil, revisiones localizadas y estados.
- [Producción y ediciones por MCP](workflows/video-production-and-multilingual-mcp.md): creación, adaptación externa, recuperación y revisión.
- [Crear una categoría o un diseño de video](workflows/create-new-video-category-or-design.md): inspección de una plantilla, capacidades y criterios de aceptación.
- [NodeTech · Prototipo Rough](flujos/nodetech-rough.md): ejemplo del paquete de video más completo.

El paquete de video Rough está en src/designs/nodetech/prototype-rough/ (ID rough). Reutiliza Explainer Kit y es distinto del paquete de imágenes.

## Programación

- [Plan de refactor de Schedule](architecture/schedule-refactor-plan.md): arquitectura, contrato Web/MCP y seguimiento.

## Mapa de la documentación existente

~~~text
docs/
├── README.md
├── SKILL.md
├── architecture/
│   ├── image-posts-system-architecture.md
│   ├── video-production-system-architecture.md
│   ├── schedule-refactor-plan.md
│   └── schedule-ui-v3-reference.html
├── data/
│   ├── image-posts-storage-and-container-permissions.md
│   └── video-productions-and-language-editions.md
├── workflows/
│   ├── image-posts-creation-review-publication-deletion-flow.md
│   ├── video-production-and-multilingual-mcp.md
│   └── create-new-video-category-or-design.md
├── flujos/                 # contratos específicos de productos y diseños
├── investigaciones/        # análisis, evidencia y decisiones fechadas
└── roadmap/                # trabajo pendiente y criterios de retirada
~~~

Las investigaciones son contexto histórico y no sustituyen al código vigente. Se conservan en su ubicación; los documentos nuevos resumen el comportamiento comprobable y enlazan la investigación útil sin duplicarla.

## Dos Rough distintos

El ejemplo de publicaciones de imagen es el paquete **NodeTech / Rough** en **src/designs/nodetech_img/rough/** (ID **image-nodetech-rough**). El paquete de video **Prototipo · Rough** vive en **src/designs/nodetech/prototype-rough/**. Comparten categoría temática, pero son contratos, flujos y motores diferentes. No traslades rutas ni datos de uno al otro.

El paquete de imagen Rough declara actualmente **state: development**; sirve como el ejemplo más completo del flujo por etapas y carrusel, pero esa declaración no equivale a una promoción a producción.
