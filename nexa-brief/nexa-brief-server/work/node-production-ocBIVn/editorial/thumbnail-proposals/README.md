# Propuestas de miniaturas y captura · NodeVisual

Son borradores editoriales y selección de recursos, sin aprobación humana ni capturas A/B/C. No prueban derechos ni autorizan publicación. Se conserva el primer plano original (`preserve_opening: true`); no hay que aplicar `apply_opening` a los cortes. Confirmar que la ruta de guardado elegida respeta esa bandera en el servidor activo.

## Propuestas concretas

| Corte | A: solo texto | B/C: imagen propuesta | Evidencia y limitación |
|---|---|---|---|
| URSS | NI UN PASO / ATRÁS | `assets/media/leader-1942.webp`, a la derecha | Inventario atribuye dominio público según Commons; retrato de Stalin, con contexto y derechos por revisar. Como alternativa menos centrada en el líder, `assets/art/workers-full.webp` es lámina generada registrada como propia, pero no está en `assets/media`. |
| EE. UU. | TIERRA DE / LOS LIBRES | `assets/media/leader-1933.webp`, a la derecha | Inventario atribuye dominio público según Commons; retrato de Roosevelt por Elias Goldensky, con derechos por revisar. Alternativa temática `assets/art/liberty-full.webp`, lámina generada registrada como propia, fuera de `assets/media`. |
| Campaña | CAMPAÑA / FICTICIA | `resources/siluetas/png/person-stand-shield.png` del perfil, no dentro del proyecto | Existe y figura como propia en licencias de la campaña. Precisa preparación de una composición legible y recurso en `assets/media` antes de activar B/C; no se ha hecho. Mantener «ficticia» visible. |

Los JSON de esta carpeta son copias de las propuestas editoriales con las rutas de retrato existentes en B/C; mantienen A seleccionado y la revisión de imagen como `alternativa`. Para la campaña usar el JSON original de la carpeta superior, que mantiene B/C sin imagen. Ninguno de estos archivos debe interpretarse como portada aprobada. Verificar los enlaces de licencia y elegir visual antes de publicar.

## Contrato técnico y puente

El modelo `PublishPackage` v2 acepta `thumbnail.text_only` (lines, highlight, pair_title), `with_image` (text, image, composition, pair_title, image_side, image_review), `tabloid` y `chosen` (`text_only`, `with_image`, `tabloid`). `image` es el nombre de archivo en `assets/media`, no una ruta arbitraria. `opening_specs()` primero exige `<design>.introv1` en el catálogo del kit; A usa esa intro, B requiere además `<design>.introv2` y archivo existente, y C usa `common.tabloid`. El renderer de captura es el del kit, con componente y parámetros; una escena del Showcase propio no se convierte automáticamente en intro de ese kit.

`service.py` evita `apply_opening()` cuando `preserve_opening` es true. Eso permite conservar el montaje, pero no hace que existan capturas. Para integrar sin reescribir el corte se necesita un adaptador de captura compatible con el catálogo de intros y la ruta de medios, o intros registradas en el kit: comprobar que cada A/B/C devuelve un spec, que la imagen elegida se resuelve dentro de `assets/media`, que la captura aislada produce PNG/WebP y firma vigente, y que guardar/escoger la miniatura deja idénticos `scene.json` o `timeline.json` y el inicio del video. En especial, no pasar `assets/art/...` al campo `image`: el contrato actual lo busca bajo `assets/media/`.

## Comprobación del modelo

Desde `nexa-brief-server` con su entorno Python:

```sh
.venv/bin/python - <<'PY'
import json
from pathlib import Path
from src.core.explainer.publishing.package import PublishPackage
p = Path('../../nexa-brief-IA/node-production-stage/editorial')
for name in ('thumbnail-proposals/sovereign-reel.json', 'thumbnail-proposals/sovereign-usa.json', 'promo-silhouette-campana.json'):
    PublishPackage.model_validate(json.loads((p / name).read_text()))
    print(name, 'OK')
PY
```

La validación de modelo pasó para los tres. No valida el catálogo de intros, las imágenes, la captura, los derechos ni la revisión editorial. Para grabación siguen pendientes los controles de motor, sonido real, formatos y revisión humana; la atribución CC BY 4.0 de «Undaunted» solo se incluye si es la pista realmente usada.
