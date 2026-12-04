# Plan de refactorización del flujo de diseños · Atlas Cinemático

**Estado:** plan para revisión. **Piloto:** NodeAtlas → Atlas Cinemático.
**Entorno de trabajo:** `alfred-server`, repositorio `/home/alfred/Projects/Git-Projects/nexa-brief`, rama `refactor/mcp-design-skills-flow`.

## Propósito y alcance

Convertir cada diseño en un paquete con su propia skill, etapas, perfiles, catálogo y código específico. Un agente puede descubrir el diseño y seguirlo por el MCP. El productor directo y Showcase usan las mismas definiciones. Un diseño que crezca puede extraerse a otro proyecto con sus archivos y dependencias declaradas.

Atlas Cinemático será el primer diseño migrado y probado. Los demás se migrarán uno por uno después de verificar el piloto y acordar el siguiente. La retirada completa de `src/skills/explainer/` es un objetivo del cierre de la refactorización. El piloto por sí solo no autoriza esa retirada.

## Estructura objetivo

```text
nexa-brief/
├── nexa-render-mcp/
│   └── src/
│       ├── tools/v2.py                     # Herramientas y respuestas públicas
│       ├── gateway/backend_client.py       # API interna del backend
│       └── store/jobs.py                   # Identidad y relación de trabajos
└── nexa-brief/
    ├── nexa-brief-web/                     # Showcase y gestión de producciones
    └── nexa-brief-server/
        └── src/
            ├── content_strategy/
            │   ├── video_publication/
            │   │   ├── active.json         # Reglas globales y excepciones por categoría
            │   │   ├── publication.md      # Instrucción editorial de respaldo
            │   │   ├── categories/          # Perfiles editoriales por categoría
            │   │   └── strategies/          # Título, miniatura, descripción, plataformas,
            │   │                            # etiquetas, comentario fijado y agradecimiento
            │   └── video_narrative/         # Perfiles narrativos comunes, selección y mercados
            ├── core/
            │   ├── agent/
            │   │   ├── registry.py         # Encuentra y valida paquetes por ID estable
            │   │   ├── orchestrator.py     # Estado, avance, dependencias y reintentos
            │   │   ├── prompt_loader.py    # Lee el Markdown de cada etapa
            │   │   └── stages/             # Investigación, guion, voz, medios,
            │   │                            # escenas, revisión y publicación
            │   ├── explainer/
            │   │   ├── producer.py         # Entrada del productor directo
            │   │   ├── narrative/          # Lógica común del guion
            │   │   └── publishing/
            │   │       └── strategies.py   # Selector editorial y reglas resueltas
            │   └── showcase/               # Catálogo y vistas previas
            ├── designs/nodeatlas/atlas-cinematic/
            │   ├── SKILL.md                # Entrada para el agente y guía breve
            │   ├── design.json             # ID atlas-cinematico, versión y motor
            │   ├── agent-flow/
            │   │   ├── flow.json           # Etapas, dependencias, límites y opciones
            │   │   └── prompts/
            │   │       ├── research.md
            │   │       ├── script.md
            │   │       ├── media.md
            │   │       ├── scenes.md
            │   │       └── publication.md  # Opcional, para instrucciones propias
            │   ├── profiles/
            │   │   ├── narrative.json      # Perfil cinematográfico canónico del diseño
            │   │   └── voices.json         # Voces admitidas y predeterminada
            │   ├── adapter/
            │   │   ├── research.py         # Validación adicional de hechos y cifras
            │   │   └── scenes.py           # Del plan visual al contrato atlas-v1
            │   ├── showcase/catalog.json   # Componentes, parámetros y ejemplos
            │   ├── public/                 # Recursos públicos propios de la vista previa
            │   └── tests/                  # Contrato del paquete y episodio con datos de prueba
            └── templates/
                ├── templates.json          # Índice generado con IDs y URLs, compatible con la web
                └── _tools/atlas/           # Ubicación objetivo del motor Atlas compartido
```

`design.json` declara el ID, la categoría, la versión del paquete, el catálogo y el contrato del motor. `flow.json` declara las etapas y sus opciones. El lector de Markdown, el acceso al perfil de almacenamiento y las validaciones comunes pertenecen al backend. El código de cada diseño se limita al comportamiento propio. El adaptador recibe los servicios que necesita del anfitrión y sus rutas se resuelven respecto al paquete. `SKILL.md` orienta al agente y enlaza a las instrucciones de etapa. Otros clientes pueden obtener las instrucciones por MCP sin leer el disco del servidor.

Showcase y el agente consumen el catálogo canónico del paquete. El MCP presenta únicamente las piezas admitidas por el flujo, el estilo y el formato seleccionados. El registro conserva el ID público `atlas-cinematico`. El índice general conserva las entradas y campos que usan los consumidores existentes. En la primera fase se incorpora la referencia del piloto conservando la lectura de las demás definiciones. La generación del índice se valida para detectar IDs duplicados o referencias rotas.

El piloto reutiliza el motor y los contratos actuales. Hoy el registro de Atlas Cinemático, Atlas en Movimiento y Noticiero apunta al motor ubicado bajo `src/templates/nodeatlas/atlas-cinematico/_atlas`. El traslado físico de ese motor a `src/templates/_tools/atlas/` será un cambio separado después de identificar y probar sus consumidores, incluidas las rutas nativas de Atlas en Movimiento. Habrá un solo motor. Los episodios, sus medios y cualquier prueba real usan el perfil activo verificado.

