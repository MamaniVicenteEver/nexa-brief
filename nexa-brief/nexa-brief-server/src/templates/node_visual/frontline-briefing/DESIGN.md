# Frontline · identidad visual

ID `frontline-briefing` · NodeVisual. Documental de mapas con globo 3D, flechas y fichas, archivo, maquetas blancas, carteles y acabado de película. La demo Berlín 1945 usa el look `archive`; cada plano puede elegir otro acabado. [Escena](assets/scene.json) · [guía del motor](_engine/FRONTLINE.md).

El registro de fuentes declara Oswald 700 para títulos y rótulos, Big Shoulders 900 para palabras gigantes, Alfa Slab One 400 para sellos de año, Black Ops One 400 para rótulos de plantilla y Open Sans 700 para subtítulos. [Fuentes](_engine/presets/fonts.json). Los colores de mapa, capas y rótulos se resuelven desde la escena o componente; identificar el valor efectivo antes de preparar una pieza.

Las transiciones incluyen `fog`, `blood`, `bars`, `cloth`, `flash`, `dip`, `whip`, `ink`, `zoom` y `crossfade`; si falta `in`, la guía indica corte directo. Los looks incluyen `archive`, `archive-heavy`, `color`, `clean` y `sepia`.

**Miniatura o portada, propuesta:** destacar un mapa, un personaje o un objeto de archivo con un titular condensado y acabado coherente con el look elegido. **Intro y promo:** combinar mapa, rótulo y un cambio de plano del catálogo. Los tamaños, zonas seguras y tiempos exactos dependen de la pieza y orientación y requieren comprobación visual.

## Puntos clave

- Combina mapas y globo con flechas, fichas y material de archivo para construir el relato.
- Elige el acabado por plano y conserva un titular condensado coherente con ese look.
- Comprueba tamaños, zonas seguras y tiempos para cada orientación.
