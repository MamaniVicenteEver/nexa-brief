# RESULT-storyboard-ibm

## Lo no cumplido

- **No se alcanzó `kit.py check` con 0 errores: resultado final 31 errores y 29 avisos.** El manifiesto permanece **en progreso**, no listo para grabar. Los errores se desglosan abajo: política general de clips/componentes y reconocimiento incorrecto de las ilustraciones TITANES como fotografías. No se modificó el diseño, el motor, el verificador ni `quality_policy_version` para hacer pasar el resultado.
- **No se conserva toda la coreografía original de PLAN-ESCENAS.** El límite global de imágenes decodificadas de `common.capas` (64 MiB / 128 archivos) producía tarjetas de error. Se mantuvieron los recursos aprobados usando composiciones nativas y se simplificaron avalancha de s29, mano+rey de s42 y marioneta de s50. La marioneta s09, apuesta s18, cuerda s30 y abismo s36 permanecen y fueron comprobados. Detalles y casos en [revisión visual](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/revision-visual.md).
- **Licencias no completamente resueltas:** `LICENCIAS.md` declara CC BY-SA 4.0 y recoge los 34 recursos usados, pero marca «apto para publicar: no» por metadatos desconocidos de ilustraciones y de narración/cierre. La aprobación visual de la biblioteca no acredita esos derechos.
- Las vistas registran un HTTP 404 de `/sandbox/nodeeconomy/titanes-ibm/config.json`; el archivo real está en `assets/config.json` y los 183 beats cargan correctamente. La medición lo identifica sin editar el cargador compartido.
- El comando directo de validación del componente propio falló por `ERR_INVALID_PACKAGE_CONFIG` global y por una ruta del perfil con 404. Se utilizó el mismo validador con un adaptador local del proyecto: **0 errores y 0 avisos**, sin modificar el motor. [Caso completo](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/RESULT-tarjeta.md).

## Resultado del storyboard

Proyecto `/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm` · perfil profesional v3 · TITANES · **183 beats, 760,22 s (12:40,22)** · 2026-11-14.

- Primer plano `titanes.introv1` en t=0. Diez cartelas de capítulo; la del prólogo va tras la apertura a 3,48 s. El resto acompaña el inicio del bloque correspondiente.
- Anclas textuales exactas de `lyrics.json`, offset 0, duraciones explícitas **2,50–5,94 s**, sin huecos ni solapes. No quedan errores de ancla ni parámetros desconocidos en el checker.
- **133 planos intensos y 50 de respiro**, máximo cuatro intensos consecutivos. Se conservan deriva, movimientos de lectura/cámara y eventos. La tarjeta final dura 3,04 s incluyendo entrada, precedida de 2,96 s de horizonte; no se mantiene seis segundos inmóvil.
- **16 apoyos fotográficos de 13 archivos**, máximo dos usos por foto; 14 usan `titanes.foto` y 2 `titanes.introv1` para mostrar Hollerith y NASA Ames completos. Todos tienen `shows`, `query` y `media_review` después de la revisión visual.
- Pregunta `common.question` de 752,10 a 755,14 s, seguida de `titanes.outro` desde 755,14 s hasta 760,22 s. Audio: `assets/song-with-outro.mp3`.
- Guion, `lyrics.json`, `song.mp3` y `song-with-outro.mp3` conservan sus hashes SHA-256 iniciales. Subtítulos automáticos desactivados en el episodio para evitar el artefacto «mil mil» y choques con el diseño. s48 muestra 67.500 M, 10.600 M redondeados y 264.000 mediante datos numéricos.
- No se renderizó ni grabó video; no hubo reinicio de API, cambios de diseño/motor, commit, push ni publicación. Sólo capturas de revisión y de medición.

