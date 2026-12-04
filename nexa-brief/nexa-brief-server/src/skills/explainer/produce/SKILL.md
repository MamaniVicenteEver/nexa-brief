Antes: [CALIDAD.md](../../CALIDAD.md) (manda) y, si orquestas, [ORQUESTACION.md](../../ORQUESTACION.md).
Al delegar: [PLANTILLA-BRIEF.md](../../PLANTILLA-BRIEF.md). Al entregar: [PLANTILLA-INFORME.md](../../PLANTILLA-INFORME.md) como `INFORME.md`.

## Específico de esta skill

# SKILL · Producir un video con un diseño que YA existe (vía rápida)

> **Punto de entrada único** para cualquier agente (Claude Code, Codex, otro) al que le piden un video
> de NodeTech, NodeHistory, NodeEconomy… con un diseño del kit (`rough`, `binary`, `acuarela`, …).
> Rutas relativas a `nexa-brief-server/`. Todo lo de abajo ya existe: el trabajo es **armar datos**
> (guion, `.json`, textos y componentes propios del tema), sin estudiar el motor ni rehacer los componentes existentes del diseño.

## 0. ¿Es este el camino?

### Diseños nativos con estilos

Si el diseño es `mapas-satelitales` o `atlas-en-movimiento`, usa esta ruta antes de los pasos del kit:
consulta `GET /api/v1/showcase/designs/<id>/styles`, elige `estilo` y consulta `/production-guide?estilo=<id>`.
Mapas ofrece `documentary` y `dynamic`; Atlas conserva sus cuatro estilos. Envía `estilo` con el pedido
de producción o lote. El host crea el episodio en el perfil activo y un contexto privado breve:
`work/agent-context/QUICK.md`, `index.json` y `entries/<id>.json`. Lee solo las piezas elegidas con sus
fuentes, posiciones y tamaños. Trabaja con escena JSON; no uses los comandos ni beats del kit de abajo.
Atlas reutiliza su generador universal y Mapas su motor compartido. El host hace voz/transcripción y
conserva los pasos terminados al retomar. Revisión visual en ambos formatos antes de grabar.
Contrato y ejemplos: `docs/estilos-produccion.md`. Para varios videos usa `../batch/SKILL.md`.

En Atlas en Movimiento es obligatorio un único motor principal. El orquestador configura componentes con
JSON; queda prohibido crear o copiar `engine/`, `components/`, un renderizador o `build_scene.py` dentro
de una producción. Si falta un componente, se implementa en el motor compartido del diseño y se registra
en Showcase; no se resuelve con código privado del episodio. El host valida la entrada y la ausencia de
motores locales al terminar el agente y antes de aceptar la escena. Los episodios existentes se migran
con comparación visual en 9:16 y 16:9 y preservando sus datos.

| pedido | dónde | costo |
|---|---|---|
| Video con un diseño existente | **acá** → carpeta de producción `"$NEXA_PROFILE_DIR/productions/<categoría>/<id>/"` | bajo |
| Plantilla/diseño NUEVO, réplica de un video de referencia, componente de diseño nuevo | `src/templates/sandbox/` (`sandbox/AGENTS.md`) | alto (estudio) |

**Nunca** producir un video con diseño existente dentro de `sandbox/`.

## 1. Lecturas específicas después del tronco común

1. Este archivo.
2. `src/templates/_tools/explainer-kit/designs/<diseño>/QUICK.md` — introducción y solo componentes y reglas elegidos, con sus ejemplos. **No leas `CATALOG.md`, `engine/`, `designs/*/components/*.js`.**
3. Un storyboard de ejemplo del MISMO diseño: `src/templates/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/assets/storyboard.json`
   (rough) o `src/templates/nodehistory/muro-de-berlin/assets/storyboard.json` (binary). Mirá los dos primeros beats, no todo el archivo; consultá otros solo si hace falta un patrón específico.
4. La estrategia de la categoría: `src/skills/explainer/categories/<categoría>.json` (título, tono, hashtags).
5. Solo si el paso lo pide: la sección puntual de la guía (`guides/storytelling.md §4–7` para el guion,
   `guides/media.md §6` para clips). Nunca guías enteras.

### Si el diseño es imperio

