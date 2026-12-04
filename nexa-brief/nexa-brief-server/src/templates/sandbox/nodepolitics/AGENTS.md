Para crear cualquier contenido empieza por el [índice](../../../skills/README.md),
[CALIDAD.md](../../../skills/CALIDAD.md) (estándar obligatorio) y
[ORQUESTACION.md](../../../skills/ORQUESTACION.md) (roles, delegación, terminado e informe).

# AGENTS.md · NodePolitics (política) — casa de pruebas

> **Antes que esto, leé `../EXPLAINER.md`** (motor, pipeline, errores ya vistos, diseños nuevos,
> checklist) y `../../_tools/explainer-kit/AGENTS.md` (el pipeline de 10 pasos completo).
> Acá está solo lo propio de política. Categoría `node_politics` · carpeta `nodepolitics` ·
> estrategia en `nexa-brief-server/niches.json → categories.node_politics.strategy` (la fuente manda si cambia).
> Estado 2026-10-10: `status: "empty"`, **ningún video todavía** (ni en producción ni acá) y ningún diseño propio.

## 1. Estrategia (de `niches.json`)

- **Público**: adultos hispanohablantes que quieren entender cómo se tomaron decisiones políticas que siguen pesando hoy.
- **Ángulo**: cómo se tomó **una decisión política concreta** y qué consecuencias tuvo, contado con hechos verificables.
- **Tono**: **neutral y firme: explica, no toma partido**.
- **Fórmulas de título**: `La decisión que dividió a {país}` · `Cómo {X} llegó al poder (y lo que vino después)` ·
  `Por qué {ley/hecho} sigue importando hoy` · `El voto que cambió {Y}`.
- **Ejemplos de título**: la estrategia no tiene todavía (`title_examples: []`). Cuando un título funcione, proponé sumarlo.
- **Temas sugeridos**: la Enmienda 19 y el voto femenino, el Plan Marshall, la caída de la Unión Soviética, Watergate.
- **Hashtags**: `#politica #historiapolitica #documental`.
- **Cadencia por defecto**: `alternate` (día por medio).
- **Reglas**: las 4 comunes (título verdadero, 40 caracteres, sin mayúsculas sostenidas/emojis, cifras en el guion) +
  - **Neutralidad**: no adjetivar a personas o partidos vivos; mostrar las posturas principales.
  - **Nada de política electoral en curso**: solo hechos cerrados con fuentes.

## 2. Reglas especiales (además de las del kit)

- **Hechos cerrados**: el punto crítico terminó y está documentado (fallos, votaciones, documentos desclasificados, investigaciones concluidas).
- **Posturas en sus propios términos**: si hubo dos bandos, cada uno con su argumento principal y su fuente. El guion no "gana" la discusión por nadie.
- **Verbos neutros** para personas vivas o partidos que existen ("votó", "declaró", "firmó"; no "traicionó", "logró por fin").
- **Citas solo textuales y con fuente** (actas, discursos grabados, documentos). Nada de citas reconstruidas.
- **Cifras electorales** de la fuente oficial (autoridad electoral, actas, archivo del parlamento), con fecha.
- La tesis del video es sobre **cómo funcionó la decisión** (mecanismo, consecuencia), no un juicio moral sobre un bando.
- En el reporte final (AGENTS.md del kit §6) agregá una línea: "neutralidad revisada: …".

## 3. Diseños que encajan (no hay propios: vale cualquiera de los 11)

| diseño | por qué | ojo |
|---|---|---|
| `enmienda` · EXPEDIENTE | pensado para historia política, justicia, leyes, derechos civiles, guerra fría (`enmienda.document`, `enmienda.map`, `enmienda.flag`, `enmienda.graph`, `enmienda.pictogram`) | estética de *13th* (cárcel, barrotes): no lo uses para temas donde eso sugiera una tesis que el video no sostiene |
| `periodico` · TITULARES | sucesos y política contados como titulares; los diarios de la época son la fuente | render más caro |
| `binary` · NODEHISTORY | el más probado; `binary.versus`, `binary.timeline`, `binary.grid`, icono `gavel`, `document`, `barrier` | sin color: la neutralidad visual es natural |
| `pelicula` / `cronica` | siglo XX, guerra fría, política (en sus `topics`) | archivo sepia / 3D oscuro |
| `rough` | decisiones explicadas como diagrama (`rough.choice`, `rough.flow`, `rough.compare`, bocetos `scales`, `flag`, `megaphone`, `papers`) | voz Sadaltager en vez de Charon |

