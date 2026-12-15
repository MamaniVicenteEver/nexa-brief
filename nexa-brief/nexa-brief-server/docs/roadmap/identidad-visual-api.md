# API de identidad visual de Nexa

Una IA recibe «haz un banner de YouTube para NodeTech», consulta la categoría y obtiene la receta del banner. La receta le dice qué representa el canal, qué mostrar, qué variante usar, qué proporciones respetar y qué elementos conservar. Para una miniatura, pide la variante del diseño del video. Para un logo, puede reutilizar un recurso registrado o preparar una propuesta nueva con reglas explícitas.

El [JSON de Atlas en Movimiento](identidad-visual-atlas-en-movimiento.example.json) muestra cuatro diseños visuales en la misma respuesta. El [JSON de Rough](identidad-visual-nodetech-rough.example.json) muestra una sola identidad y una lista breve de piezas con su estado. Ambas respuestas se limitan a la ficha de la plantilla. Las recetas completas se piden con `pieza` y los componentes con `componentes=true`.

La implementación de lectura está en [el servicio de identidad](../../src/core/visual_identity/service.py) y [su router HTTP](../../src/presentation/api/routers/visual_identity.py). Los catálogos, las fichas y los presets se leen desde sus fuentes actuales. El árbol de traslado más abajo documenta una posible organización futura. Actualmente no hace falta mover los motores ni copiar sus datos.

Las auditorías de [NodeMotion](identidad-visual-auditoria-nodemotion.md), [los diseños editoriales](identidad-visual-auditoria-editorial.md) y [Atlas, Visual y Action](identidad-visual-auditoria-atlas-visual-action.md) enlazan las fichas, configuraciones y muestras registradas y explican los límites de la evidencia.

## Fuentes en el checkout

Árbol reducido del checkout local. La ruta de Rough cuelga de `src/designs/nodetech/`. Las demás categorías están al mismo nivel que `nodetech/`.

```text
nexa-brief/                                # raíz Git
├── nexa-branding/
│   ├── src/features/channels/data/channels.json  # marca NODETECH
│   ├── public/assets/nodetech/                   # medallón y símbolo
│   └── banners/youtube/
│       ├── plantillas/v4.json                    # banner NODETECH · Rough
│       ├── plataformas.json                      # lienzos, recortes y zonas seguras
│       └── licencias.json
└── nexa-brief/nexa-brief-server/
    ├── niches.json                               # categorías, temas y asociaciones
    └── src/
        ├── designs/
        │   ├── nodeaction/
        │   ├── nodeactualidad/
        │   ├── nodeatlas/
        │   ├── nodeeconomy/
        │   ├── nodehistory/
        │   ├── nodemotion/
        │   ├── nodepolitics/
        │   ├── nodetech/prototype-rough/
        │   │   ├── design.json                    # id público rough
        │   │   ├── showcase/catalog.json          # piezas, parámetros y ejemplos
        │   │   ├── localization/identity/         # voz, persona, textos y mercado
        │   │   ├── adapter/
        │   │   ├── agent-flow/
        │   │   ├── profiles/
        │   │   ├── tests/
        │   │   └── SKILL.md
        │   ├── nodetech_img/rough/                # otro paquete: image-nodetech-rough
        │   └── nodevisual/
        └── templates/_tools/explainer-kit/designs/
            ├── common/thumbnails.json             # reglas base de miniaturas
            └── rough/
                ├── DESIGN.md                      # identidad visual documentada
                ├── design.json                    # colores, tipografía, temas y motor
                └── components/thumbnails.json     # ajustes de las variantes de Rough
```

