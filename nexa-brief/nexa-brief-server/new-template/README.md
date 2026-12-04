# new-template · Guía base: cómo se hace un video y cómo se crea una plantilla nueva

**Foto del 2026-12-03.** Fuente de verdad: `alfred-server`, repo `nexa-brief-server` (`~/Projects/Git-Projects/nexa-brief/nexa-brief/nexa-brief-server`), rama `refactor/mcp-design-skills-flow`, HEAD `c59954d6`, con 81 cambios sin commit. La copia local del repo va por detrás: no la uses como referencia.

Esta carpeta existe en dos lugares con el mismo contenido: en la carpeta de trabajo local (`new-template/README.md`) y en el servidor (`nexa-brief-server/new-template/README.md`). Si algo de aquí no coincide con el código, manda el código. Cada sección cita su archivo de origen.

**Para qué sirve:** que nadie tenga que volver a investigar qué se necesita para hacer un video ni cómo se arma una plantilla nueva. Responde esas dos preguntas con rutas, comandos y cifras medidas el 3/12/2026.

---

## 0. Resumen en una página

- **Qué es.** Una fábrica de videos explicativos narrados (NodeTech, NodeHistory, NodePolitics, NodeEconomy, NodeAtlas). Cada video es solo datos: guion, voz, transcripción, storyboard, medios y paquete de publicación. Lo dibuja un **motor compartido** con un **diseño** (un canal visual) y **componentes** reutilizables.
- **Cómo logra la misma calidad.** El motor y el diseño no cambian por video; el video aporta datos. Los componentes se llaman por nombre y parámetros. La calidad se valida con código (`kit.py check`, `publishing check`) y con revisión humana (hoja de contactos, voz, miniatura).
- **Dos caminos.**
  - **A. Video con un diseño que ya existe.** Costo bajo. Sigue `explainer/produce/SKILL.md` (sección 4).
  - **B. Plantilla o diseño nuevo a partir de una referencia.** Costo alto (estudio y motor). Sigue `sandbox/PROTOTIPO.md` (sección 5).
- **Lo que bloquea hoy.**
  1. La cola de producción por lotes **no funciona**: el servicio `nexa-content-worker` está en bucle de reinicios por un error de permisos en la carpeta de datos del perfil (§7.3).
  2. Los videos anteriores **no cumplen todos la misma política**: 32 de 58 configuraciones no tienen la versión 5 de calidad (§7.1).
  3. **Riesgo de canal:** publicar plantillas repetidas puede desmonetizar el canal. Lo dice el propio equipo (§6).

## Cómo refrescar esta foto

Esta guía envejece. Antes de confiar en una cifra, comprobarla con:

```bash
cd ~/Projects/Git-Projects/nexa-brief/nexa-brief/nexa-brief-server
git rev-parse --abbrev-ref HEAD && git rev-parse --short HEAD && git status --short | wc -l
systemctl --user show nexa-content-worker -p ActiveState,SubState,NRestarts
find ~/.local/share/nexa-brief/profiles/profesional/productions -name manifest.json | wc -l
```

---

## 1. Mapa de capas

| Capa | Dónde (servidor) | Qué contiene | Regla |
|---|---|---|---|
| Motor | `src/templates/_tools/explainer-kit/engine/` | `kit.js` (634 líneas), `loader.js`, `player.js`, `kit.css` | No se edita para hacer un video |
| Diseño (canal visual) | `explainer-kit/designs/<id>/` | `design.json` (paleta, fuentes, voz, cierre, defaults), `DESIGN.md`, `QUICK.md`, `components/` | Un diseño = un canal. Se registra en `designs/index.json` |
| Componentes | `designs/<id>/components/*.js`, `designs/common/*.js`, `capas/` | Dibujos parametrizados con `Kit.register` | Reutilizar antes de crear |
| Catálogo | `explainer-kit/catalog.json`, `CATALOG.md` (generado) | 265 componentes, 41 iconos, 90 bocetos | Se regenera con `kit.py catalog` |
| Biblioteca aprobada | `explainer-kit/component-library.json` | 18 componentes aprobados en otras producciones | Consultar con `kit.py library` |
| Video (datos) | `~/.local/share/nexa-brief/profiles/profesional/productions/<categoría>/<id>/` | `index.html` (no se edita), `PLAN.md`, `publish.json`, `manifest.json`, `assets/`, `work/`, `render/` | Solo se escribe dentro de esa carpeta |
| Reglas de calidad | `src/skills/CALIDAD.md` (manda), `explainer-kit/production-policy.json`, `catalog.json → quality`, `quality_policy_version` en cada `assets/config.json` | Umbrales y versiones de política | Lo que dice CALIDAD manda sobre cualquier skill |
| Duraciones | `explainer-kit/lengths.json` | 5 min mínimo, 10 normal, 15 serio, 30 largo, 60 máximo | Fuente única |
| Publicación | `src/skills/explainer/` (`active.json`, `categories/*.json`, `strategies/*`) y `src/core/explainer/publishing/` | Estrategias de títulos, miniaturas, descripción y tags | La estrategia son datos. Una versión usada en producción no se edita: se copia a `…_v2` |
| Instrucciones para agentes | `src/skills/README.md` (índice), `explainer/produce/SKILL.md`, `explainer/batch/SKILL.md`, `explainer-kit/AGENTS.md`, `FLUJO.md`, `guides/` | Pasos, comandos y reglas | Leer solo lo que corresponde al pedido |
| Herramientas | `explainer-kit/tools/` | `kit.py` (entrada única), `media.py`, `narrate.py`, `transcribe.py`, `check_storyboard.py`, `shoot.py`, `catalog.py`, `delegate.py`, `usage.py`, `licencias.py`, `promote.py` | No modificar durante una producción |
| Configuración por categoría | `niches.json` del repo | Diseños por categoría (por ejemplo `node_tech → rough`) | La foto del 19/11 indica que la app lee el del perfil (`~/.local/share/nexa-brief/profiles/profesional/config/niches.json`), no el del repo. Verificar antes de cambiar |
| Cola de lotes | `src/core/explainer/batch_cli.py`, `batches.py`, servicio `nexa-content-worker` (systemd de usuario) | Pedidos de varios videos, de 1 a 5 productores | Hoy caída (§7.3) |
| Sandbox | `src/templates/sandbox/` (solo motores y docs) y `~/.local/share/nexa-brief/profiles/profesional/sandbox/` (proyectos y referencias) | Plantillas nuevas y pruebas | Nunca producir un video con diseño existente dentro del sandbox |