Crear el video SIEMPRE con `--folder sandbox/nodepolitics`: como la categoría no tiene diseños, sin
`--folder` `kit.py new` lo manda a la carpeta del diseño (nodehistory o nodetech).
Si se crea un diseño propio para política, seguí `../EXPLAINER.md` §5 y registralo en `categories.node_politics.designs`.

## 4. Buenos y malos temas

| bien (hecho cerrado, decisión concreta) | mal |
|---|---|
| El voto que dio el sufragio femenino (Enmienda 19, 1920) | cualquier elección, candidato o campaña en curso |
| El Plan Marshall: la decisión de financiar a ex enemigos | "quién tiene razón" en un conflicto abierto |
| La noche en que se disolvió la URSS (dic. 1991) | figuras vivas en actividad política, como protagonista a juzgar |
| Watergate: la cinta que obligó a renunciar | leyes en trámite, juicios sin sentencia firme |

## 5. Dónde investigar

- Documentos primarios: textos de leyes y enmiendas, actas parlamentarias, fallos judiciales, documentos
  desclasificados (National Archives, archivos nacionales de cada país), bibliotecas presidenciales.
- Library of Congress, Britannica, obras de historiadores reconocidos, prensa de referencia de la época.
- Para cada postura, una fuente que la represente en sus propios términos (anotala en PLAN §3).
- Fotos: Wikimedia Commons (LoC, archivos gubernamentales en dominio público). Personas: solo fotos
  documentales, nada que las ridiculice.

## 6. Ejemplo trabajado (idea de prueba)

```bash
K=src/templates/_tools/explainer-kit/tools/kit.py; M=src/templates/_tools/explainer-kit/tools/media.py
.venv/bin/python $K new enmienda enmienda-19-voto --title "El voto que cambió todo" --folder sandbox/nodepolitics
# PLAN.md: punto crítico = la votación de ratificación (decidilo investigando), posturas a favor/en contra con fuente
.venv/bin/python $M search "Nineteenth Amendment ratification 1920"
.venv/bin/python $K voice enmienda-19-voto
.venv/bin/python $K transcribe enmienda-19-voto
# storyboard: enmienda.title en t=0 (no introv1), enmienda.document / enmienda.word / enmienda.graph…
.venv/bin/python $K check enmienda-19-voto       # "0 common.lyric" es esperable en enmienda
.venv/bin/python $K sheet enmienda-19-voto --orient both
.venv/bin/python $K manifest enmienda-19-voto
```

En `assets/config.json` sobreescribí el cierre (`configs[0].outro.channel`/`handle`): por defecto dice
NODETECH (ver `../EXPLAINER.md` §4). Pedile al usuario el nombre y el handle reales del canal.

## 7. Lecciones de NodePolitics

- Todavía no hay videos: **el primero es también la prueba de la categoría**. Dejá acá qué diseño
  funcionó, cuánto tardó, qué título se eligió y cómo se resolvió la neutralidad.
- Lo heredado de History aplica igual (punto crítico, respeto, mitos anotados): ver `../nodehistory/AGENTS.md` §6.
- Al promover, la app lo pone en NodePolitics por la carpeta (`nodepolitics/`) aunque el diseño sea de
  NodeHistory (o por `category: "node_politics"` en el manifest, que manda).

- 2026-10-15 · dos diseños nuevos, réplicas de las referencias Klickpin de esta carpeta, con mapas
  **d3-geo + topojson + world-atlas** (`_tools/explainer-kit/vendor/geo/`, offline y determinista):
  - **`atlas`** (mapamundi oscuro, costas con brillo cian, países en blanco, alfileres negros que se acumulan).
    La réplica fiel es SOLO mapa + país pintado + alfiler + etiqueta: Codex había agregado tarjetas de cifra,
    líneas de frontera y zooms a nivel ciudad (el país llena la pantalla de blanco) que la referencia no tiene;
    se sacaron del demo. Alfileres de tamaño fijo (no se achican con el zoom: cabeza 0,22·H activo, 0,13·H anteriores).
    El sello de la referencia es un logo ajeno: se reemplazó por un emblema B/N genérico (o la foto, B/N).
    `check` avisa "tres atlas.country seguidos": es lo esperado en este diseño. Demo `atlas-demo` con material de `nodehistory/muro-de-berlin`.
  - **`imperio`** (atlas físico, sol carmesí que late, rayos en abanico, título original + condensada, archivo B/N).
    Los rayos van en MULTIPLICAR: #a8606e en el tramo de mapa (sobre el océano da el #635f70–#706779 medido)
    y carmesí #b3122f en el archivo (`rayColor`); en modo normal quedaban rosados. Apertura: de ~24° a ~84° de ancho (inOut); el sol no se
    dibuja en el tramo de archivo (solo los rayos). Demo `imperio-demo` con material de `nodehistory/turing-enigma`.