| Componente | Beats |
|---|---:|
| `titanes.titular` | 48 |
| `titanes.introv1` | 35 |
| `common.capas` | 18 |
| `titanes.duelo` | 17 |
| `titanes.cifra` | 15 |
| `titanes.foto` | 14 |
| `titanes.capitulo` | 10 |
| `titanes.cronologia` | 9 |
| `titanes.tarjeta` | 5 |
| `titanes.plantilla` | 4 |
| `titanes.bolsa` | 3 |
| `titanes.escenario` | 2 |
| `titanes.escala` | 1 |
| `common.question` | 1 |
| `titanes.outro` | 1 |

`PLAN.md` contiene el mapa real de s01–s54 y outro. `manifest.json` fue regenerado con el CLI y mantiene su estado real; se adjuntó `storyboard_review` con la auditoría específica, sin sustituir la calidad fallida del kit.

## Validación y avisos

`kit.py check titanes-ibm`: salida 1, 31 errores, 29 avisos. [Log íntegro](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/check-final.log).

| Grupo de errores | Cantidad | Evidencia y decisión |
|---|---:|---|
| Duración de supuestas fotos | 20 | Son `figura` de ilustraciones, no fotografías documentales. El brief fija 2,5–6 s. |
| Reutilización de supuestas fotos | 6 | Son ejecutivo, apretón y escritorio reutilizables de la biblioteca aprobada. Las fotos reales respetan máximo 2. |
| Apoyo de miniatura/video por tercio | 3 | La política reconoce familias rough/binary/tabloid y no la gramática TITANES. |
| Clips largos/componentes propios | 2 | Exige 2 clips ≥12 s y 4 componentes propios; el brief pide planos ≤6 s, fotografías autorizadas y una tarjeta propia. |

El checker ignora `titanes.foto.src` como medio fotográfico, pero cuenta `figura`. Sus49 medios reconocidos tienen49 revisiones; el inventario fotográfico real está en la auditoría adjunta. No se presenta ese conteo defectuoso como cobertura documental real.

`capas.py scene-check assets/storyboard.json`: **OK,0 errores en18 escenas**. `titanes.tarjeta`:0 errores/0 avisos, dos rondas de su hoja y seek inverso sin diferencia.

Avisos justificados: las tres fotos con segundo uso cumplen el brief; los dos tríos numéricos conservan `titanes.cifra` pero alternan cifra sola y cifra con figura; el logo Microsoft no está autorizado como gráfico; no se añaden clips/letras de otra política ni se promueve el componente al Showcase del diseño compartido en esta tarea. Los avisos sobre duración y predominio de fotos heredan el conteo erróneo de ilustraciones. [Diagnóstico](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/incidencias-check.md).

## Tres rondas y hojas finales

1. **Ronda 1:** detectó presupuesto de capas excedido, pregunta no cargada, contraste de capítulos/fotos y recorte de `introv2`. Se reutilizaron componentes existentes, se cargó el `common.question` compartido por configuración y se sustituyó la composición fallida. El lanzador recibió143 externo; el hijo terminó las dos hojas. No se cortó manualmente.
2. **Ronda 2:** ambos formatos completos. Se redujeron figuras/capítulos, se corrigió el apoyo del abismo, se sustituyó Hollerith por una composición que conserva el retrato completo y se mejoró la separación de texto/escritorio.
3. **Ronda 3:** ambos formatos completos,31 tiras revisadas en cada uno. Remate con la misma API `shoot.shoot` del kit: siete celdas por formato recapturadas para romper disposiciones repetidas y ajustar la pregunta; una recaptura posterior de NASA Ames por formato separó el título de la imagen. Las hojas finales de183 beats se recompusieron conservando todos los demás cuadros de esta ronda. **No se hizo una cuarta hoja completa del CLI.** Las hojas completas originales de182 beats están conservadas y el registro identifica las celdas sustituidas; esta procedencia es parte del entregable.

Se miraron las dos hojas completas y cada captura corregida. No se observaron tarjetas de error, recortes de texto ni solapes pendientes. Se comprobó el contacto de hilos y pies antes de la caída. La revisión es por planos y controles focales, no una inspección de todos los cuadros de un video exportado.

