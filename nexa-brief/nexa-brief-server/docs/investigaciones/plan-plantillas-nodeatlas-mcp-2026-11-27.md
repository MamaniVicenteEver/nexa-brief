# Plan: plantillas de NodeAtlas dentro del modo asistente (MCP)

Escrito para: el equipo y los agentes (Claude Code y Codex) que integrarán las plantillas de NodeAtlas al MCP.
Fecha: 2026-11-27. Estado: plan, sin implementar. Fuente de verdad: `alfred-server`, `nexa-brief-server/docs/investigaciones/plan-plantillas-nodeatlas-mcp-2026-11-27.md` (esta es la copia local).

## 1. Qué se pide

Que las plantillas de la categoría NodeAtlas, además del noticiero, se puedan producir por el MCP con el mismo estándar que ya aplicamos al noticiero: la IA elige piezas del catálogo y el servidor arma; las mismas entregas (investigación, guion, medios, escenas y publicación v2); revisión final; miniaturas; y ninguna ruta ni proceso interno en lo que ve el asistente.

No es parte de este plan: implementar nada, hacer renders, publicar, commit o push. Todo eso se pide por separado.

## 2. Estado de hoy (verificado 2026-11-27)

- Servidor MCP: 13 herramientas registradas (la lista de ChatGPT se actualizó el 27/11 a las 09:54 UTC).
- Diseños habilitados en `src/core/agente/enabled.json`:
  - `cara-a-cara` (NodeNews): adaptador `cara_a_cara`.
  - `sandbox-a476d9552a6cf43f01c78eb8` («Resumen geopolítico · Atlas noticiero», NodeAtlas): adaptador `noticiero`, contrato `agente.json`, miniatura `true`.
  - `rough` (NodeTech): sin adaptador. No funciona en este modo; decidir si se quita (§8).
- Adaptadores en `src/core/agente/designs/`: `cara_a_cara.py`, `noticiero.py`, `docs.py` (filtra lo que no debe ver el asistente).
- Publicación v2 (paquete, validación, miniaturas A/B/C): solo el noticiero (`PUBLISHES_BY_STAGE`).
- Pruebas del agente: 34, todas pasan.

## 3. Inventario de plantillas de NodeAtlas

| Plantilla | Dónde vive | Documentos de agente | Catálogo | Showcase | En Plantillas | Observación |
|---|---|---|---|---|---|---|
| Resumen geopolítico · Atlas noticiero | `nodeatlas/atlas-cinematico/_atlas/noticiero/` | `AGENTE.md`, `GUION.md`, `INVESTIGACION.md`, `agente.json` (MCP) | `componentes.json` | sí | varios publicables | Ya está en el MCP. Es la referencia. |
| Atlas en movimiento | `nodeatlas/atlas-en-movimiento/` (motor único en `engine/`) | `AGENTE.md` (320 líneas), `GUION.md` (104), `PUBLICACION.md` (33), `COMPONENTES.md` (154 secciones) | 379 entradas en el Showcase | sí | publicables (p. ej. «Bridgeton») | Motor data-driven: `assets/script.json`, `assets/scene.json`, `assets/config.json`. Los documentos son de trabajo interno (comandos, rutas, roles, orquestador). Carpeta de trabajo con muchas versiones de HTML y una copia local del motor (`index.engine-local.html`), que su propio documento prohíbe. |
| Atlas cinemático (motor `_atlas`) | `nodeatlas/_atlas/` | `ESCENA.md`, `HUD.md`, `OVERLAYS.md`, `PRODUCIR.md` (comandos con `produce.mjs`), `SKILL.md` | `components.json` | 38 entradas | DEMO («Las ocho mayores economías») | El noticiero ya usa este motor. Falta decidir qué otros diseños del motor entran. |
| Mapas satelitales (motor `_mapas`) | `nodeatlas/_mapas/` | `ESCENA.md` (la escena son datos en `assets/scene.json`; `index.html` se copia de `fronteras-demo`) | `components.json`, `places.json` | 23 entradas | prototipo («Fronteras») | Escena solo de datos: es el caso más simple. Está como prototipo: decidir si entra ya. |
| Atlas (diseño «atlas») | `_tools/design-definitions/atlas/` | — | — | 20 entradas | — | Catálogo del Showcase; revisar si es la base de Atlas en movimiento o de Atlas cinemático. |
| Demos y pruebas | `atlas-economias-demo`, `fronteras-demo`, `japon-expansion-prueba`, `resumen-geopolitico-demo` | — | — | — | DEMO | No son diseños del MCP. Sirven de referencia. |
| Videos de NodePolitics que aparecen en NodeAtlas | categoría compartida | — | — | — | publicables (Imperio, La noche que cedió el Muro, 1914, Una isla de 57 mil personas) | Diseños por verificar. Fuera de alcance salvo decisión (§8). |