---

## 2. Cómo está hecho un componente

**Contrato** (`explainer-kit/engine/kit.js`, cabecera y función `register`):

```js
Kit.register({
  name: "rough.title",                 // familia.camelCase; regex ^[a-z]+\.[a-zA-Z0-9]+$
  summary: "una línea",
  tags: ["intro", "gancho", "texto"],
  example: { text: "1202", kicker: "…" },
  params: { text: { type: "string", required: true, doc: "…" } /* … */ },
  create(ctx, p) {
    /* arma el SVG una vez */
    return { render(lt, beat) { /* solo cambia atributos según lt */ }, dispose?(), points?(), hold? };
  }
});
```

- **Tipos de parámetro:** `string`, `number` (con `min`/`max`), `color` (acepta `palette.<clave>`), `bool`, `enum` (con `options`), `image`, `video`, `icon`, `array`, `object`.
- **Contexto (`ctx`):** `stage` (`W`, `H`, `u` = 1 % del lado corto, `content`, `caption`), `C` (paleta y fuentes del diseño) y `beat`.
- **Primer beat:** en `t: 0`. El validador acepta `<familia>.title`, `<familia>.introv1`, `<familia>.introv2` o `common.tabloid` (`check_storyboard.py`, líneas 555–557). La guía del sandbox todavía dice solo `title`: manda el validador.

**Reglas duras** (`sandbox/EXPLAINER.md §5.3` y `sandbox/PROTOTIPO.md §4`):
- **Determinismo.** Todo depende de `lt` o `t`. Nada de `Math.random`, `Date`, timers ni animaciones CSS. Si hace falta azar, con semilla (el motor trae `rng(seed)`, mulberry32).
- Colores solo de `ctx.C.palette`. Medidas en `u` o en `stage.content`.
- Fuentes de canvas declaradas en `fonts.load` del `design.json`. Si no, el render puede colgarse.
- Imágenes: parámetros `src1..src4`, no un array.
- `handle` sin `@` inicial (un string que empieza con `@` se toma como ancla de palabra).
- En 9:16 el componente usa toda la altura; no es una versión achicada del 16:9.
- Un solo acento de color por plano. Sin emojis.

**Cómo se reutiliza:**
1. Antes de crear nada: `kit.py library` (componentes aprobados) y `kit.py catalog` / `CATALOG.md`.
2. Si existe algo parecido, extenderlo con un parámetro. No copiar el motor dentro de la producción.
3. Si el tema necesita un objeto propio: `assets/components/<nombre>.js` del video, validar con `kit.py components <id>`, revisar su hoja PNG (máximo 2 rondas) y subirlo a la biblioteca con `kit.py promote`, con OK del usuario.
4. **Límites de uso:** un componente propio, máximo 6 usos y 15 % de los beats desde su segunda aparición. Cada foto o clip, máximo 2 usos. Nunca el mismo componente dos veces seguidas. Ningún icono más de 2 veces.

**Cifras medidas:**
- Catálogo: 265 componentes. Por diseño: rough 31, binary 28, pop 25, enmienda 24, imperio 23, carta 18, collage 16, dinero 16, titanes 13, grunge 11, pelicula 11, atlas 11, common 10, periodico 9, acuarela 7, cronica 7, memorias 5.
- Biblioteca aprobada: 18 componentes.
- Demo de NodeTech (`src/templates/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats`, diseño rough): 79 beats y 23 tipos de componente distintos. Usa `rough.introv2` 9 veces, `rough.photo` 7, `rough.choice` 6 y `common.clip` 5. Tiene 2 componentes propios (`escenas-datos.js`, `registro-chat.js`).
- Entre los 11 videos de NodeTech con configuración, 7 no tienen componentes propios y 4 tienen entre 2 y 3.

