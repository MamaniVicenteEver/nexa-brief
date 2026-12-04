# Estructura de plantillas y calidad: investigación previa (03/12/2026)

Estado: investigación de solo lectura. No se cambió código, no hubo commit, render ni publicación. Este documento es el único archivo nuevo.

Fuentes: `alfred-server`, repo `~/Projects/Git-Projects/nexa-brief` (rama `refactor/mcp-design-skills-flow`, HEAD `c59954d6`). El servidor va anidado en `nexa-brief/nexa-brief-server/`. Las rutas de abajo son relativas a `nexa-brief-server/` salvo que se indique otra cosa.

## 0. Resumen

- Un video no es un programa: es un conjunto de datos (guion, anclas a la transcripción, un storyboard JSON con componentes y parámetros) que dibuja un motor compartido. Los videos salen iguales porque el motor, el diseño y las reglas son fijos y solo cambian los datos.
- Hay dos familias: explicativos narrados (NodeTech y otros canales, en `explainer-kit`) y NodeMotion (letras y promos). Cada una tiene su motor, su contrato y sus compuertas, y no comparten el procedimiento para crear una plantilla nueva.
- La calidad se sostiene en cuatro mecanismos: diseño y motor fijos, componentes con parámetros validados, compuertas automáticas (unas bloquean y otras solo avisan) y revisión visual por hoja de contacto. No escala todavía la revisión visual, falta versionar componentes en los explicativos y las reglas no están calibradas con el demo.
- El demo de NodeTech, pasado por su propio checker sobre una copia, tiene 1 error bloqueante y 33 planos de más de 8 s. Hay que decidir si manda el demo o manda el checker.
- Antes de construir hay que decidir la familia, el criterio de calidad y qué hacer con los cambios sin commit (57 entradas en el servidor y 12 en el kit).

## 1. Estado verificado hoy

La foto del 19/11 (`docs/investigaciones/contexto-proyecto-2026-11-19.md`) ya no es válida:

| Dato | Foto del 19/11 | Hoy (03/12, verificado) |
|---|---|---|
| Rama y HEAD | `feat/nodetech-paquete-publicacion` @ `0ec04378` | `refactor/mcp-design-skills-flow` @ `c59954d6` (03/12) |
| Raíz git | no indicada | `~/Projects/Git-Projects/nexa-brief`. Git no usa el `.git` interno de `nexa-brief-server` |
| Cambios sin commit | 919 entradas en todo el repo | 57 en `nexa-brief-server` (27 A, 24 M, 5 R, 1 ??) y 12 en `explainer-kit` |
| Letras NodeMotion | 30 | 31 carpetas (incluye `lyrics-kinetic-noir`) |
| Promos NodeMotion | 9 | 9 (más `_source`, que no es plantilla) |
| Validación NodeMotion | 147 fallos en la última suite completa (base 137) | `docs/nodemotion-validation.md` sigue con 147; no hay corrida posterior documentada |

El último commit (03/12, `c59954d6`) toca sobre todo el flujo MCP de promos (`promo/tools`) y sus pruebas.

## 2. Explicativos (NodeTech y familia)

### 2.1 Dónde vive cada cosa

```
src/templates/_tools/explainer-kit/          fábrica; no pertenece a ningún video
├── engine/            motor (kit.js, loader.js, player.js, kit.css). No se edita para hacer un video
├── designs/<id>/      diseño = design.json (paleta, fuentes, voz, cierre, defaults) + DESIGN.md + components/
├── designs/common/    componentes comunes (text, clip, logo, question, tabloid, capas, hook, outro-v1)
├── designs/index.json registro de 16 diseños (binary, rough, atlas, imperio, titanes…)
├── catalog.json       265 componentes con parámetros (generado), 41 iconos, 90 bocetos
├── CATALOG.md         el mismo catálogo en texto (kit.py catalog)
├── component-library.json  componentes aprobados de otras producciones (kit.py library)
├── capas/             biblioteca de personajes: fichas JSON, poses y máscaras; solo assets aprobados
├── tools/kit.py       entrada única del pipeline; check_storyboard.py; media.py; voice; transcribe; sheet
└── guides/, prompts/  instrucciones para el productor (IA)

src/skills/explainer/                        categorías (node_tech.json…), estrategias de publicación, lotes
src/core/agente/designs/rough.py             adaptador MCP de NodeTech: valida cada etapa del pedido
```

