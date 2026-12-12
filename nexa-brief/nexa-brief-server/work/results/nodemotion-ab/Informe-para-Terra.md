# Informe para Terra

12 de diciembre de 2026 · Alfred · Prompt 2

La recuperación de miniaturas terminó en las nueve demos. Agenda muestra **50 pendientes | 9 listas para grabar | 0 listas para publicar**. Ocho demos tienen Grabar habilitado en Studio. **Mono conserva un bloqueo independiente: HyperFrames no está habilitado para su ID.** Su JPG A y portada WebP sí están recuperados. Esta diferencia debe resolverse con validación del motor en el Prompt 3; el contador de Agenda expresa preparación del contenido y todavía no refleja esa restricción del grabador.

Trabajo realizado por SSH en `/home/alfred/Projects/Git-Projects/nexa-brief`, rama `refactor/mcp-design-skills-flow`, base `89750742`, perfil Profesional v3. Se conservaron las ediciones presentes en el checkout, sin commit ni push. Se leyeron los AGENTS aplicables; el checkout no contiene DEPLOY.md ni el nuevo target deploy. La vista verificada fue `http://192.168.20.5:3000/programacion`. Se reinició únicamente `nexa-brief-api-dev` cuando una recarga quedó esperando solicitudes antiguas; terminó saludable. No se reconstruyeron ni recrearon los contenedores de producción.

**Estado por demo**

| Demo | Draft | Selección y versión del JPG A | Agenda | Studio |
| --- | --- | --- | --- | --- |
| Editorial | `8f55dc1f704b` | A · `69949923ed1a41d253cd` | Lista | Preparada; Grabar habilitado |
| Kinetic | `93c8c868d545` | A · `2f83c1eaf1deabb9606c` | Lista | Preparada; Grabar habilitado |
| Trendy | `1e54192dd9a2` | A · `8b4938cdda44297531e9` | Lista | Preparada; Grabar habilitado |
| Dynamic | `ac702cc85287` | A · `460331e6d0e35a17d82a` | Lista | Preparada; Grabar habilitado |
| Urban | `4971a4c6f1d4` | A · `d0f20e724ef421050510` | Lista | Preparada; Grabar habilitado |
| Sports | `ba3eb69534c2` | A · `a34a9c47dbbac9ade018` | Lista | Preparada; Grabar habilitado |
| Breaking | `65163c438637` | A · `f9d8ae26f48c3db9fc5d` | Lista | Preparada; Grabar habilitado |
| Pulse | `c0d1c1a6ca2c` | A · `b9256beeed886c3265ac` | Lista | Preparada; Grabar habilitado |
| Mono | `c9f205e5c004` | A · `0da3f2bd67b80566a82a` | Lista | Preparada; HyperFrames sin habilitar |

La comprobación antes/después confirma los mismos detalles de publicación, entradas, URL de preview, estado y job_id en las nueve demos. Sus opciones A/B y la selección final A coinciden con el inventario inicial. Se conservaron **83 capturas antiguas con sus mismos SHA-256**: seis demos tenían cinco rutas por destino; Breaking, Pulse y Mono tenían una ruta común. No se retiraron archivos. También se verificaron sin cambios las **35 sesiones de revisión comercial**, incluidas su revisión, aprobación, huella y calidad.

La prueba de selección B en Editorial se guardó en Profesional y después se restauró A. No se grabó esa demo ni se eligieron cuentas de publicación. La portada siguió siendo A y su archivo no cambió. Los originales de imágenes, fuentes, medios, motores y grabaciones existentes se conservaron.

**Flujo implementado y contratos**