- Originales finales: [16:9](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/sheet-final-16x9.png) · [9:16](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/sheet-final-9x16.png).
- Reducciones: [16:9](/home/alfred/codex/nexa-brief/titanes/storyboard/ibm-final-16x9.jpg) · [9:16](/home/alfred/codex/nexa-brief/titanes/storyboard/ibm-final-9x16.jpg).
- Registro de composición: [remate](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/round3-polish.json) · [NASA](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/round3-polish-refine.json).
- [Revisión adversarial final](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/REVIEW-adversarial-storyboard.md).

## Rendimiento


## Lo no cumplido y límites de la medición

- No se ejecutó una exportación de video por prohibición del brief. La estimación corresponde al recorrido probado: actualización de escena y captura PNG completa en memoria. No mide codificación, mezcla de audio, almacenamiento de cuadros ni esperas de producción.
- Se identificó un HTTP 404 real en `/sandbox/nodeeconomy/titanes-ibm/config.json`; no era el favicon. La configuración existente es `assets/config.json` y la vista inicializó y respondió a búsquedas desde apertura hasta cierre; el storyboard fuente contiene 183 beats. No se modificó el motor para ocultarlo.
- La prueba dura 307,55 s y tiene tres reaperturas; no demuestra ausencia de una fuga durante sesiones de varias horas.
- La muestra cubre 20 instantes y nueve tipos de componente por formato, no cada uno de los 183 beats. La comprobación visual completa pertenece a las hojas del coordinador.

## Método y entorno

- Fecha UTC: 2026-11-14T16:26:49.275012+00:00 → 2026-11-14T16:31:56.824372+00:00.
- Servidor: Intel(R) Core(TM) i3-8100 CPU @ 3.60GHz; 4 CPU lógicas; 11304 MiB de RAM; Chromium 148.0.7778.96 headless.
- Herramienta local `work/results/test/storyboard/perf_storyboard.py`, equivalente de medición del kit: importa `shoot.serve`, abre la entrada real del episodio y usa la API pública `window.__promo.seek`.
- 20 instantes iguales en 1920×1080 y 1080×1920, DPR 1. Incluye apertura, s09, s30, s36, s50, pregunta y outro; completa la distribución por distancia temporal. Cada instante se calienta y mide seis cuadros consecutivos a incrementos de 1/30 s: 120 cuadros por formato, 240 medidos en total. Los bytes PNG se descartan; no se guardó ni codificó video.
- CPU/RSS de los procesos propios: muestreo cada segundo; PSS en puntos de control. RAM disponible y swap son datos del host e incluyen actividad ajena. RSS suma páginas compartidas más de una vez; PSS reduce ese doble conteo.
- Detecta errores de consola, HTTP con URL exacta y tarjetas «ESCENA DE CAPAS» mediante DOM y llamadas Canvas de texto. Instrumentación sólo en la página de prueba, sin editar archivos de motor ni diseño.
- SHA-256 storyboard: `6c525c031aaa18aa6c55e764387739a00275f57382d2d3e8e1c9849e0f5a1cca`. Sin cambios durante la medición: **True**.

## Tiempos por cuadro y estimación

| Formato | Seek JS medio | Captura total media | Mediana total | P95 total | Máximo total | Estimación de captura total |
|---|---:|---:|---:|---:|---:|---:|
| 16x9 | 64.69 ms | 640.08 ms | 687.98 ms | 846.58 ms | 893.50 ms | 4 h 03 min |
| 9x16 | 64.00 ms | 718.60 ms | 777.93 ms | 851.09 ms | 933.31 ms | 4 h 33 min |

Fórmula: 760,22 s × 30 fps = 22.806,6 cuadros equivalentes; media de ms por cuadro × cuadros / 60.000. Redondear a 22.807 cuadros no cambia la estimación al minuto. Sólo el seek JS equivaldría a unos 24,6 min (16:9) y 24,3 min (9:16), pero no incluye la rasterización/captura completa y no sirve como presupuesto de exportación.