## Publicación y estrategia editorial

- **Texto:** cuando el flujo activa publicación, el orquestador carga el `publication.md` de Cinemático si existe. Si el paquete omite ese archivo opcional, usa `content_strategy/video_publication/publication.md`. Si el flujo declara explícitamente un archivo y falta, la configuración es inválida.
- **Reglas:** la prioridad es selección explícita del diseño, excepción de categoría y valor global. Se reutilizan las estrategias por pieza, sus IDs y su validación. Se mantienen `title_alarmista_v1` por defecto, el título neutral de NodeActualidad, y las demás excepciones existentes.
- **Consistencia:** el MCP hoy resuelve por categoría al dar instrucciones y vuelve a resolver al entregar. La preparación editorial ya dispone de un selector por diseño y guarda reglas resueltas. Unificar ambos recorridos reutilizando esa lógica. Guardar las reglas de publicación resueltas cuando se preparen las instrucciones por primera vez y usar esa misma versión al validar, reanudar y revisar el paquete. Conservar los IDs de estrategia en `publish.json`.
- **Alcance editorial:** Cinemático conserva `narrative_cinematica_v1`. El perfil general `narrative_amarillista_v2` sigue disponible para los diseños que lo usan. La estrategia de carruseles permanece en `src/skills/image_posts/` con sus consumidores actuales.

## Fases del piloto

1. **Inventario y línea base.** Registrar la rama y revisión de partida, los IDs publicados, las etapas y opciones de Cinemático, los resultados de Showcase en ambos formatos y una producción de referencia. Inventariar también imports dinámicos, datos en disco, alias y reglas editoriales por entrada.
2. **Paquete y flujo.** Crear el paquete Cinemático y conectar las etapas existentes en orden. Investigación y guion establecen los hechos y la narración. Voz y medios se procesan según sus dependencias. El plan visual conserva las anclas de la transcripción, la cámara, los componentes, el look y los formatos. El motor prepara la escena nativa; después se ejecutan la revisión y la publicación.
3. **Conectar los consumidores.** Adaptar el backend para que el MCP, el productor directo y Showcase resuelvan la misma definición. Mantener herramientas v2, IDs, campos públicos, formatos, URLs de vista previa y recuperación de trabajos. Los trabajos previos conservan una vía de lectura y reanudación compatible durante la transición.
4. **Validar el piloto.** Ejecutar pruebas de contrato y un episodio real por el MCP. Comprobar también el productor directo y Showcase. Corregir cualquier diferencia sin añadir otra copia del motor, del catálogo ni de la estrategia. Guardar evidencias pequeñas y registrar la revisión validada.
5. **Adopción gradual.** Revisar el resultado del piloto antes de repetir el patrón. Migrar un diseño a la vez. Retirar cada módulo anterior del diseño cuando pasen las verificaciones de paridad y se confirme que sus consumidores ya usan el nuevo paquete.

## Criterios de aceptación

| Comprobación | Resultado esperado |
|---|---|
| MCP autenticado | Listar Cinemático, obtener instrucciones por etapa, entregar los datos, consultar estado y recuperar el resultado. |
| Producción real | Investigación y créditos trazables, voz y transcripción, medios, escenas del diseño, revisión y paquete editorial con las miniaturas que exige el diseño. El piloto se acepta cuando `v2_get_result` confirma `ready_to_record: true` y Plantillas muestra el paquete completo y el estado listo para grabar. |
| Showcase | Mismos IDs y parámetros de los componentes, selector de estilos y vista previa funcional en 16:9 y 9:16. Revisar visualmente cuadros representativos. |
| Productor directo | Preparar el mismo diseño con el motor y la estrategia esperados, y validar la escena por su entrada normal. |
| Publicación | Verificar el Markdown propio y el global, el perfil neutral de NodeActualidad y la persistencia de reglas si cambia la configuración durante un trabajo. |
| Compatibilidad | Consultar y reanudar un trabajo previo donde corresponda, y comprobar las referencias de motor de Atlas en Movimiento y Noticiero. |
| Portabilidad | Cargar el paquete desde una raíz distinta con servicios de prueba por interfaz y sus dependencias declaradas. Verificar que los recursos propios y su catálogo se resuelven sin rutas absolutas del servidor. |

## Qué se retira al terminar toda la refactorización

| Origen actual | Destino o criterio |
|---|---|
| `src/skills/explainer/active.json`, `categories/` y estrategias de publicación | Migrar a `src/content_strategy/video_publication/` con las reglas y excepciones vigentes. |
| `src/skills/explainer/strategies/narrative/`, selección y mercados | Migrar los perfiles comunes a `src/content_strategy/video_narrative/` y los exclusivos al paquete correspondiente. Actualizar los lectores de narrativa, localización y ediciones. |
| `src/skills/explainer/produce/`, `batch/` y guías | Repartir las instrucciones vigentes entre las skills de diseños y la documentación del productor o de lotes, según su función. Actualizar índices, exportación de documentos de Showcase y comandos que los referencien. |
| Adaptadores, contratos y rutas sustituidos | Retirar las implementaciones reemplazadas y la compatibilidad temporal solo cuando dejen de ser necesarias para trabajos previos. Mantener los servicios compartidos que otros módulos utilicen. |

