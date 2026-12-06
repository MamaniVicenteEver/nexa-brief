# Estado de reutilización NodeVisual

Revisión: 6 de diciembre de 2026. Base inspeccionada: `e20b08ea` más cambios de trabajo sin commit en el servidor. Este documento registra el código y las pruebas; no anuncia un despliegue.

**El plan completo sigue abierto.** Hay 60 IDs con contrato conectado y pruebas del adaptador en el checkout: 33 de Sovereign, 17 de Frontline y 10 de Silhouette. El catálogo consultado contiene 242 entradas entre los tres diseños, incluidas las entradas virtuales de video y temas. Los otros 182 IDs requieren una decisión o pruebas adicionales; algunos tienen soporte nativo anterior, pero no se han certificado aquí con recursos ajenos a su demo.

## Dónde está cada cosa

- Plan: [nodevisual-plan-reutilizacion.md](nodevisual-plan-reutilizacion.md).
- Ejemplos de entrada validados: [nodevisual-uso-componentes.md](nodevisual-uso-componentes.md).
- Contratos y conversión: `src/core/agente/designs/sovereign_components.py`, `frontline_components.py` y `stencil_components.py`; consulta vinculada a `src/core/agent/design_context.py`.
- Medios Sovereign: `sovereign_image.py`, `sovereign_music.py`, `sovereign_video.py` y el módulo de reproducción `_engine/core/video.js`.
- Pruebas unitarias: `tests/unit/test_sovereign_components.py`, `test_frontline_components.py` y `test_stencil_components.py`. Guiones visuales e instrucciones: [tests/visual/nodevisual/README.md](../tests/visual/nodevisual/README.md).
- Resultados y capturas sintéticas persistentes: [nodevisual-evidencia](nodevisual-evidencia/README.md).

## Disponibilidad real

Los cambios de Python están en el checkout del servidor y visibles para la API de desarrollo. La API de producción que utiliza el MCP **todavía no contiene estos archivos Python**; no se ha reiniciado ni desplegado. La consulta del agente de desarrollo devolvió 503 al no estar configurado su token; la de producción devolvió 403 sin credenciales. Se probaron las rutas por ASGI en un proceso aislado, no con el MCP de producción. Por tanto, ningún ID de este informe debe marcarse como disponible en producción hasta realizar esa integración y su comprobación.

El contrato se consulta desde `GET /api/v1/agente/design-context/{diseno}/components` y su detalle. En la etapa de escenas, el contexto ofrece el esquema de composición y el envío usa `POST /api/v1/agente/jobs/{id}/escenas`. Los contratos nuevos son explícitos mediante `component_schema`; las entradas nativas anteriores mantienen su recorrido. La lista de componentes es contexto de lectura y su campo `creation_supported` no equivale a habilitación de producción.

## Medios y límites comprobados

- Sovereign acepta imágenes de proyecto; si una imagen tiene alfa, conserva una copia PNG y mantiene el JPEG anterior para compatibilidad. No usa medios de muestra de la demo.
- La música se selecciona por ID de biblioteca. Su inicio, fin, desplazamiento de origen y volumen se guardan junto con su referencia y licencia. Las letras se aceptan por frase o con tiempos de palabra y se guardan junto con la escena.
- El piloto de Sovereign usa un clip propio de prueba, imágenes, música y letras sintéticas; se verificaron entrada, salida, pausa, avance y retroceso en 16:9 y 9:16. El flujo existente admite clips de sus proveedores autorizados, los prepara sin audio propio y limita su duración. Falta comprobar la carga de un archivo local del usuario por la interfaz y la grabación final. No se afirma mezcla del audio original del clip.
- Frontline: las 12 transiciones nuevas solo están habilitadas entre dos planos `archive`; el acabado elegido es global y sustituye los acabados por plano de las recetas para ese contrato. Otros tipos de plano siguen pendientes.
- Silhouette: los cuatro temas, cinco transiciones y `scenes.plain` se probaron en 16:9. El formato vertical sigue siendo experimental para este diseño.
- Los portales validan planos existentes, intervalos y ciclos; todavía rechazan fuentes que contengan clips de video. Los marcos exigen una imagen padre del mismo plano. Los videos y las letras mantienen sus propios relojes explícitos.

## Comprobaciones

Pasaron las pruebas unitarias y de integración aislada de los contratos y de la revisión, incluidas pruebas con FFmpeg real y la ruta HTTP en proceso. Los resultados visuales individuales están en la carpeta de evidencia. La comparación A/B controlada de Sovereign registró siete cuadros idénticos y uno con una diferencia media inferior a 0,000008 sobre 255. La revisión final abrió las tres demos en ambos formatos sin errores de página ni medios ausentes; las diferencias de la captura final frente a una referencia anterior usan condiciones de navegador distintas y no constituyen una comparación A/B controlada. La demo de Frontline contiene cambios de otros presentes en el checkout que se respetaron. Se abrió la versión actual en 16:9 y 9:16 sin errores ni medios ausentes, sin cambios de sus archivos durante la comprobación; falta una comparación A/B con una referencia posterior a esos cambios.

