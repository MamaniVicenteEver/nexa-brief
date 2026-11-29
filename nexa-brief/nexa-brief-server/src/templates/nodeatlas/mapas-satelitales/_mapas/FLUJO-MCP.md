# Flujo MCP · Mapas Satelitales

Esta plantilla produce escenas cartográficas para el motor existente. El adaptador traduce el plan del asistente a `scene.json`; no copia ni modifica el motor. La documentación de las cuatro entregas está en `mcp/investigacion.md`, `mcp/guion.md`, `mcp/medios.md` y `mcp/escenas.md`.

## Contrato y selección visual

- El estilo predeterminado es `dynamic`. El catálogo activo de Showcase es la fuente de verdad para `documentary` y `dynamic`; sus piezas y parámetros se consultan al preparar cada escena.
- El contrato MCP conserva sus claves históricas en español (`segmentos`, `camara`, `capas`, `lugares`, `regiones`, `satelites`, `ventanas`, `parametros`) para mantener compatibilidad con el flujo común. Las funciones y variables nuevas de implementación siguen nombres en inglés.
- Se usan las capas y transiciones del mapa, la cámara, la geografía, `proto.intro`, `proto.captions`, `map.satellite` y `proto.media-window`. El host conserva el control del cierre y de las anclas compartidas.
- La escena se valida mediante `prepare_scene` y se prepara para revisión en `16x9` y `9x16`.

## Etapas

| Etapa | Entrada y comprobaciones | Salida |
|---|---|---|
| Investigación | Markdown entre 600 y 20 000 caracteres; 3–25 fuentes verificables; al menos 8 hechos numerados y vinculados a una fuente. | Investigación y fuentes entregadas al guion. |
| Guion | Prueba corta de 2 minutos o episodio de 5–30 minutos. El guion respeta la narrativa asignada, actos en orden, tono, intensidad, pregunta final y objetivo de palabras/segmentos. El productor ejecuta `_validate_script`. | El audio y la transcripción se generan por el productor. La entrega inicia el audio en segundo plano. |
| Medios | Espera a que el audio esté listo. Se aceptan de 1 a 24 imágenes, hasta 12 por entrega, con crédito y licencia permitida. No se admiten clips. El flujo común impone los límites acumulados y elimina parámetros temporales de las URLs registradas. | Imágenes verificadas y disponibles por id; al completarse la etapa se habilita la escena. |
| Escenas | Un segmento MCP por segmento de guion y en el mismo orden. Máximo 20 movimientos de cámara y 100 capas por segmento, 100 lugares y 100 regiones. Anclas exactas de la transcripción. Showcase valida cada pieza contra el estilo. | `scene.json`, `config.json` y `overlays.json`; comienza la revisión estricta. |
| Publicación | Se entrega el paquete editorial a `atlas_publication`; los datos de publicación y miniaturas siguen las reglas compartidas de Atlas. | Archivos listos para revisión y publicación posterior. |

## Capacidades particulares

- **Capas de mapa:** posiciones, rutas, fronteras, rótulos, iconos, banderas, fotos, años, cifras y marcadores. Los campos salen del catálogo del estilo; no se aceptan tipos inventados.
- **Satélite adicional:** `satelites` admite hasta 8 imágenes aceptadas. Cada elemento usa `pieza: map.satellite`, el id lógico de la imagen y límites `[oeste, este, sur, norte]` dentro del rango terrestre, en orden creciente. El fondo mundial ya lo aporta el motor.
- **Ventana de medio:** `ventanas` es opcional; admite hasta 24 fotos con ancla presente en la voz, duración de 0.5–30 segundos y proporción `16:9`, `4:5`, `9:16`, `1:1`, `3:2` o `2:3`. No se aceptan clips, rutas ni URLs proporcionadas en el plan. El servidor obtiene la ruta y atribución del registro de licencia.
- **Licencias de imagen:** Dominio Público, CC0, CC BY, CC BY-SA, Pexels o Pixabay. La imagen debe existir en el episodio y su id/archivo deben coincidir en `licencias.json`; las ventanas además exigen crédito.
- **Límites del encuadre:** lugares y regiones usan las validaciones de Showcase y límites geográficos; los puntos propios deben estar dentro de longitud y latitud terrestres. Anclas no halladas, IDs fuera de orden, campos desconocidos y parámetros fuera del catálogo detienen la entrega.
- **Anclas de voz:** cámara y capas cuentan las ocurrencias dentro del segmento correspondiente y se guardan con el tiempo resuelto en la transcripción. Las anclas de ventanas de medios se interpretan en el contexto global del episodio.
- **Audio y medios:** `BACKGROUND_MEDIA = True` hace que el router responda con estado de procesamiento mientras termina la voz y use la entrega protegida en segundo plano para medios. El flujo no permite reservar medios hasta que la voz esté lista.

## Pruebas y alcance

Las reglas inglesas entregadas al MCP están en `src/core/agente/designs/english_guidance.py`, asociadas a la huella SHA-256 del texto filtrado de cada documento español de la carpeta `mcp/`. Al modificar uno de esos documentos, actualizar la traducción y su huella y ejecutar `test_agente_mapas_satelitales.py`. Si la huella no coincide, se muestra un aviso y la fuente vigente en español para evitar instrucciones inglesas desactualizadas.

`tests/test_mapas_satelitales.py` comprueba el catálogo real, escenas en ambos estilos y formatos, filtrado de datos internos, límites, entrega de ventanas/satélite y el tránsito de audio a medios. La prueba de guion usa la narrativa predeterminada `narrative_cinematica_v1` y valida el resultado con `_validate_script` del productor real. Las pruebas no generan voz ni publican videos.

El adaptador está registrado en la copia integrada de revisión, pero aún no está instalado ni habilitado en el servidor activo. Esta documentación no despliega la plantilla por sí sola.