Un video vive en el perfil, no en el repo: `~/.local/share/nexa-brief/profiles/profesional/productions/<categoría>/<id>/`.

```
index.html          una línea: carga el motor con data-design (no se edita)
PLAN.md             investigación, tesis, arco, mapa visual, medios
publish.json        títulos, miniaturas, descripción, tags (paquete v2)
manifest.json       todo lo que se sabe del video: storyboard, medios, calidad, revisión de medios
assets/             config.json · script.json · lyrics.json (transcripción por palabra) · storyboard.json
                    · song-with-outro.mp3 · media/ · components/ (componentes propios del video)
work/               partes de audio, control de voz, hojas (no va a git)
render/             mp4 (no va a git)
languages/          ediciones por idioma (en-US y pt-BR en el demo)
```

### 2.2 Cómo se arma un plano

- El guion se divide en segmentos. Cada plano del storyboard se ancla a una frase que la voz dice (`at`), y la hora sale de la transcripción (`lyrics.json`). En el demo solo el primer plano usa hora fija (`t`); el adaptador también admite `segundo`. Así se cumple «cada frase dibuja algo cuando la voz lo dice».
- Un plano tiene la forma `{ "use": "<componente>", "at": "<frase>", "dur" o "until", "params": {…} }`. El componente y sus parámetros salen del catálogo; no hay código por video.
- Los parámetros de estilo del diseño (clip, overlay, minDur, paleta) van en `design.json → defaults`. Una regla visual se cambia una vez para todos los videos de ese diseño.

### 2.3 Qué es un componente

Se registra con `Kit.register({ name, tags, layer, summary, example, params, create(ctx, p) })`; `create` devuelve `render(t)`. Reglas duras (`guides/components.md §4`): determinista (sin `Math.random`, `Date` ni timers), colores solo de la paleta del diseño, medidas en unidades del escenario, todo texto como parámetro.

Hay cuatro niveles de reutilización:

| Nivel | Dónde | Ejemplo | Alcance |
|---|---|---|---|
| Diseño | `designs/<id>/components/*.js` | `rough.choice`, `rough.stack`, `binary.grid` | Todos los videos de ese diseño |
| Común | `designs/common/*.js` | `common.clip`, `common.lyric`, `common.tabloid`, `common.question` | Todos los diseños |
| Biblioteca | `component-library.json` + `kit.py library` | componentes propios revisados en otras producciones | Se copian a otro video con su hoja |
| Propio del video | `assets/components/*.js` | `escenas-datos.js` y `registro-chat.js` en el demo | Solo ese video; si sale bien, se promueve al diseño |

Dentro de cada diseño, los archivos se separan por línea temática (`shapes.js`, `ui.js`, `extra.js`, `intros.js`, `outro.js`). Cuando un archivo pasa de unas 600 líneas, se parte (`guides/components.md §1`).

El demo de NodeTech usa 23 componentes distintos (4 propios). El catálogo tiene 31 de `rough` y 10 comunes.

### 2.4 Qué es un diseño

Cada diseño es un canal: `binary` = UNO CERO (historia), `rough` = PROTOTIPO (tecnología; NodeTech). Un diseño nuevo se crea copiando una carpeta, cambiando `design.json` y sumándolo a `designs/index.json`.

## 3. NodeMotion (letras y promos)

Estructura según `docs/nodemotion-template-authoring.md` §2 y §3:

```
src/templates/nodemotion/<lyrics|commercial|image|video>/<id>/   plantilla: index.html, DESIGN.md, README.md,
                                                                 publish.json, prompts/ (letras) o components/ (promos)
src/templates/_tools/nodemotion/<lyrics|promo>/designs/<id>/     motor registrado: manifest.json, document.html, scripts/,
                                                                 styles/, runtime/, contract.json, contracts/, revisions/ (inmutables)
src/templates/_tools/nodemotion/shared/                          ensamblado y herramientas: assemble.py, extract.py --check,
                                                                 refresh_catalogs.py, bundled.py
<perfil>/productions/nodemotion/<cat>/<id>/                      prototipos y episodios (datos)
<perfil>/productions/nodemotion/recursos/                        medios compartidos (pendiente de código)
```