Notas de inventario:

- La carpeta `atlas-en-movimiento/` contiene carpetas ocultas de herramientas (`.aws`, `.codex`, `.agents`, `.git`). **No leer ni copiar su contenido en un contexto de IA.** `.aws` puede tener credenciales.
- El Showcase de Atlas en movimiento tiene 379 entradas. Ninguna IA debe recibir las 379 en el contexto: hay que curar un subconjunto por tipo de escena (§6, fase 2).

## 4. Estándar que debe cumplir cada diseño

Viene de `docs/INTEGRACION-DISENOS.md` (MCP) y de lo que corregimos hoy.

- **E1. La IA elige; el servidor arma.** El asistente entrega datos declarados por la etapa (segmentos, medios, un plan de escena). Nunca entrega código, rutas ni JSON de escena escrito por él.
- **E2. Una sola copia de cada cosa.** El flujo común vive en `flow.py`; lo propio de cada diseño en `designs/<adaptador>.py`; lo que se puede pedir en `enabled.json`; los datos en `agente.json`.
- **E3. Instrucciones del asistente hechas para el MCP.** Se escriben de nuevo a partir de los documentos internos: sin comandos, sin rutas, sin nombres de roles, sin herramientas internas ni enlaces a skills. `docs.py` las filtra y una prueba lo verifica.
- **E4. Piezas desde el catálogo del motor.** El asistente recibe un subconjunto curado del catálogo (`components.json` o el catálogo del Showcase), con campos, tipos y ejemplos. El servidor valida pieza, campo, ancla y tipo.
- **E5. Ejemplos sin marcas de canal ni datos del video.** Los hashtags fijos vienen del contexto (`reglas.etiquetas.hashtags_obligatorios`), no del ejemplo.
- **E6. Categoría de publicación = categoría del video.** No se fija en el contrato. El diseño puede estar compartido con otra categoría.
- **E7. Segmentos con ids `sNN`** en el orden del guion. El servidor acepta también los nombres del guion.
- **E8. Sin fuga.** Ningún contexto ni instrucción contiene `assets/`, `work/`, `explainer-kit`, `kit.py`, `_tools/`, `_pizarra`, `nodeaction` ni rutas del servidor. Prueba automática. Vigilar la alerta «posible fuga» en los registros del contenedor.
- **E9. Publicación v2 (si el diseño publica).** El paquete se valida con las reglas de la app para la categoría del video. Miniaturas A/B/C solo si `miniatura: true`. El video queda listo solo si el paquete valida.
- **E10. Revisión final.** Cuadros en tres instantes y prueba de tapados (HUD). Sin notas de «revisión pendiente»: o pasa, o falla con motivo.
- **E11. Showcase documentado.** Cada pieza tiene `params` (tipo, requerido, valor por defecto, opciones), ejemplo, `data.uso` y etiquetas de búsqueda («intro», «miniatura», etc.).
- **E12. Sin render, publicación ni commit sin autorización** (`CLAUDE.md`). Las pruebas no renderizan.
- **E13. Pruebas por diseño:** contrato por campo, plan válido e inválido, revisión, publicación, fuga y catálogo del Showcase.

## 5. Lo que aprendimos hoy (y ya quedó corregido en el noticiero)

