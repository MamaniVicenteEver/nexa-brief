# Plan de reutilización de componentes de NodeVisual

> Estado y evidencia del trabajo: [nodevisual-avance-reutilizacion.md](nodevisual-avance-reutilizacion.md).

Plan para Terra 6.1 Max en el próximo chat de implementación. Abarca Sovereign (`sovereign-reel`), Frontline (`frontline-briefing`) y Silhouette (`promo-silhouette`).

Un video nuevo debe poder elegir una pieza por su ID `plantilla.familia.componente` y aportar sus propias imágenes, clips, música, textos o letras según el contrato de la pieza. El creador resuelve el ID y prepara la escena con el motor existente. Showcase presenta el resultado con datos de muestra. Las demos y los videos existentes conservan el contenido y el comportamiento que tienen antes del cambio.

La primera entrega parte de **Sovereign**, que es el diseño de la captura. Se prueba primero un acabado y una transición con imágenes nuevas. El piloto completo añade música, un clip y letras sincronizadas. Los filtros y transiciones de los otros motores se preparan con el mismo criterio. Cada pieza se incorpora en un cambio pequeño con su propia evidencia.

## Qué existe y qué falta

Inventario comprobado en `alfred-server` el 5 de diciembre de 2026. La revisión de Git era `e1a1cf40` y el árbol remoto tenía cambios locales. Usa ese dato como referencia de la auditoría y vuelve a identificar el estado efectivo antes de implementar.

| Diseño | Componentes | Escenarios | Estado de reutilización |
|---|---:|---:|---|
| Sovereign | 52 | 41 | Capas, variantes, cámaras, acabados y transiciones disponibles en el motor. El catálogo declara parámetros para 50 de las 93 entradas, con tipos y dependencias incompletos. Las dos placas y los 41 escenarios dependen de sus ejemplos. |
| Frontline | 60 | 48 | Acabados y transiciones implementados. El creador ya admite `type: set` con los 48 IDs previstos y ajustes por escenario. El catálogo incluye parámetros para las 108 entradas, aunque hay datos genéricos, valores de demo y campos que requieren comprobación. |
| Silhouette | 35 | 0 | Las escenas y transiciones funcionan en Stencil. El catálogo público tiene 35 entradas sin campos `params` poblados. Parte de la información vive en los valores iniciales de cada componente y en las líneas de tiempo de ejemplo. |
| **Total** | **147** | **89** | **236 entradas inventariadas.** La disponibilidad en el motor, la reutilización final por ID y la compatibilidad con otro motor se verifican por separado. |

Los tres diseños aparecían en el catálogo MCP consultado. Sovereign y Silhouette se anunciaban sin audio por ese flujo. Frontline contempla narración y efectos. Los reproductores de Sovereign y Silhouette pueden usar audio y esa capacidad requiere conexión con el creador. Silhouette validaba `16:9` por el flujo de producción y su `9:16` seguía experimental. Quedó pendiente la consulta autenticada de los detalles por MCP en producción. En desarrollo, Showcase respondió y las rutas `/design-context` devolvieron HTTP 503. Trátalo como una verificación de integración y acota cualquier corrección a la causa que se reproduzca.

En Sovereign la validación previa aceptó una imagen sin recurso y un portal con un plano inexistente. El motor detecta ambos al cargar. Los parámetros de forma de `forge-workers` tienen validación, pero el alias `body` inexistente pasó el planificador. Son casos concretos que deben convertirse en errores con ubicación antes de llegar a la reproducción.

Las 29 tarjetas de transición corresponden a 12 de Sovereign, 12 de Frontline y 5 de Silhouette. Frontline tiene `crossfade` y `dip` entre sus IDs, y `fade` pertenece al inventario de Sovereign y Silhouette. El corte seco puede ser una operación de línea de tiempo o una transición registrada según el motor. Los cuatro temas de Silhouette son configuraciones de paleta, tipografía y estilo. Se registrarán como temas y quedan fuera del total de 236 tarjetas.

## Reglas para preservar las demos