Reglas del estándar vigente desde el 16/11: en `src/` solo código y JSON; los medios van al perfil; cada ejecución fija una revisión del motor; configuración, letra y guion se reciben como datos; no se copia el motor dentro de la demo. Criterios de aceptación en §7; entrega con `REPORT.md` (§8).

Cantidades: 31 letras, 9 promos, 3 imágenes y 1 video.

## 4. Cómo se garantiza la calidad

### 4.1 Compuertas

| Mecanismo | Qué comprueba | Efecto | Límite |
|---|---|---|---|
| Parámetros validados por componente | Claves desconocidas, tipos y rangos de cada plano (`rough_catalog.validate_params` en el MCP) | Bloquea | Verifica la forma, no si el plano se ve bien |
| `check_storyboard.py` (kit) | Anclas existentes y no ambiguas; imágenes y clips existentes; duraciones; clips en bucle; letras grandes; planos por minuto; palabras; capítulos; medios repetidos; tres planos iguales seguidos; logo acompañado; audio con cierre | Bloquea y avisa (unas 44 líneas que añaden error y 15 que añaden aviso) | Mide estructura, no estética |
| Mismo checker en el MCP | Lo mismo, al entregar la escena | Bloquea si falla; los avisos no bloquean | Igual que el anterior |
| `catalog.json → quality` | Voz 130 ppm (aviso desde 138); foto 5–10 s; video 8–16 s; en videos de 8 min o más: 10 componentes distintos, 4 propios y dos tramos de video de 12 s o más; medios ≥ 0,65 por minuto; hueco máximo 75 s; icono ≤ 25 % (32 % en cortos) | Según la regla | Hay varias versiones de política (`quality_policy_version` 2 a 5) |
| `media_relevance` | Cada plano con medio tiene revisión escrita; los medios genéricos (servidor, teclado, código verde, teléfono) no pasan de 2 | Bloquea | La revisión la escribe quien produce |
| `publishing check` | Títulos, miniaturas, cifras del guion, hashtags, capítulos, largo de descripción | Bloquea | No verifica hechos |
| Control de voz (`narration.qc`) | Palabras que faltan o sobran frente al guion; ppm | Aviso | No corrige la voz |
| Revisión visual | Hojas de contacto 9:16 y 16:9; rúbrica de componentes (5 criterios, ≥ 4 para aprobar, máximo 2 rondas); puerta de `CALIDAD.md §7` | Manual | No escala a cientos sin muestreo |
| `CALIDAD.md` | Investigación de los últimos 12 meses, dos fuentes por cifra, guion sin relleno, licencias | Manual | Casi nada se verifica por máquina |
| Capas (personajes) | Esquema cerrado; solo assets aprobados; 64 MiB de memoria por escena; caché de 192 MiB | Bloquea | Solo sobre personajes de la biblioteca |

### 4.2 Qué no mide ninguna compuerta

- Si los hechos son ciertos y vigentes. `validate_research` (MCP de NodeTech) exige entre 600 y 20.000 caracteres, entre 3 y 25 fuentes y hechos numerados con enlace a una fuente enviada; no comprueba la fecha ni que la cifra coincida con la fuente.
- Si el plano se ve bien. La estética se revisa mirando hojas de contacto.
- Si el ritmo es el adecuado. Los umbrales de ritmo contradicen el demo (ver §6).

## 5. Cómo escala y qué cuesta