| Dato | Lo que existe | Lo que falta para el uso por IA |
|---|---|---|
| Qué cuenta la categoría | Registro de categorías en `niches.json` y descripción y temas de canal en Branding | Publicar propósito, temas y asociaciones con identificadores estables. Distinguir `node_tech` (categoría de API), `nodetech` (carpeta y marca) y `rough` (diseño). |
| Marca del canal | Ficha de Branding y archivos registrados de medallón y símbolo | Registrar versiones y condiciones de uso, fondos admitidos, márgenes, tamaño mínimo y descargas. Exponer las fuentes de cualquier regla aprobada. |
| Diseños visuales de cada plantilla | Atlas en Movimiento declara cuatro presets. Mapas Satelitales declara dos. Sus archivos guardan paleta, tipografía y tratamiento del entorno. | Devolver los presets en `disenos[]`, con nombre, valores, formatos y predeterminado. Los lectores deben resolverlos desde el registro que ya usa Showcase. |
| Componentes | Showcase tiene catálogo, detalle y, según el diseño, estilos y vistas previas. | Reutilizar el catálogo y el filtro de estilo existentes cuando `componentes=true`. |
| Banner | V4 de NodeTech incorpora paleta, fuentes, seis paneles, medidas, recortes y referencias de imágenes | Registrar su asociación con canal, diseño y plataforma. Publicar un ejemplo accesible y resolver licencias y disponibilidad por recurso. Revisar la pieza antes de declararla aprobada. |
| Miniatura, portada, intro y promo | Rough registra miniaturas A/B/C e intros asociadas. Algunas fichas describen portadas y promos como propuestas | Exponer geometría y parámetros efectivos por pieza. Completar recetas de portada y promo con medidas y muestras revisadas donde apliquen. |

## Dónde quedaría centralizado

`nexa-brief-server/src/designs/` sería la raíz de las fuentes editables de identidad visual. Para cada dato hay un dueño. La API arma el catálogo al leer los manifiestos que ya existen y resuelve los valores cuando recibe una consulta. El árbol muestra NodeAtlas con varios diseños visuales y NodeTech con uno. Los archivos nuevos o trasladados tienen `+`. En la primera fase los índices y presets de Atlas se leen desde sus rutas actuales bajo `src/templates/`.

```text
nexa-brief-server/
└── src/
    ├── designs/
    │   ├── _visual/ +
    │   │   ├── schemas/                          # contratos para identidad y piezas
    │   │   └── platform-formats.json             # fuente canónica de medidas y recortes
    │   ├── nodeaction/
    │   ├── nodeactualidad/
    │   ├── nodeatlas/
    │   │   ├── atlas-in-motion/
    │   │   │   ├── design.json                   # id atlas-en-movimiento y referencia al índice visual
    │   │   │   ├── visual/estilos/ +              # índice y presets trasladados juntos
    │   │   │   │   ├── index.json                 # IDs y selección predeterminada
    │   │   │   │   ├── v4-atlas.json              # identidad del diseño visual V4 · Atlas
    │   │   │   │   ├── v2-mando.json
    │   │   │   │   ├── v3-cine.json
    │   │   │   │   └── clasico.json
    │   │   │   └── showcase/catalog.json          # catálogo existente de la plantilla
    │   │   └── satellite-maps/
    │   │       ├── design.json                    # id mapas-satelitales, demo y estilos
    │   │       ├── visual/estilos/ +
    │   │       │   ├── index.json                 # default dynamic
    │   │       │   ├── dynamic.json
    │   │       │   └── documentary.json
    │   │       └── showcase/catalog.json          # catálogo existente de la plantilla
    │   ├── nodeeconomy/
    │   ├── nodehistory/
    │   ├── nodemotion/
    │   ├── nodepolitics/
    │   ├── nodetech/
    │   │   ├── brand.json +                      # marca, tokens de canal y referencias a sus recursos
    │   │   ├── visual/recipes/ +
    │   │   │   ├── banner.youtube.v4.json         # receta de canal; referencia los tokens de Rough
    │   │   │   └── logo.json                      # reglas de uso de los recursos de marca
    │   │   └── prototype-rough/
    │   │       ├── design.json                    # manifiesto e ID rough
    │   │       ├── DESIGN.md +                    # entrada humana con enlaces
    │   │       ├── visual/
    │   │       │   ├── identity.json +            # paleta, tipografía, tratamiento y reglas de Rough
    │   │       │   └── recipes/ +
    │   │       │       ├── thumbnail.youtube.json # composición propia y referencias al motor
    │   │       │       ├── cover.json
    │   │       │       ├── intro.json
    │   │       │       └── promo.json
    │   │       ├── showcase/catalog.json          # catálogo existente
    │   │       ├── localization/identity/         # identidad editorial y voz existente
    │   │       └── adapter/ …
    │   ├── nodetech_img/
    │   └── nodevisual/
    ├── core/visual_identity/ +                    # carga, validación y resolución
    └── presentation/api/routers/visual_identity.py +
```

