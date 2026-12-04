# Estructura de plantillas NodeTech y calidad a escala

**Fecha:** 2026-12-03. **Tipo:** investigación de solo lectura. No se cambió código, producciones ni git.
**Estado verificado:** `alfred-server`, repo `nexa-brief` (raíz git), rama `refactor/mcp-design-skills-flow`, HEAD `c59954d6`, 53 entradas sin commit.
**Contexto anterior:** la foto del 19/11 (`contexto-proyecto-2026-11-19.md`) apuntaba a la rama `feat/nodetech-paquete-publicacion` (HEAD `0ec04378`). Ese commit sigue en la historia, pero ya no es la rama de trabajo. La foto está desfasada.

## 1. Resumen

- NodeTech no es una plantilla única. Es una cadena de capas: motor compartido (`explainer-kit`), diseño visual congelado (`rough`), paquete de producto para la app y el MCP, datos por video en JSON y validadores automáticos. Un video es datos sobre un diseño que no se toca.
- La consistencia sale de cuatro piezas: el diseño congelado en `design.json`; la sincronía por palabra (cada plano se ancla a una palabra exacta de `lyrics.json`); el validador `kit.py check`; y la revisión de hojas de contacto.
- La escala real hoy es pequeña: 11 videos NodeTech con manifiesto (313 carpetas de producción en todo el perfil), un único diseño para la categoría y un demo de 12 minutos (`lo-que-le-contas-a-la-ia-no-es-privado-tus-chats`).
- Cinco brechas hay que cerrar antes de producir en serie (§7):
  1. 7 de 11 videos no declaran `quality_policy_version`. El código les aplica la versión 1, la más laxa.
  2. El estado no depende de la puerta de calidad. `apolo-1202` y `codex-ariane-501` figuran «listo» y sus informes (12/11) dicen «bloqueado para adaptación y publicación».
  3. Solo 1 de 11 videos tiene `research.json`, y 7 no tienen `INFORME.md`, incluido el demo.
  4. El demo no cumple lo que documenta su propio diseño: cada plano dura 8,5 s de mediana (la guía dice 2,5 a 6 s) y narra a 147 ppm (el diseño dice 120 a 138).
  5. NodeTech tiene un solo diseño (`rough`). La propia guía advierte que la repetición de plantilla es un riesgo para el canal.

## 2. Qué cambió desde la foto del 19/11

| Punto | Foto 19/11 | Verificado 03/12 |
|---|---|---|
| Rama y HEAD | `feat/nodetech-paquete-publicacion` · `0ec04378` | `refactor/mcp-design-skills-flow` · `c59954d6`, con 7 commits posteriores a `0ec04378` |
| Cambios sin commit | 919 entradas (repo completo) | 53 (27 A, 20 M, 5 R, 1 sin seguimiento) |
| Letras NodeMotion | 30 en catálogo | 31 carpetas en `src/templates/nodemotion/lyrics/`. Falta confirmar si la diferencia es Cinético Noir |
| Promos NodeMotion | 9 | 9 carpetas `promo-*` más `_source` |

## 3. Anatomía: capas de NodeTech