**Retirada final prevista:** eliminar del repositorio **toda la carpeta `src/skills/explainer/`** cuando el inventario esté reconciliado y se hayan migrado y probado sus consumidores de código, configuración, comandos, Docker y documentación. Antes de aplicar esa eliminación, revisar el diff y las dependencias, comprobar que las rutas nuevas están en el artefacto de despliegue y contar con una revisión de Git que permita volver a la versión anterior. El hito de Cinemático puede cerrarse con la carpeta heredada todavía presente mientras otro diseño o servicio la use.

## Orquestación en el servidor y consumo

| Rol | Modelo | Encargo |
|---|---|---|
| Orquestador | Agente principal de Codex | Decide la estructura, asigna archivos, integra cambios y ejecuta las pruebas reales y de regresión. |
| Tarea pequeña | Luna con esfuerzo máximo | Inventario acotado, traslado mecánico de una sección de Markdown o verificación puntual de referencias. Un encargo y una comprobación por tarea. |
| Tarea mediana | GPT-6.1 Terra con esfuerzo alto | Revisión de un contrato de Showcase o MCP, o verificación de una parte aislada de la integración. |

Se comprobó que Codex CLI está instalado en `alfred-server`. Antes de delegar en la fase de implementación se verificará que los modelos y niveles de esfuerzo solicitados estén disponibles en la sesión autorizada del servidor. El orquestador puede asumir las tareas si un modelo solicitado no está disponible. Cada encargo llevará los archivos autorizados, el resultado esperado y la comprobación requerida. Las tareas en paralelo deben editar archivos distintos. Se trabajará en la rama indicada, sin crear copias del proyecto o del motor. Se registrarán modelo, esfuerzo y consumo cuando el ejecutor lo informe. El orquestador conserva la revisión final y repite pruebas únicamente cuando un cambio o fallo lo justifique.

## Inventario de retirada del piloto

- La definición y el catálogo de Cinemático pasan del registro anterior al paquete. Los lectores de definición migran al registro común.
- El adaptador anterior queda como importación de compatibilidad durante el piloto. Retirarlo al actualizar sus últimos consumidores y las pruebas que todavía comprueben la ruta histórica.
- El perfil de voz de Cinemático queda en el paquete. La CLI del motor conserva su comando de perfil y la entrada de voz. Las referencias al motor, la definición de Noticiero y los perfiles narrativos comunes conservan sus rutas en esta fase.
- La guía de publicación global ya ocupa su ubicación nueva. Los JSON editoriales, la retirada de src/skills/explainer/ y el traslado del motor compartido se hacen en pasos posteriores bajo los criterios indicados arriba.

## Resultado del piloto · Atlas Cinemático

El episodio «Piloto Cinemático · El Canal de Panamá» completó el flujo real por MCP como `job_e681fed03c`. La escena `atlas-v1` tiene siete cámaras, catorce capas y 97,18 segundos de voz y transcripción. El paquete editorial v2 conserva `title_alarmista_v1`, incluye cinco capítulos y generó las miniaturas A, B y C. El resultado está en la biblioteca.

La prueba descubrió dos fallos de reproducción. El motor intentaba interpretar el look satélite de Cinemático como un estilo de Noticiero, y una regla CSS histórica dejaba visible el canvas auxiliar del mapa sobre el escenario. Se corrigieron ambos y se reanudó la revisión del mismo trabajo. La revisión visual volvió a comprobar los dos formatos antes de habilitar publicación.

Se verificaron 73 pruebas específicas del backend, 168 pruebas unitarias y de seguridad del MCP, 4 de integración, 13 pruebas de banderas y 14 de estilos y composición de Noticiero. La batería histórica de Showcase conserva los mismos nueve fallos presentes en la línea base. La API de Showcase devolvió los tres catálogos Atlas verificados y el navegador dibujó en ambos formatos. Terra 6.1 en alto volvió a consultar por MCP el resultado final. Luna revisó las referencias de las pruebas de regresión.

Los archivos de perfil y la ejecución del adaptador se comprobaron dentro de Nexa. La prueba con un anfitrión independiente sigue pendiente antes de extraer el paquete. Para la siguiente migración conviene incluir en la instrucción de publicación los requisitos resueltos de la variante de miniatura, los hashtags y el tema del agradecimiento. El siguiente diseño propuesto es Atlas en Movimiento, para verificar la reutilización del flujo y las variantes de estilo sin mover todavía el motor compartido.

## Migración de Atlas en Movimiento

El paquete vive en `src/designs/nodeatlas/atlas-in-motion/` y conserva el ID público `atlas-en-movimiento`. El flujo declara las mismas etapas y abre la preparación de escenas cuando están listos la transcripción y los medios. El motor táctico, sus recursos y las cuatro variantes siguen en `src/templates/nodeatlas/atlas-en-movimiento/`. Se conservan `clasico`, `v4-atlas` (predeterminado), `v2-mando` y `v3-cine`.

Se trasladaron byte por byte `AGENTE-MCP.md` y `GUION-MCP.md`. El paquete contiene sus traducciones existentes y referencia la voz Charon; la configuración editorial conserva los perfiles que ya resolvía el productor. Los guiones y los planes visuales siguen usando las reglas originales. El brief de publicación expone la selección y revisión de la miniatura, los hashtags por plataforma y el tema obligatorio cuando aplica la variante del agradecimiento. Las instrucciones y la validación de entrega leen las mismas reglas resueltas del episodio.

