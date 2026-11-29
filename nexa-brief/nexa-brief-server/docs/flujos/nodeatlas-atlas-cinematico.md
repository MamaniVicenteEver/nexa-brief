# Flujo MCP de Atlas Cinemático

## Alcance

Atlas Cinemático se habilita en `node_atlas` con el adaptador `atlas_cinematico`. Usa el motor Atlas y el contrato de escena `atlas-v1`. El adaptador no comparte el flujo HUD del noticiero: las escenas cinematográficas se organizan con cámara, capas geográficas y, si el guion lo necesita, retratos persistentes.

## Opciones del pedido

- Duración de prueba: 2 minutos. Producción normal: 5 a 30 minutos.
- Look inicial: cualquiera de los looks declarados por el catálogo del motor; el predeterminado es `satelite-realista`. También se permiten cambios de look durante el relato.
- Voz: Orus por defecto o Sulafat. La elección se conserva en el pedido y se vuelve a leer al recuperar la síntesis.
- Personajes: no aplica. El diseño es narrado y no usa presentadores animados.
- Medios: al menos una imagen real con autor, licencia y atribución; no admite clips. Las banderas proceden del paquete local con su licencia MIT incluida.

## Etapas

1. **Investigación.** El asistente entrega una tabla con columnas `id | afirmación verificable | valor numérico | unidad | año/período | alcance | URL`. El valor usa decimal con punto y sin separadores de miles; `—` representa un hecho cualitativo. La URL debe coincidir con una fuente recibida. La validación exige al menos ocho hechos, dos por minuto objetivo y tres fuentes.
2. **Guion.** Los segmentos conservan el contrato narrativo del perfil de NodeAtlas. Cada uno incluye `act`, `tone`, `intensity`, `delivery_note`, `chapter`, `fact_ids` y `visual_intent`; `on_screen_question` se conserva cuando el acto final lo requiere. El servidor vuelve a comprobar longitud, estructura, tonos y referencias antes de sintetizar.
3. **Voz y transcripción.** El host usa el perfil de voz de Atlas, la voz elegida y el modelo TTS configurado. Comprueba coincidencia de voz y WER; luego produce transcripción por palabra para que las anclas sean reales. Una recuperación usa la misma voz guardada.
4. **Medios.** El host descarga y registra imágenes, licencias y créditos. Las referencias posteriores son IDs, no rutas; las banderas se resuelven desde el conjunto local autorizado.
5. **Plan visual.** El asistente entrega un plan por segmento: claves de cámara, piezas del catálogo, anclas, cambios de look, lugares, regiones y datos verificados. El host valida cada componente y parámetro contra el catálogo, construye la escena `atlas-v1` y ejecuta el comprobador oficial Atlas.
6. **Revisión.** La revisión estricta inspecciona cuadros en 16:9 y 9:16, comprueba que el canvas del escenario dibuje contenido, y bloquea errores de JavaScript, cuadros vacíos o capas que tapen el HUD. Si pasa, el pedido continúa a publicación.
7. **Publicación.** El adaptador usa el paquete v2 compartido de Atlas para títulos, tres variantes de miniatura, descripción, etiquetas, capítulos, fuentes y créditos. La herramienta deja preparado el paquete; no sube contenido a redes.

## Extensiones del plan

El catálogo admite capas de mapa, trayectos, etiquetas, métricas, cámara, cambios de look y HUD. El plan también puede elegir apertura `atlas.introv1`/`atlas.introv2`, subtítulos, cierre `atlas.outrov1`/`atlas.outrov2`, animaciones de entrada y salida, banderas locales y retratos persistentes. Una entrada de `datos` contiene únicamente `id` y `fact_id`. El host copia `value`, `unit`, `year`, `scope` y `source` del hecho guardado en `research.json`; rechaza metadatos añadidos por el plan y hechos sin valor numérico estructurado. Las métricas numéricas deben referirse al dato y coincidir con su valor y unidad. Las anclas por segmento se resuelven a segundos de la transcripción antes de entregarlas al motor, para que una frase repetida no apunte a otro segmento. Esto conserva el vínculo con la investigación; no sustituye la verificación de la fuente original.

Para imágenes, se indica `{"medio":"id_entregado"}`. Para banderas, `{"bandera":"US"}` usa el SVG local de dos letras ISO y guarda el aviso de licencia junto al episodio. No se aceptan rutas de archivo en el plan.

## Límites conocidos

- El MCP produce un episodio validado y su paquete de publicación; la grabación/exportación y el envío a una plataforma siguen siendo operaciones separadas del flujo MCP.
- El comprobador valida geometría, anclas, datos, fuentes y medios. La cobertura de teselas satelitales y de relieve depende de la región y de la caché disponible; una región nueva puede requerir preparación antes de exportar.
- El perfil de voz de este diseño ofrece español latinoamericano. No se habilitan idiomas adicionales hasta que el motor tenga perfiles de voz y contratos narrativos para ellos.
- La revisión visual requiere que el servidor local pueda cargar el reproductor Atlas y los recursos de mapa. Un fallo de recursos bloquea la aprobación y requiere corregir la escena o preparar la cobertura.

Los seis archivos administrativos y de etiquetas viven en `nodeatlas/atlas-cinematico/_atlas/data/geo`. En la copia de revisión, el generador admite `geo build --data-dir <directorio>` y produce también las etiquetas de países `labels-admin0.geojson`. Las operaciones `geo resolve`, `geo scene` y `geo list` aceptan la misma opción; sin ella se conserva el directorio histórico. La preparación de Cinemático indica explícitamente el directorio de su motor al resolver una escena. La construcción descarga datos externos, por lo que debe ejecutarse de forma explícita y comprobar sus fuentes y cobertura antes de una producción.

## Estado de validación

La copia integrada pasó las pruebas Python del adaptador, incluidas la compilación de datos desde un hecho estructurado, la clasificación nativa y el rechazo de animaciones mal formadas. La suite Node del motor pasó 94 pruebas en un sandbox con los GeoJSON del servidor y una escena y créditos de ejemplo copiados a `/tmp`. La resolución de una escena temporal encontró la región real `US-TX`. La prueba del generador usa geometría sintética y no verifica una descarga real. Sigue pendiente una comprobación visual de un episodio real en ambos formatos, con voz seleccionada y paquete de publicación v2. Las pruebas y el comprobador no sustituyen esa validación visual.