---

## 3. Diseños y categorías

| Categoría (`niches.json`) | Diseños | Notas |
|---|---|---|
| `node_tech` | `rough` (canal PROTOTIPO) | Un solo diseño. Voz Sadaltager |
| `node_history` | `binary` (canal UNO CERO), `acuarela`, `carta`, `collage`, `cronica`, `enmienda`, `grunge`, `pelicula`, `periodico`, `pop` | Voz Charon en `binary` y en los otros nueve |
| `node_politics` | `atlas`, `imperio` | Imperio tiene política propia (`style_policies.imperio`) |
| `node_economy` | `dinero`, `titanes` | Titanes tiene política propia (`style_policies.titanes`) |
| `node_atlas` | ninguno en `niches.json` | Atlas en Movimiento, Mapas y Atlas Cinemático tienen ruta propia (`produce/SKILL.md`) |

- `designs/index.json` lista **16 diseños**. `EXPLAINER.md §5.5` dice que solo tiene binary y rough: está desactualizado.
- **Duración** (`lengths.json`): 5 min mínimo, 10 normal (por defecto), 15 serio, 30 largo, 60 máximo.
- **Narrativas** (`narrative_id`): `narrative_amarillista_v1`, `narrative_amarillista_v2`, `narrative_documental_v1`, `narrative_titanes_v1`, `narrative_cinematica_v1`. Por defecto, amarillista.
- **Nivel de título** (`title_level`): alto, medio o básico.

---

## 4. Camino A: hacer un video con un diseño que ya existe

**Antes de empezar,** leer en este orden: `src/skills/CALIDAD.md` (manda), `explainer/produce/SKILL.md` y `explainer-kit/designs/<diseño>/QUICK.md`. Mirar los dos primeros beats de un storyboard de referencia del mismo diseño: `nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/assets/storyboard.json` (rough) o `nodehistory/muro-de-berlin/assets/storyboard.json` (binary).

**Qué se necesita en la entrada:** tema, diseño o categoría, minutos, narrativa, nivel de título, y las referencias o fuentes que el usuario quiera usar.

**Comandos.** Desde `nexa-brief-server`, con `K=src/templates/_tools/explainer-kit/tools/kit.py` y `M=src/templates/_tools/explainer-kit/tools/media.py`:

1. **Crear.** `.venv/bin/python $K new <diseño> <id> --minutes <N> --title "<título>"`. Crea la carpeta en `productions/<categoría>/<id>/` del perfil.
2. **Investigar y planear (`PLAN.md`).** Tesis, punto crítico, arco y gancho. Al menos 10 hechos con URL en §3 (el estado exige 8). Guardar `research.json` y `research.md`. Reglas de CALIDAD §1: fecha de hoy primero; cobertura de los últimos 12 meses; dos fuentes independientes por cifra, una primaria; si discrepan, la cifra no se usa; cada hallazgo con `strength` (1–5) y `recency`.
3. **Guion (`assets/script.json`).** Segmentos de 15–45 palabras. Números escritos en palabras. Oraciones de 6–18 palabras, tuteo neutro. Curva de intensidad: pico 1.0 entre el 60 % y el 72 % del video, caída de 0.2–0.4 después. Prohibido: citas inventadas, cifras sin fuente en PLAN §3, relleno, spoiler del clímax en el gancho. Palabras según `kit.py status <id>`; ritmo de voz de 115–130 ppm en binary y 120–138 en rough.
4. **Medios.** `$M search-concept "<sujeto>" --query "<inglés>"` busca en Pexels, Pixabay y Commons. Prioridad: material real con licencia libre (Wikimedia Commons), después stock de ambiente, después gráficos propios. Licencias aceptadas: PD, CC0, CC BY, CC BY-SA, Pexels, Pixabay, Unsplash. Rechazar NC, ND y uso justo. Cada medio se registra una vez en `resources/<tipo>/<id>/` con su ficha y se acredita en `CREDITS.md`. Una foto cada ~25 s como máximo. Revisión a tamaño completo: sin marcas ajenas, sin texto superpuesto, sujeto correcto.
5. **Voz y transcripción (lo hace el host).** Al completar guion, PLAN, medios, componentes y paquete preliminar, escribir `work/phase.json` con `{"phase":"script_ready"}` y terminar la corrida. El host genera voz y transcripción. Fuera del pipeline, a mano: `kit.py voice <id>` y `kit.py transcribe <id>`.
   - **Voz:** Gemini TTS, en cadena `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` → `gemini-3.1-flash-tts-preview`, con 7 claves que rotan solas. Estado en `explainer-kit/.state/gemini-quota.json` (no se abrió para esta guía). Estado de claves por API: `GET /api/v1/voice/keys`.
   - **Transcripción:** Whisper large-v3 en CPU, 1,5–3 min por minuto de audio, sin timeout corto.