La batería ampliada ejecutó 139 pruebas: 138 pasaron y una falló en `cara-a-cara`, porque su estilo predeterminado `mobile` no aparece en el catálogo de estilos. Ese diseño y los archivos implicados estaban sin cambios respecto a HEAD y no se modificaron en este trabajo. En la repetición con dos comprobaciones adicionales y excluyendo ese caso ajeno pasaron 140 pruebas. La prueba visual usó recursos sintéticos y resoluciones de vista previa. No se grabó ni publicó video. Quedan pendientes la verificación de salida final a resolución de producción, consumo con los trabajadores de render, carga propia de clips y derechos concretos de cada recurso real.

## Orden pendiente

1. Completar y comprobar la integración en el servicio de producción cuando corresponda, sin interrumpir trabajos existentes.
2. Terminar las capacidades de alta prioridad de los bloques 2–4 en los diseños que aún carecen de contrato, y probar los clips de usuario por la entrada real.
3. Demostrar los mismos IDs de acabado y transición en dos motores con diferencias visuales documentadas; hoy existen contratos separados por diseño.
4. Completar capas de gráficos, ambiente y acciones del bloque 6.
5. Auditar una por una las recetas y los escenarios del bloque 7; conservar como referencia los que dependen de contenido específico hasta sustituirlo y probarlo.

## Inventario individual

La revisión indicada al inicio aplica a todas las filas. `QA en checkout` significa conversión y comprobación del componente con datos de prueba; no significa despliegue. `Ruta anterior` identifica escenarios aceptados por el adaptador histórico de Frontline sin certificación individual aquí. Las demás filas siguen pendientes de contrato y/o prueba individual. Las evidencias enlazadas contienen formato y datos sintéticos utilizados.

### sovereign-reel