La validación nativa comprueba el plan antes de la revisión en Chromium. La revisión espera el primer cuadro dibujado por el motor y conserva el control de los dos formatos. Si la revisión solicita corregir escenas, Reintentar abre esa etapa sobre el mismo episodio y conserva la voz, la transcripción y los medios válidos.

El trabajo real `job_09c20f6119` dejó el piloto «El estrecho de Magallanes» listo en NodeAtlas con el ID `c57d3626d22f428fb3fb2adb42f2e7a5`. Usó V4 · Atlas, Charon, cuatro imágenes acreditadas y 27 componentes en 109,66 segundos. Se revisó en 16:9 y 9:16, y el paquete editorial generó las miniaturas A, B y C. La API que consume Plantillas lo devuelve como `listo`, `ready: true`, sin archivos renderizados.

El catálogo distingue el estado editorial que escribe la preparación web de la instantánea fijada por MCP. Así un episodio que ya completó la revisión y la publicación editorial del agente aparece en Preparación. Las preparaciones iniciadas desde la web siguen verificando su firma de contenido.

Retirada posterior: las rutas Python `core/agente/designs/atlas_en_movimiento.py` y `atlas_en_mov_catalog.py` quedan como alias mientras existan consumidores de esos imports. La duplicación anterior del catálogo y la definición ya se retiró. La separación del motor compartido y la retirada de `src/skills/explainer/` siguen los criterios de cierre del plan.

## Migración de Mapas satelitales

El paquete `src/designs/nodeatlas/satellite-maps/` conserva el ID público `mapas-satelitales`, la voz Charon y los estilos Documentary y Dynamic, con Dynamic predeterminado. Las cuatro guías originales y sus traducciones se trasladaron al paquete conservando sus huellas. Las capacidades, piezas y parámetros continúan en el catálogo de Showcase y el motor compartido permanece en `src/templates/nodeatlas/mapas-satelitales/_mapas/`.

La prueba real `job_797764f971` preparó «Piloto Mapas satelitales · El lago Titicaca» con siete segmentos, dos imágenes acreditadas, revisión de ambos formatos y miniaturas A, B y C. La API de Plantillas lo devuelve como listo y preparado. No se inició grabación.

El módulo anterior `src/core/agente/designs/mapas_satelitales.py` permanece como alias para consumidores heredados. Al terminar la migración general, inventariar esos imports y retirar el alias cuando sus consumidores y pruebas hayan migrado. El marcador de transacción de producción permanece en la ruta histórica. La retirada de `src/skills/explainer/` sigue sujeta al cierre general del plan.


El adaptador de Mapas se dividió en módulos de configuración, ejecución, catálogo, tiempos, investigación, instrucciones, guion, escenas y publicación. La entrada del paquete mantiene los nombres que utiliza el flujo existente.

## Cara a Cara · paquete y piloto

El ID público `cara-a-cara` se resuelve desde `src/designs/nodeactualidad/cara-a-cara/`. El paquete contiene el flujo, las instrucciones de las cuatro etapas, los límites, la referencia de las cinco identidades y voces y el catálogo de Showcase. El adaptador separa configuración, investigación, instrucciones, guion y voz, escenas y publicación. La publicación sigue integrada en la entrega del guion, como en el contrato anterior. Se compararon las cuatro instrucciones resultantes con el adaptador del índice de Git y son idénticas. Los datos de personajes y el productor directo siguen usando el motor compartido `sandbox/nodeaction/_pizarra` y la base `sandbox/_proto`.

El piloto único «Eclipse solar y eclipse lunar: ¿qué los diferencia?» (`job_d10b62b11a`) completó el flujo autenticado de MCP con Nara: 14 planos, cinco imágenes acreditadas y 94,7 segundos de voz y transcripción. La API que consume Plantillas lo devuelve en `node_actualidad` con `status=listo`, `ready=true` y sin grabación. Showcase sirve el catálogo del paquete con 65 piezas y la revisión original. Pasaron 78 pruebas focalizadas y otras 14 de paquete y recuperación, con solapamiento entre ambas ejecuciones; el índice de diseños y `git diff --check` también pasaron. La batería histórica de Showcase mantiene nueve fallos de expectativas y datos heredados ya pendientes. El exportador general ya omite paquetes antes de leer rutas anteriores, pero su comprobación informa diferencias preexistentes en otras definiciones; no se regeneraron ni sobrescribieron.

Rutas que se conservan y criterio de retirada:

- `src/core/agente/designs/cara_a_cara.py` queda como alias para imports y trabajos anteriores. Retirarlo solo después de inventariar y migrar sus consumidores y sus pruebas de recuperación.
- `src/core/explainer/cara_a_cara_production.py` sigue siendo la implementación anfitriona usada por el productor directo y por el adaptador. Extraer sus responsabilidades restantes solo al migrar y comprobar ambas entradas sin duplicar el productor.
- `src/templates/nodeactualidad/cara-a-cara/assets/avatar/` y `assets/guides/` conservan identidades, voces, políticas y recursos utilizados por el productor, el motor y Showcase. Trasladarlos solo cuando todos los lectores, las URL y las referencias dinámicas tengan reemplazo probado y se haya comprobado la equivalencia de datos y medios.
- `src/templates/nodeactualidad/cara-a-cara/README.md`, `PLAN.md`, `work/briefs/voz.md` y las guías de personajes corresponden a la demo y a sus recursos; no se sustituyeron íntegramente por las instrucciones MCP, por lo que no se retiraron Markdown. Los fragmentos de instrucciones MCP procedían del adaptador Python.
- Los diarios históricos bajo `_tools/design-definitions/` deben conservar su vía de recuperación; los lectores actuales resuelven los contratos empaquetados y reconocen los formatos de diario anteriores. Retirar la compatibilidad únicamente tras inventariar y resolver las transacciones pendientes.
- La retirada completa de `src/skills/explainer/` sigue pendiente hasta migrar estrategias, narrativa, guías y todos sus consumidores de código, índices, comandos, Docker y documentación; se requiere comprobar el artefacto de despliegue y revisar el diff y la recuperación antes de eliminar la carpeta, según los criterios generales anteriores.

La comprobación visual posterior en Plantillas → NodeNews confirmó la ficha del piloto como «LISTO PARA GRABAR» y su registro de creación como «Lista · Listo». La apertura del enlace directo requiere la sesión autenticada de la aplicación.

## Resumen geopolítico · Atlas noticiero

El paquete `src/designs/nodeatlas/atlas-news/` conserva el ID público `sandbox-a476d9552a6cf43f01c78eb8`, las variantes Original y Dynamic News y el motor compartido `src/templates/nodeatlas/atlas-cinematico/_atlas/noticiero/`. La definición, el catálogo de Showcase y los perfiles del agente y de voz se resuelven desde el paquete. Los cuatro extractos españoles procedentes de las guías y sus traducciones inglesas conservan el contenido anterior. El adaptador separa configuración, investigación, catálogo, tiempos, instrucciones, guion, escenas y publicación; MCP, productor directo y Showcase resuelven la misma definición.

Se conservaron las diferencias previas de la voz: MCP usa el perfil de locutor de Noticiero y el productor directo mantiene la receta `binary` que ya aplicaba, incluidos sus silencios. Unificarlas cambiaría la salida y requiere una decisión editorial posterior. Las escenas de referencia de ambos estilos conservan sus huellas originales; no se modificó el motor gráfico. La revisión espera al primer cuadro efectivamente dibujado antes de evaluar la imagen.

Rutas que se conservan y criterio de retirada:

- `src/templates/nodeatlas/atlas-cinematico/_atlas/noticiero/AGENTE.md`, `GUION.md`, `INVESTIGACION.md`, `MENU.md` y las demás guías completas no están sustituidas íntegramente por los extractos MCP: las CLI, la orquestación, documentación y episodios anteriores todavía pueden leerlas. Retirarlas solo tras trasladar todo el contenido vigente, inventariar y actualizar consumidores directos y dinámicos y comprobar la recuperación de trabajos existentes.
- `src/core/agente/designs/noticiero.py` conserva el alias de importación; retirarlo después de migrar todos sus consumidores y verificar la reanudación de trabajos anteriores.
- El diario `.production-transaction.json` de la definición histórica permanece para recuperación. Retirarlo únicamente después de auditar y resolver las transacciones pendientes y comprobar los lectores compatibles.
- La retirada final de `src/skills/explainer/` queda pendiente hasta migrar estrategias, narrativa, guías y sus consumidores de código, índices, configuración, comandos, Docker y documentación; antes de borrarla se debe verificar el artefacto desplegable y revisar el diff y la recuperación conforme al criterio general de este plan.

El piloto único `job_e46b681e58`, «Resumen geopolítico del 23 al 29 de noviembre de 2026», usó Original, once segmentos, cinco fotografías de archivo acreditadas y 155,5 segundos de escena. La primera revisión encontró cuadros vacíos porque la captura precedía al dibujo de Atlas; se reabrieron las escenas del mismo trabajo y se incorporó la espera al primer cuadro. La revisión final pasó en 16:9 y 9:16, el plan no tuvo avisos y se prepararon las miniaturas. Plantillas → NodeAtlas mostró «LISTO PARA GRABAR» y «Lista · Listo»; el MCP confirmó el trabajo completo sin grabación.

Pasaron 24 pruebas focalizadas del paquete, publicación, anclas y auditoría; 91 pruebas de compatibilidad de diseños y publicación; y 14 pruebas gráficas del motor en ambos estilos y orientaciones. Las huellas de las escenas y del catálogo de referencia permanecieron iguales. También pasaron la verificación del índice y `git diff --check`. En pruebas adicionales persistieron dos fallos ajenos de Mapas satelitales: una prueba de recuperación que parchea la ubicación anterior y una fixture del productor directo sin perfil de voz heredado. La comparación visual automática comprueba cuadros del piloto; no se dispone de una comparación píxel a píxel anterior y posterior para cada escena posible.

La auditoría del repositorio ya revisa también las definiciones empaquetadas. Los lectores de opciones, formatos y localización conservan rutas históricas para archivos opcionales que este diseño no trasladó; deben migrarse al retirar esos recursos y comprobar sus consumidores. No se retiraron Markdown completos de Noticiero porque los fragmentos empaquetados no sustituyen sus guías completas.