6. **Storyboard (`assets/storyboard.json`).**
   - Anclas = palabras exactas de `lyrics.json`.
   - Primer beat en `t: 0`: `<familia>.introv1`, `<familia>.introv2` o `common.tabloid`.
   - Un plano cada 2,5–6 s (clímax 2–3 s, duelo 5–8 s).
   - Cifras de la guía: 2 a 8 `common.clip` en 13 min, nunca seguidos.
   - Como máximo 75 s sin medio real. En videos de 8 min o más, dos tramos de video de 12 s o más.
   - Imagen visible 5–10 s; video 8–16 s.
   - Terminar con `common.question` antes del cierre. Audio `song-with-outro.mp3`.
   - Cada beat con foto o clip lleva `shows`, `query` y `media_review`.
   - En videos de 8 min o más, al menos 4 componentes propios.
   - Un acento de color por plano.
7. **Validar.** `$K check <id>` debe dar 0 errores. Después `$K sheet <id> --orient both` y **mirar las dos hojas**.
8. **Publicación.** `publish.json` v2, copiando la forma del de la demo de NodeTech. Después `.venv/bin/python -m src.core.explainer.publishing check <id>` con 0 errores. Usar `publishing build <id>` solo si no hay `render/*.mp4`, porque el build reescribe la intro y borra los renders que tenían la intro vieja. En amarillista, la miniatura C (`common.tabloid`) es obligatoria, con una cifra del guion como bullet rojo (referencia «250 PUESTOS»).
9. **Cierre.** `$K manifest <id>` y `$K usage <id>`.
10. **Revisión.** En la app, `/plantillas?cat=<categoría>` sirve el `index.html` por HTTP. La revisión humana es en vivo.
11. **Render solo si se pide.** `$K render <id>`: cuadro a cuadro en CPU, unos 15–20 min por formato en binary y rough. `periodico` tarda 0,3–1,8 s por cuadro. Para mirar un tramo: `$K render <id> --seconds 20`.
12. **Publicar.** Fuera de este flujo. Requiere OK explícito del usuario.

**Referencias de tiempo.** Según `EXPLAINER.md §3`, el video Dartmouth (`productions/nodetech/nacimiento-ia-dartmouth`) salió en unos 50 min de agente, con `check` en 0 errores y 0 avisos, 54 beats, voz Charon a 124 ppm y WER ≈ 0,014. El `usage.json` de la demo de NodeTech registra 91 llamadas (13 fallidas) y 13.257 s sumados por llamada. Es suma de tiempos por llamada, no tiempo de reloj.

**Prompt para pedirle un video a cualquier IA** (`FLUJO.md §3`):

```text
Leé src/templates/_tools/explainer-kit/AGENTS.md y seguilo al pie de la letra.
Video: <HISTORIA | TECNOLOGÍA> — diseño <binary | rough> — video-id: <id-corto>
Quiero un video sobre <tema>, centrado en <el momento crítico>.
Hacé los pasos 1 a 9 sin pedirme confirmación (no renderices). Al final, el reporte de la sección 6.
```

**Ubicación.** El video vive en el perfil, no en `src/templates/`. No mover carpetas, no crear envoltorios ni parches, no editar `kit.py` ni el motor. Si una herramienta falla por configuración, parar, escribir `work/BLOQUEO.md` y reportar.

---

## 5. Camino B: plantilla o diseño nuevo a partir de una referencia

Hay tres rutas distintas. Elegir según lo que se quiera crear.

| Qué se quiere | Ruta | Guía |
|---|---|---|
| Plantilla nueva de **letras** o **promo** de NodeMotion | Estándar NodeMotion: motor en `src/templates/nodemotion/<cat>/<id>/`, prototipos en `productions/nodemotion/` | `AGENTS.md` raíz («Estándar vigente…») y `docs/nodemotion-template-authoring.md` |
| **Diseño nuevo de explainer** (un canal visual nuevo para cualquier tema) | Sección 5 de la guía del sandbox | `src/templates/sandbox/EXPLAINER.md §5` |
| **Plantilla nueva a partir de un video de referencia** (la que después da cientos de videos) | Prototipo, fases 0 a 6 | `src/templates/sandbox/PROTOTIPO.md` |

### B1. Diseño nuevo de explainer (`EXPLAINER.md §5`)

1. **Analizar la referencia.** Poner el video en `sandbox/<carpeta>/_referencias/`. Medir cortes (`ffmpeg` con `scene > 0.2`), colores (muestreo con PIL), tiempos de cada movimiento contando cuadros y tipografías (equivalente en Google Fonts). Las texturas se generan en código con ruido sembrado; nunca se recortan de la referencia, por licencias.
2. **Estructura** en `explainer-kit/designs/<id>/`:
   - `design.json`: copiar el del diseño más parecido y cambiar todo. Claves: `id`, `family`, `name`, `tagline`, `topics`, `channel`, `fontsCss`, `scripts` (orden de carga), `defaults` (`family`, `palette`, `fonts`, `captions`, `transition`, `outro`, `clip`, `minDur`, `overlay`), `voice`, `media`.
   - `DESIGN.md`: análisis de la referencia, identidad, movimientos replicados, qué quedó igual y qué difiere, límites del motor y una sección «Verificación».
   - `components/_<id>.js`: runtime de familia (`Kit.family`): fondo, post-proceso, cámara si hace falta.
   - `components/<líneas>.js`: un archivo por línea temática. Partir si pasa de unas 600 líneas.
   - `components/intros.js`: `<id>.introv1` (golpe) y `<id>.introv2` (pregunta y revelación), con el contrato de `designs/common/hook.js`.
   - `components/outro.js`: `<id>.outro`, sin recuadro, con orden fijo: gracias, canal, LIKE, flecha, SUSCRÍBETE con campana, apoyo y handle.