| Capa | Ubicación | Qué contiene | Quién la cambia y a cuánto afecta |
|---|---|---|---|
| 0. Calidad y editorial | `src/skills/CALIDAD.md`, `ORQUESTACION.md`, `src/skills/explainer/categories/node_tech.json`, `src/skills/explainer/strategies/` | Reglas de investigación, guion, medios y la puerta de 6 preguntas. Perfil editorial de la categoría. Estrategias de título, miniatura y descripción | Rara vez. Afecta a todos los videos |
| 1. Motor | `src/templates/_tools/explainer-kit/engine/` (`loader.js`, `kit.js`, `player.js`, `kit.css`) | Render determinista: cada cuadro es función de `t` (`seek(t)`) | Casi nunca |
| 2. Diseño | `explainer-kit/designs/rough/`: `design.json`, `DESIGN.md`, `QUICK.md`, `components/` (14 archivos .js) | Paleta, fuentes, subtítulos, outro, clips, duración mínima, overlays, voz y reglas de medios | Solo con autorización. Afecta a todos los videos del diseño |
| 2b. Compartidos | `explainer-kit/designs/common/` (8 archivos: clip, hook, logo, outro-v1, question, tabloid, text, capas) | Componentes usables por cualquier diseño | Con cuidado. Cambia en todos los diseños que los cargan |
| 3. Paquete de producto | `src/designs/nodetech/prototype-rough/`: `design.json`, `SKILL.md`, `adapter/*.py`, `agent-flow/flow.json`, `localization/`, `profiles/narration.json`, `showcase/catalog.json`, `tests/` | Etapas del flujo (research, script, voice, transcription, media, scenes, review, publication) y contratos de idioma (en-US y pt-BR en borrador) | Al cambiar el flujo de la app |
| 3b. Registro | `templates.json` (1 entrada de NodeTech) y `niches.json` → `node_tech: ["rough"]` | Qué diseños ofrece la app por categoría | Al añadir diseños |
| 4. Producción | `~/.local/share/nexa-brief/profiles/profesional/productions/nodetech/<id>/` | `assets/config.json`, `script.json`, `lyrics.json` (segmentos y palabras con tiempo), `storyboard.json` (beats con `at`, `use`, `params`, `shows`, `query`, `media_review`), `assets/media/` y `CREDITS.md`, `assets/components/` locales, `PLAN.md`, `publish.json`, `manifest.json`, `usage.json`, `INFORME.md` | Por cada video |
| 5. Salidas | `profiles/profesional/renders/videos/<categoría>/<id>/legacy-*/video.mp4` | mp4 en 9:16 y 16:9 | Al renderizar |
| 6. Recursos | `profiles/profesional/resources/` (410 fichas `resource.json`) | Medios con licencia, reutilizables por id | Por medio |
| 7. Lote | `src/core/explainer/batch_cli.py` y el servicio `nexa-content-worker` | Cola persistente con 1 a 5 productores | Por pedido |

Detalle de diseño: el paquete visual (`explainer-kit/designs/rough`) y el paquete de producto (`src/designs/nodetech/prototype-rough`) son piezas separadas a propósito. La arquitectura lo describe así: el adaptador conecta reglas propias con el contrato común y no duplica productor ni motor.

## 4. Componentes: organización y reutilización

Hay cuatro niveles, del más compartido al más local:

1. **Comunes** (`designs/common/`): 10 componentes registrados, por ejemplo `common.clip`, `common.lyric`, `common.punch`, `common.question` y `common.tabloid`. Cualquier diseño puede usarlos.
2. **Por diseño** (`designs/<id>/components/`): `rough.*` (31 componentes registrados), `binary.*` (28), `pop.*` (25), `enmienda.*` (24), `imperio.*` (23), y así hasta 17 familias (16 diseños más `common`).
3. **Biblioteca aprobada** (`component-library.json`): 18 componentes aprobados en otras producciones, cada uno con su hoja PNG y su video de origen. Las guías piden consultarla con `kit.py library` antes de crear uno nuevo.
4. **Locales a la producción** (`assets/components/`): el demo tiene 2 archivos (`escenas-datos.js`, `registro-chat.js`). Subir uno a diseño o a `common` es un paso manual con autorización.

En total hay 265 componentes registrados, 41 iconos y 90 bocetos (`catalog.json`). `CATALOG.md` (507 KB) se genera desde el código con `Kit.register`, y las guías prohíben leerlo entero.

**Contrato de un componente** (`EXPLAINER.md §5.3` y `produce/SKILL.md §3`):

- Determinista: sin `Math.random`, `Date` ni timers. El mismo `t` da siempre el mismo cuadro.
- Colores solo de la paleta del diseño; medidas en `u`.
- Todo por parámetros JSON. El texto explícito tiene un máximo de 7 palabras.
- Fuentes declaradas en `fonts.load`, un `example` y una hoja PNG revisada.
- Límite de uso: un componente propio tiene 6 usos como máximo y 15 % de los beats (`repeat_max_uses`, `repeat_max_share`).

**Reglas automáticas del diseño** (`design.json → defaults`): clips centrados en marco (`layout: frame`, tamaño 0,92), duración mínima de clip (8 s en `rough`) y overlays que terminan con la escena.

## 5. Cómo se busca la calidad a escala