- Preparar un original crea/reutiliza el JPG de A y convierte esos mismos píxeles a WebP para la tarjeta. Los WebP están versionados en `.system/cache/template-posters/<template-id>/`; `current.json` identifica A, el draft y el JPG con su hash. No se escriben imágenes en src.
- `ThumbnailSet.option_fingerprints` versiona A y B por separado. El agregado `fingerprint` sigue disponible para el contrato de preview y la lectura de rutas antiguas. Se incluyen texto, diseño, renderer, configuración, motor y recursos/fuentes de la opción. Editar B no invalida el JPG válido de A. Los archivos nuevos son `<versión-de-opción>-A.jpg` o `-B.jpg`.
- La admisión comprueba preview, preparación, copias de los cinco destinos, selección y aprobación editorial cuando corresponde. El JPG deja de ser un requisito previo. Antes del pipeline de video se valida y reutiliza la captura vigente o se genera únicamente la elegida. Las capturas iguales concurrentes comparten un candado. Los JPG antiguos permanecen en disco.
- Studio, Agenda y MCP llegan al mismo `draft_recording.admit`, `drafts.can_render`, `start_render` y `run_render`. La aprobación de una promo comercial sigue ligada a la revisión y huella persistidas. Las demos originales mantienen su regla independiente.
- Se corrigieron los decoradores de `select_thumbnail` y `update_thumbnail_option`: reciben el objeto Draft y extraen su draft_id. También se registró el candado `promo-original-*` que el almacén JSON rechazaba antes.
- Una edición de A en un original renueva su captura y luego la portada. Una elección de B conserva la portada A. El editor ofrece **Guardar selección A/B**, también después de grabar.
- En un video ya grabado, guardar la selección o editarla prepara/reutiliza el JPG elegido y conserva `rendered`; no vuelve a ejecutar el pipeline de video. La publicación toma la selección vigente del borrador, sin depender de la miniatura antigua del job.
- Antes de invocar el conector, cada entrega guarda `thumbnail_snapshot`: draft, opción, versión, archivo, SHA-256 y capacidad usada. Los reintentos reutilizan esa instantánea y comprueban sus bytes. YouTube normal recibe el JPG; Instagram y Facebook reciben una portada de la orientación correspondiente, derivada sin recortar el texto cuando hace falta. Shorts y TikTok conservan su capacidad de portada desde el video: no se simula una subida de JPG.
- Las preferencias de publicación de originales v2/v3 se guardan en el documento del perfil `template_originals.publication`. Los publish.json incluidos en las plantillas quedan como defaults de lectura. Esto corrige el PermissionError observado al guardar una selección desde el contenedor, sin cambiar permisos del repositorio.
- Los listados de Studio conservan los manifiestos de proyectos ya existentes; la hidratación de las demos comparte una lectura de recursos y corre fuera del bucle de eventos. Las lecturas dejan de reescribir opciones. Un error de recursos en otro proyecto no oculta la demo. Los plazos del guardado A/B y de la preparación idempotente de requisitos se ajustaron a 60 segundos.

**Puntos principales del código**

Las rutas siguientes son relativas a `nexa-brief/` en Alfred.

| Archivo | Responsabilidad |
| --- | --- |
| `nexa-brief-server/src/core/drafts.py:200` | Admisión sin exigir JPG previo |
| `nexa-brief-server/src/core/drafts.py:527` | Listado e hidratación de Studio sin escrituras de lectura |
| `nexa-brief-server/src/core/drafts.py:774` | Selección/edición A/B y guardas corregidas |
| `nexa-brief-server/src/core/drafts.py:973` | Captura elegida antes del primer frame y vínculo con la tarjeta A |
| `nexa-brief-server/src/core/draft_thumbnails.py:75` | Rutas por versión independiente de opción |
| `nexa-brief-server/src/core/draft_thumbnails.py:569` | Huellas de texto, diseño, motor y recursos |
| `nexa-brief-server/src/core/draft_thumbnails.py:907` | Captura validada, caché y coordinación por imagen |
| `nexa-brief-server/src/core/draft_thumbnail_delivery.py` | WebP de A y preparación de la miniatura por entrega |
| `nexa-brief-server/src/core/template_original.py:238` | Defaults y preferencias de publicación del perfil |
| `nexa-brief-server/src/core/schedule/models.py:90` | Contrato thumbnail_snapshot |
| `nexa-brief-server/src/core/schedule/engine.py:262` | Instantánea antes del conector y comprobación de integridad |
| `nexa-brief-server/src/config/template_manifest.py` y `src/presentation/api/routers/templates.py` | Portada del perfil mediante la ruta segura de assets existente |
| `nexa-brief-server/src/adapters/catalog/repository.py` | Consumo de la portada A en el catálogo |
| `nexa-brief-server/src/adapters/data/json_store.py` | Candados de originales y capturas |
| `nexa-brief-web/src/features/studio/components/record/DraftThumbnailPicker.tsx` | Guardado explícito y edición posterior a la grabación |
| `nexa-brief-web/src/features/studio/components/sandbox/PrototypeActions.tsx` | Habilitación sin exigir URL de captura |
| `nexa-brief-web/src/features/studio/api/studio-service.ts` y `src/features/templates/api/templates-service.ts` | Plazos de las operaciones A/B y requisitos |