3. **Probar.** Aislado: `showcase/stage.html?d=<id>&c=<id>.<componente>&loop` (servir `src/templates/` por HTTP). Capturas: `.venv/bin/python src/templates/_tools/explainer-kit/tools/shoot.py hoja.png <id>.<comp> --orient both`. Criterios: tamaño ≥ 60 % del ancho en 9:16, texto legible, nada cortado, consola sin avisos `[kit]`.
4. **Registrar (con OK del usuario).** Son recursos compartidos:
   - `explainer-kit/showcase/designs.json` → `designs`.
   - `explainer-kit/designs/index.json`.
   - `niches.json` → `categories.<categoría>.designs`. Un diseño pertenece a una sola categoría.
   - `.venv/bin/python $K catalog` regenera `CATALOG.md` y `catalog.json`. Sin esto, `check` da «componente desconocido».
5. **Demo.** `kit.py new <id> <id>-demo --folder sandbox/<carpeta>`, con un guion **nuevo**, no copiando el del Muro. La app previsualiza el diseño con ese video. Luego `check` (0 errores), `sheet --orient both` y `render --seconds 20`. En `manifest.json`: `"demo": true` y `"category": "<node_…>"`. Después `promote` y `poster`.

Los nueve diseños de octubre (`acuarela`, `carta`, `collage`, `cronica`, `enmienda`, `grunge`, `pelicula`, `periodico`, `pop`) siguieron este procedimiento. Todos usan el mismo guion del Muro de Berlín con `demo: true`. Sirven para ver cada diseño, no para copiar su storyboard.

### B2. Plantilla nueva a partir de una referencia (`PROTOTIPO.md`)

Es la ruta que describe el usuario: un prototipo del que salen cientos de videos. Pasa por el sandbox, no por producción.

**Entrada.** Un brief en `$PERFIL/sandbox/referencias/<categoría>/<idea>/BRIEF.md` (plantilla en `_tools/sandbox/BRIEF.template.md`), con `NOTAS.md`, el archivo de referencia, la categoría y las plantillas parecidas que ya existen.

**Fases** (siempre las mismas):

| # | Fase | Comando o entregable | Puerta humana |
|---|---|---|---|
| 0 | Arranque | `_tools/sandbox/new_prototype.py <cat> <id> --ref <cat>/<idea> --engine <motor> [--based-on <id>] [--new-design]` | — |
| 1 | Análisis | `analyze_ref.py <ref> --out sandbox/<cat>/<id>/work/ref` (produce `contact.jpg` y `ANALISIS.md`) | Mirar `contact.jpg` y `ANALISIS.md` |
| 2 | Plan | `PLAN.md`: motor, componentes que reutiliza, componentes nuevos, escenas, audio y JSON existentes que sirven | Si el motor es nuevo, justificarlo |
| 3 | Componentes | Componentes nuevos en el motor, con entrada en su `components.json` (`used_by`) | Demo de cada uno en el navegador |
| 4 | Ensamblado | `index.html` y `assets/` (escenas JSON, medios, voz, sincronía) | — |
| 5 | Comparación | Comparar con la referencia (`compare.jpg`). `compare.py` todavía usa rutas históricas: no usarlo sin confirmar | Pedir ajustes (vuelve a 3 o 4) |
| 6 | Cierre | Checklist (abajo) | Aparece en el sandbox |

**Reglas de la ruta:**
- Partir siempre de la plantilla más parecida (`--based-on`). Diseño desde cero (`--new-design`) solo si ningún motor sirve, con el motivo registrado.
- Un componente recibe todo por parámetros, vive en la carpeta del motor (no en la plantilla) y funciona con el reloj del motor. Debe verse igual en vivo, con `?controls=1` y en la grabación.
- Presupuesto: una plantilla que sigue a otra cuesta ¼–½ de la base de su motor (`_tools/sandbox/info.py show <cat>/<id>`).
- Prohibido: tocar plantillas de producción, reiniciar la API o la web, borrar referencias, copiar un motor entero dentro de la plantilla.

**Checklist de cierre** (`PROTOTIPO.md §7`):
- `index.html` carga sin errores de consola, con y sin `?controls=1`.
- `info.json` completo: `title`, `summary`, `engine`, `based_on`, `is_new_design`, `libraries`, `inputs`, `notes`, `status: "lista para revisar"`.
- Contrato `PREPARAR-PRODUCCION.md` cumplido.
- `work/results/entrega-produccion.md` con inventario y pruebas. Lo no comprobado queda como pendiente, sin darlo por hecho.
- Tokens registrados con `info.py add-usage`.
- Componentes nuevos registrados en `components.json` con `used_by`.
- `INFORME.md` según `PLANTILLA-INFORME.md`.