## Atlas · Neón Geopolítica

El diseño público `atlas` se empaquetó en `src/designs/nodeatlas/atlas-neon/` con skill, flujo, instrucciones, catálogo, perfil y adaptador separado por configuración, investigación, guion, escenas y publicación. La configuración visual, fuentes, mapa 2.5D y componentes siguen en el motor compartido `src/templates/_tools/explainer-kit/designs/atlas/` y no se modificaron. El perfil de narración del paquete referencia la voz original en el contrato compartido para que no existan dos valores divergentes; Charon, alternativas, modelos, ritmo objetivo y silencios siguen siendo los anteriores. Los contratos de Showcase y sus huellas no cambiaron.

Las instrucciones originales de investigación, guion, medios y escenas y un storyboard de referencia se compararon exactamente con la línea base previa a la migración. El catálogo y seis archivos de configuración y componentes gráficos conservaron sus huellas. La publicación guarda las reglas editoriales efectivas al preparar el episodio y las reutiliza al validar y reanudar. El lector del catálogo del agente y el comprobador de storyboard resuelven también las definiciones empaquetadas. Se conservó el alias `src/core/agente/designs/atlas_neon.py` para imports anteriores.

Rutas pendientes y criterio de retirada:

- `src/templates/_tools/explainer-kit/designs/atlas/QUICK.md` y `DESIGN.md` son guías completas del motor y las usan el productor y la documentación compartida; los prompts MCP son instrucciones distintas y no las sustituyen. Trasladarlas o retirarlas solo después de migrar sus lectores, ejemplos, rutas dinámicas y documentación y de verificar trabajos antiguos.
- El contrato visual `src/templates/_tools/explainer-kit/designs/atlas/design.json` sigue siendo la fuente única de configuración visual y voz para el motor, la CLI de narración, el cierre y el cálculo de duración. No se duplica. Podrá dividirse solo tras migrar todos esos lectores y demostrar la misma salida y recuperación.
- `src/core/agente/designs/rough.py` y `rough_catalog.py` proporcionan servicios compartidos que siguen usando Rough y Neón. No retirarlos ni dividirlos sin migrar y probar ambos consumidores; el alias Neón se retira cuando cesen sus imports y se compruebe la reanudación de episodios existentes.
- La carpeta completa `src/skills/explainer/` se retira al final únicamente después de migrar y verificar todas las estrategias, narrativa, guías y referencias de código, configuración, índices, comandos, Docker y documentación, comprobar el artefacto desplegable y revisar el diff y la recuperación.

El gancho de revisión espera a que termine la carga de fuentes de la portada y vuelve a situar la escena antes de capturarla; no modifica el motor ni la animación. Se completó un único piloto MCP (`job_cc154259e3`, vídeo `ac3103ff00b844fe9e42be0e615b2a78`): el registro de Plantillas lo informa como listo en NodeAtlas, sin grabación ni publicación. La revisión manual detectó una narración de 167 palabras por minuto frente al objetivo existente de 118–135 y posibles rótulos del mapa persistentes en transiciones; debe revisarse su calidad antes de uso. La interfaz de Plantillas quedó cargando los vídeos, por lo que el estado se verificó mediante la API de la aplicación.

Se retiraron las antiguas definiciones JSON `src/templates/_tools/design-definitions/atlas/design.json` y `catalog.json` tras actualizar los lectores. No se retiró ningún Markdown: las guías antiguas que quedan son compartidas y aún tienen consumidores.

## Prototipo · Rough

El ID público `rough` se resuelve desde `src/designs/nodetech/prototype-rough/`. El adaptador delega al servicio compartido que también usa Atlas · Neón, conserva los prompts existentes, el catálogo de Showcase y el motor gráfico de `explainer-kit/designs/rough/`. La voz sigue referenciando el contrato original del motor. MCP y Showcase resuelven el paquete; el productor directo crea el diseño existente.

La identidad, los mercados, formatos, textos localizables, léxicos y guías de edición se trasladaron íntegros y con huellas verificadas a `src/designs/nodetech/prototype-rough/localization/`. Los lectores comunes resuelven esta carpeta desde el manifiesto del paquete, con compatibilidad para diseños que conservan la ruta histórica. Las capas narrativas v2 en inglés y portugués brasileño se añadieron como borradores; las voces y la identidad siguen pendientes de revisión editorial real. Las guías `explainer-kit/designs/rough/QUICK.md` y `DESIGN.md` siguen siendo compartidas. La retirada final de `src/skills/explainer/` mantiene los criterios descritos en Atlas · Neón.

El piloto MCP único «Cómo funciona un código QR» (`job_23a46cbc8d`, vídeo `e60ccc63acf6418099e65212e8b31dbc`) completó el flujo, con 16 planos y cuatro medios acreditados. La API de Plantillas lo devuelve en NodeTech como `listo`, `ready=true`, sin grabaciones; la interfaz se quedó cargando el listado. La revisión de apertura y cuadros en 16:9 y 9:16 no detectó oclusiones. Se corrigió la espera de fuentes del revisor antes de capturar la portada, sin modificar el motor. La voz generada va a 157 palabras por minuto y el control señala una posible confusión de «legible» con «elegible»; requiere escucha y revisión antes de usarla. Se retiraron los dos JSON antiguos de definición y catálogo, verificando el reemplazo; no se retiraron Markdown porque los que permanecen aún tienen consumidores.