Leer `src/templates/_tools/explainer-kit/guides/imperio-production.md` antes de PLAN/medios.
La política central `production-policy.json → style_policies.imperio` prevalece sobre los
rangos generales de esta guía: **video visible 8–16 s, foto visible 6–12 s**. Mapas y rótulos
no son clips/fotos. Planificar también el sonido: biblioteca local primero; si falta un
recurso, importación SFXMint → agente de ficha → aprobación → cues → mezcla. Voz limpia en
`audio.narrationSrc`, mezcla seleccionada en `audio.src` y trazabilidad en `soundDesign`;
jamás mezclar sobre una mezcla anterior. Efectos ×1,155 respecto a la base, voz intacta.
`kit.py check` verifica los intervalos realmente asignados, incluidas plates anidadas.
Cada ambiente debe cubrir exactamente la entrada y salida de su imagen/video de apoyo.
Guardar `soundDesign.supportWindows` con `asset_id`, `start` y `duration`, además del
`planUrl` real; el checker rechaza cobertura parcial, huecos o sonidos fuera del apoyo.
Si el archivo es corto, reutilizar fragmentos con uniones suaves o elegir otro más largo;
no alterar la voz ni rellenar la duración con silencio.
No renderizar. Esta excepción de diseño no cambia el resto de las familias.

### Si el diseño es titanes

Leer `src/designs/nodeeconomy/titanes/guides/production.md` antes de
producir. Para elegir personajes y objetos, ejecutar
`.venv/bin/python src/templates/_tools/explainer-kit/tools/capas.py list --json`
y usar solo los IDs y opciones que devuelve; revisar también sus licencias.
El host conserva la responsabilidad de voz y transcripción en el pipeline.
La política `style_policies.titanes` prevalece sobre los apoyos generales:
fotografías documentales en `src` de `titanes.foto` o `titanes.introv1/introv2`,
visibles 4–10 s, máximo dos usos por archivo y `shows`, `query` y `media_review`
obligatorios; `figura` y `common.capas` son gráficos, no medios documentales.
No poner fotos documentales en `figura`: el check no las reconoce ni exige revisión.
Cada tercio necesita foto/video real, capas, o cifra/bolsa/plantilla con figura;
clips largos opcionales y mínimo un componente propio cuando aplica el umbral
general de duración. El check bloquea más del 12 % de planos principales de solo
texto o más de dos seguidos: titular sin variante documental (`documento` o `cita`),
duelo sin métricas e introv1 sin figura ni foto. Ver detalles en la guía de producción de Titanes.

### Estrategia narrativa

`assets/config.json → narrative_id` (por defecto `narrative_amarillista_v1`). Si existe y no es
`narrative_documental_v1`, sus actos (`src/skills/explainer/strategies/narrative/<id>.json`) reemplazan
`storytelling.md §3`; el prompt trae el resumen y `storytelling.md` («Narrativa elegida en el video») las reglas
del guion. Sin duraciones fijas: las decides tú. `kit.py check` valida la forma.
En amarillista, `publish.json` v2 elige por defecto la miniatura C (`common.tabloid`); completa `thumbnail.tabloid` según la estrategia y ejecuta `publishing build` y `publishing check`.
La miniatura C es obligatoria: el bullet rojo con borde amarillo lleva un dato dicho en el guion (referencia «250 PUESTOS»), el 20 % de alerta sobre la identidad del diseño. `publishing check` bloquea si falta.

## 2. Pasos (comandos exactos)

```bash
K=src/templates/_tools/explainer-kit/tools/kit.py; M=src/templates/_tools/explainer-kit/tools/media.py
.venv/bin/python $K new <diseño> <id> --minutes <N> --title "<título>"   # crea en producción (carpeta de la categoría)
```
1. **PLAN.md**: tema, ángulo, 1 punto crítico y mapa visual. Guarda `research.json` y `research.md` con todas las cifras, dos fuentes independientes (una primaria), fechas, fuerza y descartes según CALIDAD §1.
2. **Guion** `assets/script.json` (formato del ejemplo): palabras según `kit.py status <id>`; números en palabras.
3. **Medios**: `media.py search-concept` / `get` (fotos .jpg; clips .mp4; busca video en Pexels, Pixabay y Commons). Solo si el pedido autoriza expresamente un logo como gráfico independiente, buscá el archivo y verificá sus derechos; de otro modo usa el nombre o una fotografía real pertinente.
   Antes de buscar, anotá para cada foto/clip en PLAN §8 la frase, el sujeto concreto que debe verse (`shows`) y la consulta (`query`); copialos al beat después de tener la transcripción. Usá `media.py search-concept "<sujeto>" --query "<inglés 1>" --query "<inglés 2>"` para consultar video en Pexels, Pixabay y Commons; si no hay clip pertinente, elegí una foto pertinente con movimiento lento. Reusá solo cuando el medio ayuda a visualizar la frase.