**Del sandbox a producción** (`PREPARAR-PRODUCCION.md` y `sandbox/AGENTS.md`). Tres pasos en la app, en este orden:
1. **Preparar para producción** → **Verificar archivos y rutas**: revisión técnica determinista, sin IA.
2. **Pasar a producción**: traslado por servicio o API, sin IA. Una demo principal de diseño nuevo va a `src/templates/<categoría>/<id>/`, con nombre estable sin fecha. Un episodio va a `productions/<categoría>/<id>/` del perfil.
3. **Completar preparación con IA**: títulos, descripciones y miniaturas A/B/C.

No generar `publish.json`, voz ni miniaturas solo para habilitar el traslado. No registrar a mano en `designs.json`, `templates.json` ni en catálogos compartidos.

### Cuando llegue el video de referencia (checklist para la próxima vez)

1. Confirmar la ruta: ¿es explainer (B2, con motor `rough` o `binary`, o un motor nuevo) o NodeMotion (su estándar propio)? Si el tema es de NodeTech, casi seguro es explainer.
2. Crear `sandbox/referencias/<categoría>/<idea>/` con el video, `BRIEF.md` y `NOTAS.md`: qué replicar, duración, qué **no** copiar (textos, marcas, música ajena) y las reglas de calidad que pide el usuario.
3. Correr `new_prototype.py` y `analyze_ref.py`. Revisar `contact.jpg` y `ANALISIS.md`.
4. Mapear cada plano de la referencia a componentes existentes (`kit.py library`, `catalog.json`). Anotar lo que falta.
5. Hacer el plan, los componentes nuevos (con demo y hoja), el ensamblado y la comparación.
6. Entregar en el sandbox. El usuario revisa en `/plantillas?cat=sandbox`. Pasar a producción solo con su OK.

---

## 6. Reglas de calidad (resumen operativo)

De `src/skills/CALIDAD.md`, que manda sobre cualquier skill:

1. **Investigación.** Fecha de hoy primero. Últimos 12 meses. Dos fuentes independientes por cifra, una primaria. Guardar URL, fecha del dato y fecha de consulta. Si las fuentes discrepan, la cifra no se usa. Formulación exacta («primer club europeo con dos tripletes», no «el mejor»).
2. **Guion.** Gancho en los primeros 3 segundos. Cada bloque aporta algo nuevo. Prohibido el relleno: cada línea necesita nombre propio, cifra, lugar, fecha, hecho concreto o una palabra con identidad del tema. Cifras con contexto y fecha. Español natural, sin calcos del inglés, sin emojis, con acentos.
3. **Medios.** Material real con licencia libre antes que stock. Relevancia antes que cantidad. Logos ajenos fuera. En licencias CC BY-SA, identificar la licencia compatible para la adaptación audiovisual; si no está resuelto, no declarar listo.
4. **Voz y música.** Voz del diseño, con pronunciación correcta de nombres propios. Música con licencia comercial guardada. Fundido de 2–3 s al final.
5. **Diseño.** Texto legible en 16:9 y 9:16, sin cortes ni solapes. Miniaturas que se entienden a 320 px, de 1 a 5 palabras y máximo dos filas. El estilo del diseño manda.
6. **Publicación.** Textos con las estrategias activas de la categoría. Nada inventado. Créditos completos. Sin emojis.
7. **Puerta final.** Antes de decir «listo», mirar las hojas de ambos formatos y las miniaturas, y responder por escrito: ¿hay línea genérica?, ¿cifra sin fuentes o desactualizada?, ¿medio que no corresponde?, ¿texto cortado?, ¿miniatura ilegible?, ¿faltan créditos? Si hay un sí, se corrige antes de entregar.

**Política técnica vigente** (`production-policy.json`, `catalog.json → quality`):
- `quality_policy_version: 5` es la versión actual. Apoyos ligados a la frase, imagen 5–10 s, video 8–16 s, cada archivo máximo dos usos, y cada tercio del video con una miniatura o un video completo.
- Narración: apuntar a 130 palabras por minuto. `check` avisa por encima de 138.
- Hueco máximo sin medio real: 75 s.
- Imperio y Titanes tienen políticas propias que prevalecen sobre las generales.

**Riesgo de canal** (`EXPLAINER.md §3`, que remite a `docs/investigaciones/estrategia-cro-titulos-descripciones-2026-09.md §0`). YouTube desmonetiza «contenido no auténtico» en masa, con plantilla y poca variación, a nivel de canal. Por eso el equipo fija:
- Nunca publicar dos videos con el mismo guion. Los nueve `*-demo` de NodeHistory usan el mismo guion.
- Variar ganchos, títulos y diseños.
- Cada video aporta investigación propia.

---

## 7. Estado medido el 3/12/2026

### 7.1 Producción de explainers (perfil `profesional`)

