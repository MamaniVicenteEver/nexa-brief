# Frontline · producción por MCP

Frontline compila archivos de datos en el reproductor canónico. Usa el catálogo de NodeVisual para crear un trabajo y consulta las instrucciones de cada etapa antes de enviar investigación, guion, medios, escenas y borrador editorial. Las decisiones creativas se entregan como texto y JSON. El servidor prepara voz, compone y valida ambos encuadres.

Se elige el idioma al crear el trabajo. `en-US` es el predeterminado y `es-419` es la edición en español de Latinoamérica. Mantén ese idioma en la narración, las piezas, los subtítulos y los metadatos. El frente editorial puede reutilizar los mismos IDs de medios en el plan de la otra edición, cargándolos para ese trabajo.

Abre la revisión con la vista previa. Para una serie, conserva el acabado y guarda las fuentes, el plan de escenas y los créditos por episodio.

Para un sector urbano, usa el tipo de plano `city_plan` de la ficha `layers.shape-streets`. El contrato de escenas muestra un ejemplo y recursos ya preparados. Elige la sombra de `0.65` a `0.75`, delimita el recorte con `map.bbox` o utiliza `map.resource_id` y conserva la época indicada por la fuente.