4. **Voz y transcripción**: en producciones del pipeline el agente NUNCA corre `voice`, `transcribe`, `outro` ni `preview`. Al completar guion, PLAN, medios, componentes y paquete preliminar escribe `work/phase.json` con `{"phase":"script_ready"}` y termina la corrida. El host valida el guion y genera voz y transcripción con cierre. En la continuación, usa el audio y lyrics existentes. Si cambias el guion, escribe de nuevo ese marcador y termina inmediatamente para que el host regenere ambos.
   Fuera del pipeline, el uso manual conserva `kit.py voice <id>` y `kit.py transcribe <id>` tanto en primer plano como con `--background` / `--wait --timeout 20`.
5. **Storyboard** `assets/storyboard.json`: anclas = palabras EXACTAS de `assets/lyrics.json`; un plano cada
   2,5–6 s; 1.º beat `<familia>.introv1|introv2` o la miniatura elegida `common.tabloid` en `t: 0`; 2–8 `common.clip` en 13 min, nunca seguidos.
   Para muchos planos, organizá las anclas con el mapa visual y respetá los comandos autorizados en el prompt.
   Repartí los apoyos por todo el video, sin orden fijo y ligados a la frase narrada: primero el estilo miniatura `rough.introv2`/`binary.introv2` con texto grande y foto/video; segundo `common.clip` con `layout: full`, `caption` grande y `textColor: ink|accent|mix`, `accentWords`, `textSide`, `textIn`, `sub` y `logo` por JSON; tercero la foto en cuadro. Cada tercio debe tener al menos una miniatura o video completo. Imagen visible 5–10 s; video 8–16 s; cada archivo máximo dos usos. Conservá el máximo de 75 s sin medio real y, en ≥ 8 min, dos tramos de video de ≥ 12 s. Si el archivo es corto, usá `loop` o `rate < 1`. Cerrá con `common.question` hasta el inicio del outro; el audio configurado debe ser `song-with-outro.mp3`.
   Si el pedido autorizó expresamente el logo como gráfico, aparece 1–2 veces por marca, siempre ACOMPAÑANDO una foto/video, nunca solo ni en tarjeta. Poné `logo` y `logoName` en el beat visual (`rough.photo`, `binary.frame`, `common.clip`, `rough.introv2`, `binary.introv2` o `common.tabloid`); `logoPos`/`logoSize` son opcionales. `common.logo` está obsoleto. Preferí SVG; PNG solo transparente. Nunca inventes un logo.
6. **Validar**: `kit.py check <id>` → 0 errores · `kit.py sheet <id> --orient both` en primer plano → mirar las dos hojas.
   En cada beat con foto/clip completá `shows`, `query` y `media_review` después de mirar la hoja: confirmá por escrito qué muestra según la narración. Si hay foto y video en un beat, escribí una revisión por ruta (`guides/media.md §6`). `manifest.media_review` guarda una línea por medio y `manifest.quality.media_relevance` resume el control. El check avisa si un recurso coincide con otra producción y bloquea el exceso configurable de clips genéricos.
7. **Cierre**: `kit.py manifest <id>` · `kit.py usage <id>`.
8. **Publicación v2** `publish.json` (copiar la forma de `nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/publish.json`) →
   `.venv/bin/python -m src.core.explainer.publishing check <id>` en 0 errores (no `build` si hay `render/*.mp4`).

**No renderizar.** La revisión humana es en vivo: el `index.html` de la producción del perfil servido por
HTTP (la app lo muestra en `/plantillas?cat=<categoría>`). `kit.py render` solo si el humano lo pide.

## 3. Componentes propios del tema

