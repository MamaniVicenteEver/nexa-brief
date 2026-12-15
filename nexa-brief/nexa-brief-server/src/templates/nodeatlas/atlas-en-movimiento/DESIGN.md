# Atlas en Movimiento · identidad visual

ID `atlas-en-movimiento` · NodeAtlas. Mapas tácticos, territorios, rutas, unidades y rótulos explican los hechos. Cada estilo tiene sus propios colores, tipografías y parámetros de piezas en [engine/tactico/estilos](engine/tactico/estilos/index.json).

| Estilo | Dirección visual | Selección |
|---|---|---|
| `v4-atlas` | Archivo, tintas cálidas y rótulos para unidades, flechas y lugares | Predeterminado |
| `v2-mando` | Letra condensada, datos monoespaciados, retícula y rojo sobrio | `estilo: v2-mando` |
| `v3-cine` | Serifa grande, poco texto, velos oscuros y bandas de cine en 16:9 | `estilo: v3-cine` |
| `clasico` | Apariencia histórica; algunas piezas conservan valores propios | `estilo: clasico` |

Los cuatro registran móvil y escritorio. Clásico no ofrece siete rótulos exclusivos de las variantes V2/V3/V4. Consultar el estilo y componente efectivo desde Showcase y la [guía de producción](../../../../docs/estilos-produccion.md); cada JSON aporta colores, tamaños y opciones.

### Colores y fuentes declarados por estilo

| Estilo | Tinta principal | Acento | Fondo / panel | Fuentes declaradas |
|---|---|---|---|---|
| `v4-atlas` | `#F4F1E9` | `#DA3B2C` | `#0B0E10` / `#0A0D0F` | Archivo para título, texto y datos |
| `v2-mando` | `#EEF1F3` | `#C8372D` | `#0B0E10` / `#0B0F12` | Barlow Condensed para título y texto; IBM Plex Mono para datos |
| `v3-cine` | `#FFFFFF` | `#8EC3E6` | `#0B0E10` / `#050708` | Instrument Serif para título; Instrument Sans para texto y datos |
| `clasico` | `#F4F1E9` | `#DA3B2C` | `#0B0E10` / `#0A0D0F` | Archivo declarado; las piezas históricas pueden conservar literales propios |

Estos son valores declarados por los JSON del índice. La ficha de cada componente y las sobreescrituras de escena determinan la apariencia final. El sistema usa `col(spec)` y `txt(ruta)` para resolver roles de color y texto; consulta [el contrato de estilo](engine/tactico/ESTILO.md) para tamaños, peso y ajustes.

**Portada y miniatura, propuesta:** encuadrar un mapa reconocible, destacar una región o ruta y poner un título corto con la familia y acento del estilo seleccionado. **Intro y promo:** usar `intro.title` y las piezas del [menú visual](MENU-VISUAL.md), conservando los tiempos de la escena y el estilo elegido. Revisar lectura, recorte del mapa y zonas seguras en cada orientación; las cajas y tiempos promocionales específicos aún no están verificados.

## Referencia de demo registrada

[póster de demo](assets/thumbnails/poster.jpg). La pieza refleja el tema y la configuración de esa demo. Para una nueva portada, conserva el lenguaje visual del diseño y ajusta los contenidos y el encuadre al encargo.

## Puntos clave

- Destaca una región o ruta reconocible y conserva referencias geográficas que ayuden a leer el mapa.
- Elige el estilo según la pieza: V4 evoca archivo, V2 usa una retícula táctica y V3 reduce el texto.
- Comprueba la compatibilidad de las piezas con el estilo elegido, especialmente en Clásico.