| Dato | Fuente única | Cómo lo utilizan los demás |
|---|---|---|
| ID, nombre y enfoque de la categoría | `niches.json` conserva el identificador y el registro editorial. | `brand.json` apunta al ID de la categoría. La API obtiene el nombre y los datos editoriales del registro. |
| ID, nombre, descripción y demo principal de la plantilla | `design.json` guarda el ID estable y apunta a la demo principal registrada en `production_template`. | La API descubre el paquete desde el registro. Renombrar la carpeta del paquete conserva el ID. |
| Categoría dueña y referencias de un diseño con demo | La carpeta de la demo principal registrada, resuelta contra el registro de categorías, determina la dueña. El `manifest.json` de esa demo guarda las referencias en `shared_categories`. | Las categorías referenciadas muestran la misma ficha del diseño con una URL canónica hacia la dueña. |
| Marca y logos de canal | `brand.json` lleva los valores propios de marca y las referencias a los recursos que ya existen en Branding. | La web de Branding y la API leen la misma ficha. La receta de logo añade reglas de uso y apunta a los recursos por ID. |
| Colores, tipografías y rasgos de Rough | `visual/identity.json` es el destino de los valores que hoy declara el motor. | El motor consume esos valores. La receta V4, las miniaturas y `DESIGN.md` los referencian por rol. `#c8ff2e` se edita en el token de acento de Rough. El acento institucional de NodeTech tiene su propio rol. |
| Identidad y predeterminado de una plantilla con varios diseños visuales | El índice que ya referencia el manifiesto en `visual_styles.index` decide las opciones y su `default`. Cada preset guarda su propia identidad y hereda los roles compartidos por referencia cuando corresponde. | Showcase, el motor y la API de identidad usan los mismos valores. Al consolidar el índice, cada preset será el dueño de su nombre, descripción y formatos compatibles. |
| Catálogo de componentes, compatibilidad y geometría | El catálogo existente de Showcase define IDs, descripción, parámetros y ejemplos. El preset puede referirse a esos IDs para cambiar su apariencia. Cada renderer conserva la geometría que consume. | La API proyecta el resultado con los lectores actuales. El banner V4 conserva su propia retícula y sus etiquetas. Su lienzo y recorte se resuelven desde `platform-formats.json`. |

**Migración por dato.** La paleta de Rough se lee inicialmente de `defaults.palette`. Solo se traslada a `visual/identity.json` en el mismo cambio que adapta el motor y las recetas para consumirla desde ahí. Lo mismo aplica a los metadatos de marca, la configuración V4 y los formatos de plataforma que hoy están en Branding. Tras adaptar al consumidor viejo, se retira el dato editable anterior. Si un motor requiere un JSON plano, se genera al compilar a partir de la fuente canónica y vive en la salida de compilación. El Compose de la API monta `nexa-branding` en `/app/nexa-branding` en modo de solo lectura para que la API lea los datos actuales del repositorio. Los binarios de Branding conservan su almacenamiento y sus IDs.

**Descubrimiento de plantillas.** Se amplía el registro existente de [paquetes](../../src/core/agent/registry.py) y se reutiliza el [registro de demos principales](../../src/core/explainer/production_templates.py). La API incorpora los tipos video, NodeMotion e imagen y usa los catálogos existentes para las plantillas que todavía carecen de paquete. Para publicar una plantilla nueva en el catálogo, el sistema descubre su `design.json` y resuelve la pertenencia de la demo referenciada. El catálogo de lectura y los permisos de creación conservan ámbitos propios.

**Pertenencia por demo principal.** `production_template` selecciona exactamente una demo principal. La raíz de su carpeta bajo `src/templates/` se traduce al ID de categoría público con el registro de categorías. El resolver comprueba que `manifest.json` declare `demo: true`, el mismo ID de diseño y la categoría que corresponde a esa carpeta. La demo principal aporta también la lista `shared_categories`. Las demás categorías muestran referencias a la dueña. Otras demos, episodios, copias y carpetas de pruebas pueden ilustrar el diseño y carecen de efecto sobre su pertenencia. Si hay varias demos candidatas, se registra una como principal. Una referencia a una demo principal inválida produce un error de validación. Para paquetes que aún carecen de una demo principal registrada, se puede mostrar la categoría declarada como provisional, con `origen_categoria: "categoria_declarada"`.