- **La lista de herramientas de ChatGPT se guarda en el conector.** ChatGPT no la pide otra vez al iniciar un chat. Cuando cambia el esquema de herramientas hay que refrescar el conector. Agregar diseños no cambia el esquema: no hace falta reconstruir el contenedor.
- **Ids de segmentos.** La herramienta pide `s01`, `s02`…; el guion tenía nombres (`apertura`, `diesel`…). Corregido: E7. Las pruebas usan ahora nombres reales.
- **Categoría fija.** El paquete de un video NodeAtlas se validó como NodePolitics; la app revisa con la categoría del video. Corregido: E6.
- **Ejemplo con marca de canal.** El ejemplo de la plantilla traía `#NodePolitics` y ChatGPT lo copió. Corregido: E5.
- **Listo antes de validar.** El video quedó «listo» aunque el paquete tenía un error que la app mostraba después. Pendiente: exigir E9 antes de marcar listo (fase 1).
- **Fuga detectada por el MCP.** La instrucción de un parámetro mencionaba `assets/media`. Corregido. El MCP lo registró como «posible fuga»: esa alerta es la señal para revisar E8.

## 6. Fases y orden

**Fase 0. Decisiones.** Responder §8. Sin código.

**Fase 1. Base común (Claude).**
1. Gate: el video queda «listo» solo si el paquete v2 pasa la revisión de la app (E9).
2. Prueba de fuga (E8) aplicada a todos los diseños del MCP.
3. Prueba de ejemplos sin marcas de canal (E5).
4. Plantilla de BRIEF por diseño (§9).
5. Inventario de carpetas de trabajo a limpiar (`index.engine-local.html`, versiones `diseno-textos*.html`, copias del motor). Se mueve a un archivo; no se borra sin autorización.

**Fase 2. Atlas en movimiento (primero: es el de mayor uso y tiene motor único con JSON).**
1. Documentos del MCP (`AGENTE-MCP.md`, `GUION-MCP.md`) escritos desde `AGENTE.md` y `GUION.md`, sin comandos, rutas ni roles. Filtrados por `docs.py`.
2. Catálogo curado de piezas para el MCP, generado desde el catálogo del Showcase (379 entradas → subconjunto por tipo de escena). Nada a mano.
3. Adaptador `designs/atlas_en_movimiento.py`: el plan de escena se convierte en `assets/scene.json` con `type`, parámetros y tiempos, validado contra el catálogo. El motor no se toca.
4. Publicación v2: `PUBLICACION.md` se reemplaza por las reglas del MCP (E9). Decidir si el diseño es `miniatura: true`.
5. Pruebas (E13) y Showcase revisado (E11).
6. Revisión final calibrada en un video real, con autorización.

**Fase 3. Mapas satelitales (si sale de prototipo).** Escena de datos según `ESCENA.md`. Lugares en `places.json`; regiones declaradas. `index.html` se copia de `fronteras-demo` (prueba: copia idéntica). Revisión final. Publicación si aplica.

**Fase 4. Atlas cinemático (otros diseños del motor `_atlas`).** Decidir qué diseños entran. El asistente nunca llama a `produce.mjs`: el servidor lo hace por dentro, si el diseño lo necesita.

**Fase 5. Pruebas end-to-end sin render** (plan válido, publicación validada, revisión sobre copia temporal). Con autorización, un video por diseño en Preparación.

## 7. Definición de terminado (por diseño)

- [ ] Entrada en `enabled.json` (adaptador, contrato si aplica, miniatura).
- [ ] Documentos del MCP reescritos y filtrados por `docs.py`, sin marcas de fuga.
- [ ] Adaptador con las funciones que lista el docstring de `designs/__init__.py`.
- [ ] Pruebas nuevas (E13) pasan, y las 34 existentes también.
- [ ] Showcase: piezas con `params`, ejemplo, `data.uso` y etiquetas de búsqueda.
- [ ] Revisión final calibrada en un video real (con autorización).
- [ ] `docs/INTEGRACION-DISENOS.md`: sección nueva del diseño.
- [ ] Sin commit, sin render y sin publicación sin autorización.

## 8. Decisiones que necesito del usuario

