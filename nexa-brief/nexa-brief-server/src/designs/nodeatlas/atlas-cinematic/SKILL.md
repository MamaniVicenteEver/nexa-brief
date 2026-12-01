# Atlas Cinemático

Usa el diseño con ID atlas-cinematico para narrar una historia geográfica verificable.
Solicita las instrucciones de la etapa actual por MCP y usa los parámetros del catálogo
para el estilo y formato elegidos. El diseño usa una voz narradora y escenas atlas-v1.

El contrato del flujo está en [flow.json](agent-flow/flow.json). Consulta las guías de
[investigación](agent-flow/prompts/research.md), [guion](agent-flow/prompts/script.md),
[medios](agent-flow/prompts/media.md) y [escenas](agent-flow/prompts/scenes.md).
El backend resuelve las reglas de publicación y entrega sus instrucciones en la etapa correspondiente.

Los hechos tienen IDs fact-… enlazados a fuentes. Usa esos IDs para las cifras
en pantalla. Después de entregar el guion, el servidor prepara voz y transcripción.
Ancla la escena a palabras verificadas de esa transcripción y usa IDs de los medios
entregados. El motor valida y prepara la escena para 16:9 y 9:16.
