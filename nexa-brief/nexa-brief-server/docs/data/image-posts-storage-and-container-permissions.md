# Datos y permisos de Image Posts

## Identidades y versionado

Una pieza se representa con **PublicationRecord**:

- **post_id** identifica el conjunto editorial y agrupa sus revisiones.
- **publication_id** identifica un registro de una revisión.
- **revision** expresa la revisión editorial; las revisiones conservan su propio **publication_id**.
- **record_version** cambia en mutaciones y protege escrituras concurrentes con control optimista.
- **supersedes_publication_id** enlaza una revisión con la publicación que reemplaza.

No son identificadores intercambiables. En la interfaz se presenta la revisión vigente; el historial permite reconstruir el conjunto y la operación de borrado debe considerar todas sus revisiones.

El registro agrupa tres áreas:

| Área | Contenido |
|---|---|
| **editorial** | Categoría, tema, estrategia/nivel, video o tema fuente, fuentes y localizadores, textos, hashtags, texto alternativo y decisión de revisión. |
| **technical** | Tipo de pieza, plantilla, **CompositionPlan**, estilo/versión, formato, exportaciones, JPEG, hash, render, música/Reel, uso de modelos y validaciones. |
| **deliveries** | Destino autorizado, caption, horario, estado, intentos, recibos remotos, retirada y eventos. Las credenciales de conexión se guardan fuera del registro. |

El plan guarda la revisión de origen, IDs de estilo y plantilla, formato, semilla, versión de renderer, láminas y **plan_hash**. Cada referencia factual declara **claim_refs**; los hechos afirmados y las fuentes no se sustituyen por el JPEG final.

## Perfil v3: árbol relevante

Las rutas dependen del perfil activo. En un perfil v3 local, los datos lógicos relevantes se distribuyen así:

~~~text
$NEXA_PROFILE_DIR/
├── profile.json
├── data/
│   └── json/
│       ├── publicaciones.json       # documents.publications + idempotency
│       └── image-agent-jobs.json    # documents.jobs + creation_keys
├── renders/                         # raíz por defecto de medios de publicación
│   ├── images/nodetech/<post_id>/<publication_id>/<asset_id>.jpg
│   └── videos/nodetech/<post_id>/<render-id>/video.mp4
├── logs/
│   └── publications/<publication_id>/  # traza, pasos y QC
└── .system/
    └── cache/
        └── media-cache/wikimedia/   # fuente reutilizable con índice/hash/licencia
~~~

**renders/** puede sustituirse por el volumen de renders configurado. Las claves mostradas son lógicas; el servicio las resuelve dentro de la raíz permitida. Para **node_tech**, el mapeo de categoría a carpeta multimedia es **nodetech**.

El archivo de sección **data/json/publicaciones.json** envuelve documentos y colecciones con versión de esquema/revisión. El repositorio de v3 guarda los registros bajo **documents.publications** y las pruebas de idempotencia bajo **documents.publication_idempotency**, en una mutación transaccional. El trabajo editorial externo vive en la sección **image-agent-jobs.json**: resultados por etapa y recibos de idempotencia; el registro final enlaza el **source_id** del trabajo. El índice de revisiones se deriva de los registros, no es otra fuente de verdad.

### Qué se guarda dónde

- **Registro JSON:** metadatos de negocio, estados, fuentes, citas, claves lógicas, hashes, uso y referencias remotas; no contiene los bytes de cada JPEG.
- **Almacenamiento de publicación:** JPEG aprobables/exportados y MP4 de Reel, con formato, dimensiones y SHA-256 en el registro.
- **Trazas:** eventos de generación/render/QC en **logs/publications** para perfiles v3.
- **Caché Wikimedia:** imágenes fuente y metadatos de licencia deduplicados por hash/URL. Es compartida: purgar un post no elimina esta caché.
- **Diseño y motor:** manifiestos, prompts, estilos y código reutilizable permanecen en el repositorio; no se copian al perfil de cada post.
- **Conexiones:** las rutas configuradas de cuentas se montan aparte del registro editorial. No incluyas valores de credenciales en documentación ni en captions.

## Perfiles heredados

La abstracción de almacenamiento conserva lectores de esquemas anteriores. En v1, los archivos multimedia parten de **data/publicaciones**; en v2, el área primaria de medios del perfil es **productions/_publicaciones**; v3 usa la raíz de renders. Puede haber medios históricos que se resuelvan desde raíces anteriores o alias verificados. El repositorio v3 solo se elige para perfiles de esquema v3 con backend JSON; otros proveedores se ensamblan mediante el puerto de publicaciones.

No muevas archivos históricos a mano ni construyas rutas en el dominio. La migración de ubicación corresponde al servicio/adaptador y debe conservar IDs, hashes y lectores existentes.

## Montajes y permisos del contenedor

En la composición actual, la API recibe el perfil activo y montajes explícitos para datos, salida de render y conexiones; el contenedor resuelve **NEXA_PROFILE_DIR**, datos como **/app/data**, renders como **/app/output** y cuentas como **/app/accounts**. La unidad web usa su volumen de datos web y no debe leer el archivo privado para construir previews.

El servicio de inicialización alinea propiedad de **data**, salida y conexiones con **APP_UID:APP_GID** (valor predeterminado **10001:10001**). Para **web-data** establece modo de directorio **2770** y archivos **660**. Si se cambia el perfil o UID/GID, se debe verificar el montaje y el acceso del proceso que escribe antes de operar.

Las protecciones se aplican en capas:

1. La sesión web concede acceso a categorías y cuentas; el router vuelve a comprobar el registro y su categoría en cada operación.
2. El gateway de agente autentica su ruta por la credencial compartida del agente.
3. El dominio recibe claves multimedia lógicas. Los adaptadores verifican que la ruta resuelta permanezca bajo el perfil o la raíz de render configurada y que no cruce symlinks.
4. La lectura de una imagen protegida valida el SHA-256 guardado antes de devolverla.

Los permisos del API son controles de aplicación. Un bind mount de lectura/escritura también hace esos directorios visibles al proceso dentro del contenedor; no es una jaula de archivos contra código comprometido en ese contenedor. Mantén permisos del host, secretos y montajes bajo el control de despliegue.

## Purga y propiedad de datos

La purga recorre todas las revisiones. Antes de borrar, comprueba que los medios no estén compartidos con otro post y que los bytes disponibles coincidan con sus hashes. Elimina publicaciones, medios propios, trazas, documentos de recursos y trabajos/recibos asociados. Si un medio tiene un hash distinto, está compartido, la entrega remota queda sin resolver o la retirada no se completa, conserva los datos locales y devuelve un conflicto para revisión.

La caché global de fotos, los estilos del diseño, las fuentes, los motores y los medios de otros posts no pertenecen a la purga de una pieza.