La previsión central del trayecto PNG probado es **4 h 03 min para 16:9** y **4 h 33 min para 9:16**, antes de codificar/multiplexar. Usar el P95 como sensibilidad da aproximadamente 5 h 22 min y 5 h 24 min. No es una garantía del tiempo de otro backend de captura: el PNG y su transferencia dominan aquí el coste.

## Memoria, CPU y liberación

| Estado | RSS propio agregado | PSS propio agregado | RAM disponible host |
|---|---:|---:|---:|
| Antes de iniciar | 42.3 MiB | 28.5 MiB | 6305.8 MiB |
| Navegador abierto, sin página | 383.9 MiB | 306.8 MiB | 6187.9 MiB |
| 16:9 después de 20 instantes | 1615.8 MiB | 1255.9 MiB | 5126.0 MiB |
| 16:9 página cerrada +5 s | 671.9 MiB | 444.2 MiB | 5999.6 MiB |
| 9:16 después de 20 instantes | 1536.6 MiB | 1174.2 MiB | 5317.9 MiB |
| 9:16 página cerrada +5 s | 677.3 MiB | 449.4 MiB | 6030.4 MiB |
| Navegador/Playwright/servidor cerrados | 85.9 MiB | 71.8 MiB | 6169.6 MiB |

Pico RSS del grupo propio: **1743.5 MiB** (~1,70 GiB). RAM disponible mínima del host: **4991.6 MiB**. No se agotó la memoria disponible.

| Fase | CPU media, 100 % = un núcleo |
|---|---:|
| Capturas 16:9 | 106.15 % |
| Capturas 9:16 | 106.43 % |
| Vista 16:9 pausada, últimos 5 s del reposo | 0.00 % |
| Vista 9:16 pausada, últimos 5 s del reposo | 0.20 % |
| Después de cerrar navegador, reposo de 10 s | 0,30 % |

Pico CPU propio: 146.83 % (aproximadamente 1,47 núcleos de cuatro). Los primeros cinco segundos tras cargar la página todavía incluyen preparación; no se presentan como reposo asentado.

Swap del host durante toda la prueba: 0.00 MiB leídos y 36.88 MiB escritos. Swap libre pasó de 2450.93 a 2414.04 MiB. La escritura de 36,88 MiB ocurrió durante la pasada vertical; la medición no permite atribuirla exclusivamente a este navegador.

Tres reaperturas de la vista vertical dejaron **cero contextos abiertos** cada vez. PSS tras cerrar: 451,13 → 451,89 → 452,83 MiB (navegador y Playwright conservados entre ciclos). Al cerrar navegador y Playwright desaparecieron todos sus procesos; la última muestra sólo conserva el Python de la prueba (71,79 MiB PSS), que después terminó con código 0. El servidor propio llamó `shutdown()` y `server_close()`.

Contadores de la página: un documento y un frame en ambos formatos; listeners constantes en 132; nodos 233 → 231. Heap JS: 3,29 → 3,39 MiB en horizontal y 3,33 → 3,71 MiB en vertical. No se observó acumulación de páginas o listeners en esta muestra; las cachés y superficies se liberaron al cerrar los consumidores.

## Errores y muestra

- **0 tarjetas «ESCENA DE CAPAS» detectadas** en 40 instantes. Se incluyeron las composiciones de riesgo s09, s30 y s36. El s50 final usa las sustituciones `titanes.introv1`/titular/cifra del coordinador.
- Único HTTP de error: `http://127.0.0.1:37953/sandbox/nodeeconomy/titanes-ibm/config.json` → 404.
- Único fallo de petición adicional: `http://127.0.0.1:37953/sandbox/nodeeconomy/titanes-ibm/assets/song-with-outro.mp3` → `net::ERR_ABORTED`, observado durante la prueba de páginas pausadas/reabiertas/cerradas; no se registró el instante exacto del aborto. La prueba de rendimiento no valida reproducción audible ni voz, ya cerradas por el brief.
- La pregunta se midió en 753,77 s y el outro en 756,94 s.