| Categoría | Carpetas | Con `manifest.json` | Estado en el manifest | Configuraciones con política v5 |
|---|---|---|---|---|
| nodetech | 17 | 11 | listo 8, renderizado 3 | 4 de 11 |
| nodehistory | 29 | 26 | listo 26 | 13 de 26 |
| nodepolitics | 7 | 5 | listo 5 | 4 de 5 |
| nodeeconomy | 5 | 3 | listo 2, en preparación 1 | 3 de 3 |
| nodeatlas | 15 | 13 | listo 12, renderizado 1 | 2 de 13 |
| nodeactualidad (formato cara a cara) | 25 | 22 | listo 15, en progreso 6, lista para revisar 1 | No aplica |

- En total hay **58 videos del kit** con manifest, más 22 de nodeactualidad con otro formato. «Cientos» es el objetivo, no el historial.
- **32 de 58** configuraciones del kit no tienen la versión 5 de calidad.
- Las carpetas de producción no contienen MP4. Algunos renders existen en la carpeta de renders del perfil; por ejemplo, 4 archivos de `nodetech/clonan-tu-voz-con-3-segundos-de-audio-las-llamad`.
- Hay 9 demos `*-demo` de diseños nuevos en NodeHistory, todos con el mismo guion.

### 7.2 Costo y uso (ejemplo: demo de NodeTech)
- `usage.json`: 91 llamadas, 13 fallidas (todas del kit). 13.257 s sumados por llamada.
- Gemini TTS: 15 llamadas. DeepSeek: 2. Whisper: 3.
- Codex y Claude corren con suscripción (CLI local), sin costo por token. Los costos de lista son estimaciones, no facturas.

### 7.3 Servidor
- **Cola de lotes caída.** El servicio `nexa-content-worker` (systemd de usuario) está en `auto-restart` con 26.083 reinicios. Causa en el log: `PermissionError` al leer `profiles/profesional/data/json/videos.json`.
- **Causa probable (no verificada del todo):** la carpeta `profiles/profesional/data` es propiedad del uid 10001, con modo `700`. Ese uid no tiene usuario en el host. La API corre en Docker (`nexa-brief-api-1`, healthy), así que probablemente el contenedor creó esa carpeta.
- Corregir esto cambia permisos de datos de producción. Requiere decisión del dueño del servidor (sudo en su terminal). No se tocó.
- Contenedores activos: `nexa-brief-api-1` (healthy), `nexa-brief-api-dev`, `nexa-brief-web-1` (healthy), `cloudflared` y `nexabrief-render-mcp`.
- Repo: rama `refactor/mcp-design-skills-flow`, HEAD `c59954d6`, 81 cambios sin commit. La foto del 19/11 (`docs/investigaciones/contexto-proyecto-2026-11-19.md`) habla de otra rama y otro HEAD: está desactualizada.

---

## 8. Brechas para «miles de videos con la misma calidad»

Lo que sí existe: datos separados del motor, diseños con defaults heredados, componentes con contrato, validadores, políticas versionadas, cola de lotes y flujo de preparación para producción. Lo que falta o frena:

1. **Cuello de botella humano.** Cada video pasa por revisión de hoja, de voz y de miniatura. No hay automatización de la revisión visual. Es el paso que más limita el volumen.
2. **Calidad no homogénea.** 32 de 58 configuraciones no tienen la versión 5 (nodehistory 13 de 26, nodeatlas 11 de 13, nodetech 7 de 11). Propuesta: re-validar con `kit.py check` y declarar cuáles cumplen v5 antes de comparar calidad.
3. **Guías que se contradicen.**
   - `EXPLAINER.md §4` dice que los clips de video están pendientes. `produce/SKILL.md` y la demo ya usan `common.clip` con MP4.
   - `EXPLAINER.md §5.5` dice que `designs/index.json` tiene solo binary y rough. Hoy tiene 16.
   - `EXPLAINER.md` pide `<familia>.title` como primer beat. El validador acepta también introv1, introv2 y tabloid.
   - La foto del 19/11 tiene otra rama y otro HEAD.
   - Propuesta: fechar las guías y marcar lo obsoleto.
4. **Riesgo de canal.** Un diseño fijo con guiones intercambiables cae en lo que YouTube desmonetiza. Hay que decidir cuánta variación exige el canal: diseños distintos, ganchos distintos, narrativas distintas e investigación propia. Es una decisión de producto, no técnica.
5. **Servidor.** La cola está caída. La guía de producción menciona que los agentes esperan memoria y que el límite de productores va de 1 a 5. La memoria del proyecto registra una preferencia del usuario: renderizar y revisar en la máquina local cuando el servidor esté saturado.
6. **Agentes.** La guía de producción asume agentes (Codex o Claude). El `CLAUDE.md` del proyecto indica trabajar directamente, sin delegar en otros agentes. Hay que decidir cuál aplica a la producción en serie.

---

## 9. Decisiones que necesitan al usuario

