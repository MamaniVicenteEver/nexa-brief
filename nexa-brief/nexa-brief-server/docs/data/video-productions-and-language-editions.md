# Datos de videos y ediciones por idioma

Explica las identidades y ubicaciones de definiciones y resultados. Las rutas físicas son ejemplos; el servidor resuelve el perfil activo y no acepta rutas locales arbitrarias del cliente.

## Identidades

~~~mermaid
erDiagram
    CATEGORY ||--o{ DESIGN : contains
    DESIGN ||--o{ PRODUCTION : creates
    PRODUCTION ||--o{ LANGUAGE_EDITION : has
    LANGUAGE_EDITION ||--o{ REVISION : versions
    DESIGN ||--o| LOCALIZATION_CONTRACT : declares
~~~

| Campo | Significado |
| --- | --- |
| category_id | Identidad de categoría del catálogo de video, como NodeTech. |
| design_id | ID público estable, por ejemplo rough. No es el slug del paquete ni el motor. |
| job_id | ID público con el que MCP consulta un trabajo propio. No es una ruta física. |
| production_id / video_id | Identidades internas de producción; conserva el campo que defina cada API. |
| locale | Idioma/mercado, como es-419 o pt-BR. |
| revision | Versión aislada, como rev-004. |
| source_revision | Huella de los datos fuente congelados para una adaptación. |

No derives IDs de títulos ni rutas desde job_id. MCP valida propiedad; el backend resuelve el registro.

## Definiciones compartidas y datos del perfil

Las definiciones viven en el repositorio:

~~~text
nexa-brief-server/
├── src/designs/<categoría>/<slug>/
│   ├── design.json
│   ├── SKILL.md
│   ├── adapter/
│   ├── agent-flow/flow.json
│   ├── agent-flow/prompts/
│   ├── profiles/
│   ├── showcase/catalog.json
│   └── localization/             # opcional
└── src/templates/_tools/explainer-kit/  # motor compartido
~~~

El video, sus fuentes, guion, medios y escenas viven en la producción del perfil activo. Un ejemplo del layout actual:

~~~text
<NEXA_PROFILE_DIR>/
└── productions/<categoría>/<video-id>/
    ├── assets/
    │   ├── script.json
    │   ├── lyrics.json
    │   ├── storyboard.json
    │   ├── config.json
    │   └── media/
    ├── research.md
    ├── PLAN.md
    ├── BRIEF.md
    ├── publish.json
    └── languages/<locale>/revisions/<revision>/
~~~

El layout puede variar por versión del perfil. Consulta perfil y esquema efectivos antes de diagnosticar rutas. No copies proyectos entre perfiles para documentar el flujo.

## Qué guarda una edición localizada

Cada revisión contiene identidad de mercado, textos, guion, audio, transcripción, alineación, escenas localizadas, publicación, revisión y miniaturas. El original conserva su carpeta e idioma. Componentes y medios se reutilizan; no se copian dentro de cada idioma.

El servicio calcula source_revision a partir de los documentos editoriales originales y de la investigación utilizada. El contexto MCP devuelve source_revision y source_hash. Si la fuente cambia, recupera contexto nuevo y rehace la adaptación; no fuerces una revisión obsoleta.

Las revisiones se guardan bajo languages/<locale>/revisions/<revision>/. El servicio activa el resultado tras sus validaciones. Checkpoints y staging son datos internos de recuperación, no API pública.

## Estado no equivale a aprobación

- queued o generating: trabajo en curso.
- completed: generación mecánica terminada.
- needs_review: hay observaciones que requieren evaluación humana.
- ready: disponible según las puertas del servicio.
- approved: aprobación humana registrada cuando la interfaz ofrece esa acción.
- stale: cambió la fuente; la revisión ya no corresponde al origen actual.
- draft en una identidad de mercado: perfil editorial aún no aprobado.

Consulta v2_get_language_edition para estado, revisión y siguiente acción. Que un locale figure en el catálogo significa que está declarado, no que su voz esté revisada o aprobada. No presentes completed o needs_review como aprobado, grabado o publicado.

## Seguridad y compatibilidad

El API mantiene límites por propietario, perfil y producción. No incluyas secretos, nombres de cuentas reales ni rutas de credenciales. El cliente recibe URLs del contrato, no rutas absolutas del servidor.

Al migrar un diseño conserva category_id, design_id, campos de API y rutas históricas mientras tengan lectores. El registro admite paquetes y definiciones heredadas. Antes de retirar una ruta, verifica el reemplazo y actualiza lectores estáticos y dinámicos. Consulta [ubicación de demos, pruebas y episodios](../ubicacion-demos-pruebas-episodios.md); los contratos ejecutables de ediciones viven en src/core/explainer/editions/ y la skill común de ediciones.