- Antes de crear uno, corré `kit.py library`: muestra nombre, dibujo, parámetros, hoja PNG y video origen de los componentes aprobados en otras producciones. Si uno sirve en la misma familia, copiá su JS a `assets/components/`, validalo con `kit.py components <id>` y usalo en el storyboard. Si necesita otra familia, proponé promoverlo a `designs/common/` con registro en los diseños. Creá uno nuevo solo si la biblioteca no cubre el concepto; sus parámetros van por JSON, sin emojis y con hoja PNG revisada.
- Para videos de 8 min o más, al menos 4 componentes propios del tema: objetos o mecanismos que vuelven en 2 o más planos o en el clímax. Revisalos en su hoja PNG y usalos en el storyboard.
- `rough.icon` es relleno, no protagonista: el check bloquea el exceso y las rachas; en la narrativa amarillista también bloquea los iconos en golpe/miedo. Alterná fotos, clips y componentes propios.
- Un componente propio conserva el límite de 6 usos y 15 % de los beats (desde la segunda aparición). Con política v5, cada foto o clip tiene un máximo de 2 usos; los videos anteriores conservan sus límites.
- `common.lyric` y `common.punch`: terminá la ventana en fin de oración o usá `params.text` de hasta 7 palabras.
- Reutilizá componentes documentados del catálogo. Crear o extender código de componentes es una tarea específica de diseño, no una lectura obligatoria para producir un video; si no se puede cumplir la política con componentes existentes, informá el bloqueo.
- Nombre `<familia>.<camelCase>`, archivo en `assets/components/`, registrado en `components` del `config.json`.
- `kit.py components <id>` registra automáticamente los componentes válidos en la biblioteca; en Imperio genera sus fotogramas aislados para el showcase. Declarar `example` y parámetros JSON representativos; los medios propios usan rutas `assets/...`. No editar el showcase para registrarlos. → mirar `work/components/<nombre>.png`. Máximo 2 rondas por componente; si no aprueba, descartalo y usá el catálogo, aunque no se alcance el mínimo.
- Se puede delegar el borrador a DeepSeek (`kit.py delegate <id> component_draft --prompt-file work/pedido-<n>.md`).
- Para una primera versión de texto o diálogo, considera Terra si ayuda: `text_draft` o `dialogue_draft`
  vía `kit.py delegate`. El resultado es Markdown para revisar; el productor decide qué conservar.

## 4. Presupuesto (obligatorio)

- Modelo y esfuerzo por rol: `src/skills/models/roles.json`; la política editorial del tronco prevalece. El host se ocupa de voz y Whisper en el pipeline.
- No releer archivos sin necesidad; revisar candidatos de medios a tamaño completo, hojas y miniaturas.
- No pares por un componente, una foto o un check: reemplazá el elemento y continuá con el catálogo. Guardá el trabajo y reportá los errores pendientes. Si no se puede corregir un requisito, informa el bloqueo demostrado sin declarar listo. Una consulta manual `--wait` con salida 2 indica que sigue en curso.
- El host limita las corridas y tokens según `production-policy.json`; con storyboard vacío puede pedir una sola corrida de rescate y, ante errores finales, una reparación corta dentro del presupuesto.

## 5. Reglas

**Ubicación y herramientas (sin excepciones):** el video vive en la carpeta que crea `kit.py new`, en el perfil del servidor (`productions/<categoría>/<video-id>/`), no en `src/templates/`. No muevas carpetas, no crees envoltorios ni parches, no toques el código del kit o de la app, y no uses variables de entorno ni `~/.cache` para cambiar rutas. Si una herramienta no encuentra el video o falla, parás, escribís `work/BLOQUEO.md` y reportás.

Sin `git commit/push`; no publicar ni grabar salvo pedido explícito; no leer `.env`, `accounts.json`,
`client_secret*.json`, `users.json` ni tokens; no editar `engine/` ni `designs/` (eso es trabajo de sandbox).
Informe obligatorio según `PLANTILLA-INFORME.md`, incluyendo títulos A/B/C, clips y avisos de `check`.

Nivel vigente de ambientes del diseño Imperio: ×1,155 de la base inicial (el +10 % anterior y un +5 % adicional, no 5 dB). Aplicarlo una sola vez al plan base. Voz y ventanas de apoyo sin cambios.