| Mecanismo | Dónde | Qué asegura | Límite verificado |
|---|---|---|---|
| Diseño congelado | `design.json`, `DESIGN.md` | Todos los videos de un diseño comparten paleta, tipografía, outro y reglas | NodeTech tiene una sola variante |
| Sincronía por palabra | `lyrics.json` + `storyboard.beats[].at` | Cada plano arranca en la palabra exacta, sin tiempos a mano | Las 79 anclas del demo se encontraron en la transcripción |
| Voz y transcripción por el host | Fases `script_ready` → voz → Whisper | Voz fija por diseño (Sadaltager) y transcripción real | Gemini tiene 7 claves rotativas. Hay errores 503 y 402 documentados |
| Validador | `tools/check_storyboard.py` (unos 43 puntos que añaden error y 15 que añaden aviso) | Anclas rotas, repeticiones, huecos de más de 75 s, clips fuera de rango, ppm | Sin archivo de pruebas propio. Lo tocan 5 pruebas de otros temas |
| Versión de política | `assets/config.json → quality_policy_version` (1 a 5) | Reglas nuevas sin romper videos viejos | Si falta la clave, se aplica la 1 (§7) |
| Hoja de revisión | `kit.py sheet` | Mirar capturas en 9:16 y 16:9 antes de declarar listo | El mismo agente produce y revisa (`explainer-kit/AGENTS.md §2`) |
| Medios con licencia | `CREDITS.md`, `licencias.json`, `media_review`, `resources/` | Atribución, revisión por beat y reutilización por id | Demo: 22 de 22 beats con medio revisado |
| Estrategias de publicación | `src/skills/explainer/strategies/` + `publishing check` | Títulos y miniaturas validados. Las cifras deben aparecer en el guion | Solo valida lo numérico. El resto es guía |
| Presupuesto | `production-policy.json`: 2 corridas por fase, 4 en total, 4 M de tokens | Límite de coste por video | — |
| Lote | `batch_cli` (1 a 5 productores) | Producción programada | El servidor tiene 4 núcleos y 81 % de swap (dato de la sesión del 03/12) |

## 6. Lo que mide el demo

Es la huella de referencia de la que habría que partir para una serie. Se leyó de los archivos del demo; no se volvió a validar con `check`.

| Métrica | Demo | Umbral o guía | Comentario |
|---|---|---|---|
| Duración | 702 s (11,7 min); objetivo 12 | Rango de `lengths.json`: 5 a 60 min | Correcto |
| Planos (beats) | 79 | — | — |
| Separación entre planos | Mediana 8,5 s; rango 5,4 a 12,9 s; 75 de 78 huecos superan 6 s | Guía de produce: 2,5 a 6 s. Diseño: 3 a 6 s. v5: imagen 5 a 10 s, video 8 a 16 s | Contradicción (§7) |
| Medios por minuto | 1,88 | Mínimo 0,65 | Correcto |
| Beats con medio | 22 (28 %); genéricos 2; fuentes repetidas 0 | — | 22 de 22 revisados |
| Componentes distintos | 23 | Mínimo 10 en videos de 8 min o más | Correcto |
| Componentes propios | 4 | Mínimo 4 en videos de 8 min o más | Justo en el mínimo |
| Iconos | 0 % | Máximo 25 % (32 % en cortos) | Correcto |
| Velocidad de voz | 147 ppm (manifiesto) | Objetivo 130. Aviso desde 138. Diseño 120 a 138 | Fuera del rango del propio diseño |
| Transcripción | 1.679 palabras; WER aprox. 0,011 | — | Nombres mal dichos: «Wang/Wong», «Heppner/Hebner», «ChatGPT/chatkpt» |
| Fuentes | 37 enlaces en `PLAN.md`; sin `research.json` | CALIDAD §1.7 exige `research.json` y `research.md` | No cumple el formato |
| Política | Versión 5 | Vigente: 5 | Correcto |
| Informe | Sin `INFORME.md` | Obligatorio (CALIDAD; `ORQUESTACION.md §5`) | No cumple |

**Coste registrado del demo** (`usage.json`: 91 llamadas, 13 fallidas, 13.257 s sumados):

| Proveedor | Llamadas | Fallidas | Segundos | Nota |
|---|---|---|---|---|
| Comandos del kit | 66 | 13 | 6.523 | Pasos de check, storyboard y otros |
| Codex | 5 | 0 | 3.933 | 148,5 M tokens de entrada, 146,8 M en caché (98,9 %) |
| Whisper | 3 | 0 | 2.104 | Unos 35 min para 11,7 min de audio |
| Voz Gemini | 15 | 0 | 647 | — |
| DeepSeek | 2 | 0 | 50 | — |