1. **Toma la referencia antes del primer cambio.** Identifica la app, el perfil efectivo, la revisión, los cambios del usuario y los motores que se sirven. La carpeta auditada reside en `alfred-server`, bajo `~/Projects/Git-Projects/nexa-brief/nexa-brief/nexa-brief-server/src/templates/node_visual/`. El checkout local observado no contenía esa carpeta. Si sigue así, verifica la fuente remota y trabaja en un entorno autorizado y aislado. Conserva el estado del usuario, incluidos los cambios aún sin commit.
2. **Registra qué está protegido.** Incluye los tres `index.html`, sus manifiestos y configuraciones, líneas de tiempo y escenas, medios, licencias, productores y enlaces de episodios existentes que alcance el cambio. Para Sovereign incluye también la referencia de `sovereign-usa`. Anota los IDs, URLs de vista previa, duración, formatos, reloj de audio y versiones del motor. Guarda hashes de los archivos de demo y de su catálogo visible, incluidas las referencias a pósteres y demos cuando apliquen. Toma como referencia la app y la fuente efectivamente desplegadas, además del checkout que vayas a modificar.
3. **Aísla la entrada nueva.** La composición por ID será una opción explícita del flujo de creación existente. La entrada antigua conserva su validación y materialización actual. Las escenas de prueba viven en el Sandbox del perfil autorizado, con un identificador nuevo y medios propios. Usa el motor compartido y ten en cuenta que los recursos incluidos con el motor, como las fuentes, son parte del diseño. Los medios editoriales se resuelven como recursos del episodio.
4. **Compara antes y después.** Con la misma versión de navegador, renderizador, formato y tiempos, comprueba cuadros al inicio, en texto visible, durante una transición y al cierre. Revisa los puntos afectados por el cambio, errores del navegador, duración, seek, audio y encuadre. Compara IDs, rutas y datos de catálogo que consume Showcase. Si la comparación de píxeles presenta variaciones propias del entorno gráfico, mide primero la variación de dos capturas de referencia en ese entorno y revisa visualmente las diferencias del candidato. Cuando el cambio toca un motor, repite la prueba del diseño y de sus demos consumidoras en los formatos que declara. Cuando solo toca el creador, verifica también que los proyectos con el contrato anterior siguen abriendo y preparando sus escenas.
5. **Cierra cada bloque con evidencia.** Registra la comparación, los checks y los casos pendientes. Si aparece una diferencia en una demo, descarta el cambio conflictivo del candidato o aísla la semántica nueva en la ruta explícita de producción. Un bloque con diferencias sin resolver o sin acceso al entorno de comparación queda pendiente. Cuando un cambio afecte reproducción, captura, caché o procesos de fondo, mide CPU, memoria y liberación de recursos conforme a `AGENTS.md`.

Los trabajos de esta iniciativa se limitan al registro de componentes, contratos, resolución de datos, adaptadores, integración de medios y pruebas necesarias. Cualquier rediseño de Showcase, actualización general de dependencias, reorganización de motores, traslado de medios o cambio de autenticación requiere un encargo separado. La implementación se verifica de forma aislada. Grabar, publicar, subir a Git, desplegar o reiniciar servicios requieren la autorización que corresponda al encargo. Usa las herramientas de diagnóstico en modo lectura para confirmar el estado de los servicios existentes.

## Contrato de producción

El identificador completo conserva el ID canónico de cada diseño y el ID de catálogo de la pieza. Por ejemplo, `sovereign-reel.layers.image-ink` se traduce a una capa nativa `image` con `ink` y, cuando corresponda, animación de revelado. `sovereign-reel.finish.sepia` se traduce a un acabado del motor. `frontline-briefing.sets.photo-cards` usa el mecanismo de escenarios de Frontline. Sigue los nombres ya usados donde correspondan y publica los alias que sean necesarios para conservar referencias existentes.

Cada pieza que se habilite debe asociar a su ID los siguientes datos:

| Datos del contrato | Qué necesita saber el creador |
|---|---|
| Identidad y compatibilidad | Diseño propietario, ID estable, tipo de pieza, revisión del contrato, motores de destino y formatos verificados. |
| Entrada | Campos obligatorios y opcionales, tipos reales de JSON, valores por defecto, unidades, límites, enumeraciones, condiciones entre campos y ejemplo neutro. |
| Ubicación | Si aplica al video, a una escena, a una capa, a un cambio entre escenas o a una pista de texto o audio. Define el reloj global o local y el orden de dibujo o de aplicación. |
| Recursos y relaciones | IDs de imágenes, clips, música o siluetas del proyecto. Referencias a planos, capas y texturas. Requisitos de canal alfa, orientación, fuente o licencia cuando el componente los necesite. |
| Conversión | Implementación existente y transformación probada a su formato nativo, incluidos los valores de variante y la forma de resolver dependencias. |
| Estado | Nativo, integrado, referencia o pendiente. Cumplir los criterios de aceptación permite publicar el estado integrado por motor y formato. |