| Diseño | Demo principal y categoría dueña según la propuesta | Categorías que la referencian |
|---|---|---|
| Titanes | [Demo IBM](../../src/templates/nodepolitics/titanes-ibm/manifest.json) → `node_politics`. El paquete está actualmente en `src/designs/nodeeconomy/titanes/`. | `node_economy` |
| Mapas Satelitales | [Demo Fronteras](../../src/templates/nodeatlas/fronteras-demo/manifest.json) → `node_atlas`. El paquete conserva `nodehistory` como categoría histórica. | `node_atlas_bol` |
| Rough | [Demo registrada](../../src/templates/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/manifest.json) → `node_tech`. Su `design.json` enlaza esa demo como principal. | Su manifiesto no declara referencias. |

En una migración posterior, la carpeta de identidad de Titanes podría quedar bajo `src/designs/nodepolitics/titanes/` para reflejar su pertenencia. La API ya podría resolverla desde la categoría dueña con el registro existente. La URL histórica a través de NodeEconomy sigue siendo válida mientras figure como referencia.

**Cambios y validación.** Las tres rutas leen la misma revisión del catálogo. Al cargar una revisión nueva, se valida que los IDs sean únicos, que las referencias y tokens existan y que las variantes declaren las combinaciones que admiten. La revisión incorpora la lista de manifiestos y el contenido de las fuentes que se resuelven. Una edición de color o la incorporación de un paquete quedan visibles al recargar en desarrollo o publicar la nueva revisión. La validación de publicación rechaza IDs duplicados y referencias sin destino.

## Varios diseños visuales en una plantilla

La API llama **plantilla** al paquete consultable por su ID estable, por ejemplo `atlas-en-movimiento`. Dentro de la respuesta, `disenos[]` contiene las apariencias completas que el motor llama `estilos`. Su cardinalidad es abierta. Atlas tiene cuatro entradas, Mapas Satelitales dos y Rough una. Una receta de banner, logo o miniatura puede elegir uno de estos diseños mediante su ID.

| Plantilla | Diseños visuales | Selección predeterminada |
|---|---|---|
| Atlas en Movimiento | V4 · Atlas (Archivo y tintas cálidas), V2 · Mando (Barlow Condensed, IBM Plex Mono y retícula), V3 · Cine (Instrument Serif, acento azul y velos) y Clásico (Archivo y tratamiento histórico). | `v4-atlas` |
| Mapas Satelitales | Dynamic (Archivo 900, titulares grandes y rutas luminosas) y Documentary (Montserrat 700, rótulos contenidos y apoyo documental). | `dynamic` en el índice. La demo `bolivia-mar` tiene `documentary` asignado. |

1. **Agregar un diseño visual.** Para sumar, por ejemplo, un quinto diseño a Atlas, se añade su preset al mismo índice que ya consume el motor. El preset contiene su ID, nombre, sus cambios de paleta, tipografía y entorno, y referencias a los valores heredados. El motor y Showcase deben poder resolverlo en los formatos que declara. La siguiente revisión de la API lo incluye sin tocar las rutas ni crear otra plantilla.
2. **Elegir el predeterminado.** La API devuelve el `default` del índice. Si la consulta incluye una demo con un estilo asignado, indica qué selección usa esa demo. Un `diseno` pedido explícitamente selecciona esa vista del catálogo. La consulta valida el formato. Si hay varias opciones y falta un predeterminado registrado, el valor es `null` y la respuesta ofrece los IDs disponibles.
3. **Extender una plantilla que hoy tiene una sola apariencia.** Primero se registra un índice con su identidad actual como opción inicial. Luego se agrega el nuevo preset. Su URL, ID de plantilla, demo principal y catálogo siguen resolviendo por el mismo paquete. Se conserva el aspecto de los contenidos anteriores con el diseño guardado o su opción inicial histórica.

## Descripción y puntos clave de la plantilla

`plantilla.descripcion` explica en un párrafo qué cuenta la plantilla, qué muestra en pantalla y qué hace reconocible su lenguaje visual. `plantilla.puntos_clave` reúne unas pocas indicaciones concretas para quien vaya a usarla. Por ejemplo, en Rough el lima marca el paso activo de un diagrama o el remate de un titular. En Atlas, una pieza estática debe dejar suficientes referencias geográficas para ubicar la región o ruta protagonista.