Se conservaron los cambios previos de `draft_recording.py`, el adaptador NodeMotion de Schedule y las herramientas MCP. No se creó otro productor ni otra entrada de renderizado.

**Pruebas y límites de la verificación**

Primero se construyó un espacio de código aislado en `/tmp/nexa-ab-isolated`, con persistencia temporal y sin conectores reales. Se probaron Promo Editorial y Letras Caution antes de recuperar Profesional.

| Prueba | Resultado |
| --- | --- |
| Borradores, miniaturas, ejecución, transporte, integración y contrato de Agenda | 174 aprobadas en la primera suite integrada |
| Regresiones de originales, perfil y flujo A/B tras corregir la exportación | 44 aprobadas |
| Última regresión de admisión, selección posterior al render y listado sin escrituras | 41 aprobadas |
| Suite ampliada de miniaturas y borradores durante el ajuste de listado | 59 aprobadas |
| Web: preparación de miniaturas, selección única y disposición de Grabar | 3 archivos aprobados |
| Web ampliada con revisión de Promos | 26 aprobadas, 3 fallos en promo-sandbox, detallados abajo |
| Contratos adicionales de NodeMotion/MCP/YouTube y renderer Editorial | 42 aprobadas, 1 fallo de expectativa SVG, detallado abajo |

Estos conteos tienen casos repetidos entre ejecuciones; no deben sumarse como un total de pruebas distintas. Los registros completos están en `evidencias/tests/`. No se declara que toda la suite del repositorio esté verde.

Se ejecutó el capturador SVG real para A, A otra vez, B y B otra vez. La segunda petición de cada opción mantuvo el mismo archivo, hash y mtime. Se comprobó además en regresión que editar B conserva la versión A y que dos solicitudes concurrentes no generan dos JPG.

| Caso aislado | A nueva | A reutilizada | B nueva | B reutilizada | Evidencia |
| --- | --- | --- | --- | --- | --- |
| `lyrics-caution` | 3.720 s | 0.023 s | 3.620 s | 0.021 s | SHA-256 y mtime idénticos en cada reutilización |
| `promo-editorial` | 1.173 s | 0.215 s | 0.998 s | 0.215 s | SHA-256 y mtime idénticos en cada reutilización |

Después se ejecutó **HyperFrames real** con un trabajador, dos segundos de Editorial y dos de Caution, cada uno en 1920×1080 y 1080×1920. FFprobe confirmó dos segundos y una pista de audio en los cuatro MP4. Los clips están en `evidencias/render-aislado/`. Esta prueba comprueba ejecución breve; no sustituye la auditoría visual y de sincronía de un video completo del Prompt 3.

La publicación se ejecutó contra un conector simulado usando el motor real de cola: se verificó que el JPG y la versión B quedan guardados antes de la llamada y que cambiar A/B después de grabar no llama de nuevo al pipeline. También se verificaron las capacidades de YouTube normal, Shorts, TikTok, Instagram y Facebook. No se enviaron videos a cuentas reales.

`git diff --check` pasó en los archivos revisados. La API de desarrollo terminó `running/healthy`; su health informó `auto_publishing=false`. Los renders y capturas fueron secuenciales. Las muestras de memoria disponible fueron 4754 MiB antes y 4392 MiB después de cerrar las vistas temporales; swap pasó de 3840 a 4069 MiB. No se hizo una prueba prolongada de fugas ni se detuvieron procesos ajenos.

**Cómo reutilizar el flujo**

1. En Studio, preparar la demo original genera A y su portada de tarjeta. Repetir para la misma versión reutiliza el JPG.
2. Elegir o editar A/B y pulsar Guardar selección A/B. B puede previsualizarse sin JPG mientras el video aún no está grabado. Editar A del original actualiza la portada al terminar la captura.
3. Grabar directamente o programar desde Agenda/MCP. La admisión es la compartida; la captura elegida se asegura antes del primer frame. Mantener las aprobaciones editoriales de los proyectos comerciales.
4. En un video grabado, cambiar la elección y guardarla para preparar su publicación. Se conserva el video; cada entrega registra qué opción/versión se utiliza.