Mantén una definición canónica de cada contrato y referencia desde el catálogo existente. Aprovecha las definiciones en `_tools/design-definitions`, los esquemas nativos y los adaptadores actuales según sus responsabilidades. Si el archivo actual mezcla metadatos de la demo con la presentación, usa una definición de producción vinculada por ID y deja intacto el consumo histórico. La vista previa conserva sus datos de muestra. Los ejemplos consultables por el creador deben usar IDs de ejemplo y omitir rutas privadas.

El flujo queda en este orden en la entrada de producción existente:

1. Descubrir el componente y su contrato para el motor de destino.
2. Resolver los IDs de medios mediante el servicio del proyecto, con límites y reglas de acceso existentes. Para un medio obligatorio ausente, devuelve el error del proyecto y conserva los medios de muestra únicamente en Showcase.
3. Validar campos y referencias antes de compilar. Señalar el ID y la ubicación del campo, por ejemplo `escenas[0].componentes[1].datos.medio`. Comprobar tipos, campos obligatorios, recursos disponibles, tiempos, relaciones entre planos o capas, ciclos y formatos según el contrato que se incorpore. Los tramos de transición deben coincidir con el intervalo en el que sus fuentes están disponibles.
4. Convertir la selección a la escena nativa. Usar el compilador y reproductor actuales. Registrar en el proyecto los IDs y revisiones resueltos que permiten repetir la preparación. Usa el mecanismo de versiones que exista para ese diseño antes de introducir otro.
5. Revisar la escena y los formatos declarados. La compatibilidad se declara por destino. La portabilidad se demuestra ejecutando la pieza en el segundo motor con datos distintos y con una comparación visual esperada.

La siguiente forma ilustra la entrada deseada. Conserva los nombres que exija el contrato real del creador. El ejemplo usa un segundo de solape para el fundido y música del episodio.

```json
{
  "plantilla": "sovereign-reel",
  "formato": "16x9",
  "duracion": 8,
  "musica": { "medio": "musica-del-episodio" },
  "acabado": { "id": "sovereign-reel.finish.sepia" },
  "escenas": [
    {
      "id": "a", "inicio": 0, "fin": 4.5,
      "componentes": [
        { "id": "sovereign-reel.layers.image", "datos": { "medio": "foto-a" } },
        { "id": "sovereign-reel.layers.text", "datos": { "texto": "Título nuevo" } }
      ]
    },
    {
      "id": "b", "inicio": 3.5, "fin": 8,
      "componentes": [
        { "id": "sovereign-reel.layers.image", "datos": { "medio": "foto-b" } }
      ]
    }
  ],
  "transiciones": [
    { "id": "sovereign-reel.transitions.crossfade", "desde": "a", "hasta": "b", "inicio": 3.5, "duracion": 1 }
  ]
}
```

## Orden de implementación