| Instante | Componente | Selección |
|---:|---|---|
| 1.80 s | `titanes.introv1` | apertura |
| 54.98 s | `titanes.duelo` | cobertura temporal |
| 107.99 s | `common.capas` | s09 escena de capas prioritaria |
| 143.86 s | `titanes.titular` | cobertura temporal |
| 182.14 s | `titanes.titular` | cobertura temporal |
| 215.56 s | `titanes.introv1` | cobertura temporal |
| 252.09 s | `titanes.introv1` | cobertura temporal |
| 288.70 s | `titanes.titular` | cobertura temporal |
| 322.90 s | `titanes.plantilla` | cobertura temporal |
| 358.28 s | `titanes.foto` | cobertura temporal |
| 397.10 s | `common.capas` | s30 escena de capas prioritaria |
| 434.86 s | `titanes.titular` | cobertura temporal |
| 474.82 s | `common.capas` | s36 escena de capas prioritaria |
| 528.04 s | `titanes.escenario` | cobertura temporal |
| 582.76 s | `titanes.titular` | cobertura temporal |
| 635.96 s | `titanes.titular` | cobertura temporal |
| 687.02 s | `titanes.introv1` | s50 escena de capas prioritaria |
| 718.94 s | `titanes.introv1` | cobertura temporal |
| 753.77 s | `common.question` | common.question cierre |
| 756.94 s | `titanes.outro` | titanes.outro cierre |

## Archivos y consumo

- Informe: `work/RESULT-rendimiento-storyboard.md`.
- JSON completo con resumen derivado: `work/perf-storyboard.json`.
- Evidencia original, procesos y tiempos de los 240 cuadros: `work/results/test/storyboard/perf-storyboard.json`.
- Herramienta reproducible: `work/results/test/storyboard/perf_storyboard.py`.
- Ejecución en primer plano con PTY desde el servidor, tras `source ../scripts/profile-env.sh`. Duración de medición: **307,55 s** (5 min 08 s). Sin búsquedas, descargas externas, cambios de diseño/motor ni exportación de video.
- Agente Codex; identificador concreto de modelo y tokens no expuestos en esta sesión: **sin dato**. No hubo llamadas de modelo dentro del script.


## Medios, licencias y fuentes

Se copiaron las seis CC BY-SA autorizadas desde recursos del perfil, con mismo nombre y SHA-256 coincidente. Quedaron15 fotos preparadas;13 se usan. Armonk y zEnterprise permanecen disponibles, sin aparecer en este montaje. El retrato bloqueado de Watson Sr. no se utilizó.

