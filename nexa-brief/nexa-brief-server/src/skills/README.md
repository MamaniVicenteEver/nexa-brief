# Skills de Nexa Brief: por dónde empezar

Entrada para agentes que consultan el catálogo o preparan contenido.

## Listar categorías y diseños de video

Consulta el catálogo unificado desde la raíz de `nexa-brief-server`. El comando devuelve categorías, nombres e IDs de los diseños habilitados y los grupos de NodeMotion. En `alfred-server`, el puerto local de admisión es `8002`.

```bash
python3 src/templates/_tools/nodemotion/promo/tools/chat.py catalog --api-port 8002
```

Las fuentes del catálogo son [enabled.json](../core/agente/enabled.json) para los diseños habilitados por categoría, [templates.json](../templates/templates.json) para las fichas de plantillas y los manifiestos de NodeMotion bajo [src/designs/nodemotion](../designs/nodemotion/). El comando ya las cruza. Si el pedido es solo listar, devuelve el resultado y termina ahí. Las guías de producción, los motores y los recursos se consultan únicamente al preparar un contenido concreto.

## Preparar un contenido

1. Identifica el tipo de pedido con la tabla de abajo. Si el usuario dio un diseño inequívoco, usa su ID. Si el nombre falta o es ambiguo, consulta el catálogo y muestra las opciones pertinentes.
2. Para crear contenido, sigue estas lecturas en orden. Abre solo la ruta que corresponda al pedido y consulta los recursos cuando los requiera una etapa.


1. **`CALIDAD.md`**: el estándar que debe cumplir cualquier resultado. Manda sobre las demás guías.
2. **`ORQUESTACION.md`**: si diriges el trabajo (el humano te lo pidió a ti) o delegas partes. Si eres un trabajador con un brief, lee solo sus §4 y §7.
3. **La skill de tu pedido** (tabla de abajo) y, dentro de ella, solo lo que te indique (contrato de la plantilla o del diseño). No leas el código de motores ni plantillas salvo que la skill lo pida.
4. Para buscar y registrar medios, `MEDIOS.md`. Al delegar, **`PLANTILLA-BRIEF.md`**. Al entregar, **`PLANTILLA-INFORME.md`** (obligatorio).

| Te piden… | Skill | Notas |
|---|---|---|
| Un video explicativo con narración y un diseño existente (NodeTech, NodeHistory, NodeEconomy, NodePolitics…) | `explainer/produce/SKILL.md` | Diseños con estilos (Atlas, Mapas): la misma skill indica su ruta |
| Una edición de un video existente para otro idioma o mercado, conservando su investigación y componentes | `editions/SKILL.md` | Web y agente utilizan la misma API privada; preflight, creación, seguimiento y recuperación con checkpoints |
| Varios videos o preparación programada | `explainer/batch/SKILL.md` | Cola persistente, máximo cinco productores |
| Crear o integrar un diseño reutilizable NodeMotion (letras o promos) | [Autoría de plantillas](../../docs/nodemotion-template-authoring.md) | Motor compartido, demo, contratos y registro; no preparación de episodios |
| Una promo de NodeMotion con un diseño existente | [Skill común de Promos](nodemotion/promo/SKILL.md) | Abre la ficha de un solo diseño desde la tabla de Promos |
| Letras de Neón | [Skill de Neón](../designs/nodemotion/lyrics-neon/SKILL.md) | La ficha indica la entrada y las etapas de audio, medios y publicación |
| Un video con el estilo Imperio (mapa histórico, sol/rayos y archivo documental; distinto de Atlas en Movimiento) | `explainer/produce/SKILL.md` y `../templates/_tools/explainer-kit/guides/imperio-production.md` | Identidad cinematográfica, aperturas A/B/C, paletas históricas y plan musical compartidos |
| Un video con Atlas Cinemático (mapas 3D) | `../templates/nodeatlas/atlas-cinematico/_atlas/SKILL.md` | Episodio en producción del perfil |
| Un video con Atlas en Movimiento | `../templates/nodeatlas/atlas-en-movimiento/SKILL.md` | Un único motor compartido |
| Una plantilla o diseño **nuevo**, o una réplica de un video de referencia | Letras y promos NodeMotion: «Estándar vigente para plantillas NodeMotion nuevas» del AGENTS.md raíz. Otras categorías: `../templates/sandbox/PROTOTIPO.md` | Coste alto: estudio y motor |
| Publicaciones de imagen (Facebook, Instagram) | `image_posts/SKILL.md` | |
| Textos de publicación (títulos, descripción, miniaturas) | `explainer/strategies/` y `output/copy/` | Lo usa el backend; respeta CALIDAD §6 |
| Qué modelo hace cada rol | `models/roles.json` | Fuente única |

Si tu pedido no encaja en la tabla, aplica `CALIDAD.md` y `ORQUESTACION.md`, busca la skill más parecida y pregunta al humano antes de crear una ruta nueva.
