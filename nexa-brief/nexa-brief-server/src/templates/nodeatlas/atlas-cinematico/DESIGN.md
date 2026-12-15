# Atlas Cinemático · identidad visual

ID `atlas-cinematico` · NodeAtlas. Videos geográficos con globo 3D, cámara, mapas, rótulos y capas. La apariencia del mapa se configura por look; la escena y sus componentes aportan texto, colores, encuadre y tiempos.

Los looks documentados en [ESCENA.md](_atlas/ESCENA.md) son `satelite-realista`, `satelite-etiquetado`, `satelite-noticiero`, `oscuro`, `claro`, `politico`, `historico-papel` y `espacio`. Los valores están en [_atlas/looks](_atlas/looks/). Un cambio se inicia en `t`, interpola números y colores durante `dur` y conmuta booleanos a mitad. El episodio puede definir sus propios rótulos y superposiciones.

El noticiero usa además el look `noticiero-globo`, con proyección de globo, fondo `#02040a` y cielo `#020510`; sus parámetros están en [noticiero-globo.json](_atlas/looks/noticiero-globo.json). `tactico.json` es un recurso histórico que la prueba del productor rechaza como look del catálogo actual. La apariencia del HUD de noticias se selecciona aparte en la [ficha del noticiero](../resumen-geopolitico-demo/DESIGN.md).

**Miniatura y portada, propuesta:** elegir un look y una región claramente identificable, conservar la iluminación y los colores del look, y dar prioridad al titular y al territorio. **Intro o promo:** usar cámara y overlays del catálogo, conservando el movimiento del globo. Consultar [guía de producción](_atlas/PRODUCIR.md) y [catálogo de componentes](_atlas/components.json). Los tamaños, fuentes, zonas seguras y tiempos de una pieza promocional se deben resolver para los componentes y formatos elegidos y revisar visualmente.

## Referencia de demo registrada

[póster de demo](../atlas-economias-demo/assets/thumbnails/poster.jpg). La pieza refleja el tema y la configuración de esa demo. Para una nueva portada, conserva el lenguaje visual del diseño y ajusta los contenidos y el encuadre al encargo.

## Puntos clave

- Elige un look y una región reconocible, conservando la iluminación y los colores del look.
- En intros y promociones, utiliza la cámara y las capas del catálogo para mantener el movimiento del globo.
- Revisa las zonas seguras, fuentes y tiempos de cada pieza y formato.
