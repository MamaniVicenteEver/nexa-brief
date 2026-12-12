# Plan: publicar videos por partes en TikTok y YouTube Shorts

Fecha: 10 de diciembre de 2026. Estado: investigación y propuesta; **no implementado**.

## 1. Objetivo y resultado deseado

Desde la publicación de un video ya grabado, permitir preparar una serie de clips consecutivos, revisarlos y publicarlos en una o varias cuentas de TikTok y YouTube. El usuario decide el número de partes o la duración deseada, puede ajustar los cortes y conserva el video original.

Ejemplos, suponiendo un video de duración exacta y sin agregar introducciones ni solapamientos:

| Video completo | Elección | Resultado propuesto |
| --- | --- | --- |
| 3:00 | 2 partes | 1:30 + 1:30 |
| 10:00 | 4 partes | 2:30 + 2:30 + 2:30 + 2:30 |
| 10:00 | 5 partes | 2:00 + 2:00 + 2:00 + 2:00 + 2:00 |

Cuando no se indique una cantidad, proponer como punto de partida una duración objetivo de 2:00: calcular `ceil(duración / 120 s)` y repartir de forma equilibrada. Así se proponen dos partes de 1:30 para 3:00 y cinco de 2:00 para 10:00. Es una **propuesta editable**, no una duración obligatoria. Si un destino impone un límite menor, recalcular o pedir que se ajuste la cantidad antes de producir los clips.

## 2. Qué se revisó

- Repositorio en `alfred-server:~/Projects/Git-Projects/nexa-brief`: revisión `e407dee2` del 10-12-2026 y cambios de trabajo existentes. La copia local disponible para este informe estaba en `71781817` y es anterior.
- Se compararon huellas del repositorio con la API activa `nexa-brief-api-1`: coinciden `engine.py`, `models.py`, `queue_repository.py`, el adaptador de YouTube, el adaptador TikTok Direct Post y el puente TikTok Service. No se comprobó que la compilación de la web activa corresponda a todos los archivos fuente revisados.
- Se revisaron solo archivos, documentación y estado técnico; no se publicaron ni generaron videos, ni se accedió a credenciales. Las conexiones reales de redes, sus permisos y la configuración efectiva de cada cuenta no se verificaron.

## 3. Estado actual y brechas

| Área | Ya existe | Falta para una serie |
| --- | --- | --- |
| Formato | Selección de 16:9 o 9:16; la interfaz distingue un vertical de hasta 180 s como elegible para Shorts. | Preparar varias partes y validar la duración y dimensiones **de cada archivo final**. |
| Recorte | El grabador Playwright/FFmpeg puede generar un único clip de TikTok desde el inicio, con `tiktok_clip_duration_seconds` de 61 s por defecto y fundidos. Otros grabadores pueden reutilizar el vertical completo. | División del video completo en N partes consecutivas; editor de cortes y resultados por parte. El clip antiguo no cubre el resto del video. |
| Publicación | Cola común para envíos inmediatos o programados, varios destinos, estados y registro de publicaciones. La API y el servicio TikTok tienen adaptadores separados. | Que una entrada identifique el archivo, textos y resultado de una parte, y que la interfaz muestre la serie y cada destino. |
| Textos | Hay textos por plataforma y un título específico para YouTube Shorts cuando existe. | Título y descripción editables por parte y por destino, con numeración y revisión de longitud. |
| Seguridad de envíos | La cola de publicación inmediata admite clave de idempotencia y el puente TikTok Service la usa para su job. Hay límites de concurrencia global y por cuenta dentro del proceso. | Identidad persistente por parte y destino, orden de serie y reconciliación tras interrupciones o respuestas ambiguas para todas las rutas. |
| Programación | Existe un planificador de cola, con horas en UTC para los videos en el motor examinado. | Programar una serie como conjunto, mostrar zona local, intervalos y progreso; controlar la dependencia entre partes. |
| Historial | La cola y `published_videos` guardan el `job_id`, la cuenta y el ID o URL del post. | `series_id`, `part_id`, versión y orden para agrupar correctamente y poder recuperar cada parte. |

Evidencia principal en el código:

- [Selección de formato e indicación de Shorts](../../../nexa-brief-web/src/shared/components/publish/brand-groups.ts) y [prueba del límite de 180 s](../../../nexa-brief-web/src/shared/components/publish/brand-groups-shorts.test.ts).
- [Recorte inicial de TikTok](../../src/adapters/recorder/infrastructure/playwright_ffmpeg_adapter.py): `_build_tiktok_clip` aplica `-t` sin un inicio alternativo. El valor predeterminado está en [settings.py](../../src/config/settings.py).
- [Motor de publicación](../../src/core/schedule/engine.py): resuelve un archivo y textos a partir del `job_id` y el formato. [El esquema actual](../../src/presentation/api/schemas/schedule_schema.py) no tiene ID de serie ni de parte. El botón actual agrupa progreso y disponibilidad por cuenta en [PublishNowDialog.tsx](../../../nexa-brief-web/src/features/schedule/components/PublishNowDialog.tsx).
- El `queue_repository.py` **del servidor**, más reciente que el local, compara la idempotencia de la publicación inmediata con `(job_id, platform, account_alias, format)`. Su `has_any_entry_for_target` considera el trabajo entero, y la recuperación de videos interrumpidos los marca `failed`; imágenes pueden quedar `outcome_unknown`. La evolución debe hacerse sobre esa versión del servidor.
- [YouTubeAdapter](../../src/adapters/publishing/youtube_adapter.py) ya usa subidas reanudables y puede esperar el procesamiento HD; el decorador de reintentos rodea la operación completa. [TikTok Service](../../src/adapters/publishing/tiktok_service/adapter.py) requiere clave de idempotencia. [TikTok Business](../../src/adapters/publishing/tiktok_business_adapter.py) y [TikTok Direct Post](../../src/adapters/publishing/tiktok_adapter.py) tienen flujos diferentes y no deben tratarse como si compartieran las mismas capacidades.
- El [registro de publicaciones](../../src/core/publish_log.py) admite datos adicionales, pero la publicación actual por cola no guarda identidad de parte. El borrado y las vistas que dependen de `job_id` deben revisarse antes de añadir varias publicaciones del mismo trabajo.

## 4. Restricciones reales de las plataformas

### YouTube Shorts