La descripción y los puntos clave pertenecen a la ficha de la plantilla. Los colores, las fuentes, los estilos y las recetas se consultan en sus campos habituales. Los puntos clave explican cuándo importa un valor sin copiar su código. Así, al cambiar el color de acento, se edita únicamente su valor en la paleta.

## Cómo consulta una IA

Las tres rutas son de lectura. La categoría se identifica por `node_tech` y la plantilla de Prototipo por `rough`. El MCP las consulta mediante `v2_get_visual_identity`, aplica los permisos de lectura de la cuenta y mantiene los IDs públicos de esta API. En MCP se usa `include_components=true` para incluir componentes.

| Consulta | Devuelve |
|---|---|
| `GET /api/v1/visual-identity/categories/` | Todas las categorías visibles para el consumidor, cada una con la lista completa de sus plantillas visibles. Cada entrada incluye ID, nombre, tipo, estado y ruta de detalle. |
| `GET /api/v1/visual-identity/categories/node_tech` | Una categoría, su identidad de canal y la lista completa de plantillas visibles, propias y compartidas. Incluye sus recetas de canal, como el logo. |
| `GET /api/v1/visual-identity/categories/node_atlas/atlas-en-movimiento` | La ficha de una plantilla con todos sus diseños visuales, sus propiedades de identidad y el predeterminado. Puede incluir un resumen de sus piezas y su estado. |

Los listados dan acceso a las fichas individuales por su ruta. Pueden incluir plantillas en desarrollo cuando estén habilitadas para consulta y deben indicar su estado. La ruta de una plantilla acepta `diseno` para seleccionar un elemento de `disenos[]`. La ruta de categoría y la de plantilla admiten `pieza` para devolver la receta solicitada. Por ejemplo, la ficha de Rough indica que existe el banner V4. Al pedirlo con `pieza=banner` se devuelven su lienzo, zona segura, tipografía, composición y referencias, con los valores que usa esa pieza.

En los listados, `categorias` y `plantillas` aceptan IDs separados por coma o como parámetros repetidos. Seleccionar `plantillas` devuelve sus fichas completas. `detalle=true` expande todas las plantillas del conjunto seleccionado. Las referencias mantienen la misma `url_canonica`. Una categoría inválida o una plantilla que no aparece en el conjunto pedido devuelve `404`.

```http
GET /api/v1/visual-identity/categories/?categorias=node_tech,node_atlas
GET /api/v1/visual-identity/categories/?plantillas=rough,mapas-satelitales
GET /api/v1/visual-identity/categories/node_motion?plantillas=lyrics-neon,promo-mono
GET /api/v1/visual-identity/categories/node_tech?pieza=logo
GET /api/v1/visual-identity/categories/node_tech/rough?pieza=banner&plataforma=youtube&variante=v4
GET /api/v1/visual-identity/categories/node_atlas/atlas-en-movimiento?diseno=v3-cine
GET /api/v1/visual-identity/categories/node_atlas/atlas-en-movimiento?diseno=v3-cine&componentes=true&formato=16:9
```

**Componentes por solicitud.** Al omitir el parámetro o pasar `componentes=false`, la respuesta carece de la clave `componentes` y el servicio resuelve la identidad sin cargar el catálogo. `componentes=true` agrega un único array `componentes` en la respuesta de detalle. La proyección toma las entradas de [ShowcaseService.catalog](../../src/core/showcase/service.py) para el ID de plantilla, el diseño visual solicitado y el formato. El resolver pasa `diseno=v3-cine` como `estilo=v3-cine` y normaliza `16:9` a `16x9`. Si falta `diseno`, se usa el predeterminado válido. La respuesta identifica el diseño efectivo de esa lista en `componentes_diseno_id`. Si falta un predeterminado entre varias opciones, se pide una selección. Las entradas incompatibles se resuelven con el filtro que ya aplica Showcase. Para consultar los parámetros y ejemplos de una pieza concreta se usa la ruta de detalle de Showcase vigente.

El `catalog.json` actual conserva la definición editable de los componentes. La API devuelve una vista de ese catálogo cuando se la piden. Si un preset del motor tiene una propiedad `componentes`, sus claves identifican qué piezas usan ciertos roles visuales. Las definiciones de esas piezas se siguen leyendo de Showcase. Un cambio en el catálogo aparece tanto en Showcase como en la consulta de identidad con `componentes=true`.