- **Pipeline del kit (10 pasos):** `new` → PLAN, guion, medios y componentes → voz → transcripción → storyboard → `check` → `sheet` → publicación → render. Cada paso tiene un criterio de terminado (`AGENTS.md §3`).
- **Modo MCP por etapas** (`src/core/agente/flow.py`): investigación → guion (3 a 150 segmentos) → medios → escenas → publicación → listo. El asistente externo investiga, redacta y compone; el servidor valida, guarda y ejecuta voz y transcripción. No lanza agentes. `enabled.json` habilita 20 diseños en 6 categorías; NodeTech (`node_tech` → `rough`) es uno de ellos.
- **Lotes** (`src/skills/explainer/batch/SKILL.md`): cola persistente en el servidor (servicio `nexa-content-worker`), hasta 5 productores en paralelo, lotes de hasta 100 pedidos y programación por fecha.
- **Ediciones por idioma:** `languages/` reutiliza la investigación y los componentes del video original (en-US y pt-BR en el demo).
- **Coste medido de un video de NodeTech** (`usage.json`): 91 llamadas (13 fallidas, todas en `check`) y 13.257 s acumulados. Tokens de entrada: 148,5 M, de los que 146,8 M en caché; casi todo en 5 llamadas de Codex (gpt-6.1-terra). Salida: 0,29 M tokens. Whisper: 3 llamadas, 2.104 s. Voz Gemini: 15 llamadas, 647 s. DeepSeek: 2 llamadas.

Lectura del coste: el gasto está en releer el contexto de la sesión del productor, no en generar texto. Antes de planear «cientos» hay que medir un lote piloto.

## 6. El demo de NodeTech medido hoy

Video de referencia: `productions/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/` (estado `listo`, última actualización 31/10, política de calidad v5). El checker se corrió sobre una copia temporal con los medios enlazados (no copiados); la copia se eliminó al terminar. La producción no se tocó.

| Métrica | Demo | Regla o recomendación | Resultado |
|---|---|---|---|
| Duración | 702 s (11,7 min); objetivo 12 | 5 a 60 min (`lengths.json`) | Cumple |
| Planos | 79 en el storyboard; 78 principales | 132 a 204 para 12 min (un plano cada 2,5 a 6 s) | Aviso |
| Duración media por plano | 9,0 s | `DESIGN.md`: 3 a 6 s; checker: 2,5 a 6 s | No cumple |
| Planos de más de 8 s | 33 (el mayor, 24,7 s) | Aviso desde 8 s | Aviso ×33 |
| Componentes distintos | 23 (4 propios) | ≥ 10, y ≥ 4 propios, en videos de 8 min o más | Cumple |
| Letras grandes | 4 | 7 a 12 | Aviso |
| Medios | 1,88 por minuto; 22 planos con medio, 22 revisados | ≥ 0,65 por minuto; todos revisados | Cumple |
| Medios repetidos | 5 usados dos veces | Un solo uso salvo cierre final | Aviso ×5 |
| Voz | Sadaltager (Gemini TTS), 147 ppm | 130 objetivo; aviso desde 138 | Aviso |
| Palabras | 1.679 | Según la duración | Sin aviso |
| Error bloqueante | Plano #0: imagen de intro `/productions/nodetech/…/chat-juicio.png` | El archivo existe en el perfil. El checker lo busca en `src/templates/`, donde no hay `productions/` | **1 error: el demo no pasa hoy su propio check** |

Lectura: el demo cumple el contenido, pero no el ritmo que fijan las reglas. Las reglas de ritmo (2,5 a 6 s por plano) y el objetivo de voz (130 ppm) no se calibraron con el demo. El error bloqueante es un problema de rutas: lo que escribe la intro y lo que lee el checker no coinciden.

Se descartaron los avisos «medio también usado en…»: aparecen solo porque la copia temporal tiene otro nombre y el checker compara con otras producciones.

## 7. Familias y procedimiento para una plantilla nueva

| Familia | Dónde se crea | Procedimiento | Estado |
|---|---|---|---|
| Explicativo narrado | `designs/<id>/` en `explainer-kit` + componentes + adaptador MCP | `src/templates/sandbox/PROTOTIPO.md` (fases 0 a 6) | Prevé delegar tareas mecánicas en subagentes (`delegate.sh`) cuando se autorice. Con la preferencia del 17/11 de trabajar directo, esos pasos se hacen a mano |
| NodeMotion (letras, promos) | `src/templates/nodemotion/<cat>/<id>/` + motor registrado en `_tools/nodemotion` | `docs/nodemotion-template-authoring.md` §5 (integración), §7 (aceptación), §8 (`REPORT.md`) | En uso. Precedente: `lyrics-kinetic-noir`, réplica de Klickpin (19/11, según la memoria del proyecto) |
| Paquete de diseño (modelo nuevo) | `src/templates/<cat>/<id>/design.json` con `agent_scene_schema: explainer-storyboard` | `docs/roadmap/mcp-design-skills-flow.md` | Plan para revisión. Piloto: Atlas Cinemático. NodeTech todavía no migró |