- En canales estándar, un video cuadrado o vertical de hasta 3:00 cumple la condición de formato para clasificarse como Short. La clasificación final corresponde a YouTube, no a `#Shorts`. La implementación debe comprobar el archivo terminado con `ffprobe`, contando cuadros y duración real; usar un margen configurable al acercarse a 180 s. [Ayuda oficial](https://support.google.com/youtube/answer/15424877?hl=en).
- Un Short de más de 1:00 con una reclamación de derechos activa se bloquea globalmente mientras subsista. Avisar que 1:30 y 2:30 requieren especial atención a licencias y reclamaciones; una licencia guardada no garantiza ausencia de una reclamación. [Ayuda oficial](https://support.google.com/youtube/answer/15424877?hl=en).
- La API acepta `status.publishAt` para videos privados nunca publicados; una hora pasada provoca publicación inmediata. El adaptador actual no pasa `publishAt`: la cola de Nexa espera la hora y luego inicia la subida. Para el MVP, mostrar la hora como **inicio previsto de publicación**, con una posible demora por subida/procesamiento; subir y programar anticipadamente en YouTube es una mejora separada. [Referencia de videos](https://developers.google.com/youtube/data/reference/rest/v3/videos#status.publishAt).
- Las URL en descripciones y comentarios de Shorts no son clicables. La opción «video relacionado» sí muestra un enlace y requiere funciones avanzadas; YouTube explica cómo configurarla en Studio. No prometer que la API actual de Nexa puede asignarla automáticamente. [Enlaces de Shorts](https://support.google.com/youtube/answer/13748639?hl=en); [video relacionado](https://support.google.com/youtube/answer/14075157?hl=en).

### TikTok

- En **Content Posting API / Direct Post**, consultar los datos actuales del creador y el `max_video_post_duration_sec` de la cuenta; mostrar las opciones reales de privacidad e interacción, pedir selección y consentimiento según la guía. La documentación revisada del adaptador Direct Post no muestra esa consulta antes de publicar. La duración, el permiso y las cuotas no deben inferirse de un número fijo. [Creator Info](https://developers.tiktok.com/docs/en/content-posting-api-reference-query-creator-info); [guía de TikTok](https://developers.tiktok.com/docs/en/content-sharing-guidelines).
- Para clientes Direct Post sin auditoría, TikTok documenta visibilidad `SELF_ONLY` y otras restricciones. La misma guía indica que una aplicación destinada solo a publicar para las cuentas de un equipo no es un uso aceptable para Direct Post. Confirmar el caso de uso, auditoría y permisos antes de contar con publicación pública por esta vía. Estas reglas no se trasladan automáticamente a TikTok Business ni al servicio de navegador. [Guía de TikTok](https://developers.tiktok.com/docs/en/content-sharing-guidelines).
- Para Direct Post hay límites de publicaciones que dependen de la cuenta y del cliente; consultar y manejar la respuesta de TikTok sin asumir que cinco publicaciones siempre serán aceptadas. La moderación puede durar más que el tiempo de espera de la aplicación. Guardar el identificador de operación en cuanto exista y reconciliar el estado. [Estado de publicación](https://developers.tiktok.com/docs/en/content-posting-api-reference-get-video-status).
- El servicio de navegador existente y la API Business deben mostrar sus propias capacidades y limitaciones verificadas. No prometer privacidad, publicación pública, programación o recuperación idénticas entre modos; si no se puede determinar una capacidad, mostrarla como desconocida y ofrecer exportación manual.

La guía antigua [social_publishing_guide.md](../../../../nexa-docs/nexa-brief/social_publishing_guide.md) habla de Shorts de menos de 60 s. Actualizarla durante la implementación con fuentes vigentes, sin extrapolar sus otros límites a cuentas o APIs actuales.

## 5. Experiencia propuesta

1. En Biblioteca / ventana «Publicar», agregar **Publicar por partes** para un video ya grabado; mantener intacta la publicación normal.
2. Elegir la grabación completa de origen, preferiblemente 9:16. Mostrar duración, dimensiones y archivo seleccionado. Comprobar explícitamente que el origen no sea solo el clip inicial de 61 s; si se eligió un fragmento, indicarlo. Si solo hay 16:9, ofrecer usar una grabación vertical existente o preparar una versión vertical con encuadre revisable; no recortar automáticamente texto o caras como si fuera seguro.
3. Ofrecer **cantidad de partes** o **duración objetivo**. La propuesta inicial puede usar los 2:00 descritos arriba. El usuario ve el número resultante, duración por clip y posibles incompatibilidades de cada cuenta.
4. Mostrar una línea de tiempo con `inicio → fin`, duración y «Parte 1 de N». Permitir mover límites o escribir tiempos. Cuando haya marcas temporales de transcripción o escenas confiables, sugerir cortes próximos a pausas sin obligar a aceptarlos. Si no existen, usar divisiones equilibradas y edición manual: no inventar cortes semánticos.
5. Revisar antes de generar que las partes cubran el origen completo, en orden, sin huecos ni solapes por defecto. Ajustar un límite mueve el inicio de la parte siguiente. Advertir si se habilita en una versión futura un solapamiento o una exclusión deliberada.
6. Generar de forma explícita, mostrar progreso y permitir previsualizar cada clip con imagen y audio. Presentar texto editable por plataforma y parte, por ejemplo `El tema · Parte 1/5`, respetando límites y sin truncar silenciosamente la numeración. Permitir corregir y volver a generar solo las partes afectadas.
7. Elegir cuentas y privacidad disponible. Permitir publicar una parte, todas en orden o programarlas, con fechas y separación editables por destino. Mostrar de forma clara las partes, cuentas, privacidad y horarios antes de que el usuario confirme el envío.
8. Mostrar una matriz `parte × cuenta`: preparada, en cola, subiendo, procesando, publicada, fallo o resultado por verificar. Cada publicación confirmada tiene su enlace si la plataforma lo ofrece. No marcar toda la serie como exitosa si solo salió una parte.
9. Permitir descargar cada clip para uso manual; especialmente útil cuando una cuenta o modo no permite automatizar el destino deseado. No bloquear la descarga si la publicación falla.

No agregar por defecto introducciones, cierres, CTA, fundidos ni marcas adicionales. Un corte puede comenzar a mitad de una idea: la previsualización y el ajuste manual son parte del producto, no una garantía de edición narrativa automática.

## 6. Diseño técnico propuesto

### 6.1. Serie, partes y destinos

Extender los contratos y almacenamiento existentes; no crear otro sistema independiente de publicación. Modelo lógico:

```text
Series: series_id, job_id, revisión, fuente/versión, duración, formato,
        configuración de división, estado de preparación, fechas
Part:   part_id estable, series_id, índice, total, inicio, fin,
        duración real, identidad/ruta interna del artefacto, estado de preparación
Target: part_id, plataforma, cuenta, revisión aprobada, privacidad,
        textos efectivos, scheduled_at UTC, estado, idempotency_key,
        ID de sesión/job remoto, post_id, URL, error y fechas
```

- Guardar los JSON en el almacenamiento de datos del perfil activo y los medios derivados en el área de medios del mismo perfil, bajo una ubicación administrada vinculada al trabajo; verificar el perfil y la ruta efectivos de la API antes de escribir. No poner MP4 en `data/` ni en el repositorio. La ubicación exacta debe seguir los contratos existentes de almacenamiento del proyecto.
- Identificar la fuente con una versión/huella verificable. Congelar revisión y metadatos al aprobar; si cambia el origen o el corte, invalidar los derivados afectados. Conservar lo ya publicado y su trazabilidad; no modificar archivos de una revisión que ya alimenta entradas activas.
- IDs de parte estables y una clave persistente por operación de **revisión + parte + plataforma + cuenta**. Un nuevo clic o una respuesta HTTP perdida reutiliza la misma operación; una publicación deliberada adicional requiere una acción explícita nueva. Los campos son opcionales para colas antiguas y el comportamiento sin serie sigue igual.
- Guardar el identificador remoto o la sesión tan pronto como el adaptador lo reciba, antes de esperar procesamiento. Si no puede saberse si la plataforma aceptó el envío, usar `resultado por verificar`; consultar el job/sesión o la plataforma y, si no es posible, pedir revisión manual. No afirmar garantía absoluta de «una sola vez» cuando la plataforma no ofrece una identificación recuperable.
- Reutilizar los límites de subida existentes, pero hacer el orden y la adquisición de trabajos persistentes y seguros también ante reinicios o más de un proceso. Los locks `asyncio` del proceso no bastan para garantizar exclusión entre procesos.

### 6.2. Propuesta de cortes y creación de archivos

1. Inspeccionar con `ffprobe` el archivo completo seleccionado: duración real, dimensiones, orientación, FPS, pistas de audio y subtítulos. Rechazar archivo inaccesible o sin duración válida. Validar que la ruta resuelta pertenezca al perfil permitido; la API recibe IDs, no rutas arbitrarias del cliente.
2. Al elegir cantidad N, crear límites equilibrados sobre el eje temporal real, sin perder el principio ni el final. Al elegir duración objetivo, calcular N y equilibrar o permitir que la última parte sea más corta, mostrando qué regla se usa. Verificar N y la duración final contra **todos los destinos seleccionados**.
3. Sugerir desplazamientos únicamente si existen marcas confiables; mantener contigüidad y el límite real de cada destino. Si no hay un punto seguro, informar y dejar la decisión al usuario.
4. Usar FFmpeg con argumentos separados, sin pasar una cadena arbitraria al shell. Para precisión entre fotogramas, preferir recodificar los clips y restablecer timestamps; `-c copy` no garantiza cortes exactos por keyframes. Codificar a un perfil de salida verificado para los destinos, con audio sincronizado y `faststart` cuando corresponda; no forzar una relación de aspecto sin vista previa.
5. Subtítulos quemados viajan en la imagen; para pistas externas o seleccionables, recortar y reajustar sus tiempos o avisar de que no se incluirán. No prometer reconstruir subtítulos si no se dispone de sus fuentes.
6. Crear archivos temporales en el almacenamiento del perfil, validar cada resultado con `ffprobe`, verificar duración, dimensiones, audio esperado y reproducción; solo entonces publicar atómicamente el artefacto final. Si falla o se cancela, limpiar los temporales propios con seguridad, conservar el original y reflejar el error por parte.
7. El servidor tiene FFmpeg y FFprobe 5.1.9 en la API activa. Empezar con **un trabajo de corte a la vez**, concurrencia e hilos limitados y límite de espacio configurable; medir tiempos, CPU, RAM, swap y disco antes de ampliarlos. El 10-12 se observaron 11 GiB de RAM, 3 GiB de swap usado y ~894 GiB libres en `/mnt/nexa-videos`; dos muestras de `vmstat` no mostraron intercambio activo. Es una fotografía breve y no demuestra que ese montaje sea la ruta efectiva del perfil.

### 6.3. Cola, orden y programación

- Extender `QueueEntry`, esquema/API, repositorio, `engine.publish_entry`, registro y vistas para aceptar una referencia opcional a serie/parte/revisión. Si existe, resolver el MP4 y los textos de esa revisión; si no, conservar el camino actual por `job_id`.
- Una entrega por parte y destino; la publicación completa y la parte 1 no son duplicados entre sí. Actualizar `create_immediate_once`, `has_any_entry_for_target`, `publishedFor`/`busyFor` de la UI, filtros y auto-fill para que la identidad incluya la parte y no bloquee ni repita las restantes.
- La ejecución de la parte N en una misma serie y cuenta queda condicionada a la confirmación de la parte N−1. Si falla o queda en resultado desconocido, pausar solo ese destino y mantener visibles las demás cuentas y partes. La selección de trabajo y la dependencia deben verificarse de forma atómica/persistente; lanzar tareas simultáneas y confiar en que un lock por cuenta mantendrá el orden no es suficiente.
- Los reintentos actúan solo sobre la entrega fallida y nunca reinician una subida ya confirmada. Reconocer por separado fallos **antes** de iniciar, **tras obtener** un ID remoto y **sin saber** si la plataforma aceptó. Extender también la recuperación de videos atascados, actualmente marcada como fallo en vez de estado desconocido.
- Ofrecer publicar ahora, fechas individuales y distribución desde una fecha inicial con intervalo. Mostrar `America/La_Paz` o la zona IANA seleccionada, persistir UTC más la zona elegida para visualizarla correctamente y manejar cambios de horario de otras zonas. La cola tiene un tick aproximado y la subida/procesamiento tarda: no prometer una hora exacta de visibilidad.
- Si el servidor se apaga y se vencen horarios, no publicar todas las partes vencidas desordenadamente. Recuperar la serie, mostrar el retraso y aplicar una política explícita configurable: pausar por defecto para revisión o continuar en orden con el intervalo configurado. Revalidar cuenta, límites y revisión antes de enviar.
- Mantener TikTok Direct Post condicionado a las reglas y permisos de esa integración. No inferir que una programación desatendida es aceptable para todos los modos o tipos de aplicación; validar requisitos de plataforma durante la integración.

### 6.4. Contratos de API e interfaz

Propuesta para concretar al implementar, después de revisar las convenciones actuales del servidor:

- Crear/consultar/editar un borrador de serie ligado a `job_id` y formato; validar límites y devolver propuesta de partes sin crear ni subir medios.
- Solicitar generación o regeneración de una revisión; consultar progreso, errores y artefactos mediante IDs. La cancelación detiene solo el trabajo propio si es posible.
- Obtener vista de revisión con tiempos, previsualización, copia por parte y restricciones por destino. Aprobar una revisión concreta, no una selección que pueda cambiar silenciosamente.
- Encolar una o varias entregas con idempotencia y calendario, reutilizando la cola existente. Responder con IDs de entrega y mostrar estados actualizados; endpoints de reintento y cancelación por entrega, con estado `outcome_unknown` cuando corresponda.
- Actualizar Biblioteca, Programación, Canales y estadísticas: agrupar la serie, mantener resultados individuales y no confundir una parte publicada con todo el video. Revisar la semántica de borrar el video fuente o una publicación: indicar qué partes y destinos están afectados, sin borrar ni volver a publicar otras entradas por accidente.

## 7. Orden de implementación

### Fase 0 — Confirmar entorno y contratos

- Trabajar sobre la revisión vigente del servidor, sin sobrescribir sus cambios. Verificar perfil activo, rutas y modo de cada cuenta, límites efectivos y comportamiento de las versiones desplegadas.
- Revisar capacidad de la tienda de datos para operaciones condicionales/atómicas entre procesos; decidir cómo persistir leasing, dependencias y reconciliación antes de habilitar envíos en lote.
- Precisar cómo se identifican todas las grabaciones verticales completas y sus marcas de tiempo para cada motor; distinguirlas del clip inicial.

### Fase 1 — Preparación sin publicar

- Modelo de serie y revisiones; análisis con FFprobe; propuesta por cantidad/duración; edición de límites; generación secuencial FFmpeg; previsualización y descarga individual.
- Aceptación: 3:00 → 2 × 1:30 y 10:00 → 4 × 2:30 o 5 × 2:00, comprobando cobertura, audio, tiempos y calidad visual. No se crea una entrada de publicación sin acción explícita posterior.

### Fase 2 — Una parte en una cuenta

- Añadir la referencia de parte al camino existente, textos por destino y persistencia temprana del identificador remoto. Adaptar historial y UI para un resultado individual.
- Aceptación: publicar una sola parte en un destino de prueba autorizado sin volver a publicar el original; un fallo conserva el clip y el estado correcto. Probar las rutas de TikTok por separado según sus permisos.

### Fase 3 — Series, programación y recuperación

- Encolar N entregas por destino, asegurar orden persistente, editar horarios y zona, pausar ante fallo/resultado desconocido, reanudar tras reconciliar y mostrar matriz parte × cuenta.
- Aceptación: 5 partes × 2 destinos producen 10 entregas distintas; si falla la tercera en un destino, no se repiten las dos primeras ni avanza la cuarta de ese destino. La otra cuenta conserva su progreso independiente.

### Fase 4 — Mejoras editoriales

- Sugerir cortes cerca de pausas cuando haya transcripción fiable; ajustar subtítulos externos; mejorar textos, presentación y opciones de relación entre partes según capacidades confirmadas por cada plataforma.
- Evaluar programación nativa adelantada de YouTube, listas de reproducción o video relacionado solo tras comprobar soporte real por API y permisos. No son requisitos del MVP de corte y publicación segura.

## 8. Plan de pruebas y aceptación

1. **Cálculo**: 180/2, 600/4, 600/5; duraciones no divisibles, milisegundos y FPS variables; un solo clip; cero, negativo, N inválido y límite de 180 s con margen. Sin huecos ni solapes por defecto.
2. **Multimedia**: video vertical y horizontal, sin audio, con audio, subtítulos quemados y externos, duración real diferente del nominal; cortes en keyframes y entre keyframes; sincronía A/V, primer y último fotograma, integridad del MP4 y orientación. Ver y escuchar muestras reales.
3. **Validación por destino**: un destino con límite menor, cuenta con permisos desconocidos o vencidos, privacidad incompatible, archivo inexistente, reclamación o rechazo remoto. Los errores deben indicar qué corregir.
4. **Concurrencia y recuperación**: doble clic, respuesta HTTP perdida, reinicio antes de iniciar / después de crear sesión / durante carga / durante procesamiento / después de publicar; reconciliar sin repetir publicaciones confirmadas. Probar múltiples procesos si el despliegue lo permite.
5. **Orden y calendario**: varios destinos, horarios iguales, una parte fallida, servidor apagado durante el horario y zona horaria local. La parte siguiente no salta a una anterior fallida o desconocida en la misma cuenta.
6. **Compatibilidad**: publicar y programar un video sin serie; datos y colas anteriores; auto-fill; historial, métricas, borrado, descarga y sesiones TikTok existentes.
7. **Recursos**: medir antes/durante/después de un caso de 10 minutos, en reposo y con corte, y revisar CPU, RAM, swap, disco, tiempo y procesos liberados. Verificar que no se reinicien servicios ni interrumpan producciones activas durante la prueba.
8. **Validación real solo con autorización expresa**: primero simuladores y pruebas locales; después un video de prueba autorizado, empezando por un destino y privacidad permitida, y comprobar en la plataforma el ID, la visibilidad y el orden. La revisión de este documento no autoriza una publicación real.

## 9. Decisiones propuestas y pendientes

- **Propuesta**: 2:00 objetivo editable; cortes contiguos sin adornos; revisión humana; un trabajo de corte a la vez; pausar un destino si una entrega anterior falla o es incierta.
- **Por comprobar antes de automatizar TikTok**: modo y capacidades reales de cada cuenta, permisos, duración admitida, auditoría y restricciones aplicables; el código disponible no demuestra que una cuenta concreta pueda publicar en público.
- **Por decidir con datos reales**: retención de clips derivados, cadencia por defecto entre partes, si cada destino comparte exactamente los mismos cortes y si se necesitan formatos verticales nuevos cuando solo existe un original horizontal.
- **Fuera del primer alcance**: generar un guion nuevo para cada parte, recortar automáticamente caras/texto sin revisión, prometer enlaces clicables mediante descripción de Shorts o publicar automáticamente contenido sin la confirmación correspondiente.