La consulta de una pieza devuelve sus valores efectivos y su procedencia. Un ID inexistente o una plantilla ajena a la categoría solicitada devuelve `404`. Si la plantilla está compartida, la consulta en esa categoría devuelve la misma ficha, la relación `referencia` y la URL canónica de la dueña. El estado distingue configuración implementada, observación documentada, propuesta y dato pendiente. Una URL `null` indica que la referencia todavía requiere un recurso habilitado o una confirmación.

En NodeMotion, una identidad `parcial` describe los valores verificables del ejemplo activo o los estilos del motor. La escena, sus medios y la cascada CSS pueden ajustar el resultado. La paleta de Silhouette requiere la configuración de tema del motor. Cuando esa fuente está ausente, la API indica el campo faltante. La revisión de una respuesta cambia al cambiar los datos que devuelve.

Las cuatro plantillas de NodeMotion que carecen de catálogo registrado son Retrato Impacto, Subject Spotlight, Living Landscape y Motion Backdrop. Sus fichas visuales siguen disponibles. Una solicitud explícita de componentes informa `componentes_estado: "sin_catalogo"` y devuelve una lista vacía.

El banner V4 lee sus colores compartidos de la paleta de Rough en la API, la vista previa y el exportador de Branding. El Compose de la API monta los JSON canónicos de Branding desde el directorio del repositorio. Los archivos de imagen y las fuentes conservan sus referencias y ubicación en Branding.

Ejemplo de una entrada del catálogo de `node_economy`:

```json
{
  "id": "titanes",
  "nombre": "TITANES",
  "relacion": "referencia",
  "categoria_duena_id": "node_politics",
  "origen_categoria": "demo_principal",
  "url_canonica": "/api/v1/visual-identity/categories/node_politics/titanes"
}
```

Ejemplo de instrucción para la IA:

> Crea una propuesta de banner de YouTube para NodeTech sobre inteligencia artificial y vida digital. Consulta primero `node_tech` y pide la receta `banner`, plataforma `youtube`, variante `v4`. Conserva la zona segura, la jerarquía de texto y los colores efectivos. Cambia el tema de los paneles de acuerdo con el encargo. Comprueba la vista completa y el recorte móvil. Si falta el logo utilizable o su permiso de uso, anota qué recurso falta y entrega el boceto sin incorporarlo.

## Beneficios y orden de integración

- Una IA compara apariencias completas antes de crear un banner o una pieza de marca. Puede elegir V3 · Cine y recibir su serifa, su acento y su tratamiento del mapa aunque la plantilla tenga V4 · Atlas como predeterminado.
- Agregar una apariencia es un cambio en el registro visual de su plantilla. El catálogo, sus referencias en otras categorías y el endpoint siguen usando el mismo ID.
- La consulta habitual devuelve solo identidad. La consulta con componentes conserva los mismos IDs, compatibilidad y parámetros que Showcase. Una corrección se hace en su fuente y llega a los dos consumidores.

El resolver y la proyección de componentes están implementados. Para un preset nuevo, registra su ID en el índice visual que ya consume la plantilla. El índice puede apuntar a `designs/<categoría>/<paquete>/visual/estilos/index.json` cuando la fuente canónica está en el paquete. Cada preset puede declarar sus formatos en `formatos_compatibles`. Los cambios posteriores pueden trasladar fuentes por familia al adaptar todos los consumidores en el mismo cambio y verificar que el motor conserva sus valores.

## Fuentes de los ejemplos