Dato importante: en la carpeta local `videos/` de `nexa-brief-IA` hay dos pines de Klickpin. «Vision Journal» (19/11; 36,5 s, 60 fps) ya se replicó como letras. «DIY Wall Art» (03/12; 1 min 53,9 s, 1280×720, 30 fps, con audio) es el nuevo. Las réplicas de Klickpin han ido a las dos familias (explicativos `dinero`, `atlas`, `imperio` y NodeMotion letras y promos). Por eso la familia hay que decidirla antes de analizar el video.

## 8. Problemas abiertos (por prioridad)

1. **Familia y criterio de calidad sin decidir.** Ver §10.
2. **Cambios sin commit.** 57 entradas en `nexa-brief-server`, 12 en el kit y `docs/roadmap/` con cambios. La memoria del proyecto registra una pérdida de disco el 18/10 con trabajo sin commit. Antes de construir hay que decidir entre commit y respaldo. No se hizo: requiere autorización.
3. **Reglas no calibradas con el demo** (§6): 1 error bloqueante por ruta, 33 planos de más de 8 s y 9 s de media por plano frente a 2,5 a 6 s.
4. **Sin versionado en explicativos.** En `kit.py` y en `design.json` no hay nada que fije la versión de un diseño o componente para un video; solo existe `quality_policy_version`. Un cambio en un componente afecta a cualquier video que se vuelva a renderizar. NodeMotion sí fija revisiones inmutables (`revisions/`); conviene copiar ese patrón antes de producir en serie.
5. **Revisión visual manual.** Las hojas de contacto y la rúbrica no escalan a cientos sin muestreo. Falta una referencia automática por plantilla (cuadros de referencia o huellas de cuadros).
6. **Veracidad sin control por máquina.** `validate_research` solo cuenta hechos y fuentes. La regla de los 12 meses (`CALIDAD.md §1.1`) depende de quien investiga.
7. **Binarios dentro de `src/`.** NodeMotion: 167 archivos en `src/templates/nodemotion/*/assets` (51 jpg, 37 webp, 22 mp4, 20 png, 30 ttf, 7 mp3), contrario a la norma del 16/11. NodeTech: 89 archivos (285 MB) en `src/templates/nodetech/`; los medios del demo están duplicados ahí (34 entradas en `assets/media`; el hash de `chat-juicio.png` coincide con el del perfil). 32 de esos archivos están versionados en Git (7 MB).
8. **Validación NodeMotion no verde.** Última suite completa: 147 fallos (base 137). Faltan capturas visuales adjuntas y un render de muestra registrado (`docs/nodemotion-validation.md`).
9. **Documentación desalineada.**
   - `DESIGN.md` de `rough` dice `minDur` 6 s; `design.json` dice 8 s (manda `design.json`).
   - `DESIGN.md` dice planos de 3 a 6 s; el checker pide 2,5 a 6 s; el demo tiene 9 s.
   - Siete plantillas de letras no tienen `README.md`: lyrics-decadas, lyrics-grunge-montage, lyrics-grunge-rojo, lyrics-hologram, lyrics-hologram-worlds, lyrics-rasgado y lyrics-trazo.
   - El contexto local del 19/11 describe la rama y el HEAD antiguos.
10. **Delegación.** `PROTOTIPO.md` y el kit usan roles de modelo y delegados. Con la preferencia de trabajar sin agentes, hay que seguir esos pasos a mano.
11. **Coste por video.** 148,5 M tokens de entrada en el demo (98,9 % en caché). Medir antes de escalar.
12. **Archivos en edición.** `src/skills/explainer/produce/SKILL.md` y `src/skills/README.md` tienen cambios sin commit; la skill que sigue el productor está en movimiento.

## 9. Lo que se necesita del video de referencia

