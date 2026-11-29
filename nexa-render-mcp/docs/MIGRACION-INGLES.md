# Migración del MCP al inglés

El código de la pasarela y los adaptadores se integró en los proyectos del servidor. La nueva pasarela está activa y conserva el volumen de datos. Siguen pendientes pruebas reales con voz, recursos y revisión visual.

- Los nombres de módulos, clases, configuración y herramientas v2 de la pasarela están en inglés. Las herramientas y claves v1 anteriores se conservan para clientes existentes.
- `config/limits.json` usa `daily_video_limit`, `concurrent_job_limit` y `requests_per_minute`; el lector también acepta las claves históricas y rechaza valores contradictorios.
- Los cinco diseños NodeAtlas son Noticiero, Atlas en Movimiento, Mapas Satelitales, Atlas Cinemático y Atlas Neón. Cada uno usa su propio adaptador y catálogo; las variantes de estilo, voces y personajes solo se anuncian si el diseño las implementa.
- El MCP ofrece 15 herramientas v2 en inglés y 15 herramientas v1 compatibles. La estructura de escenas y errores v2 se traduce según el diseño; IDs, parámetros nativos y texto editorial conservan sus valores.
- Las guías editoriales de Atlas en Movimiento, Mapas Satelitales y Noticiero usan traducciones inglesas asociadas a la huella del documento español. Si cambia la fuente, se muestra una advertencia con el original hasta actualizar la traducción. Algunas reglas dinámicas y mensajes del backend todavía pueden aparecer en español.
- Los scripts administrativos canónicos son `create_key.py` y `revoke_user.py`; admiten también opciones históricas. Las rutas de datos y secretos existentes se conservan hasta planificar su migración.
- Las pruebas aisladas cubren adaptadores, validaciones, seguridad, concurrencia, el SDK MCP y el enrutador ASGI. No sustituyen la comprobación real de extremo a extremo.

La recuperación ante interrupciones y sus límites se describen en [RECUPERACION-CREACION.md](RECUPERACION-CREACION.md). El flujo de cada diseño está en `nexa-brief-server/docs/flujos/`.