Son tiempos sumados, no tiempo de reloj. Según la nota de `usage.json`, Codex y Claude corren con suscripción local, y DeepSeek y Gemini se pagan por token.

## 7. Contradicciones y deriva

| # | Tema | Dice A | Dice B | Verificado | Propuesta |
|---|---|---|---|---|---|
| 1 | Ritmo de planos | `produce/SKILL.md` §2, paso 5: 2,5 a 6 s | `rough/DESIGN.md`: planos de 3 a 6 s | Demo: mediana 8,5 s | Decidir con el video nuevo. La cifra va a `design.json` o `catalog.json`, no a la prosa |
| 2 | Duración mínima de clip | `DESIGN.md`: 6 s | `design.json`: 8 s | — | Corregir `DESIGN.md`. `design.json` manda |
| 3 | Velocidad de voz | `design.json`: 120 a 138 | Demo: 147 ppm | — | Regenerar la voz o ampliar el rango, con autorización |
| 4 | Versión de política | `explainer-kit/AGENTS.md`: «desde v2 en config.json». `kit.py new` escribe 5 | Código: si falta la clave, usa 1 | Sin clave: apolo-1202, clonan-tu-voz, codex-ariane-501, ia-despidos, nacimiento-ia-dartmouth, programadores-nueva-era, vago-pero-emocionante | Revalidar con `check` en una copia. Migrar con autorización |
| 5 | Investigación | CALIDAD §1.7: `research.json` y `research.md` | Explainer: fuentes en `PLAN.md §3` | 1 de 11 tiene `research.json`. apolo-1202 tiene la tabla de §3 vacía y ningún enlace | Hacer de `research.json` la fuente y que `PLAN §3` lo resuma |
| 6 | Estado | `manifest.status` | `INFORME.md` | apolo-1202 y codex-ariane-501: «listo» en el manifiesto (30/10 y 18/10) y «bloqueado» en el informe (12/11). ia-despidos: «revisión editorial pendiente» | El estado debe salir de los checks y del informe, no escribirse a mano |
| 7 | Dónde viven los videos | `explainer-kit/README.md` y `FLUJO.md`: `src/templates/<cat>/<id>/` | `explainer-kit/AGENTS.md` y `produce/SKILL.md`: perfil `productions/` | Las producciones reales están en el perfil. `src/templates/nodetech/` tiene solo el demo como copia | Actualizar README y FLUJO. `FLUJO.md` tiene estado de 2026-10-07 |
| 8 | Ruta de render | `manifest.video_formats`: `render/<id>-9x16.mp4` | Real: `renders/videos/nodetech/<id>/legacy-*/video.mp4` | 10 mp4 en `renders/`. La carpeta `render/` de los 11 videos está vacía o no existe | Documentar la ruta real |
| 9 | Nombre del canal | `design.json → channel.name`: PROTOTIPO | `defaults.outro.channel`: NODETECH. Categoría: NodeTech | — | Decidir la marca antes de la serie |
| 10 | Revisor | `explainer-kit/AGENTS.md §2`: un solo agente puede cumplir todos los roles | `ORQUESTACION.md §1`: el revisor es otro agente | — | En serie: revisión separada, humana o de otro agente |
| 11 | Delegación | `ORQUESTACION.md`, `PROTOTIPO.md §2` y `produce/SKILL.md §3` piden delegar en Codex, Terra, DeepSeek o trabajadores | Regla vigente del dueño (17/11): sin agentes, Claude directo | — | Decidir cómo se produce la serie |
| 12 | Carpetas que no son video | `productions/nodetech/` | — | 3 carpetas `img_*` y 1 `legacy-*` solo tienen `work/` | Mover o borrar solo con autorización |
| 13 | Pronunciación | La guía pide revisar nombres propios en la transcripción | Demo: nombres mal pronunciados | — | Diccionario de pronunciación por diseño |
| 14 | Dónde renderizar | Regla del dueño: usar la máquina local para renders y QA | `explainer-kit/AGENTS.md`: render en CPU del servidor | — | Decidir para la serie |

## 8. Capacidad: estimación

Con tiempos documentados, no medidos en esta investigación:

- Render en CPU: 15 a 20 min por formato, cuadro a cuadro (`explainer-kit/FLUJO.md`, `EXPLAINER.md §3`).
- Transcripción en CPU: 1,5 a 3 min por minuto de audio (`EXPLAINER.md §2`). El demo quedó en unos 3 min por minuto, en la parte alta del rango.
- Un video de 12 min en 9:16 y 16:9 ocupa entre 50 min y 1 h 20 min de máquina en serie (transcripción más render).
- 100 videos: unas 83 a 133 h de CPU en serie (3,5 a 5,5 días sin parar). 300 videos: 250 a 400 h (10 a 17 días).

Antes de planificar conviene medir en el servidor un render corto (`kit.py render <id> --seconds 20`) y una prueba de 2 minutos (`short_test`).

## 9. Cómo replicar un video de referencia dentro de esta arquitectura

La familia decide la ruta:

- **Explicativo narrado** (NodeTech, NodeHistory…): `src/templates/sandbox/EXPLAINER.md §5` (crear diseño), `PROTOTIPO.md` (fases) y `PREPARAR-PRODUCCION.md` (traslado). El diseño nuevo va en `explainer-kit/designs/<id>/` y se registra en `designs/index.json`, `showcase/designs.json`, `niches.json` y el catálogo, con autorización.
- **Letras o promos NodeMotion**: `docs/nodemotion-template-authoring.md` y el estándar «vigente» de `AGENTS.md`. Motor en `src/templates/nodemotion/<cat>/<id>/` y prototipo en `productions/nodemotion/`.
- **Atlas o mapas**: las skills de NodeAtlas.

Pasos comunes:

1. **Ficha de la referencia**: familia, duración, formatos, idioma, canal y derechos sobre el video. Se replica el lenguaje visual, no los assets (fotos, música, voz o texto) del original. La guía ya exige texturas generadas en código, no recortadas de la referencia.
2. **Medir antes de diseñar**, con la plantilla del §6: duración y separación de planos; cortes (`ffmpeg` con `scene > 0,2`); paleta por muestreo; tipografías (equivalente en Google Fonts); velocidad de animación; ppm y pausas; sonoridad; subtítulos; inventario de piezas gráficas. Resultado: un `DESIGN.md` con lo que se mantiene y lo que cambia.
3. **Inventario contra el catálogo**: cada pieza gráfica se asigna a un componente existente (`kit.py library`, `catalog.json`) o pasa a «nuevo». Se mide el porcentaje reutilizado.
4. **Huella como datos**: un perfil de calidad del diseño con los rangos medidos en la referencia (separación de planos, ppm, medios por minuto, componentes distintos y propios, iconos). El validador lo lee. Hoy esos números están repartidos entre `catalog.json`, `design.json`, prosa y código.
5. **Demo con guion nuevo** (`<id>-demo`), no el del Muro de Berlín ni el de NodeTech: `check` v5 con 0 errores, hoja en ambos formatos y render de 20 s.
6. **Aprobación humana** del demo. Después, registro y promoción.
7. **Serie con control**: cada video pasa `check` y su huella queda dentro del rango. Una muestra (1 de cada N) pasa revisión humana. Hay variación de gancho, título y tema por el riesgo de canal que ya señala `EXPLAINER.md §3`.

## 10. Decisiones que necesito del dueño

1. Familia del video nuevo: explicativo narrado, letras o promo NodeMotion, u otra.
2. Derechos: ¿se replica solo el estilo, sin assets de la referencia? (Recomendado: sí.)
3. Marca del canal: PROTOTIPO, NODETECH u otra.
4. ¿Se revalidan los 7 videos sin versión? Solo `check`, en una copia, sin tocar su contenido.
5. ¿Cómo se produce la serie: con el pipeline de agentes que describen las guías, o directo con Claude como indica tu regla?
6. Ritmo: ¿la regla de planos sale del video nuevo, de la guía o del demo?
7. ¿Dónde se renderiza la serie: en el servidor (4 núcleos, swap al 81 %) o en la máquina local?

## 11. Qué no hice

- No ejecuté `kit.py check`, `sheet`, `render` ni ningún comando que escriba en producciones. Todo fue lectura.
- No leí `.env`, `accounts.json`, `client_secret*`, `users.json` ni tokens. Tampoco el estado de cuotas de Gemini.
- No revisé visualmente el demo. Las conclusiones de calidad salen de métricas y de código, no de ver el video.
- Los tiempos de render y de transcripción son los documentados, salvo el de Whisper, que sale de `usage.json`.
- No hay commit ni cambios en código.