1. **Confirmación del archivo.** El MP4 de `videos/` (DIY Wall Art) u otro. Formato del archivo local: 16:9, 1280×720, 30 fps, con audio. Confirmar si también se quiere 9:16.
2. **Desglose por plano:** inicio y fin, tipo visual (texto gigante, diagrama, foto, clip, icono, logo, lista…), texto en pantalla, colores, transición y movimiento.
3. **Audio:** si hay voz, de quién es y si es la voz del canal; música y su licencia.
4. **Estilo:** paleta (hex), tipografías, fondo y textura, marco de fotos, uso del acento (cuántos colores vivos por plano), subtítulos (tamaño y posición).
5. **Ritmo:** duración de cada plano y cantidad por minuto.
6. **Lo que no se negocia:** la lista de rasgos que hacen que ese video sea el referente.
7. **Miniatura y textos de publicación**, si también se replican.

## 10. Decisiones pendientes

1. **Familia.** ¿Explicativo narrado (como NodeTech) o NodeMotion (letras o promo)? Depende de si el video es una narración con tema o música, texto y promo. El pin de DIY Wall Art tiene audio, así que no basta para decidir.
2. **Criterio de calidad.** ¿Manda el demo (y las reglas se ajustan a él) o manda el checker (y el demo se ajusta a las reglas)?
3. **Delegación.** ¿Se construye directo, sin subagentes, aunque `PROTOTIPO.md` prevea delegar? Recomendación: sí, según la preferencia del 17/11.
4. **Estructura.** ¿Nuevo diseño en el kit actual (`designs/<id>/`) o paquete del modelo nuevo del roadmap? Recomendación: el kit actual, porque NodeTech corre ahí y el piloto del roadmap no está validado.
5. **Cambios sin commit.** ¿Se autoriza commit o respaldo antes de empezar? No se ha hecho nada en ese sentido.
6. **Piloto de coste.** ¿Cuántos videos de prueba se hacen para medir coste y tiempo antes de escalar? Propuesta: 5.

## 11. Ruta propuesta (no ejecutada)

1. **Análisis del video de referencia:** fotogramas, planos, transcripción y paleta. Salida: ficha de referencia.
2. **Familia y diseño** (§10).
3. **Inventario de componentes:** existentes (se reutilizan) y propios (se crean, con rúbrica).
4. **Reglas de calidad:** tabla de umbrales calibrada con el demo, con versión; cada regla marcada como bloquea o avisa.
5. **Demo completo:** pasar las compuertas, revisión visual y aprobación.
6. **Fijar versión** del motor y de los componentes; lote piloto de 5 videos con coste y tiempo medidos.
7. **Escalar** por lotes, con revisión por muestreo.

Renders y publicaciones solo con autorización explícita. Para la fase de réplica, el responsable indicó Opus 5.5 en alto.

## 12. Verificaciones hechas (solo lectura)

- Git: estado, rama, HEAD y últimos commits de `nexa-brief-server`.
- Lectura de: `explainer-kit/AGENTS.md`, `README.md`, `capas/README.md`, `guides/components.md`, `designs/rough/DESIGN.md` y `design.json`; `src/skills/CALIDAD.md`, `ORQUESTACION.md`, `README.md`, `explainer/README.md`, `explainer/batch/SKILL.md`; `src/templates/sandbox/PROTOTIPO.md`; `docs/nodemotion-template-authoring.md`; `docs/nodemotion-validation.md`; `docs/roadmap/mcp-design-skills-flow.md`; `src/core/agente/flow.py`, `designs/rough.py`, `designs/rough_catalog.py`, `enabled.json`; `src/core/agent/registry.py`.
- Demo: `manifest.json`, `assets/storyboard.json`, `assets/config.json`, `assets/script.json`, `usage.json`; conteo de medios y comparación de hashes.
- Checker: `check_storyboard.py` ejecutado sobre una copia temporal del demo con medios enlazados; la copia se eliminó. Ningún archivo de producción cambió.
- Video local: metadatos con `ffprobe`; no se abrió el contenido.
- No se leyeron `.env`, `accounts.json`, `client_secret*.json` ni tokens.