| ID | Bloque | Estado | Formatos probados | Evidencia o siguiente acción |
|---|---|---|---|---|
| `sovereign-reel.camera.parallax` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/relationships-visual.json); falta activación en producción |
| `sovereign-reel.camera.shake` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/relationships-visual.json); falta activación en producción |
| `sovereign-reel.finish.clean` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.finish.noir` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.finish.poster` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.finish.poster-rwb` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.finish.red-black` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.finish.sepia` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.finish.trailer` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.layers.flag` | 6 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/extra-layers-visual.json); falta activación en producción |
| `sovereign-reel.layers.flag-canton` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.flag-plain` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.flag-raise` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.flash` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.forge-workers` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.image` | 1 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/video-pilot-visual.json); falta activación en producción |
| `sovereign-reel.layers.image-ink` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/variants-visual.json); falta activación en producción |
| `sovereign-reel.layers.image-portrait` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/variants-visual.json); falta activación en producción |
| `sovereign-reel.layers.mapboard` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.particles-bubbles` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.particles-debris` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.particles-dust` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.particles-embers` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.particles-fireworks` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.pillar` | 6 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/extra-layers-visual.json); falta activación en producción |
| `sovereign-reel.layers.portal` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/relationships-visual.json); falta activación en producción |
| `sovereign-reel.layers.quad` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/relationships-visual.json); falta activación en producción |
| `sovereign-reel.layers.quad-frame` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/relationships-visual.json); falta activación en producción |
| `sovereign-reel.layers.rays` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.roundel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.searchlight` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.smoke` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.solid` | 1 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/video-pilot-visual.json); falta activación en producción |
| `sovereign-reel.layers.squadron` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.star` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.sunburst` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.layers.text` | 1 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/video-pilot-visual.json); falta activación en producción |
| `sovereign-reel.layers.text-title` | 4 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/variants-visual.json); falta activación en producción |
| `sovereign-reel.layers.video` | 3 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/video-pilot-visual.json); falta activación en producción |
| `sovereign-reel.sets.s01-medals` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s02-flag-skyline` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s03-room` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s04-workers` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s05-soldier-eagle` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s06-worker-serpent` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s07-ink-battle` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s08-leader` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s09-factory` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s10-railway-gun` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s11-aircraft-crane` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s12-star-tanks` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s13-submarine` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s14-hands-book` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s15-artillery` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s16-artillery-fire` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s17-map-board` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.s18-finale` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s01-medals` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s02-flag-skyline` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s03-room` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s04-rally` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s05-gi-eagle` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s06-riveter-serpent` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s07-ink-beach` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s08-leader` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s09-carrier` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s10-submarine` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s11-hands-torch` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s12-assembly` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s13-battleship` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s14-airfield` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s15-roundel-tanks` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s16-landing` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s17-artillery` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s18-artillery-fire` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s19-flag-raise` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s20-map-board` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s21-victory-night` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s22-finale` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.sets.sovereign-usa.s23-liberty-title` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `sovereign-reel.titles.editorial-intro` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.titles.editorial-outro` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `sovereign-reel.transitions.blinds` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.cover-cloth` | 2, tras sus capas | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/covers-visual.json); falta activación en producción |
| `sovereign-reel.transitions.cover-flag` | 2, tras sus capas | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/covers-visual.json); falta activación en producción |
| `sovereign-reel.transitions.cover-pillar` | 2, tras sus capas | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/covers-visual.json); falta activación en producción |
| `sovereign-reel.transitions.cover-waves` | 2, tras sus capas | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/covers-visual.json); falta activación en producción |
| `sovereign-reel.transitions.crossfade` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.fade` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.ink` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.iris` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.startear` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.whip` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |
| `sovereign-reel.transitions.zoomflash` | 1–2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/effects-visual.json); falta activación en producción |

### frontline-briefing

| ID | Bloque | Estado | Formatos probados | Evidencia o siguiente acción |
|---|---|---|---|---|
| `frontline-briefing.camera.globe` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.camera.screen` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.camera.stage` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.finish.archive` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.finish.archive-heavy` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.finish.clean` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.finish.color` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.finish.sepia` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.layers.arrow` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.backdrop` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.bars` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.city` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.clouds` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.flag` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.front` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.image` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.label` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.panel` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.rockets` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.roundel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.shape-crossframe` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.shape-emblem` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.shape-rays` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.shape-splat` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.shape-streets` | 6 | Trabajo paralelo | Pendiente | Existe un contrato de mapas en desarrollo; falta validación independiente en esta revisión |
| `frontline-briefing.layers.smoke` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.snow` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.sprite` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.streaks` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.tag` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.territory` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.layers.title3d` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.banner` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.bars_title` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.city_plan` | 7 | Trabajo paralelo | Pendiente | Existe un contrato de mapas en desarrollo; falta validación independiente en esta revisión |
| `frontline-briefing.recipes.cutout_collage` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.diary` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.emblem_stamp` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.finale` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.footage` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.globe_sequence` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.insignia` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.photo_cards` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.run_to` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.screen` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.stage_sequence` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.stencil_collage` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.recipes.sunburst_title` | 7 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `frontline-briefing.sets.allied` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-1` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-2` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-3` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-4` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-5` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-6` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.archive-dark` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.arrow-down` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.assault-cuts` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.banner` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.barbarossa` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.bars-seelow` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.bars-through` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.berlin-map` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.bomber-close` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.bombers` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.casualties` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.defenses` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.diary` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.enter-berlin` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.explosions` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.fast-cuts` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.hitler-dead` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.insignia` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.interior` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.offensive` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.old-young-weak` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.paper-reichstag` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.photo-cards` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.push` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.reichstag-model` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.reichstag-street-map` | 7 | Referencia | Pendiente | Auditar dependencias y decidir si se parametriza |
| `frontline-briefing.sets.run-to` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.seelow` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.seelow-top` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.stalingrad` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.stamp-1945` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.statue-bridge` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.street-assault` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.street-plan` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.street-war` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.tank` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.target` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.three-years` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.train` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.typhoon` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.victory` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.sets.years` | 7 | Ruta anterior | Pendiente | Sustituir datos de muestra y verificar el escenario por separado |
| `frontline-briefing.transitions.bars` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.blood` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.cloth` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.clouds` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.crossfade` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.dip` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.flash` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.fog` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.fog-quick` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.ink` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.whip` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |
| `frontline-briefing.transitions.zoom` | 2 | QA en checkout | 16:9, 9:16 | [Resultado](nodevisual-evidencia/frontline-effects-visual.json); falta activación en producción |

### promo-silhouette

| ID | Bloque | Estado | Formatos probados | Evidencia o siguiente acción |
|---|---|---|---|---|
| `promo-silhouette.scenes.aim-shadow` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.angled-panel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.bar-sweep` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.bust-row` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.carrier` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.corridor` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.crack-split` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.doorway` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.figure` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.flag-crest` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.frame-lines` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.gear` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.glass-lines` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.hero-bust` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.horizon` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.jets` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.locket` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.plain` | 4 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.scenes.profile-bust` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.profile-portrait` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.reel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.roundel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.shard-star` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.shatter` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.spiral-tunnel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.star-burst` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.title-roundel` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.scenes.windows` | 6 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.themes.blue-black` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.themes.noir-crimson` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.themes.red-black` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.themes.white-black` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.titles.editorial-intro` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.titles.editorial-outro` | 4 | Pendiente | Pendiente | Definir o completar contrato y probar con datos nuevos |
| `promo-silhouette.transitions.bars` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.transitions.cut` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.transitions.fade` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.transitions.iris` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
| `promo-silhouette.transitions.wipe` | 2 | QA en checkout | 16:9 | [Resultado](nodevisual-evidencia/stencil-effects-visual.json); falta activación en producción |