### Ediciones multilingües por MCP — antecedentes

El manifiesto de Rough declara `localization_dir`; los lectores de formatos, identidad, guías y textos predeterminados resuelven el paquete y conservan la ruta histórica para los diseños que aún no migraron. Se trasladaron los 12 archivos de la antigua definición de Rough con sus huellas iguales, incluidas las guías Markdown y los léxicos. Las capas de estrategia `narrative_amarillista_v2` para `en-US` y `pt-BR` se añadieron como borradores y el preflight del piloto acepta ambos mercados.

El MCP expone `v2_get_language_edition` y `v2_create_language_edition`, limitados a trabajos del mismo propietario. Se reutiliza el servicio de ediciones, su preflight y sus checkpoints; una solicitud repetida consulta o reanuda la misma edición, sin grabar ni publicar. Las solicitudes MCP requieren Codex verificado, guardan esa elección en el trabajo y no usan un proveedor de respaldo; `codex_ready` muestra la disponibilidad comprobada. El comportamiento de las demás entradas no cambia. La skill común de ediciones describe estos pasos. Los contratos del resto de diseños no se anuncian como disponibles hasta migrarlos y probarlos.

La prueba real del trabajo `job_23a46cbc8d` para `en-US` creó la edición y llegó a `agent` (18 %), donde quedó fallida y reanudable: el aislamiento de Codex no está verificado para el kernel actual y la sesión del proveedor de respaldo expiró. El usuario pidió usar Codex, de modo que no se cambiaron políticas ni se reintentó con otro proveedor. Antes de completar el piloto debe verificarse de forma independiente el aislamiento real de Codex en el kernel vigente; luego se reanuda esa misma edición por MCP y se revisan su voz, traducción, miniaturas y sincronización. Los perfiles de idioma y las estrategias siguen en borrador hasta esa revisión.

La consulta MCP de `en-US` y `pt-BR` ahora indica `preflight_ready=false` cuando `codex_ready=false`, evitando anunciar como ejecutable un idioma con el ejecutor bloqueado. La prueba MCP de estado confirma que la edición inglesa permanece reanudable y que no existe una edición portuguesa. La prueba sintética parcial de permisos y las pruebas unitarias no sustituyen la matriz completa de herramientas ni una verificación independiente del kernel: no se ha ampliado la lista de builds aprobados. Dos casos históricos de `test_agent_isolation_guard.py` esperan que Claude no esté instalado y fallan en este host, donde el ejecutor sí está presente; las pruebas focalizadas de Codex y del agente de idiomas pasan.

### Adaptación editorial externa de idiomas — en curso

Rough dispone de `localization/SKILL.md` y `localization/flow.json` para describir la adaptación por un agente externo. El módulo compartido `src/core/explainer/editions/external_editorial.py` prepara el contexto editorial ya auditado, con revisión del original, investigación, diálogo, escenas, identidad y estrategias. La validación reutiliza el esquema y las reglas existentes y rechaza un original modificado o una entrega incompleta. La extracción se comprobó con el piloto QR y se probaron ambos mercados con datos de prueba.

El MCP ofrece búsqueda paginada de videos propios por título o ID con categoría, diseño y estados por idioma, junto con las herramientas de contexto y entrega editorial externa. El agente consumidor adapta guion, textos, publicación, capítulos, fuentes y créditos; el servidor valida IDs, anclas, cifras, versión de origen, autores, licencias y enlaces antes de guardar el checkpoint y continuar voz, transcripción, escenas y miniaturas. No requiere un modelo editorial en el servidor. La entrada antigua con agente interno se mantiene por compatibilidad.

El piloto usa el trabajo público job_23a46cbc8d y el mismo video original. La revisión inicial se recuperó con la entrega externa; se corrigió la extracción de capítulos, fuentes y créditos. La revisión en-US rev-003 completó el 100 % y quedó en needs_review. La revisión pt-BR rev-004 también completó el 100 % por el MCP principal y quedó en needs_review: conserva 16 componentes y los cuatro medios originales, con cuatro capítulos, tres fuentes, cuatro créditos y tres miniaturas. Una interrupción del servidor durante la primera revisión portuguesa se recuperó en el mismo trabajo y reutilizó la voz ya generada. Se adaptaron textos largos para evitar recortes, sin modificar el motor gráfico. La transcripción del año 1994 aparece dos veces a ambos lados de un límite de segmentos; el segundo reconocimiento tiene probabilidad 0,09 y la limpieza conserva las cifras. No se ha podido escuchar la voz para determinar si el eco es real: deben revisarse audio y subtítulos alrededor de 00:50–00:51, además del cierre, antes de aprobar. Se revisaron muestras de los 16 planos en 16:9 y 9:16 y las tres miniaturas, sin observar nuevos recortes en esas muestras. El cierre incluye una señal estimada que también debe revisarse con audio. La identidad sigue en borrador. Las revisiones requieren validación humana y no implican grabación ni publicación.

Pendiente de calidad: confirmar mediante escucha si la repetición proviene de la voz o del reconocimiento; corregir el subtítulo repetido sin ocultar la discrepancia original. Cualquier cambio futuro en la limpieza compartida de transcripción debe proteger las cifras auténticas, contemplar cifras escritas en palabras y cubrir tanto duplicaciones como repeticiones legítimas en pruebas antes de aplicarse a otros diseños. No editar checkpoints ni artefactos para simular una revisión exitosa.