| ID en el JSON | Fuente revisada |
|---|---|
| `category-registry` | [Registro de categorías de Nexa](../../niches.json) |
| `brand-node` | [Ficha de marca y referencias del medallón y símbolo](../../../../nexa-branding/src/features/channels/data/channels.json) |
| `rough-engine` | [Configuración visual de Rough](../../src/templates/_tools/explainer-kit/designs/rough/design.json) |
| `rough-guide` | [Ficha DESIGN.md de Rough](../../src/templates/_tools/explainer-kit/designs/rough/DESIGN.md) |
| `rough-package` | [Manifiesto de Rough e IDs de las variantes](../../src/designs/nodetech/prototype-rough/design.json) |
| `rough-showcase` | [Catálogo de componentes de Rough](../../src/designs/nodetech/prototype-rough/showcase/catalog.json) |
| `rough-demo` | [Manifiesto de la demo existente de Rough](../../src/templates/nodetech/lo-que-le-contas-a-la-ia-no-es-privado-tus-chats/manifest.json) |
| `rough-thumbnails` | [Geometría específica](../../src/templates/_tools/explainer-kit/designs/rough/components/thumbnails.json), [geometría común](../../src/templates/_tools/explainer-kit/designs/common/thumbnails.json) y [resolución efectiva](../../src/core/explainer/static_thumbnails.py) |
| `banner-v4` | [Plantilla V4 de NodeTech](../../../../nexa-branding/banners/youtube/plantillas/v4.json) |
| `banner-platforms` | [Formatos y guías de recorte](../../../../nexa-branding/banners/youtube/plataformas.json) |
| `banner-rights` | [Registro de imágenes y fuentes del banner](../../../../nexa-branding/banners/youtube/licencias.json) |
| `atlas-motion-package` | [Manifiesto de Atlas en Movimiento](../../src/designs/nodeatlas/atlas-in-motion/design.json) |
| `atlas-index` | [Índice visual de Atlas en Movimiento](../../src/templates/nodeatlas/atlas-en-movimiento/engine/tactico/estilos/index.json) |
| `atlas-guide` | [Ficha visual de Atlas en Movimiento](../../src/templates/nodeatlas/atlas-en-movimiento/DESIGN.md) |
| `atlas-v4`, `atlas-v2`, `atlas-v3`, `atlas-clasico` | [V4 · Atlas](../../src/templates/nodeatlas/atlas-en-movimiento/engine/tactico/estilos/v4-atlas.json), [V2 · Mando](../../src/templates/nodeatlas/atlas-en-movimiento/engine/tactico/estilos/v2-mando.json), [V3 · Cine](../../src/templates/nodeatlas/atlas-en-movimiento/engine/tactico/estilos/v3-cine.json) y [Clásico](../../src/templates/nodeatlas/atlas-en-movimiento/engine/tactico/estilos/clasico.json) |
| Mapas Satelitales | [Índice de estilos](../../src/templates/nodeatlas/mapas-satelitales/_mapas/estilos/index.json) y [selección por demo](../../src/designs/nodeatlas/satellite-maps/design.json). |

## Cómo comprobar que la centralización funciona

1. Cambiar el acento de Rough en su fuente canónica. La ficha de Rough, el banner V4 y las miniaturas que heredan ese token deben usar el valor nuevo en su próxima revisión. El acento institucional debe seguir saliendo de su propia ficha.
2. Incorporar un manifiesto de prueba con un ID nuevo, visibilidad de consulta y una demo principal. En la misma revisión debe aparecer en el listado general, la categoría de la demo y la ruta de detalle. Registrar un ID repetido o un token inexistente debe fallar con un mensaje que identifique el archivo.
3. Consultar Titanes desde NodePolitics y desde NodeEconomy. Las dos respuestas deben apuntar al mismo manifiesto. NodePolitics debe ser dueña y NodeEconomy referencia. Agregar una tercera categoría a `shared_categories` debe agregar solo una referencia. Comprobar que una demo secundaria y un cambio de nombre de la carpeta del paquete dejan la pertenencia en la demo principal.
4. Comparar la identidad de los cuatro diseños de Atlas con sus presets y añadir una quinta opción en un entorno de prueba. Verificar que la API la detecta y que el predeterminado sigue siendo el que indica el índice. Verificar también el predeterminado general y la selección de demo de Mapas Satelitales.
5. Consultar una plantilla sin `componentes`, con `componentes=false` y con `componentes=true`. Las dos primeras respuestas omiten la clave. En la última, IDs, compatibilidad y revisión deben coincidir con Showcase para el mismo diseño visual y formato, incluido el caso Clásico con piezas incompatibles. Una corrección hecha en el catálogo existente debe verse en las dos interfaces.
6. Dar a una IA solo las respuestas y los recursos accesibles. Pedir un banner NodeTech con el mismo look de Rough y otra pieza basada en V3 · Cine. Comprobar que la selección se conserva en color, tipografía, composición y tratamiento del entorno.