1. Quién corrige los permisos de `profiles/profesional/data` (uid 10001) para reactivar el worker.
2. Cuánta variación exige el canal para no caer en contenido repetido.
3. Si los videos anteriores se re-validan con la política v5 o se dejan como están.
4. Ruta del video de referencia: explainer (B2) o NodeMotion. Si es explainer, qué diseño o motor nuevo.
5. Si la producción en serie se hace con agentes o de forma directa.

---

## 10. Reglas no negociables (de AGENTS, CALIDAD y PREPARAR)

- Sin `git commit`, `push`, render, grabación ni publicación sin autorización explícita. «Solo preparación» significa sin render.
- No leer `.env`, `accounts.json`, `client_secret*.json`, `users.json` ni tokens. Las claves no se imprimen, copian ni pegan.
- Solo escribir dentro de la carpeta del video. No editar `index.html`, `engine/`, `designs/` ni `kit.py` desde una producción.
- No mover, copiar ni renombrar carpetas de videos. No crear envoltorios ni parches.
- Antes de mover o borrar: copia verificada y OK del usuario.
- Si una herramienta falla por configuración, parar, escribir `work/BLOQUEO.md` y reportar. No improvisar rutas.
- Los informes se escriben como `.md`, no como Artifacts.
- Sin nombres del usuario ni etiquetas de autor en documentos, briefs o plantillas.

---

## 11. Errores ya vistos (y su arreglo)

| Síntoma | Causa | Arreglo |
|---|---|---|
| Storyboard desincronizado | Whisper cortado con `timeout 180` | Nunca timeout corto. Si tarda, correr en segundo plano y esperar |
| Frase repetida o «sus sus» en el control | Alucinación de Whisper (palabras de duración ~0) | `transcribe.py --clean assets/lyrics.json assets/script.json` |
| Primera frase dicha dos veces | Arranque en falso del TTS | `tools/splice.py` y re-masterizar |
| Desvío leve del TTS | Pronunciación | Si no falta contenido, aceptar; no regenerar (cuota) |
| Sin cuota o 503 | Modelo agotado; pedidos largos | El kit rota 7 claves × 3 modelos. Sin cuota: `kit.py preview` y «voz pendiente» en el reporte |
| Voz muy rápida (138–143 ppm) | Primera tanda | Rangos: binary 115–130, rough 120–138. Regenerar si un video importante se pasa |
| `check`: ancla no encontrada | Número escrito en palabras en el ancla | Usar la cifra como está en `lyrics.json` («1989», «1202») |
| Beat que muestra la frase equivocada | Ancla ambigua | 3–4 palabras únicas en lo que sigue |
| Anclas rotas en cadena | Overlay fuera de orden | Todos los beats en orden de tiempo, incluidos los overlays |
| Icono con otro significado | `waves` = ondas de radio, no agua | Leer el `summary` y la lista de iconos de `CATALOG.md` |
| Lima en todos los planos; más de 7 textos gigantes | Criterio editorial | Un acento por plano; 4–6 `common.lyric` y 2 o menos `common.punch` |
| Misma fórmula de gancho en dos videos | Sin registro de ganchos | Revisar `publish.json` de la carpeta antes de elegir gancho y título |
| Título que contradice el PLAN | Brief escrito antes de investigar | Releer `publish.json` contra PLAN §3 al final |
| Handle del cierre roto | String que empieza con `@` | Escribir `youtube.com/@canal` |
| Producción «failed» de golpe | `uvicorn --reload` al editar un `.py` | No tocar `.py` del backend mientras corre algo |
| Render colgado o fuentes raras | Fuente de canvas no precargada | Declarar la fuente en `fonts.load` del `design.json` |
| Cierre con recuadro | Preferencia del usuario | El cierre va sin caja |

---

## 12. Dónde leer más (solo si hace falta)

- Flujo en una página: `explainer-kit/FLUJO.md`.
- Manual del kit: `explainer-kit/AGENTS.md` (20 KB; leer por secciones).
- Lista de componentes: `explainer-kit/CATALOG.md` (generado, 508 KB; buscar con `rg`).
- Guías: `explainer-kit/guides/` (`storytelling.md`, `storyboard.md`, `media.md`, `voice.md`, `components.md`, `qa.md`, `manifest.md`, `publish-package.md`, `orquestacion.md`).
- Sandbox: `src/templates/sandbox/PROTOTIPO.md`, `EXPLAINER.md`, `PREPARAR-PRODUCCION.md`, `AGENTS.md`.
- NodeMotion: `docs/nodemotion-template-authoring.md`.
- Publicación: `src/skills/explainer/README.md`.
- Lotes: `src/skills/explainer/batch/SKILL.md`. Comandos: `.venv/bin/python -m src.core.explainer.batch_cli configure|submit|status|resume|validate|delete`.
- Videos de referencia (existen en el perfil): `productions/nodehistory/turing-enigma`, `productions/nodehistory/muro-de-berlin`, `productions/nodehistory/codex-titanic`, `productions/nodetech/apolo-1202`, `productions/nodetech/vago-pero-emocionante`, `productions/nodetech/codex-ariane-501`, `productions/nodetech/nacimiento-ia-dartmouth`.
- Demo principal de NodeTech (en el repo): `src/templates/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/`.
