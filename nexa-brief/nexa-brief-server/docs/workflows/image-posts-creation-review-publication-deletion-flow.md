# Flujo de creación, revisión, publicación y eliminación

## Recorrido desde la interfaz

~~~mermaid
sequenceDiagram
    actor Persona
    participant Web as Web image-posts
    participant API as /api/v1/image-posts
    participant Service as ImagePostService
    participant Store as Repository + Media
    participant Network as Scheduler / redes

    Persona->>Web: Elige categoría, video, estilo, formato
    Web->>API: GET styles / strategies / capabilities
    Web->>API: POST /plans + Idempotency-Key
    API->>Service: construir y validar plan
    Service->>Store: guardar post y referencias
    Store-->>Web: plan, post_id, publication_id
    Persona->>Web: Edita plan con If-Match
    Web->>API: PUT /plans/{plan_id}
    API->>Service: validar revisión esperada y fuentes
    Web->>API: POST /plans/{plan_id}/render
    API->>Service: render review_required=true
    Service->>Store: JPEG + SHA-256 + traza/QC
    Store-->>Web: estado ready_for_review
    Persona->>Web: Revisa texto, fuente, licencia y piezas
    Web->>API: POST /{post_id}/review
    Persona->>Web: Decide publicar o programar
    Web->>API: POST /{post_id}/deliveries
    API->>Service: autoriza cuentas y crea entregas idempotentes
    Service->>Network: scheduler / publish-now
    Network-->>Web: estado, permalink y métricas
~~~

## Recorrido por agente y paquete Rough

El agente usa **/api/v1/agente/images**, protegido por el gateway común:

1. **GET /catalog** o **GET /capabilities** descubre categorías, diseño, formatos y tipos de pieza.
2. **POST /jobs** crea un trabajo con **Idempotency-Key**; **POST /creation-status** permite recuperar una solicitud cuyo resultado de creación no llegó al cliente.
3. **GET /jobs/{job_id}** devuelve estado y próxima etapa; **GET /jobs/{job_id}/instructions** entrega la guía, el esquema JSON y el contexto aprobado previo.
4. **POST /jobs/{job_id}/stages/{stage_id}** entrega una etapa por vez. Rough sigue **research → copy → media → slides → publication**; una etapa repetida con el mismo contenido es idempotente. Una etapa fuera de orden, un cambio de diseño, referencia factual desconocida o cifra sin respaldo se rechaza.
5. Al completar la salida editorial, **POST /jobs/{job_id}/render** construye/recupera el mismo tipo de registro y prepara la pieza para revisión. **GET /jobs/{job_id}/assets/{asset_id}** sirve previews privadas.

En carruseles Rough, el tipo de pieza debe estar soportado por el paquete. El diseño define reglas visuales (por ejemplo, fotografías licenciadas frente a variante tipográfica); no crea un segundo motor.

## Revisión y publicación

Los estados principales del registro incluyen **draft**, **rendering**, **rendered**, **ready_for_review**, **approved**, **scheduled**, **completed**, **partial**, **failed**, **cancelled** y estados de retirada. La aprobación editorial se registra con decisión y revisión concreta: una nueva revisión requiere su propia aprobación.

La generación puede terminar aunque la pieza todavía necesite revisión. La persona comprueba cada texto, hecho y fuente, atribución/licencia, legibilidad, recorte y formatos; aprueba explícitamente esa revisión. Para publicar/programar, **POST /{post_id}/deliveries** exige revisión y acceso a las cuentas. Las claves de idempotencia evitan duplicar una entrega ante reintentos.

Una entrega tiene estados propios: **draft**, **queued**, **publishing**, **published**, **failed_retryable**, **failed_permanent**, **outcome_unknown**, cancelación y retirada. **outcome_unknown** requiere conciliación; no se vuelve a publicar a ciegas. La ruta **/deliveries/{delivery_id}/reconcile** actualiza el resultado remoto sin volver a enviar la publicación.

## Endpoints por tarea

Las rutas siguientes llevan el prefijo **/api/v1**.

| Tarea | Interfaz | Agente |
|---|---|---|
| Catálogo y capacidades | **GET /image-posts/styles**, **/designs**, **/strategies**, **/capabilities** | **GET /agente/images/catalog**, **/capabilities** |
| Crear/revisar plan editorial | **POST /image-posts/plans**, **PUT /image-posts/plans/{plan_id}** | **POST /agente/images/jobs**, **GET /jobs/{job_id}/instructions**, **POST /jobs/{job_id}/stages/{stage_id}** |
| Render y estado | **POST /image-posts/plans/{plan_id}/render**, **GET /image-posts**, **GET /image-posts/{post_id}** | **GET /jobs/{job_id}**, **POST /jobs/{job_id}/render** |
| Revisión/preview | **GET /image-posts/{post_id}/preview**, **GET /image-posts/{post_id}/assets/{asset_id}**, **POST /image-posts/{post_id}/review** | **GET /jobs/{job_id}/assets/{asset_id}** |
| Formatos y campos | **POST /image-posts/{post_id}/format**, **PATCH /image-posts/{post_id}** | — |
| Entrega | **POST /image-posts/{post_id}/deliveries**; **POST /deliveries/{delivery_id}/publish-now**, **cancel**, **reconcile**; **GET /deliveries/{delivery_id}** | No publica sin pasar por el servicio común y su puerta de revisión. |
| Eliminar | **GET /image-posts/{post_id}/deletion-preview**, **DELETE /image-posts/{post_id}** | — |

El router de interfaz requiere sesión y verifica categoría/cuenta. El router de agente usa la credencial del gateway compartido. Los IDs de cuenta recibidos por el cliente no sustituyen esas autorizaciones.

## Confirmación segura de eliminación

La eliminación purga el conjunto de revisiones de un **post_id**; no equivale a ocultar una fila o borrar solo el JPEG actual.

1. La interfaz llama a **GET /{post_id}/deletion-preview**; el servicio presenta título, categoría, revisiones, láminas, activos, destinos remotos y bloqueos, y genera un **snapshot** de confirmación.
2. La persona confirma el snapshot con **DELETE /{post_id}**. Si el registro cambió desde la vista previa, devuelve conflicto y se debe repetir la revisión.
3. Se bloquea la operación si hay render activo, publicación en curso, entrega con resultado desconocido o reintento pendiente.
4. El servicio cancela entregas en cola y solicita la retirada de las ya publicadas antes de purgar la fuente local. Si una retirada requiere acción manual, conserva los datos locales.
5. Comprueba propiedad y hash de los medios de todas las revisiones, purga sus registros y limpia medios/trazas/recursos/trabajos de agente propios. Una colisión de medio compartido detiene la operación para proteger el otro post.
6. La respuesta confirma conteos eliminados. Las cachés fuente compartidas, los motores y los activos de otras publicaciones permanecen.

Las credenciales de plataforma se mantienen en el almacén de conexiones, nunca en la solicitud de eliminación. La interfaz refresca la galería tras una purga confirmada.