Los contratos de los demás diseños no se anuncian como completos hasta migrar y probar sus identidades, voces, reglas y recursos. Mantener las guías compartidas y las rutas históricas mientras tengan consumidores; retirar src/skills/explainer/ al finalizar la migración y verificar que ningún lector estático o dinámico las use.


Comprobaciones adicionales: Plantillas muestra el piloto en NodeTech, listo; Showcase responde con la definición Rough y 134 entradas de catálogo. La batería focalizada del servidor pasó 256 pruebas, y la del MCP 163 con una omitida. Las once fallas anteriores de Showcase se revisaron: los casos de registro y aislamiento se actualizaron al catálogo vigente sin eliminar sus verificaciones; se corrigieron el acceso v1 a paquetes y motores compartidos, los episodios históricos opcionales y la consulta de un registro v2 desde un perfil v1. Una batería completa de Showcase pasó 111 pruebas y otra de rutas, seguridad, productor y ediciones pasó 72. El acceso v1 a rutas privadas y alias de recursos de otro perfil sigue bloqueado. La comprobación de espacios de los cambios preparados detectó espacios finales en prompts ya existentes de Cara a Cara, fuera de esta tarea.

La apertura del piloto se comprobó en la vista previa 16:9: el recuadro mantiene un margen de 32 píxeles tanto en español como en inglés. El componente emite en ambos casos la misma advertencia preexistente por falta de foco de la fotografía; esto no sustituye la revisión audiovisual completa.

## Titanes · NodeEconomy

El diseño público Titanes vive en src/designs/nodeeconomy/titanes/. El registro conserva el ID titanes, NodeEconomy como categoría y la demo titanes-ibm en NodePolitics. El productor directo y la preparación MCP reutilizan Explainer Kit. Se conservan la voz Alnilam y sus alternativas, la narrativa narrative_titanes_v1 y la dirección gráfica de Titanes.

El flujo separa configuración, investigación y medios, guion y voz, escenas y publicación. Las escenas admiten las poses de la biblioteca compartida mediante common.capas. El catálogo distingue la aprobación técnica de la licencia de uso. Las paletas y los escenarios por plano conservan los parámetros del motor. Showcase mantiene los sesenta IDs y sus parámetros históricos y registra también la miniatura C y la pregunta final como componentes comunes cargados. El exportador comprueba la definición y el catálogo del paquete.

La identidad es-419, los formatos y los contratos de textos y predeterminados de localización quedan como base para revisar cada mercado. No se anuncian en-US ni pt-BR. Para habilitar un mercado, completar su ficha de voz y cierre, contrastar las cadenas implícitas y las reglas editoriales, y verificar un episodio en ambas proporciones. Los presets por plano siguen vigentes. Una variante de estilo con selector propio requiere su catálogo y prueba de equivalencia entre el motor, el productor y Showcase.

Se trasladaron FABRICA.md a guides/production.md, GUIA-PRODUCCION.md a guides/scene-recipes.md y DESIGN.md a guides/visual-design.md. Se actualizaron la referencia del productor y el metadato de la política. La hoja QUICK.md sigue en el motor porque agent_context.py la carga por convención y tools/catalog.py la regenera. Retirarla cuando ambos lectores resuelvan y regeneren la versión del paquete y se confirme la recuperación de producciones anteriores. Las guías comunes del kit y los datos compartidos de capas permanecen en el motor. La retirada final de src/skills/explainer/ sigue sujeta a que migren y se prueben las estrategias, la narrativa, los índices, los comandos, los lectores dinámicos y el artefacto desplegable.

El piloto autenticado job_14fbc40a50, «Apolo y el precio de volver de la Luna», produjo 17 planos, nueve imágenes de archivo acreditadas y 108,1 segundos de escena con Alnilam. El perfil profesional conserva el mismo trabajo y su ID 687eb92e6f2f436e9617e41005156eac. El MCP devolvió completed, ready_to_record=true y recorded=false. El listado de NodeEconomy que usa Plantillas devolvió listo y ready=true, con miniaturas A, B y C y sin archivos de grabación. La vista previa devolvió HTTP 200. El navegador sin sesión fue redirigido a la pantalla de acceso de Plantillas.

El gateway v2 traduce la estructura de escenas de Titanes y conserva los IDs, valores y parámetros de sus piezas. El cliente autenticado verificó el catálogo unificado, los pasos y la entrega final. Showcase mostró la intro y la miniatura C en ambos formatos sin errores de JavaScript. Se reconcilió solamente la revisión de Titanes en el perfil, conservando NodePolitics como categoría de la ficha y NodeEconomy como categoría compartida. El contexto del productor directo carga la voz y la biblioteca existentes.

Pasaron 97 pruebas focalizadas del servidor y 51 del gateway, además del índice, el exportador de Titanes y la comprobación del diff. La batería ampliada de contexto directo encontró un fallo de resolución del estilo mobile en Cara a Cara, fuera de esta migración. El arranque de la API necesitó restaurar su configuración de montaje del HDD y verificar el peso de Whisper utilizado para voz y transcripción. El trabajo se completó en la misma producción y conservó las revisiones existentes.