| Bloque | Prioridad y alcance | Resultado para cerrar |
|---|---|---|
| **0. Referencia de las demos** | Obligatorio antes de tocar código. Identificar fuente, perfil, flujo y captura de referencia. Registrar el estado individual del inventario. | Comparación reproducible y entorno aislado. Identificar la ruta normal de creación y de consulta de componentes. |
| **1. Primera composición Sovereign** | Muy alta. Implementar el contrato mínimo, `layers.solid`, `layers.image`, `layers.text`, `finish.clean`, `finish.sepia` y `transitions.crossfade`. Hacer funcionar lista y detalle de estas piezas en el flujo usado por el creador. | Dos escenas preparadas por la entrada normal, con medios ajenos a la demo y un fundido. Cambiar imágenes y textos mediante datos. Comprobar 16:9 y 9:16, y rechazar antes de reproducir cuando falte un recurso. Mantener la demo equivalente. |
| **2. Filtros y transiciones** | Muy alta. Terminar primero acabados y transiciones simples de Sovereign. Seguir con los nativos de Frontline y Silhouette, incluidos los temas de este último. Incorporar los telones y efectos compuestos cuando estén resueltas sus capas. | Cada ID documenta controles, valores, orden y tiempos. La transición se verifica antes, durante y después del cambio con escenas de contenido nuevo. Para acabados prueba texto, imagen y al menos una segunda combinación de datos. |
| **3. Medios y sincronización** | Muy alta. Avanza en cuanto exista el recorrido del bloque 1, sin esperar todos los efectos. Asegurar imagen con y sin alfa y texto. Conectar música por ID. Integrar al menos un clip con entrada y salida. Implementar letras por frase y, si hay tiempos por palabra, su marcado sincronizado. Reusar la resolución, mezcla y temporización existentes donde encajen. | Video piloto con imágenes, clip, música y letras propios. Revisa sincronía en reproducción, pausa y salto hacia delante y atrás. Comprueba manejo de medios ausentes, duración, derechos de los insumos y encuadre en los formatos del piloto. |
| **4. Capas básicas y composición** | Alta. Variantes de imagen y texto, rótulos, paneles, créditos, cámaras, portal, marco, introducción y cierre. | Cada pieza admite sus datos reales, aplica valores iniciales correctos y reporta referencias inválidas y ciclos. Las variantes reutilizan su implementación base cuando corresponda. |
| **5. Uso entre motores** | Alta para familias comunes. Empieza por `clean`, `sepia`, corte o fundido. Define qué diferencias visuales son esperadas y si el acabado se aplica por capa, escena o video. | Al menos un acabado y una transición invocados desde un segundo motor mediante los IDs acordados. Usa el adaptador de destino o una implementación compartida existente si cumple el mismo contrato visual. Los casos incompatibles reciben un error explícito. |
| **6. Gráficos, ambiente y acciones** | Media. Banderas, emblemas, formas, partículas, humo, mapas, efectos y montajes especializados. | Recursos sustituibles, semilla o tiempo determinista cuando aplique, composición estable y mediciones si el efecto cambia el consumo del motor. |
| **7. Recetas y escenarios** | Menor. Parametriza recetas de Frontline y los escenarios con utilidad editorial. Cubre los 89 escenarios con una decisión por ID y prioriza retrato, habitación, tarjetas de fotos, mapas genéricos y cierre. | Estado por escenario con su motivo. Los que se promueven tienen recursos explícitos, sustitución de nombres y contenidos, y dependencias resueltas. Los muy ligados a su producción conservan el estado de referencia hasta que se justifique un equivalente reutilizable. |

En el bloque 3, una pista de música se gobierna por el reloj del episodio y tiene tiempos de entrada, salida y volumen. Un clip define el tramo del archivo, el encaje, el tiempo de la escena y el tratamiento de su audio. Un título, un subtítulo y una letra sincronizada llevan tiempos y validaciones propios. Revisa primero si hay un adaptador de clips o letras en Nexa que encaje. Si hace falta una función nueva, intégrala en el motor del piloto con la menor superficie posible y comprueba que el mismo instante dé el mismo resultado al buscarlo o capturarlo. El soporte se anuncia por diseño después de probarlo.

## Verificación y registro de avance

Una entrada pasa a **integrada** cuando el flujo normal descubre su contrato, recibe datos del proyecto, compila su formato nativo, reproduce el resultado con dos conjuntos distintos de datos y verifica los formatos declarados. Si la pieza se ofrece por MCP, comprueba también la consulta autenticada y el recorrido de preparación mediante esa entrada. Conserva al menos un caso negativo relevante y confirma la equivalencia de las demos afectadas. En un efecto sin medios propios, los dos conjuntos son composiciones o parámetros diferentes. Para una pieza **nativa**, la implementación existe y sigue pendiente de cumplir alguno de esos pasos. **Referencia** corresponde a una escena ilustrativa acoplada al demo. **Pendiente** corresponde a una capacidad que requiere implementación o integración aún sin comprobar.

