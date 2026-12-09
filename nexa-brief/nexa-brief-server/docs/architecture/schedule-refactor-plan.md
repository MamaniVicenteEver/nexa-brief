# Refactor de Programación de Nexa Brief

**Estado de verificación en el [registro de continuidad](#12-registro-de-continuidad).** Revisión del 7 de diciembre de 2026, hora de Bolivia. Entorno de referencia `alfred-server`. [Referencia de interfaz v3](schedule-ui-v3-reference.html).

**Rama de implementación:** `refactor/mcp-design-skills-flow` en Alfred, por decisión del usuario. Antes de editar, comprobar qué archivos están ya preparados en el índice. Los cambios de Schedule se dejan sin preparar para que se puedan revisar por separado.

## 1. Mandato y guía para retomar

Implementar `schedule` como un módulo independiente dentro de Nexa. Una persona debe poder crear encargos, programar grabaciones, programar publicaciones y gestionar series desde la web o mediante el MCP. Las dos entradas operan sobre **los mismos episodios del mismo perfil**. La Agenda muestra el avance y las incidencias de ambos orígenes.

Este documento guía la implementación. La v3 es la referencia visual y de interacción; las reglas, permisos y contratos de este documento prevalecen sobre los datos y atajos de la maqueta. Si cambia una decisión, actualizar esta guía junto con el cambio que la implementa. Usar el [registro de continuidad](#12-registro-de-continuidad) para retomar el trabajo desde la primera fase pendiente, tras contrastarlo con el código y las pruebas vigentes.

- **Nombre y lenguaje.** Backend en `src/schedule/`, web en `src/features/schedule/`. Carpetas, nombres de archivo, identificadores, código, comentarios y pruebas en inglés. Documentación en español. Las etiquetas, mensajes y fechas de interfaz pasan por la localización existente. Se conserva la ruta visible `/programacion`.
- **Separación.** Schedule posee la planificación y el seguimiento. Nexa conserva el catálogo, el productor, los ejecutores de agentes, el grabador, la cola compartida de publicación y los adaptadores de canales.
- **Tres etapas independientes.** Crear/preparar, grabar y publicar pueden programarse por separado o enlazarse al mismo episodio. Cada una tiene fecha, hora y condiciones de inicio. Preparar material editorial o aprobar una revisión no implica autorizar una entrega externa.
- **Un solo contrato funcional.** Web y MCP comparten casos de uso, validaciones, permisos, estado y manejo de duplicados. Se conserva el MCP de producción actual. El refactor no introduce un segundo productor ni otra cola de publicación.
- **Agentes por terminal.** Para la producción programada, usar Codex CLI o Claude Code instalados en Alfred y sus sesiones de suscripción nativas. El proveedor y el modelo los elige el usuario. Para imágenes generadas, usar Codex cuando esa capacidad esté verificada en el entorno de ejecución.
- **Orden de entrega.** Empezar por el límite del módulo, la Agenda y Grabar en conjunto. Añadir Crear por CLI/MCP, después la entrega por canal y finalmente las series. Entregar las operaciones MCP en las mismas fases que sus equivalentes web.

Para desarrollar el refactor, la recomendación acordada es Codex con GPT-6.2 Sol en Muy alto (`xhigh`) para los límites, contratos y migración, y Alto (`high`) para cambios acotados. Esta elección de desarrollo es independiente del modelo que el usuario elija para producir un episodio.

El agente principal es responsable de las decisiones, el código integrado y la aceptación final. El primer reparto usa Sol 6.2 en Alto para el análisis de backend, Terra 6.1 en Alto para el recorrido de la v3 y Terra 6.1 en Muy alto para comprobar de forma independiente el gateway MCP, sus permisos y los casos de recuperación. El agente principal reconcilia los resultados y verifica el cambio completo.

## 2. Punto de partida comprobado

| Superficie | Estado de partida | Qué se aprovecha |
| --- | --- | --- |
| Alfred, revisión `71781817` al verificar el código | `core/schedule/workflows.py` implementa pedidos con tres fechas. El router tiene `/api/v1/schedule/workflows`; el proceso se arranca con el ciclo de vida de la API. | Identidad de pedido, enlace con preparación y render, persistencia y compatibilidad de `/workflows`. |
| Copia local del repositorio | Hay código para `render-candidates` y `render-batches`, con su interfaz y pruebas. La implementación difiere de Alfred. | Inventario y lotes como base para Grabar, previa comparación con la revisión real de Alfred. |
| Cola y horarios compartidos | Grabador, borradores, imágenes y eliminación de videos importan partes de `core/schedule`. El piloto recurrente es distinto del flujo explícito por episodio. | Mantener la cola y sus consumidores. Inventariar los horarios activos y su propietario antes de migrar cualquier ejecución. |
| MCP de Nexa desplegado | Expone creación y etapas editoriales, consulta de avance, recuperación y resultado. El resultado interno incluye `video_id`; el gateway lo filtra del resultado público habitual de `v2_get_result`, que sí traduce `ready_to_record`. Ya existe una ruta de creación con idempotencia en el backend. | Conservar los nombres y contratos `v2_*`. Enlazar por producción y perfil en el servidor y añadir herramientas de programación al gateway existente. |
| Propuesta v3 | Maqueta interactiva con Agenda, Grabar, Publicar, Series y asistente de Nuevo encargo. Usa datos y estados de ejemplo. | Navegación, lenguaje, distribución y acciones. Los catálogos, horarios, permisos y estados se consultan y validan en el servidor. |

Antes de editar, identificar la rama y el commit de Alfred y de la copia local, revisar cambios sin confirmar en el área y comparar los archivos de Schedule, la web y el gateway. La revisión anterior orienta la búsqueda y debe verificarse al comenzar. No copiar carpetas completas entre versiones ni sobrescribir trabajo ajeno.

## 3. Arquitectura y árboles objetivo

```text
nexa-brief-server/
├── src/
│   ├── schedule/
│   │   ├── domain/
│   │   │   ├── requests.py             # Encargo, opciones de agente y prompt
│   │   │   ├── episodes.py             # Identidad del episodio y sus etapas
│   │   │   ├── series.py               # Regla, vigencia y ocurrencia
│   │   │   └── policies.py             # Elegibilidad, fechas, retraso y revisión
│   │   ├── application/
│   │   │   ├── creation.py             # Admitir, iniciar y seguir la preparación
│   │   │   ├── recording.py            # Inventario, vista previa y lotes
│   │   │   ├── publication.py          # Autorizar y enviar destinos a la cola
│   │   │   ├── planning.py             # Materializar y editar ocurrencias
│   │   │   ├── agenda.py               # Lectura común de episodios y actividad
│   │   │   └── dispatch.py             # Reclamar, despachar y conciliar etapas
│   │   ├── ports.py                    # Contratos con servicios y almacenamiento
│   │   ├── adapters/
│   │   │   ├── nexa.py                 # Catálogo, revisiones, grabador y cola
│   │   │   ├── agents.py               # Ejecutores CLI y enlace al MCP editorial
│   │   │   └── storage.py              # Persistencia del perfil y exclusión mutua
│   │   ├── api.py                      # Rutas y esquemas de Schedule
│   │   ├── worker.py                   # Entrada del proceso independiente
│   │   └── bootstrap.py                # Inyección de servicios y configuración
│   ├── core/schedule/                  # Cola y compatibilidad existente
│   ├── adapters/agent/                 # Ejecutores aislados existentes
│   └── presentation/                  # Montaje de API y rutas compatibles
└── tests/
    ├── unit/schedule/
    └── integration/schedule/
```

```text
nexa-brief-web/
└── src/
    ├── app/[locale]/(admin)/programacion/page.tsx
    └── features/schedule/
        ├── index.ts                    # Entrada pública de la funcionalidad
        ├── components/
        │   └── ScheduleView.tsx        # Navegación común de Programación
        ├── agenda/                     # Lista, filtros y calendario
        ├── create/                     # Idea, ficha, agente, horario y revisión
        ├── record/                     # Inventario, selección y lotes
        ├── publish/                    # Destinos, formatos, fecha y estado
        ├── series/                     # Regla, ocurrencias, edición y pausa
        ├── details/                    # Panel de episodio y acciones por etapa
        ├── api/                        # Cliente y tipos del contrato de Schedule
        └── __tests__/
```

Los árboles definen responsabilidades. Crear los archivos de cada fase cuando tengan una función real. `domain` no importa FastAPI, repositorios concretos, procesos CLI ni routers. `application` usa los puertos. Solo los adaptadores y el punto de arranque conocen los servicios concretos. Evitar dependencias de Plantillas, Biblioteca e Imágenes hacia los internals del módulo.

El gateway MCP existente registra herramientas de Schedule y traduce sus entradas al contrato privado. No importa código del backend ni administra su propia persistencia de episodios. El MCP editorial sigue resolviendo el contrato de cada diseño, sus entregas y su resultado.

En el primer despliegue, la API puede alojarse en Nexa y el proceso de Schedule en Alfred. Cuando convenga moverlo, sustituir las llamadas internas del adaptador por llamadas autenticadas a Nexa. Los IDs y resultados son el acuerdo entre servicios. Los medios permanecen en su almacenamiento y las sesiones CLI quedan en el host que las usa.

## 4. Datos, identidad y ejecución

| Dato | Propietario y contenido mínimo |
| --- | --- |
| Encargo y episodio | Schedule. `episode_id`, perfil, `origin` (`web`, `mcp`, `series` o migrado), categoría, diseño, tema, opciones editoriales, actor, versión y fechas. Una fila de Agenda por episodio. |
| Preparación | El productor conserva los datos y entregables. Schedule conserva `mcp_job_id` cuando aplica, la referencia interna a producción, `video_id`, revisión, estado de revisión y ejecución del agente. |
| Grabación y lote | Nexa valida la revisión y genera el archivo. Schedule conserva el ID del lote, sus integrantes y el ID de grabación por integrante, con estado por formato. |
| Publicación | La cola de Nexa posee el estado de entrega y el enlace remoto. Schedule conserva la fecha, revisión, referencia de render y destinos elegidos, con plataforma, cuenta estable, formato, privacidad admitida e ID de entrega por destino. |
| Serie e intentos | Schedule conserva reglas, vigencia y ocurrencias. Cada intento registra etapa, identidad de operación, estado, momento, referencias, error accionable y si requiere conciliación. |

- **Perfil y revisión.** Resolver el perfil desde la identidad autorizada. Unificar web, MCP y catálogo mediante IDs, no por coincidencia de título. Si cambia la revisión aprobada o desaparece un archivo, pedir una decisión sobre el trabajo pendiente. Evitar una sustitución silenciosa de lo que se iba a publicar.
- **Fechas.** Recibir y conservar instantes con zona u offset, normalizar a UTC y presentar en `America/La_Paz` por defecto. Guardar las reglas recurrentes con zona IANA y hora local. Cada etapa admite fecha propia, precisión de minutos y cruce de medianoche. Crear desde `00:00`, grabar desde `02:00` y publicar desde `07:00` son tres fechas programadas, no una promesa de duración.
- **Reclamo y reintento.** Persistir la intención y la clave estable antes de llamar a un ejecutor. Reintentar con la misma clave o consultar por ella si se perdió la respuesta. Garantizar exclusión por perfil y etapa en los procesos simultáneos. Usar el almacenamiento y los bloqueos del perfil actual mientras se verifique que cubren este contrato. El historial del MCP y los eventos web son observaciones del mismo trabajo.
- **Dependencias.** Para grabar, comprobar que esa revisión esté habilitada. Para entregar, comprobar el archivo, formato, permisos, paquete editorial, canal y destinos. Un video ya grabado puede entrar directamente a Publicar. Para un video nuevo que todavía no tiene archivo, Publicar requiere una grabación en el mismo encargo o una dependencia explícita a una grabación existente.
- **Grabación separada del envío.** Pedir al grabador el video completo y los formatos autorizados con publicación directa desactivada. Un archivo reservado para una entrega explícita queda fuera del relleno de horarios recurrentes hasta que se resuelva esa reserva.
- **Detención y recuperación.** Editar o cancelar etapas futuras. Si una etapa arrancó, consultar su estado real y ofrecer únicamente las acciones que admite su ejecutor. Ante un envío con resultado incierto, conciliarlo antes de reenviar. Una falla en un destino conserva el resultado de los demás. Una falla de grabación no convierte una salida en elegible.
- **Estado visible.** El estado del episodio se deriva de sus etapas. Distinguir programado, en preparación, espera de revisión, listo para grabar, en cola, grabando, listo para publicar, subiendo, publicado, cancelado, vencido y requiere atención. Incluir motivo y acción posible. Mantener separadas hora prevista, inicio real y fin real. Mostrar porcentaje solo cuando el ejecutor lo proporciona.

## 5. Interfaz de la v3 que se implementará

| Vista | Comportamiento |
| --- | --- |
| **Agenda** | Abre en Hoy, con Próximos 7 días e Historial. Los filtros y tareas que requieren acción aparecen antes de la línea de tiempo. El calendario de día, semana y mes permite ver coincidencias. Mantener coherentes fecha, lista y contadores cuando se comparte el alcance. Señalar la fecha si se consulta otro período. Un espacio muestra lo ocurrido hoy y otro identifica claramente el inventario listo sin hora. |
| **Detalle** | Panel lateral en escritorio y vista completa en móvil. Las tres etapas muestran fecha, avance, bloqueo y acción. Al mover una fecha, ofrecer conservar las demás o desplazar las etapas futuras con vista previa. Agrupar los datos técnicos y el origen en el detalle. Mantener accesibles las acciones mediante teclado y etiquetas, además del color. |
| **Nuevo encargo** | Idea en texto libre → ficha editable → agente y modelo → fechas y etapas → resumen. Las opciones proceden del catálogo y de las capacidades reales. Mostrar las interpretaciones ambiguas para que se puedan corregir. Ofrecer preparación sola o las etapas adicionales. |
| **Grabar** | Inventario de todos los videos elegibles del perfil, incluidos los del MCP, con filtros, búsqueda y selección entre categorías. Diferenciar «Seleccionar visibles» y «Seleccionar todos los resultados». La vista previa muestra integrantes, formatos, hora más temprana, renders reutilizables y exclusiones con causa. Permitir editar un integrante sin rehacer el lote. |
| **Publicar** | Seleccionar un render listo o enlazado, cuenta, plataforma, formato, fecha y privacidad cuando se admita. Mostrar el resumen con lo que quedará persistido y el estado por destino. Valorar explícitamente la espera si falta el archivo. Una propuesta de plataforma sin cuenta confirmada queda pendiente de elegir destino. |
| **Series** | Mostrar regla y próximas ocurrencias. Distinguir «prevista por una serie» de «episodio creado». Al editar, elegir «Solo este episodio» o «Desde esta fecha en adelante», con vista previa del alcance. Al pausar, mostrar qué ocurrencias futuras se detienen y permitir decidir qué hacer con los encargos ya materializados. |

Separar **En preparación**, **Listo para revisar** y **Listo para grabar** como estados. Si el filtro superior contiene también grabaciones o revisiones, llamarlo **En curso**. Cada acción primaria debe resolver el siguiente paso real. Los fallos históricos van en el historial. Una consulta parcial o desconectada se distingue de un inventario vacío. La lista mantiene búsqueda, filtros y selección al volver del detalle; comprobar a teclado y en móvil los recorridos principales.

Corregir antes de portar la lógica de la maqueta: conservar los minutos, permitir fechas independientes, persistir la privacidad y el margen de publicación, resolver cuentas por ID y obtener los estados de los servicios reales. La simulación de progreso, opciones y sesiones de la v3 queda como ejemplo de UX.

## 6. Contrato compartido de API y MCP

Prefijo previsto `/api/v1/schedule`. Los nombres de la tabla son el **contrato objetivo**, no rutas desplegadas. Conservar métodos y respuestas de `/workflows`, `/slots`, `/queue` y demás clientes vigentes con adaptadores de compatibilidad cuando se migren. Acordar el esquema preciso y su versionado en la primera fase. Actualizar OpenAPI y los esquemas MCP en el mismo cambio funcional.

| Operación disponible en web | API objetivo | Herramienta MCP propuesta |
| --- | --- | --- |
| Ver Agenda, calendario, búsqueda, filtros y paginación | `GET /agenda` | `schedule_list_episodes` |
| Ver detalle, etapas, progreso, historial y destino | `GET /episodes/{episode_id}` | `schedule_get_episode` |
| Consultar categorías, diseños, formatos, agentes, modelos disponibles y cuentas autorizadas | `GET /capabilities`, con referencias a catálogos existentes | `schedule_get_capabilities`; conservar `v2_list_categories` y `v2_list_designs` |
| Interpretar un encargo y previsualizar su ficha | `POST /requests/preview` | `schedule_preview_request` |
| Crear un encargo y elegir sus etapas | `POST /episodes` | `schedule_create_episode` |
| Previsualizar cambios, mover fechas y actualizar etapas, destinos o margen | `POST /episodes/{id}/preview`, `PATCH /episodes/{id}` | `schedule_preview_episode_update`, `schedule_update_episode` |
| Revisar o pedir correcciones, aprobar una revisión permitida, reanudar, conciliar o cancelar | `POST /episodes/{id}/actions` con acciones tipadas | `schedule_episode_action` con las mismas acciones y permisos |
| Listar videos listos para grabar | `GET /render-candidates` | `schedule_list_render_candidates` |
| Previsualizar, programar y consultar una grabación individual o un lote | `POST /render-batches/preview`, `POST /render-batches`, `GET /render-batches/{id}` | `schedule_preview_recording`, `schedule_create_recording`, `schedule_get_recording` |
| Previsualizar y programar salidas desde un render existente o desde un episodio, editar o cancelar una salida futura y consultar un destino | `POST /publications/preview`, `POST /publications`, etapa de publicación de `/episodes/{id}` y acciones sobre sus entregas | `schedule_preview_publication`, `schedule_create_publication`, `schedule_update_episode`, `schedule_episode_action`, `schedule_get_episode` |
| Consultar series y sus ocurrencias, crear, previsualizar cambios, editar, pausar o reanudar | `GET/POST /series`, `GET/PATCH /series/{id}`, `POST /series/{id}/preview`, `POST /series/{id}/actions` | `schedule_list_series`, `schedule_get_series`, `schedule_create_series`, `schedule_preview_series_update`, `schedule_update_series`, `schedule_series_action` |

El contrato usa campos tipados, errores legibles por máquina y mensajes localizables. Incluir IDs, `origin`, estado, `updated_at`, versión, enlaces de referencia y próximas acciones permitidas. Las listas declaran filtros y cursor. Las vistas previas devuelven condiciones y exclusiones sin crear tareas. El alta asíncrona devuelve la referencia para consultar el estado, y el servidor revalida al guardar. Las mutaciones aceptan idempotencia donde pueden repetirse y una versión esperada donde una edición concurrente podría sobrescribir cambios. Distinguir validación, permisos, inexistencia, conflicto, bloqueo operativo y resultado incierto. La Agenda puede refrescar con los eventos existentes y una consulta de recuperación al reconectar.

Programar un render existente puede asociarse a su episodio previo o crear un episodio que empiece por Publicar si todavía no figura en Schedule. Resolver la asociación por perfil, video y revisión. La operación devuelve el ID del episodio y sus destinos para consultarlos desde ambos clientes.

El backend aplica las mismas autorizaciones para web y MCP sobre el perfil, episodios, revisiones, destinos y acciones sensibles. Programar una publicación requiere destinos explícitos y la autorización correspondiente. La reconexión de cuentas usa el flujo de la plataforma; el MCP puede indicar el estado y el enlace permitido. El MCP usa referencias opacas autorizadas y no recibe credenciales, rutas privadas ni IDs que el contrato editorial ya protege. Atajos, diseños de pantalla y selectores son presentación; las operaciones que ejecutan sí tienen paridad.

El gateway desplegado usa una lista explícita de rutas bajo `/api/v1/agente` y scopes editoriales. Para integrar Schedule, añadir rutas permitidas y un contrato autenticado que vincule al actor con el perfil en el servidor. Los scopes existentes de creación editorial no deben conceder por sí solos permisos para grabar o publicar. Verificar aislación entre perfiles e identidad estable aunque el cliente pierda la respuesta después de un alta.

### Enlace entre producción MCP y Agenda

1. **Encargo iniciado por Schedule.** Guardar el episodio primero. Al iniciar el MCP editorial, enlazar la identidad de operación y el identificador devuelto al mismo episodio. Las nuevas llamadas de progreso, revisión y resultado actualizan las referencias de ese episodio.
2. **Trabajo iniciado directamente con `v2_create_video`.** El alta canónica del trabajo de video habilita su proyección en Schedule. Asociar por perfil e identidad de la producción, con mapeo al ID público del MCP. Mientras siga pendiente, aparece En preparación, aunque no tenga hora. Al llegar la revisión exigida y `ready_to_record`, entra automáticamente al inventario de Grabar. Conservar el comportamiento y respuesta de `v2_create_video`.
3. **Cambio desde cualquier entrada.** Web y MCP modifican el mismo registro. Si se perdió un evento, una lectura o reconciliación vuelve a enlazar el estado usando los IDs persistidos. Los reintentos de un mismo alta o envío no deben crear un segundo episodio, render o destino.

## 7. Ejecución por terminal y medios

1. Al guardar, validar opciones del diseño, proveedor/modelo, fechas y alcance. Conservar el prompt original, la ficha editable y la versión de la instrucción base del productor. Si la interpretación de la idea usa un modelo, seguir la misma política de CLI con suscripción. Permitir completar la ficha directamente. En cada ejecución registrar proveedor y modelo solicitados, y los efectivos cuando el ejecutor los informa.
2. Invocar los ejecutores aislados existentes de Nexa. Usar `codex exec --json` y `claude -p` con salida estructurada según el CLI disponible. Pasar el encargo por `stdin` y el modelo como argumento validado, sin interpolar texto del usuario en una línea de shell. Mantener recursos, permisos y directorio de trabajo limitados a la tarea.
3. Verificar el inicio de sesión bajo la misma cuenta y entorno que ejecutarán el trabajo. El diagnóstico previo confirmó que Codex reconocía ChatGPT en Alfred y que la cuenta consultada de Claude Code figuraba sin sesión. Repetir esa comprobación para el proceso definitivo. Los CLI gestionan sus sesiones nativas. No pasar claves de API ni cambiar de proveedor automáticamente al detectar sesión ausente, cuota o modelo no disponible. Mostrar el motivo y permitir retomar con la identidad del episodio.
4. La instrucción base debe encargar al agente que consulte el diseño por MCP, siga las etapas y sus esquemas, conserve el ID y verifique el resultado. Ante una interrupción, consultar y retomar el trabajo existente. El alcance editorial incluye el paquete de publicación cuando el diseño lo requiera, con textos y miniaturas; la subida a redes es una acción posterior de Nexa.
5. Cuando el diseño o usuario pida generar una imagen, registrar un pedido asociado al episodio y usar Codex aunque Claude produzca el resto. Verificar la capacidad integrada en el CLI aislado con sesión de suscripción y comprobar que el recurso llega al episodio por el flujo previsto. El ejecutor revisado deshabilitaba la skill `imagegen`; un indicador de capacidad en el CLI no basta para declarar el flujo operativo. Hasta que pase la prueba, mostrar «Imagen pendiente» y permitir aportar un recurso autorizado. Mantener el aislamiento y evitar recurrir a una API de imagen con clave.

## 8. Series y capacidad

Una serie guarda categoría, diseño, estrategia editorial, días, inicio y fin, hora local de cada etapa, formatos, destinos, política de revisión y política para retrasos. Permitir vigencia anual sin crear de golpe los encargos editoriales de todo el año. Mostrar las ocurrencias futuras como previsiones y materializar en una ventana corta configurable. Usar una identidad única por `profile_id + series_id + local_date` para el caso inicial de un episodio por día y serie. Si en el futuro se admite más de un episodio diario, versionar esa regla antes de ampliar la clave.

Para noticias, guardar alcance, fuentes, antigüedad máxima, regla de originalidad y qué hacer si faltan hechos verificados. El tema se elige cerca del día de producción. La política permite saltar o usar un tema de reserva autorizado y claramente identificado. Para una publicación atrasada, elegir vencer tras un margen o esperar, según la serie. Después de una caída, aplicar esa política a las ocurrencias vencidas antes de ejecutar pendientes.

La capacidad se mide en Alfred. Limitar por separado preparación, render y subida con los límites de sus ejecutores. Un grupo previsto a las `02:00` puede esperar turno. Medir tiempos de cola y ejecución, CPU, memoria, intercambio y disco durante el piloto. Usar esas mediciones para escalonar horas y estimar si cuatro categorías llegan a la ventana de salida. El volumen de referencia es de 28 episodios por semana para cuatro series diarias, antes de contar formatos y destinos.

## 9. Fases, migración y regreso seguro

| Fase | Resultado verificable |
| --- | --- |
| **0 · Base y contrato** | Contrastar la versión de Alfred con el código local, inventariar rutas y consumidores, identificar cómo mapear IDs MCP, fijar responsables de cada etapa y acordar esquemas y permisos. Registrar el commit de trabajo. |
| **1 · Límites, Agenda y Grabar** | Montar `src/schedule/`, conservar compatibilidad y entregar Agenda, detalle, inventario, lotes y herramientas MCP equivalentes. Una grabación individual y un lote pueden crearse, consultarse y reprogramarse desde ambos clientes. |
| **2 · Crear con CLI/MCP** | Un episodio de NodeAtlas y el diseño habilitado de Resumen geopolítico se admite desde web o MCP, se prepara mediante Codex por terminal con la sesión de suscripción y completa el recorrido hasta revisión o inventario. Validar Claude y la generación de imágenes por separado, con estados explícitos si la capacidad está pendiente. |
| **3 · Publicar por destino** | Cerrar contrato y UI para canales, formato, privacidad y margen. Verificar que la fecha y la revisión se preservan desde la vista previa hasta la cola. Probar la descarga/entrega con adaptadores simulados o el flujo de prueba acordado antes de activar envíos reales. |
| **4 · Series y operación** | Una serie diaria completa el piloto y soporta pausa, edición por alcance, vencimiento y reinicio. Expandir gradualmente a cuatro categorías con mediciones y paridad Web/MCP. |

Durante la migración, leer e inventariar `schedule/workflows.json`, planes, horarios, entradas en cola y lotes del perfil activo mediante repositorios. Preservar IDs, estado, fechas y referencias. Ensayar la migración sobre datos aislados y comparar totales, casos pendientes y asociaciones. Las rutas antiguas siguen funcionando durante la transición. Cualquier conversión debe ser repetible y dejar una relación verificable entre registro anterior y nuevo.

**Un único responsable por pedido.** Antes de transferir el despacho, comprobar qué trabajos están activos y quién tiene el reclamo. Los activos pueden terminar con el ejecutor que ya los tomó. Transferir los pendientes con una marca persistente o una exclusión que impida que ambos procesos los reclamen. Entregar las salidas explícitas al ejecutor de la cola compartida de Nexa. Si la versión de destino requiere un despachador específico para ellas, debe usar el mismo reclamo de entrega y limitarse a ese origen. Verificar que las entregas explícitas puedan operar con las reglas recurrentes desactivadas, y comprobar cuál de las dos capacidades está habilitada antes de activar cualquier envío.

Para regresar, pausar el despacho nuevo, conservar sus registros y conciliar los IDs ya entregados a los ejecutores. Solo devolver al proceso anterior los trabajos que se confirmaron pendientes y transferibles. No volver a disparar etapas con resultado desconocido. Comprobar que Plantillas, Biblioteca e Imágenes siguen operando con el módulo pausado. Aplicar las reglas de respaldo y reinicio del repositorio antes de tocar el perfil o reiniciar servicios.

## 10. Pruebas de aceptación

| Escenario | Evidencia esperada |
| --- | --- |
| **MCP → web → MCP** | Crear el encargo por MCP, verlo en Agenda, editar la fecha desde web y consultar por MCP el mismo ID con la versión y fecha actualizadas. Repetir en sentido inverso. |
| **MCP editorial directo** | Crear mediante `v2_create_video`, ver el avance sin fecha en Agenda y comprobar que entra en Grabar cuando termina la revisión requerida. Reconciliar un evento perdido sin duplicar la fila. |
| **Horarios independientes** | Guardar `00:05`, `02:45` y `07:30` en Bolivia, recargar y comprobar los mismos minutos y equivalentes UTC. Probar cruce de medianoche y conflicto al mover una etapa. |
| **Inventario y lote** | Seleccionar videos de dos categorías, confirmar inclusiones y exclusiones, reutilizar un render válido y editar un integrante sin cambiar el otro. Un video con revisión pendiente no entra. |
| **Publicación** | Verificar cuenta exacta, revisión, formato, privacidad y margen tras guardar y volver a abrir. Si falla un canal, los demás conservan su estado. Ante respuesta incierta, conciliar antes de reintentar. |
| **Suscripción e imagen** | El proceso correcto usa la sesión de Codex y el modelo elegido. Sin sesión o cuota queda en espera con causa. Si la prueba de imágenes pasa, el recurso llega al mismo trabajo MCP. Registrar Claude e imagen como pendientes cuando su entorno no esté verificado. |
| **Reinicio, concurrencia y pausa** | Dos procesos y un reintento con respuesta perdida conservan un solo episodio, grabación y entrega. Pausar Schedule deja operativos Plantillas, Biblioteca e Imágenes. |
| **Series y UX** | Una ocurrencia por día, cambio desde fecha, pausa y vencimiento según regla. Una persona puede encontrar un video en preparación, seleccionar dos de diferentes categorías y cambiar la hora de uno sin ayuda. Probar esas acciones en escritorio, móvil y con teclado. |

Agregar pruebas de contrato API/MCP, de permisos y de persistencia con datos aislados. Usar las pruebas vigentes de workflows, lotes, cola y concurrencia como regresión. Registrar alcance, resultado y limitaciones de cada comprobación. Un caso simulado no acredita una subida de video real ni la capacidad diaria de Alfred.

## 11. Límites de esta entrega documental

Este documento establece cómo implementar y verificar el cambio. Todavía falta conciliar la base exacta al empezar, cerrar los esquemas con los consumidores existentes y comprobar las capacidades CLI/MCP desde el entorno definitivo. Las fechas de ejemplo, el horizonte de materialización y los márgenes sirven para probar el comportamiento; los valores operativos de cada serie se fijan con el usuario y los datos del piloto.

## 12. Registro de continuidad

| Fecha | Fase | Evidencia | Siguiente paso |
| --- | --- | --- | --- |
| 2026-12-07 | Plan preparado | v3 revisada. En Alfred se confirmó el router de workflows y el contrato editorial MCP; la copia local contiene código para lotes. | Fase 0. Identificar las revisiones de trabajo, comparar workflows y lotes, fijar el esquema y añadir las pruebas de compatibilidad de la primera entrega. |
| 2026-12-07 | Fase 0 iniciada | Alfred usa `refactor/mcp-design-skills-flow` en `71781817`. El checkout local de trabajo estaba en `caf44633` y tenía cambios en Schedule. El gateway desplegado conserva el mapeo privado entre el trabajo MCP y la producción. | Preparar un worktree de la revisión de Alfred y probar los contratos vigentes antes de mover el flujo. Revisar los lotes locales por dependencia y por prueba. |
| 2026-12-07 | Primer cambio de fase 1 aplicado en Alfred | El flujo explícito está en `src/schedule/application/workflows.py`; `src/schedule/api.py` monta las rutas de workflows y `src/schedule/worker.py` conserva el reclamo existente. El módulo anterior mantiene importaciones de compatibilidad. OpenAPI coincide en 13 rutas y tres esquemas. En Alfred pasaron 11 pruebas dirigidas y ambas API respondieron con las rutas protegidas. El índice previo conservó su contenido. | Añadir la lectura canónica de Agenda y detalle, luego el inventario y los lotes. Acordar las referencias públicas y permisos del cliente MCP antes de exponer sus primeras herramientas. |
| 2026-12-07 | Refactor aplicado en la rama de Alfred | La API de desarrollo responde con 32 rutas de Schedule y exige autenticación. La consulta de solo lectura al perfil devolvió 39 episodios, 60 candidatos de grabación y 5 de publicación. Pasaron 21 pruebas de servidor, 4 de interfaz y 6 dirigidas al gateway. El runtime MCP 1.30.0 de Alfred registró las 22 herramientas nuevas en un contenedor aislado. El índice previo conservó su contenido. | Completar la verificación del ejecutor por suscripción y desplegar el gateway con su secreto y scopes. La API de producción sigue en la versión anterior. |

Verificación de la primera separación en Alfred: la batería amplia de workflows, concurrencia y preparación tuvo el mismo resultado antes y después (36 aprobadas y los mismos seis fallos preexistentes de `test_preparation_batches.py`). Los fallos cubren una prueba de exclusión entre procesos, cuatro casos de fixtures de guion/revalidación y una importación de `style_media_policy`. Las 11 pruebas dirigidas a Schedule pasaron.

Al cerrar una fase, dejar su commit o referencia de cambio, archivos principales, pruebas ejecutadas, datos migrados o pendientes y el próximo punto verificable. Si el trabajo continúa en otro chat, empezar por esta tabla y confirmar el estado en el código antes de volver a ejecutar tareas.

### Validación en Alfred

El código de esta fase está en `src/schedule` y `src/features/schedule`, con el gateway en `nexa-render-mcp/src/tools/schedule.py`. Los nuevos episodios se registran en la colección `schedule_episodes`; la Agenda lee también los pedidos históricos de `schedule_workflows`. Las API de Alfred pueden convivir con versiones distintas durante la actualización porque cada generación de worker reclama su propia colección. Las entregas de episodios nuevos entran a la cola compartida al vencer su fecha y las reclama el worker de Schedule. El planificador anterior continúa gestionando horarios y cola programada de su generación.

El kernel `7.0.0-44-generic` de Alfred todavía no figura en la política de aislamiento de Codex disponible en esta revisión. El contenedor de la API tampoco incluye los CLI de suscripción. El estado de capacidad refleja esa disponibilidad. Codex para imágenes y la investigación automática con fuentes actuales necesitan una verificación en el ejecutor aislado. Las pruebas funcionales usan trabajos y proveedores simulados para verificar horarios, idempotencia, privacidad, tolerancia y recuperación.

1. Acceder por la web de desarrollo de Alfred en el puerto `3000` y abrir **Programación**. Confirmar que **Hoy** muestra las fechas de Bolivia y que **7 días** y **Todo** recuperan los episodios fuera del día. Usar **Horarios y cola** para consultar los trabajos administrados por el sistema anterior.
2. En un perfil de prueba, abrir **Grabar**, elegir dos videos preparados de distintas categorías, revisar hora y formatos y confirmar. Comprobar en Agenda una sola fila por episodio y un identificador estable para el lote. Verificar que grabar deja el artefacto reservado para la entrega elegida.
3. Abrir **Publicar** con un render de prueba listo. Elegir cuenta, formato, privacidad cuando se admita y tolerancia. Contrastar la vista previa con el plan confirmado y probar, con una cuenta de pruebas o un publicador simulado, una entrega dentro y otra fuera de su tolerancia.
4. En **Series**, elegir días y vigencia. Revisar los horarios de las próximas ocurrencias y comprobar que la serie pausa la generación de nuevas fechas. Al editar, comprobar que aparece la fecha de vigencia y que las ocurrencias que ya existen conservan su historial.
5. En el MCP, usar una identidad de prueba que tenga `schedule:read`, `schedule:write` y, para un caso simulado de publicación, `schedule:publish`. Crear un pedido con `request_id`, localizar su `episode_id` en Agenda, modificarlo por la web y volver a leerlo por MCP. Repetir el pedido con la misma clave y verificar que conserva el mismo episodio.

Antes de activar la preparación por CLI en el entorno de desarrollo, verificar el ejecutor y el kernel con la [guía de aislamiento](../verification-codex-isolation.md). El proceso de Schedule debe ver la instalación verificada y su sesión nativa. Con `SCHEDULE_EDITORIAL_ENABLED` y los modelos permitidos configurados, `/api/v1/schedule/capabilities` indica si el ejecutor está disponible. La suscripción y la cuota se confirman con una consulta real posterior. El supervisor alimenta las etapas editoriales del MCP con la salida estructurada del CLI. La tarea del modelo se limita a preparación y la revisión humana de cada diseño sigue vigente.

Para activar el MCP de Programación, montar un secreto independiente con `NEXA_SCHEDULE_TOKEN_FILE` en API y gateway, fijar `SCHEDULE_MCP_PROFILE` y `SCHEDULE_MCP_ACTORS` en la API y conceder los scopes de manera explícita a los operadores autorizados. El backend rechaza otro perfil, otro actor y los tokens editoriales ordinarios en las rutas de Schedule. Consultar la guía del gateway antes de cambiar un despliegue.

### Ejecutor por socket Unix en Alfred

El servicio de usuario `nexa-editorial-executor.service` ejecuta las CLI oficiales con sus sesiones en Alfred. La API de desarrollo lo alcanza por el socket en `src/.editorial/socket`. El directorio admite únicamente el recorrido del UID de Docker `10001`, y el socket concede conexión a ese UID y al propietario. El servicio y el cliente verifican el UID del otro extremo. El perfil autorizado es `profesional`. En la web, los pedidos editoriales requieren una sesión de administrador verificada por Next. La CLI hereda un entorno acotado y el servicio descarta las variables de claves API de los proveedores.

La cola local está en `~/.local/state/nexa-editorial/jobs.sqlite3`, con WAL y persistencia `FULL`. Cada etapa guarda una identidad que permite repetir una solicitud sin duplicar la tarea. El ejecutor conserva hasta 100 tareas activas y 12 por actor, en orden de admisión, con una CLI en ejecución. Programación reserva un turno para la fase de voz y transcripción. Mientras el turno está ocupado, guarda el resultado editorial y espera antes de lanzar otra preparación de audio. El ensayo de carga envió 50 tareas de 10 actores y repitió cada solicitud con la misma identidad. Se comprobó que solo hubo 50 ejecuciones. Una terminación forzada conservó el resultado anterior y las tareas pendientes, recuperó la tarea interrumpida mediante SQLite y mantuvo el orden de la cola.

Después de una caída se reutilizan los resultados confirmados. Una etapa en curso puede repetirse una vez porque el proveedor puede haber consumido parte de la cuota antes de que el ejecutor escriba su respuesta. Programación también intenta recuperar una vez las interrupciones reconocidas de voz o revisión. Si la etapa vuelve a interrumpirse o falla el proveedor de voz, aparece **Retomar preparación** para un reintento explícito. El flujo de grabación y la cola de publicación conservan sus propias referencias. Una entrega externa con resultado incierto pasa a conciliación antes de cualquier reenvío.

En Alfred, `systemctl --user status nexa-editorial-executor.service` muestra el servicio y `journalctl --user -u nexa-editorial-executor.service` muestra su arranque. La base y los logs de las CLI quedan en el directorio privado del ejecutor. En **Programación → Agenda → Todo** busca **Piloto de Programación: por qué cambian las fases de la Luna**. Se verificó el episodio preparado en Agenda y seleccionable en Grabar. Claude Sonnet completó la investigación, el guion y las escenas con su sesión local. El control de voz aprobó el audio conservado una vez disponible la caché local de Whisper y Programación retomó el episodio desde la transcripción. El operador aportó seis imágenes verificadas de la NASA para que las escenas pudieran usar medios con procedencia identificada. La grabación y la publicación quedaron sin programar.

El adaptador de Programación usa el binario nativo verificado de Codex, con GPT-6.1 Terra y GPT-6.1 Sol como modelos permitidos. El servicio comprueba al arrancar el hash del binario y el comportamiento de su entorno de solo lectura con archivos y un puerto sintéticos. Si la comprobación falla, la capacidad de Codex aparece como no disponible y Claude conserva su turno. Las herramientas locales usan un espacio privado sin acceso directo a la red. Solo la fase de investigación dispone de la búsqueda alojada de Codex para comprobar fuentes públicas. La CLI oficial autentica las consultas con la sesión de ChatGPT del usuario de Alfred.

En **Nuevo encargo → Crear un video nuevo**, elige **Codex**, una plantilla compatible y **Generar imágenes**. La opción está habilitada para **Cara a Cara**. Cada ilustración se registra como una tarea independiente en la misma cola. El ejecutor usa su catálogo privado para seleccionar la herramienta directa de imágenes, con el motor general de ejecución, shell y edición deshabilitados. Recupera el archivo de la sesión recién abierta, lo normaliza y guarda el resultado en la cola antes de incorporarlo al episodio. Nexa registra la procedencia de cada ilustración. Una interrupción entre la generación y la incorporación permite retomar el mismo resultado. Los pedidos de Claude usan Sonnet y mantienen el flujo de preparación existente.

En Alfred se verificó el episodio **Piloto Codex: cómo funciona el ciclo del agua**, creado desde la web con GPT-6.1 Terra. Completó la preparación y quedó disponible en **Grabar** con cuatro imágenes distintas generadas por Codex, acreditadas y usadas en sus escenas. La grabación y la publicación quedaron sin programar. Se verificó Claude Sonnet con una tarea real en el mismo socket tras renovar su sesión. El conjunto de regresión ejecutó 72 pruebas del backend y la web pasó la comprobación de tipos.

### Puntos de entrada locales

- [Router de Schedule](../../src/schedule/api.py), [cola compartida](../../src/core/schedule/queue_repository.py) y [lotes de render](../../src/schedule/application/recordings.py).
- [Ejecutor CLI](../../src/adapters/agent/infrastructure/cli_runner.py) y [contrato de agente](../../src/core/ports/agent_port.py).
- [Funcionalidad de Schedule en la web](../../../nexa-brief-web/src/features/schedule/index.ts) y [estudio previo sobre lotes y almacenamiento](../legacy/investigaciones/arquitectura-lotes-render-hdd-2026-11-18.md).
