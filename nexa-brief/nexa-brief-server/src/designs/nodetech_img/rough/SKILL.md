# Rough · publicaciones de NodeTech

Usa `image-nodetech-rough` para explicar tecnología con precisión y un lenguaje
claro. El estilo `node_tech_rough` aporta la paleta, las fuentes y los componentes
registrados para NodeTech. El diseño admite 4:5, 3:5 y 9:16.

El flujo está en `agent-flow/flow.json` y cada etapa tiene instrucciones en
`agent-flow/prompts/`. Consulta la etapa pendiente y entrega únicamente sus
resultados. Relaciona cada dato con una fuente verificable y cada medio con su
licencia y sus créditos. Señala las dudas para revisión.

El agente que se comunica con el MCP dirige la investigación, la redacción y
la composición. Solicita las instrucciones de cada etapa y entrega el resultado
por la herramienta correspondiente. El backend valida los datos, conserva el
estado y ejecuta las operaciones de render y revisión. Cuando se pidan varias
noticias, prepara un post por noticia salvo que se solicite un carrusel conjunto.