El piloto completo usa dos versiones de la misma receta con imágenes, textos y audio propios, en un entorno permitido. Incluye al menos una transición, un acabado, un clip y una letra con tiempos. Verifica la vista previa en 16:9 y 9:16 para Sovereign, los tiempos al saltar por la línea de tiempo y los casos de datos inválidos. Comprueba también que puede prepararse aunque los medios editoriales de las demos queden fuera de su conjunto de recursos. Registra el resultado que llega al creador y el que muestra Showcase desde el componente compartido.

Por cada pieza anota **ID, bloque, commit o revisión inspeccionada, estado, motor de destino, formatos, datos de prueba, verificación de demo y pendiente concreto**. Empieza por los casos que ya fallaron en la auditoría y por el recorrido de usuario. Usa pruebas nuevas cuando cubran una regresión específica y no exista cobertura equivalente. Registra cualquier parte sin comprobar como pendiente. Cuando un cambio abarque varias piezas de la misma familia, comprueba cada ID afectado y deja una evidencia por pieza.

## Punto de partida en el código

Las rutas siguientes son relativas a `nexa-brief-server` en el checkout que se verificó en `alfred-server`. Antes de una edición, lee los `AGENTS.md` aplicables y las guías que correspondan al trabajo.

| Trabajo | Código para inspeccionar |
|---|---|
| Registro de diseños y catálogo | `src/templates/_tools/design-definitions/<diseño>/design.json`, `catalog.json`, `src/core/agent/design_context.py` y `src/presentation/api/routers/agente.py`. |
| Contrato y compilación Sovereign | `src/templates/node_visual/sovereign-reel/_engine/catalog.json`, `schema/scene.schema.json`, `core/renderer.js`, `layers/`, `fx/` y `presets/looks.json`, bajo `_engine/`. |
| Preparación Sovereign | `src/core/agente/designs/sovereign_external.py`, `sovereign_prepare.py`, `native_scene_preflight.py`, `native_asset_plan.py` y el inicializador existente en `stencil_stage.py`. |
| Frontline | `src/core/agente/designs/frontline_external.py`, `frontline_scene.py`, y `_engine/kit/`, `_engine/schema/`, `_engine/presets/` y `_engine/fx/` bajo el diseño. |
| Silhouette | `src/templates/node_visual/promo-silhouette/data/`, `schema/timeline.schema.json`, `components/`, `engine/core.js` y `src/core/agente/designs/stencil_external.py`. |
| Verificación visible | Vista previa del proyecto, módulos `showcase.js` de los motores que los tienen, tarjetas existentes y herramientas de captura y revisión ya disponibles. |

## Encargo para pegar en el próximo chat

> Eres Terra 6.1 Max y te encargas de implementar el plan de reutilización NodeVisual. Lee `docs/nodevisual-plan-reutilizacion.md`, los `AGENTS.md` de la ruta real y los archivos del bloque en curso. El objetivo es preparar un video nuevo mediante IDs `plantilla.familia.componente` y datos de su proyecto, con filtros y transiciones primero. Showcase es la vista de muestra. Preserva las demos actuales y sus dependencias, así como el funcionamiento de los videos existentes, y compruébalo después de cada cambio. Trabaja sobre el flujo, motores y catálogos existentes. Implementa un bloque a la vez y verifica cada pieza. Continúa todos los bloques en el orden del plan, registra por ID lo probado y lo pendiente, y conserva las demos. Conserva los cambios de otros en el checkout y mantén las pruebas en el entorno aislado. La edición de la demo, la grabación, la publicación, el despliegue y los cambios de servicios quedan fuera de este encargo. Si falta una posibilidad técnica, demuestra el límite y sigue con los trabajos que no dependan de ella.

## Inventario por diseño y bloque

Cada ID del anexo se entiende dentro del diseño de su encabezado. Las entradas de una misma fila comparten prioridad y estado inicial de auditoría. Dentro de cada fila se avanza de izquierda a derecha salvo que una dependencia técnica requiera otro orden.

### Sovereign `sovereign-reel`