El procedimiento aplicado a los originales existentes y su inventario están en Alfred bajo `nexa-brief-server/work/results/nodemotion-ab/`: `recover.py`, `before.json`, `after.json`, `recovery.log`, `agenda.json` y `final-verification.json`. La recuperación no elimina archivos y exige el perfil Profesional v3. Los archivos de antes/después y el resultado final también se entregan en `evidencias/`.

**Bloqueos y trabajo para el Prompt 3**

- **Mono:** `HyperframesAdapter.supports_niche` rechaza su ID porque `requires_lyrics=True` y `promo-mono` falta en `HF_VALIDATED_LYRICS_TEMPLATE_IDS`, definido en `nexa-brief-server/src/adapters/recorder/infrastructure/hyperframes_adapter.py:155`. Studio muestra «HyperFrames aún no está habilitado para esta plantilla». Se mantuvo el registro de validación existente. Verificar reloj, imagen, audio y sincronía en ambas orientaciones antes de habilitarlo; alinear también esta capacidad en el inventario de Agenda/MCP. Su estado de miniatura A y WebP es correcto.
- En la captura de Mono se observó además el fallback básico por un fallo al cargar el renderer de miniaturas del navegador. Su JPG fue generado y validado por el renderer real del servidor. No se determinó si ese fallo del navegador persiste fuera de la carga inicial; repetirlo durante la auditoría.
- Los **50 proyectos comerciales** siguen pendientes. El adaptador clasificó 29 por aprobación de la revisión vigente, 16 sin sesión editorial, 2 por comprobaciones técnicas pendientes, 2 por preview/preparación incompletos y 1 con el mensaje de miniatura inválida. `evidencias/agenda.json` contiene IDs, títulos y razones por proyecto. En ese último caso el mensaje del adaptador es una clasificación; contrastar la huella de aprobación y las rutas para determinar la causa primaria.
- El usuario SSH no pudo leer `resources/videos/59cd474d/source.mp4` de otro proyecto (directorio con permisos 770 y propietario/grupo distintos). Se conservó sin cambiar permisos. Comprobar la identidad efectiva del proceso que lo consume antes de recuperar ese proyecto.
- En la revisión web quedaron tres fallos en `promo-sandbox.test.tsx`: contenido de revisión/correcciones, recursos visuales y banda sonora, y reemplazo de un recurso por su slot. Se registraron sin reescribir el trabajo de revisión de Promos que ya estaba en la rama.
- `test_promo_editorial_thumbnails.py::test_editorial_renderer_keeps_copy_short_and_never_adds_lyrics_labels` encuentra dos nodos de texto adicionales sin data-role antes de title/brand. No se modificó el renderer SVG para satisfacer esa expectativa. Revisar el contrato visual en la auditoría. No se ejecutó una comparación completa de esos cuatro fallos contra el árbol inicial; se documentan como observados, no como una suite inicial certificada.
- La carga inicial de requisitos/recursos de algunos diseños continúa costando decenas de segundos en este host. Se corrigieron los plazos y el bloqueo del bucle de eventos en las rutas tocadas, pero sigue pendiente el análisis general del almacén y de los previews de video.

**Capturas entregadas**

Portada A de Editorial, con A restaurada al terminar:

![Portada A en Studio](studio-portada-a.jpg)

B guardada en el perfil durante la prueba; después se restauró A:

![Selección B en Studio](studio-seleccion-b.jpg)

Las nueve demos en Agenda:

![Nueve demos listas en Agenda](agenda-nueve-filas.jpg)

También están `agenda-nueve-demos.jpg` con el contador naranja, `portadas-a.jpg` con la galería, las capturas individuales de Studio y `studio-promo-mono-bloqueo.jpg`. Los WebP A utilizados por el catálogo están en `evidencias/portadas/`. `studio-checks.json` recoge las observaciones; algunos valores preview=false corresponden a capturas tomadas mientras el iframe todavía estaba cargando, no a una certificación de fallo del video. Los proyectos y sus medios deben auditarse completos en el Prompt 3.