- 2026-10-16 · `imperio` estandarizado: el sol y los rayos usan la **bandera del país foco** (`flag: auto`;
  Japón = carmesí de la referencia). Fluidez en vivo arreglada (ver `designs/imperio/DESIGN.md` → Fluidez): si un
  diseño con mapa se traba en el navegador, medir con un perfil de Chrome antes de tocar nada; el costo real suele
  estar en el primer `drawImage` (el canvas difiere el dibujo) y en recorrer la tierra de todo el mundo.


- 2026-11-02 · Imperio compartido: NodePolitics conserva la propiedad de `imperio`; NodeAtlas lo ofrece mediante `shared_designs`, sin duplicar el motor. `imperio-demo` vive en producción NodePolitics y usa `shared_categories: [node_atlas]`; sigue marcado como demo por su audio heredado de Turing. `japon-expansion-prueba` vive solo en `nodeatlas/`. La promoción respeta la categoría declarada en el manifest y ajusta las rutas al kit. Para campañas continuas se cuentan hitos distintos con anclas reales (`storyboard.moments`); el perfil `short_map` conserva el formato aprobado de dos minutos. Los paquetes v2 con `preserve_opening` generan miniaturas independientes sin sustituir la apertura nativa. El registro de categorías activo está en el perfil de datos: actualizarlo junto con el de referencia del repo. Conservar los miembros del grupo al incorporarlo como categoría de producción.

- 2026-12-03 · **Motor Sovereign** (`_engine/`, ver `_engine/SOVEREIGN.md` y `_engine/SKILL.md`): tráileres de
  naciones e imperios al estilo «tráiler de juego de estrategia» (cartel en capas, paralaje, telas, tablero de mapa,
  telones y acabado papel/rojo), todo en `scene.json`. Demo `sovereign-reel` (perfil) = réplica de
  `referencias/nodepolitics/hoi4-no-step-back`: 18 planos, 20 transiciones, sin grabar. Lo aprendido:
  la vista por la ventana es un `portal` fijo a pantalla (`fill: screen`): el exterior no se achica, solo se aleja el
  marco; el rojo vivo se conserva con `grade: poster` (los cielos naranjas de las láminas pasan a papel);
  los cortes van en los golpes de la música; personas reales solo con foto de archivo de dominio público;
  el rival es un emblema genérico. La carpeta de datos del motor se llama `presets/` porque el `.gitignore`
  del repo padre ignora cualquier `data/` (le pasa también a `_vida/data`). Componentes aislados en
  `_engine/showcase.html` (58 filas: capas, cámara, transiciones, acabados y los 18 planos).
- 2026-12-03 · **Sovereign EE. UU.** (`sovereign-usa`, perfil): fórmula completa de 23 planos y 81 s, molde por
  defecto para otras naciones (`_engine/kit/build_scene.molde.py`). Antes de crear algo, mirar
  `_engine/BIBLIOTECA.md`; el paso a paso con comandos está en `_engine/SKILL.md`. Lo aprendido: medir la música con
  `_engine/tools/beats.py` y poner lo lento en los tramos suaves; `offset` negativo deja una apertura con redoble;
  los fuegos estallan sobre el acorde final; en 9:16 casi todo plano necesita `portrait` propio (y las capas anchas,
  como reflectores y fuegos, su `portrait` por capa); una textura que se redibuja (flechas del tablero) debe
  regenerar mipmaps o se apaga al alejar la cámara; nunca pedir al generador banderas del bando enemigo (dibujó un
  tricolor negro-blanco-rojo) y revisar los fondos lejanos con `_engine/tools/contact_sheet.py`. Showcase: 90 filas
  (capas `roundel`, `searchlight`, `particles` `fireworks`, transiciones `blinds` e `iris`, acabado `poster-rwb`,
  planos `sets.sovereign-usa.*`).

## 8. Promover

`kit.py promote <id>` → crea `nodepolitics/<id>/` (la carpeta nace con el primer video), después
`kit.py poster <id>`. Checklist: `../EXPLAINER.md` §7 + §2 de este archivo (neutralidad revisada).

> Al terminar una prueba, sumá acá (§7) lo que funcionó y lo que no.

- Resumen geopolítico: `noticiero.outrov1` reutiliza el `lower-title` de `noticiero.apertura`, con línea lateral y escalas móvil/escritorio; al modificarlo actualizar su demo en `components.json`, el cierre en `assets/scene.json` y la miniatura de Showcase.