| Bloque | Grupo | Estado inicial | IDs |
|---|---|---|---|
| 1 | Capas básicas | Nativo | `layers.solid`, `layers.image`, `layers.text` |
| 1–2 | Acabados | Nativo | `finish.clean`, `finish.sepia`, `finish.noir`, `finish.red-black`, `finish.trailer`, `finish.poster`, `finish.poster-rwb` |
| 1–2 | Transiciones simples | Nativo | `transitions.crossfade`, `transitions.fade`, `transitions.whip`, `transitions.zoomflash`, `transitions.iris`, `transitions.ink`, `transitions.blinds`, `transitions.startear` |
| 2, tras sus capas | Telones compuestos | Nativo con dependencias | `transitions.cover-pillar`, `transitions.cover-cloth`, `transitions.cover-flag`, `transitions.cover-waves` |
| 4 | Variantes, cámaras y composición | Nativo | `layers.image-portrait`, `layers.image-ink`, `layers.text-title`, `camera.parallax`, `camera.shake`, `layers.quad`, `layers.quad-frame`, `layers.portal` |
| 4 | Placas editoriales | Referencia de composición | `titles.editorial-intro`, `titles.editorial-outro` |
| 6 | Gráficos y ambiente | Nativo | `layers.pillar`, `layers.flag`, `layers.flag-plain`, `layers.flag-canton`, `layers.flag-raise`, `layers.star`, `layers.roundel`, `layers.sunburst`, `layers.rays`, `layers.searchlight`, `layers.flash`, `layers.smoke`, `layers.particles-dust`, `layers.particles-embers`, `layers.particles-bubbles`, `layers.particles-debris`, `layers.particles-fireworks` |
| 6 | Acciones y mapas | Nativo con dependencias | `layers.mapboard`, `layers.squadron`, `layers.forge-workers` |
| 7 | Habitación, retrato, mapa y cierre | Referencia de producción | `sets.s03-room`, `sets.sovereign-usa.s03-room`, `sets.s08-leader`, `sets.sovereign-usa.s08-leader`, `sets.s17-map-board`, `sets.sovereign-usa.s20-map-board`, `sets.s18-finale`, `sets.sovereign-usa.s22-finale`, `sets.sovereign-usa.s23-liberty-title` |
| 7 | Otros planos del demo principal | Referencia de producción | `sets.s01-medals`, `sets.s02-flag-skyline`, `sets.s04-workers`, `sets.s05-soldier-eagle`, `sets.s06-worker-serpent`, `sets.s07-ink-battle`, `sets.s09-factory`, `sets.s10-railway-gun`, `sets.s11-aircraft-crane`, `sets.s12-star-tanks`, `sets.s13-submarine`, `sets.s14-hands-book`, `sets.s15-artillery`, `sets.s16-artillery-fire` |
| 7 | Otros planos de Sovereign USA | Referencia de producción | `sets.sovereign-usa.s01-medals`, `sets.sovereign-usa.s02-flag-skyline`, `sets.sovereign-usa.s04-rally`, `sets.sovereign-usa.s05-gi-eagle`, `sets.sovereign-usa.s06-riveter-serpent`, `sets.sovereign-usa.s07-ink-beach`, `sets.sovereign-usa.s09-carrier`, `sets.sovereign-usa.s10-submarine`, `sets.sovereign-usa.s11-hands-torch`, `sets.sovereign-usa.s12-assembly`, `sets.sovereign-usa.s13-battleship`, `sets.sovereign-usa.s14-airfield`, `sets.sovereign-usa.s15-roundel-tanks`, `sets.sovereign-usa.s16-landing`, `sets.sovereign-usa.s17-artillery`, `sets.sovereign-usa.s18-artillery-fire`, `sets.sovereign-usa.s19-flag-raise`, `sets.sovereign-usa.s21-victory-night` |

### Frontline `frontline-briefing`

