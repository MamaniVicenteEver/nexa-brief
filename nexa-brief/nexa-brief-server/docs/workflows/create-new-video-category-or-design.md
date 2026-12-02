# Crear una categoría o un diseño de video

Guía para revisar un diseño existente, crear un diseño reutilizable o añadir capacidades. Empieza por el catálogo, paquete y motor existentes; no comiences copiando una plantilla. Una categoría organiza diseños, un diseño define una experiencia audiovisual reutilizable y una producción es un video concreto.

## Inspección antes de editar

Revisa el catálogo de video habilitado, el manifiesto del paquete o su definición heredada, el adaptador, flow.json, prompts, perfiles, catálogo Showcase y pruebas. Sigue el engine_id y scene schema hasta el motor y sus catálogos. Inspecciona una producción representativa con el perfil autorizado. Compara la preview con la producción si se exige conservar su apariencia.

Registra estos puntos:

| Área | Preguntas |
| --- | --- |
| Identidad | ¿Cuáles son category_id, design_id y engine_id? ¿Qué slug y rutas heredadas usan sus lectores? |
| Apariencia | ¿Qué componentes, parámetros, tipografía, medios, colores, movimiento y formatos deben conservarse? |
| Editorial | ¿Dónde se investigan hechos, se redacta diálogo, se acreditan medios y se prepara publicación? |
| Personajes | ¿Se requieren? ¿Cuáles son sus IDs y qué aportan? No son lo mismo que voces narradoras. |
| Estilos | ¿Hay función styles(), opciones reales, default y revisión? |
| Voces | ¿Hay función voices() y voces seleccionables, o un único perfil de narración? |
| Idiomas | ¿Hay localization_dir, mercados e identidad, textos localizables, transcripción, voz, cierre y léxico? |
| Calidad | ¿Qué formatos, límites, pruebas, revisión visual y aprobación exige? |

Clasifica el cambio:

1. Video nuevo con diseño existente: crea una producción, no otra definición.
2. Nueva variante compatible: declara la capacidad en el contrato que la implementa y valida sus formatos.
3. Nuevo diseño en categoría existente: paquete y adaptador propios sobre el productor y motor compartidos.
4. Nueva categoría: además del diseño, completa los metadatos y reglas de catálogo y publicación existentes.
5. Nuevo o cambiado motor compartido: trátalo como cambio de infraestructura con consumidores propios; no lo escondas dentro de un episodio.

Si el dueño de los medios, el motor, el contrato visual o la compatibilidad no están claros, deja la evidencia pendiente antes de cambiar datos.

## Paquete de diseño

~~~text
src/designs/<categoría>/<slug>/
├── SKILL.md
├── design.json
├── adapter/
│   ├── config.py
│   ├── research.py
│   ├── script.py
│   ├── scenes.py
│   └── publication.py
├── agent-flow/
│   ├── flow.json
│   └── prompts/
├── profiles/
│   ├── narration.json
│   └── characters.json       # si aplica
├── showcase/catalog.json
├── localization/             # cuando esté habilitada
│   ├── SKILL.md
│   ├── flow.json
│   ├── formats.json
│   ├── localizable.json
│   ├── identity/
│   └── extras/lexicon/
└── tests/
~~~

Separa responsabilidades del adaptador. Orquestador, productor y Explainer Kit siguen compartidos. No copies motor ni productor. Conserva IDs públicos, campos de API y rutas con consumidores existentes.

## Capacidades declaradas

- **Personajes:** declara si son obligatorios y enumera IDs válidos. Comprueba cómo characters() entrega las opciones y qué datos necesita el esquema de escenas. Si no se usan, rechaza una selección de personaje.
- **Estilos:** implementa styles() solo si hay variantes reales del motor. Valida IDs y default, y conserva la elección en la producción.
- **Voces:** implementa voices() solo si las opciones se pueden aplicar a TTS. Voz narradora y personaje son conceptos separados. Para voz fija, documenta su perfil.
- **Formatos y duración:** declara solo valores que el motor y flujo hayan probado.
- **MCP:** v2_list_designs debe derivar capacidades del adaptador, no de una lista duplicada en MCP.

La falta de una función significa que no se admite esa selección explícita. IDs de categoría, diseño, personaje, estilo y voz se validan por separado.

## Habilitar localización sin cambiar el video

1. Declara localization_dir en design.json y locales en localization/flow.json.
2. Proporciona identidad de persona y mercado, voz/TTS, transcripción, cierre, léxico y estrategias editoriales para cada mercado.
3. Enumera en localizable.json los textos visibles que pueden cambiar; verifica el contrato de escena para que el texto nuevo no altere el diseño.
4. Indica al agente que preserve hechos, nombres, cifras, certeza, fuentes, autores, licencias, URLs, IDs y componentes, y adapte diálogo, rótulos, capítulos, títulos, descripciones y miniaturas.
5. Recupera el contexto del video terminado por MCP; no vuelvas a investigar ni a buscar medios para la edición.
6. Entrega textos y anclas con source_revision y source_hash. El servidor genera la voz, transcribe el nuevo audio, calcula tiempos y aplica los textos a las escenas existentes.
7. Revisa voz, subtítulos, escenas en todos los formatos y material editorial. Mantén identidad draft hasta superar la revisión humana.

Un locale declarado indica contrato disponible, no calidad aprobada. Las herramientas externas actuales aceptan en-US y pt-BR; otros idiomas requieren ampliar y validar también los contratos de mercado, MCP y productor.

## Registro y validación

Registra el diseño y adaptador en el catálogo habilitado de video. Mantén design.json, flow.json, adaptador, Showcase y scene schema alineados. Declara capacidades solo si funcionan en paquete y productor. Para una categoría nueva, modifica las fuentes existentes de categorías y reglas en vez de añadir listas paralelas.

Verifica MCP, productor directo y Showcase: catálogo y capacidades correctos, creación con el mismo design_id, preview, componentes, medios, formatos y recursos resueltos. Prueba esquema, dependencias del flujo, validadores editoriales, salida de escena y rutas de idioma. Para idiomas, completa una edición de prueba y deja explícitos estados y límites de revisión.

Antes de retirar Markdown o rutas históricas, comprueba el reemplazo y actualiza todos sus lectores, incluso los dinámicos. No grabes ni publiques como parte de crear o probar el diseño.

Como referencia de paquete completo, usa src/designs/nodetech/prototype-rough/. Es Prototipo · Rough para video y reutiliza Explainer Kit; no lo confundas con el paquete Rough de imágenes en src/designs/nodetech_img/rough/.

Consulta la [arquitectura](../architecture/video-production-system-architecture.md), los [datos](../data/video-productions-and-language-editions.md) y el [flujo de producción](video-production-and-multilingual-mcp.md) para entender los contratos compartidos.
