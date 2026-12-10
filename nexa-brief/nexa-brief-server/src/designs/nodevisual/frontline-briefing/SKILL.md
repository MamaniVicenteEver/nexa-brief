# Frontline · producción por MCP

Frontline compila archivos de datos en el reproductor canónico. Usa el catálogo de NodeVisual para crear un trabajo y consulta las instrucciones de cada etapa antes de enviar investigación, guion, medios, escenas y borrador editorial. Las decisiones creativas se entregan como texto y JSON. El servidor prepara voz, compone y valida ambos encuadres.

Se elige el idioma al crear el trabajo. `en-US` es el predeterminado y `es-419` es la edición en español de Latinoamérica. Mantén ese idioma en la narración, las piezas, los subtítulos y los metadatos. El frente editorial puede reutilizar los mismos IDs de medios en el plan de la otra edición, cargándolos para ese trabajo.

Abre la revisión con la vista previa. Para una serie, conserva el acabado y guarda las fuentes, el plan de escenas y los créditos por episodio.

Para un sector urbano, usa el tipo de plano `city_plan` de la ficha `layers.shape-streets`. El contrato de escenas muestra un ejemplo y recursos ya preparados. Elige la sombra de `0.65` a `0.75`, delimita el recorte con `map.bbox` o utiliza `map.resource_id` y conserva la época indicada por la fuente.

Hay dos formatos de plan. `documentary` es el documental narrado de 2 a 10 minutos que termina en `finale` o `sets.victory`. `trailer` es una apertura o adelanto de 30 a 150 segundos guiado por la música: admite cortes desde 0,25 s, pide `music` de la biblioteca y no exige cierre fijo. La música se mezcla con la voz y baja bajo la narración; `snap_cuts` acerca cada corte al golpe más cercano en pistas percusivas.

Los medios usan prefijos por función: `arc-` fotos y documentos, `bg-` fondos de cuadro completo, `cut-` figuras con transparencia y `vid-` clips. Un clip de archivo se pide con la URL de la película completa (Wikimedia Commons, Internet Archive, Pexels o Pixabay) y la ventana `start_seconds`–`end_seconds` de hasta 20 s; el servidor descarga cada película una vez por episodio, quita las bandas negras y prepara el clip. En el plano `archive`, `start` elige el segundo dentro del clip y `place` agrega el sello de año y lugar. Si el asistente genera imágenes, las sube con `v2_request_media_upload` y las entrega con `upload_id` marcadas como reconstrucción.