| Foto usada | Usos | Autor | Licencia | Fuente |
|---|---:|---|---|---|
| ibm-cuantica | 1 | OJB Quantum (Onri Jay Benally) | CC BY 4.0 | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_Quantum_System_One.jpg) |
| ibm-deep-blue | 1 | Erik Pitti from San Diego, CA, USA | CC BY 2.0 | [Fuente](https://commons.wikimedia.org/wiki/File:Say_hello_to_Deep_Blue_(2586059148).jpg) |
| ibm-hollerith | 1 | Charles Milton Bell | Dominio público (EE. UU.; vida + 100 años o menos) | [Fuente](https://commons.wikimedia.org/wiki/File:Herman_Hollerith,_head-and-shoulders_portrait,_facing_left_LCCN96502521.jpg) |
| ibm-ibm7090 | 1 | NASA Ames Research Center / Emerson Shaw | Dominio público: obra del Gobierno federal de EE. UU. | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_7090_computer.jpg) |
| ibm-nasa | 1 | NASA Ames Research Center / NASA | Dominio público: obra del Gobierno federal de EE. UU. | [Fuente](https://commons.wikimedia.org/wiki/File:Data_Processing_System_at_Ames_Research_Center_(A-31180).jpg) |
| ibm-system360-sala | 1 | Warren K. Leffler | Dominio público: donación US News & World Report | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_2030_in_New_Haven.jpg) |
| ibm-tabuladora | 1 | Tomwsulcer | CC0 1.0 Universal | [Fuente](https://commons.wikimedia.org/wiki/File:Hollerith_census_machine_at_CHM_by_Tomwsulcer.jpg) |
| ibm-tarjetas | 1 | NARA | Dominio público: obra del Gobierno federal de EE. UU. | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_card_storage.NARA.jpg) |
| ibm-consola360 | 1 | Living Computers: Museum+Labs | CC BY-SA 4.0 | [Fuente](https://commons.wikimedia.org/wiki/File:Console,_IBM_System_360_Model_65.jpg) |
| ibm-ibm5150 | 2 | Ruben de Rijcke; fondo eliminado por Gwolf | CC BY-SA 3.0 | [Fuente](https://commons.wikimedia.org/wiki/File:Ibm_pc_5150.jpg) |
| ibm-mainframe-z | 1 | Agiorgio | CC BY-SA 4.0 | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_z13_and_LinuxONE_Rockhopper.jpg) |
| ibm-pcotra | 2 | Rama & Musée Bolo | CC BY-SA 2.0 fr | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_PC-IMG_7271.jpg) |
| ibm-system360 | 2 | ArnoldReinhold | CC BY-SA 3.0 | [Fuente](https://commons.wikimedia.org/wiki/File:IBM_System_360_model_30_profile.agr.jpg) |

Las cinco fotos CC BY-SA efectivamente usadas son dos 3.0, dos 4.0 y una 2.0 fr; además hay dos CC BY, cinco de dominio público y una CC0. `LICENCIAS.md` generado al final incluye fotografía, ilustraciones, tipografías Anton/Inter, código y ambas voces; las procedencias desconocidas permanecen marcadas. [Licencias completas](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/LICENCIAS.md) · [créditos de fotos](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/assets/media/CREDITS.md).

El guion y su verificación se recibieron resueltos según el brief. No se repitió investigación. Se cotejaron los rótulos con ese expediente: pérdida 1991 aproximada y rango 2.800–2.900 M; 1985>405.000 como base redondeada; 1994=219.839; 22 trimestres sin inventar serie; Kyndryl como traslado de personal; EEOC como determinación administrativa; 7.800 como estimación de puestos potenciales. Consola 65, NARA 1959 y z13 se rotulan sin adjudicarles otra fecha/modelo. [Fuentes recibidas, con fechas y enlaces](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/fuentes-recibidas.md) · [research.json](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/research.json).

## Puerta de calidad y consumo

1. **Relleno:** cada apoyo se liga a un segmento; los dos escenarios sin texto son pausas breves deliberadas. Las simplificaciones de coreografía están declaradas arriba.
2. **Cifras:** se usa el expediente recibido, sin nuevos hechos ni porcentajes inventados. Las discrepancias conocidas se rotulan como aproximación; no se hizo una nueva auditoría externa.
3. **Medios:** originales vistos, contexto histórico anotado y ambos formatos revisados. Ilustraciones explícitas, sin atribuir un rostro real. Sin logos independientes de IBM.
4. **Texto:** legible y sin solapes observados en las hojas finales; anotación s48 defectuosa no aparece en pantalla.
5. **Miniaturas de publicación:** fuera del encargo; no se generaron ni aprobaron.
6. **Créditos:** inventario final completo; quedan procedencias/licencias desconocidas de biblioteca y voz, por lo que el kit no declara apto para publicar.

| Pasada | Modelo efectivo / esfuerzo | Trabajo | Tiempo de inferencia | Tokens |
|---|---|---|---|---|
| Orquestador Codex | No expuesto / sin dato | Montaje,3 rondas,revisión,documentación | Sin dato | Sin dato |
| Trabajador tarjeta | No expuesto / sin dato | Componente y validación | Sin dato | Sin dato |
| Trabajador medios/revisor | No expuesto / sin dato |6 copias,15 originales y revisión adversarial | Sin dato | Sin dato |
| Trabajador rendimiento | No expuesto / sin dato |40 instantes y recursos | Sin dato | Sin dato |

No hubo nuevas llamadas a modelos de voz/imagen del pipeline. Búsquedas externas: 0; descargas externas: 0; copias locales: 6. Tokens, caché, razonamiento y coste no expuestos: `null` en `logs/usage.jsonl`, nunca se estiman. El presupuesto de memoria de las capas se redujo a seis combinaciones de asset/pose (~56 MiB con máscaras) mediante composición del episodio, sin alterar límites globales.

### Consumo histórico del pipeline ya recibido

`kit.py usage titanes-ibm` también encuentra la narración de la fase anterior: 4 llamadas a `gemini-3.8-flash-tts`, 2.774 tokens de entrada y 18.802 de salida (**21.576 tokens conocidos**), 174,66 s; coste sin dato. Son llamadas de una fase anterior, anteriores al trabajo de storyboard, y no se volvieron a ejecutar. Los ceros que ese resumen agrega para Codex tienen `usage_known:false`; no representan consumo nulo ni sustituyen los `null` del registro de esta tarea. Las tres hojas completas suman 2.113,39 s de herramienta; la prueba de rendimiento duró 307,55 s. [Salida del resumen](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/usage-final.log).

## Archivos y estado

[Storyboard](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/assets/storyboard.json) · [PLAN](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/PLAN.md) · [manifest](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/manifest.json) · [auditoría](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/results/test/storyboard/audit-final.json) · [consumo](/home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/logs/usage.jsonl).

El storyboard y sus evidencias quedan entregados; **la aprobación técnica general está bloqueada** por los31 errores descritos. Resolverlos requiere una tarea separada sobre política/catálogo del diseño o cambiar las restricciones del encargo. No se solicita ni se presupone aprobación para grabar o publicar.


## Resolución de preparación para grabar · 2026-12-02

Esta actualización sustituye los estados de bloqueo técnico anteriores. La demo principal de TITANES IBM está en NodePolitics; NodeEconomy tiene su referencia compartida.

- Se corrigió el cargador de la plantilla compartida para generar las seis miniaturas y resolver los medios de la demo registrada. Se revisaron visualmente las tres variantes en horizontal y vertical; ninguna quedó negra y las variantes con fotografía la muestran.
- La preparación ahora rechaza imágenes ilegibles o uniformes y conserva los permisos ACL al actualizar el manifiesto. El usuario alfred conserva acceso de escritura tras preparar la demo.
- Se reparó el registro de uso de demos principales registradas fuera de la raíz física del perfil, con identidad separada de los videos del perfil. La comprobación real registró su ejecución correctamente.
- En torno a 10:59, dos transcripciones automáticas locales coincidieron con el guion en «67 mil 500». Se corrigieron la palabra duplicada de la transcripción y su ancla de storyboard; no se modificó la voz. Esto no sustituye una escucha humana completa.
- La preparación editorial terminó en estado listo y sin incidencias. `kit.py check titanes-ibm` terminó con 0 errores y observaciones no bloqueantes. Pasaron 19 pruebas relevantes: 15 de uso, preparación y permisos, y 4 de capturas y sus controles.
- La interfaz muestra «LISTO PARA GRABAR DEMO» y permite seleccionar 16:9 y 9:16; se revisó la apertura en vista previa vertical. No se ejecutó una grabación, un render del video ni una publicación.
- Consumo de la API al cerrar la vista previa: instantánea de 0,39 % CPU y 498,5 MiB. Esta medición puntual no demuestra ausencia de fugas de memoria.

Pendiente antes de publicar: verificar la licencia/procedencia de las ilustraciones señaladas en `LICENCIAS.md` y las condiciones concretas aplicables a la voz. El estado de preparación técnica para grabación no acredita derechos de publicación.