1. **Alcance y orden.** Recomendado: Atlas en movimiento → Mapas satelitales → Atlas cinemático.
2. **Mapas satelitales.** Está como prototipo: ¿entra ya o después?
3. **Estrategia de títulos para NodeAtlas.** ¿Amarillista (`title_alarmista_v1`, como hoy) o neutra? Pendiente desde el 24/11. NodeAtlas y NodePolitics usan hoy la misma estrategia.
4. **Videos de NodePolitics dentro de NodeAtlas.** ¿Quedan fuera del MCP de NodeAtlas?
5. **`rough` (NodeTech) en `enabled.json` sin adaptador.** ¿Lo quitamos o lo dejamos para después?
6. **Publicación v2 en diseños nuevos.** ¿Sí, igual que el noticiero?
7. **Carpetas de trabajo.** ¿Autorizas mover (no borrar) las versiones duplicadas de `atlas-en-movimiento`?

## 9. Cómo trabajar

**Chat.** Nuevo chat. El chat actual tiene mucho contexto acumulado y cada mensaje lo vuelve a leer, lo que cuesta caro y mezcla temas (ChatGPT, CSS, hashtags, MCP). El chat nuevo empieza con este documento como única fuente.

**Modelos.**
- Planificar, decidir y revisar: un modelo grande de Claude (Opus 5.5, o el de mayor capacidad que tengas en Claude Code). El modelo que corre en este chat (Haiku 5.5) no es el adecuado para estas decisiones.
- Implementar, un diseño por tarea: Codex con GPT-6.1 Terra en esfuerzo alto, que es el que usa el equipo en sus briefs. Para el adaptador más complejo (el plan de escena de Atlas en movimiento), GPT-6 Luna en xhigh.

**Reparto.**
- Codex implementa un diseño por tarea con su BRIEF.
- Los archivos compartidos (`flow.py`, `enabled.json`, `publicacion.py`, `revision.py`, `docs.py`, `designs/__init__.py`) los toca solo Claude, para no tener conflictos entre tareas de Codex.
- Claude revisa cada entrega: `git diff --stat`, las partes cambiadas, pruebas y checklist de §7. No vuelve a leer documentos grandes.

**BRIEF por diseño.** Objetivo; archivos que puede tocar; archivos prohibidos; estándar (E1–E13, con referencia a este documento); criterios de aceptación (pruebas); entrega (resumen, lista de archivos, resultado de pruebas). Prohibido: render, commit, publicación.

**Tokens.** `COMPONENTES.md` tiene 824 líneas y `AGENTE.md` 320. Usar catálogos JSON y secciones concretas, no documentos enteros.

**Máquina.** Si el servidor está saturado, Codex puede correr en la máquina local (regla de la memoria «Usar máquina local»).

## 10. Riesgos

- Documentos internos llenos de comandos: hay que reescribirlos, no copiarlos.
- Catálogo de 379 piezas: la IA se confunde. Curar subconjuntos.
- Voces y cuota: otros diseños pueden necesitar voces distintas (el noticiero usa una voz fija). Hubo errores de cuota (402) con voces antes.
- Revisión visual: los diseños con mapa tapan el HUD de otra forma; calibrar por diseño.
- Tiempo de revisión: 2 a 4 minutos por video con Chromium; una revisión a la vez en el servidor.
- Carpetas ocultas con posibles credenciales dentro de las plantillas (`.aws`): no leer.

## 11. Comprobaciones de estado (solo lectura)

- Pruebas del agente: `cd nexa-brief-server && .venv/bin/python -m pytest tests/unit/test_agente_publicacion.py tests/unit/test_agente_designs.py tests/unit/test_agente_revision.py -q` (esperado: 34 pasan).
- Herramientas del MCP: `docker exec nexabrief-render-mcp python -c "..."` con `build(config.load())` y `list_tools()` (esperado: 13).
- Conexiones de ChatGPT: `docker logs --timestamps nexabrief-render-mcp | grep -E "ListToolsRequest|posible fuga"`.
- API en desarrollo (`make dev`): recarga sola al cambiar `src/`. Los contratos en `src/templates` se leen en cada llamada.
