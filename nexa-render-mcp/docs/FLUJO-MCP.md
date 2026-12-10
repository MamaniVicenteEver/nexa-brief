# Flujo y reglas del MCP

Este documento describe el código integrado en el servidor; la nueva pasarela está activa y todavía requiere pruebas de producción reales. Las herramientas v1 y v2 comparten almacenamiento, autorización y backend. Los nombres de esta guía corresponden a la interfaz inglesa v2.

```mermaid
flowchart TD
    A[Cliente MCP] --> B[Autorización y permisos]
    B --> C[Límite de llamadas por usuario]
    C --> D[Consultar categorías y diseños]
    D --> E[Elegir diseño y capacidades disponibles]
    E --> F[Comprobar cuotas y crear trabajo]
    F --> G[Investigación y fuentes]
    G --> H[Guion y reglas narrativas]
    H --> I[Generar voz y transcripción]
    I --> J[Entregar medios y licencias]
    J --> K[Plan de escenas del diseño]
    K --> L[Composición y revisión técnica]
    L --> M{¿El diseño requiere paquete?}
    M -->|Sí| N[Preparar y validar publicación y miniaturas]
    M -->|No| O[Contenido listo para revisión humana]
    N --> O
    I -. Fallo recuperable .-> P[Consultar estado y reintentar]
    J -. Preparación asíncrona .-> P
    L -. Fallo recuperable .-> P
    P -. Recuperar la etapa afectada .-> Q[Reanudar voz, medios o revisión]
```

## Reglas comunes

- El acceso requiere autorización y el permiso adecuado: `video:read` para consulta y `video:create` para las entregas. El servidor aplica el límite de llamadas configurado para cada usuario.
- El consentimiento rechaza claves y solicitudes caducadas, permisos no concedidos y recursos de otro servidor. Los códigos de autorización y tokens de renovación son de un solo uso; el token de acceso queda vinculado a este MCP.
- La creación comprueba límites diarios y de trabajos simultáneos antes de llamar al backend. Las dos versiones comparten un bloqueo por usuario y por base de datos para que solicitudes simultáneas no eludan esas comprobaciones en trabajadores locales.
- La pasarela reserva el intento antes de crear la producción y reutiliza su clave al reintentar. El backend compatible guarda esa clave en el registro inicial y devuelve la misma producción si ya terminó de prepararla; si la preparación quedó a medias, responde `ERR_NEEDS_REVIEW`. Un rechazo en el primer intento solo libera la reserva si una consulta interna confirma que no se creó producción. Los límites de esta recuperación están en [RECUPERACION-CREACION.md](RECUPERACION-CREACION.md).
- Los trabajos y alias públicos son opacos; cada consulta comprueba el propietario. La pasarela solo admite las rutas de backend autorizadas y enmascara excepciones no previstas.
- El backend valida cada entrega y solo permite operar en la etapa correspondiente. Investigación, guion y escenas se serializan por trabajo; los medios y procesos en segundo plano tienen controles de propiedad y recuperación.
- Los estilos, voces, personajes, duraciones, componentes y restricciones dependen del adaptador. Una capacidad solo se ofrece cuando el diseño la declara; una selección desconocida se rechaza.
- En v2, las claves estructurales de escenas y sus rutas de error se traducen según el diseño del trabajo. Los parámetros nativos de cada componente e IDs se conservan; si falta un contrato de traducción conocido, la operación falla en lugar de enviar datos ambiguos. Las instrucciones principales ya están en inglés, pero algunas reglas dinámicas y detalles de validación aún pueden estar en español; el contenido editorial solicitado conserva su idioma.
- La validación automática comprueba estructura, estados, recursos y condiciones técnicas. La revisión humana debe confirmar hechos, fuentes, licencias y composición antes de aprobar el contenido.
- La preparación del paquete no graba ni publica el video. Esas operaciones siguen separadas y requieren la instrucción correspondiente.

## Herramientas principales v2

1. `v2_list_categories` y `v2_list_designs`: descubrir diseños y sus capacidades.
2. `v2_create_video`: crear el pedido y obtener su identificador público.
3. `v2_get_stage_instructions`: consultar las instrucciones y límites de la etapa actual.
4. `v2_submit_research`, `v2_submit_script`, `v2_submit_media`, `v2_submit_scenes` y `v2_submit_publication`: entregar las etapas que solicita el diseño.
5. `v2_get_job_status`, `v2_get_progress`, `v2_retry_job` y `v2_get_result`: consultar avance, recuperar errores y obtener el resultado.
6. `v2_search_atlas_components` y `v2_get_atlas_component`: consultar las piezas disponibles de Atlas en Movimiento antes de entregar escenas.
7. `v2_request_media_upload`: pedir URLs de subida para imágenes que el asistente generó o tiene en local. El asistente envía cada archivo con `PUT` (PNG, JPEG o WebP, hasta 10 MB; el PNG conserva la transparencia de los recortes `cut-`) y después entrega el elemento en `v2_submit_media` con `upload_id` y `generated: true` en lugar de `url`. Cada subida pertenece a un usuario y a un pedido, acepta un solo archivo y caduca a los 30 minutos. Una entrega admite hasta 40 MB de archivos subidos.

En `v2_submit_media`, los clips admiten `start_seconds` y `end_seconds` para cortar una ventana de hasta 20 segundos de una película larga cuando el diseño lo permite (Frontline acepta Wikimedia Commons e Internet Archive además de Pexels y Pixabay).

El flujo exacto y las excepciones de cada plantilla están documentados en `nexa-brief-server/docs/flujos/`.