| Bloque | Grupo | Estado inicial | IDs |
|---|---|---|---|
| 2 | Acabados | Nativo | `finish.clean`, `finish.sepia`, `finish.color`, `finish.archive`, `finish.archive-heavy` |
| 2 | Transiciones | Nativo | `transitions.crossfade`, `transitions.dip`, `transitions.whip`, `transitions.flash`, `transitions.zoom`, `transitions.ink`, `transitions.fog`, `transitions.fog-quick`, `transitions.clouds`, `transitions.bars`, `transitions.cloth`, `transitions.blood` |
| 4 | Capas generales y cámaras | Nativo | `layers.image`, `layers.sprite`, `layers.label`, `layers.tag`, `layers.panel`, `layers.backdrop`, `layers.title3d`, `layers.bars`, `camera.screen`, `camera.stage`, `camera.globe` |
| 6 | Gráficos, mapas y ambiente | Nativo | `layers.roundel`, `layers.flag`, `layers.arrow`, `layers.front`, `layers.territory`, `layers.shape-rays`, `layers.shape-crossframe`, `layers.shape-splat`, `layers.shape-emblem`, `layers.shape-streets`, `layers.city`, `layers.smoke`, `layers.streaks`, `layers.clouds`, `layers.rockets`, `layers.snow` |
| 7 | Recetas | Nativo con datos por revisar | `recipes.screen`, `recipes.photo_cards`, `recipes.finale`, `recipes.footage`, `recipes.diary`, `recipes.bars_title`, `recipes.sunburst_title`, `recipes.cutout_collage`, `recipes.stencil_collage`, `recipes.emblem_stamp`, `recipes.insignia`, `recipes.banner`, `recipes.city_plan`, `recipes.globe_sequence`, `recipes.stage_sequence`, `recipes.run_to` |
| 7 | Fotos, archivo, mapa y cierre | Nativo por `type: set`, condicionado a su contenido de origen | `sets.photo-cards`, `sets.archive-1`, `sets.berlin-map`, `sets.victory` |
| 7 | Otros escenarios 1–12 | Nativo por `type: set`, condicionado a su contenido de origen | `sets.insignia`, `sets.three-years`, `sets.barbarossa`, `sets.typhoon`, `sets.casualties`, `sets.stalingrad`, `sets.bombers`, `sets.bomber-close`, `sets.street-plan`, `sets.years`, `sets.allied`, `sets.seelow` |
| 7 | Otros escenarios 13–24 | Nativo por `type: set`, condicionado a su contenido de origen | `sets.explosions`, `sets.seelow-top`, `sets.assault-cuts`, `sets.offensive`, `sets.train`, `sets.defenses`, `sets.banner`, `sets.target`, `sets.push`, `sets.stamp-1945`, `sets.old-young-weak`, `sets.street-war` |
| 7 | Otros escenarios 25–36 | Nativo por `type: set`, condicionado a su contenido de origen | `sets.street-assault`, `sets.archive-2`, `sets.reichstag-model`, `sets.fast-cuts`, `sets.statue-bridge`, `sets.diary`, `sets.archive-3`, `sets.bars-seelow`, `sets.tank`, `sets.paper-reichstag`, `sets.archive-dark`, `sets.enter-berlin` |
| 7 | Otros escenarios 37–44 | Nativo por `type: set`, condicionado a su contenido de origen | `sets.archive-4`, `sets.bars-through`, `sets.archive-5`, `sets.interior`, `sets.hitler-dead`, `sets.arrow-down`, `sets.run-to`, `sets.archive-6` |

### Silhouette `promo-silhouette`

| Bloque | Grupo | Estado inicial | IDs |
|---|---|---|---|
| 2 | Transiciones | Nativo sin parámetros públicos | `transitions.cut`, `transitions.fade`, `transitions.wipe`, `transitions.iris`, `transitions.bars` |
| 4 | Bases y títulos | Nativo sin parámetros públicos | `scenes.plain`, `scenes.figure`, `titles.editorial-intro`, `titles.editorial-outro` |
| 6 | Gráficos y figuras | Nativo sin parámetros públicos | `scenes.angled-panel`, `scenes.bar-sweep`, `scenes.bust-row`, `scenes.doorway`, `scenes.flag-crest`, `scenes.frame-lines`, `scenes.gear`, `scenes.glass-lines`, `scenes.hero-bust`, `scenes.horizon`, `scenes.locket`, `scenes.profile-bust`, `scenes.profile-portrait`, `scenes.roundel`, `scenes.title-roundel`, `scenes.windows` |
| 6 | Acciones y formas especializadas | Nativo sin parámetros públicos | `scenes.aim-shadow`, `scenes.carrier`, `scenes.corridor`, `scenes.crack-split`, `scenes.jets`, `scenes.reel`, `scenes.shard-star`, `scenes.shatter`, `scenes.spiral-tunnel`, `scenes.star-burst` |

El bloque 2 también cubre los temas `noir-crimson`, `red-black`, `white-black` y `blue-black`. Publícalos con su propia compatibilidad y controles. Su disponibilidad no implica soporte de posprocesado de Sovereign o Frontline.
