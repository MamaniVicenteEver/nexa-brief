# Biblioteca de miniaturas de Nexa Brief

Abre [index.html](index.html) para explorar las tarjetas. Pulsa una para ampliar, revisar a 320 px y editar sus campos. Los cambios de la sesión se guardan con **Descargar JSON**. Para recuperarlos, elige **Importar JSON**. Prueba [ejemplo.json](ejemplo.json) para convertir la portada vertical de Waterloo en una de Trafalgar.

## Categorías y ejemplos

Las 30 plantillas se agrupan en [NodeAtlas](index.html#nodeatlas), [Nodeconomy](index.html#nodeconomy) y [Contraste](index.html#contraste). En **Inicio** aparecen primero las tres destacadas. El número de cada tarjeta identifica su JSON.

- **28 · NodeAtlas**. [Conquistador y mapa](miniatura28.json) une un mapa opaco con un personaje recortado. El papel, el título, el sello y la fecha se dibujan por separado. La muestra de Alejandro usa una recreación y un territorio aproximado basado en un [atlas histórico](https://commons.wikimedia.org/wiki/File:Map-alexander-empire.png). Sustituye el mapa y comprueba el [periodo de la campaña](https://www.uh.edu/honors/human-situation/survival-kit/study-aids/hellenistic1.pdf#page=6) para cada episodio.
- **29 · Nodeconomy**. [Rostro y titular](miniatura29.json) incluye tres ejemplos. Pulsa **Chips**, **Aranceles** o **Energía** para cambiar las dos líneas, el fondo y el rostro conservando tus colores y firma. Son recreaciones editoriales. Elige una figura cuya relación con el tema esté documentada en el guion. La propiedad `marca` acepta `"logo"` (predeterminado, con el símbolo del canal), `"texto"` (usa `textos.marca`) o `"ninguna"`. Deja `textos.linea2` en `""` si basta una línea.
- **30 · Contraste**. [Dos épocas, un rostro](miniatura30.json) combina dos archivos independientes a partes iguales. La muestra representa a una persona ficticia en dos ambientes. Para otro episodio, prepara las dos imágenes juntas y sigue `guia.seleccionPareja`. Comprueba a 320 px que ambas mitades se entiendan incluso al ocultar el titular. El editor avisa si se conserva una sola imagen de muestra. El motor devuelve ese aviso en `canvas.dataset.avisoPareja`. Comprueba manualmente que el contenido sea comparable y que la unión coincida.

## Elegir una composición

Un sistema puede leer [catalogo.json](catalogo.json) y filtrar `plantillas` por `categoria`, `formato`, `familia` y las imágenes disponibles. Cada ficha describe la composición, cuándo usarla y cuándo evitarla. `recortesConTransparencia` indica qué imágenes necesitan siluetas con canal alfa. La propiedad `archivo` señala la receta que corresponde al ID elegido.

Cada `miniaturaN.json` contiene la resolución, los datos de ejemplo y las capas en orden de dibujo. En una caja, los cuatro números expresan izquierda, arriba, ancho y alto en porcentajes del lienzo. En una imagen, `foco` controla el encuadre horizontal y vertical entre 0 y 1. Las capas de puntos y topónimos de los ejemplos 9 y 10 se ajustan al mapa de muestra. Si cambias de región, actualiza también las posiciones en la receta.

## Guía para el agente

Abre una tarjeta y elige **Guía del agente**. El filtro **Selección 23–27** reúne las cinco propuestas anteriores.

1. Elige una ficha en `catalogo.json` según el guion, el formato y los recursos disponibles. Abre su `archivo` y lee `guia`. El botón **Catálogo JSON** descarga todas las guías con los datos de ejemplo y las paletas originales.
2. Para cada clave de `datos.imagenes`, lee la clave homónima de `guia.imagenes`. Sustituye los términos entre corchetes de `consulta` por datos del episodio. Comprueba `buscar`, `encuadre`, `fondo` y `descartarSi` antes de elegir. Si `transparenciaObligatoria` vale `true`, comprueba el canal alfa sobre un fondo de contraste. El campo `espejoHorizontal` describe la transformación que aplica el motor.
3. `tamanoObjetivoPx` expresa el ancho y alto de destino aproximados. Busca suficiente resolución para cubrir el recorte. Los archivos de muestra ilustran la composición. Para un episodio documental, comprueba el origen, la fecha y los derechos de los materiales que uses. Identifica las recreaciones como tales.
4. Rellena `datos.textos` siguiendo `guia.textos`. Cuenta los caracteres visibles, incluidos espacios y signos. Los asteriscos de color quedan fuera del recuento. Conserva la paleta recomendada. Consulta `guia.colores` si necesitas cambiar el contraste.
5. Revisa `guia.adaptacion` y `guia.comprobarA320px`. Comprueba también el encuadre ampliado. Si falla la lectura, acorta el titular o selecciona una imagen más adecuada.

Cada receta contiene `datos`, `capas` y `guia`. **Descargar JSON** guarda los campos de `datos` directamente en la raíz junto a `guia`. El importador admite las dos estructuras. El motor toma su composición y su guía de la receta de la biblioteca.

## Colores predeterminados

Omite `colores` para conservar la paleta de la plantilla. Si envías solo una clave, las restantes mantienen sus valores. Un color ausente, vacío o nulo conserva el valor original. Usa `#RRGGBB` para los cambios. En la tarjeta, **Restaurar solo la paleta** conserva tus textos, fotos, firma y encuadres.

## Pasar datos

Conserva el ID de la ficha. Envía las claves de `textos`, `imagenes` y `colores` que quieras sustituir. Los demás valores proceden de la receta. El acento se aplica a las palabras entre asteriscos. Usa colores de seis cifras y una ruta relativa al índice, una URL con CORS o una imagen en formato Data URL. El selector de archivos de la tarjeta incorpora la imagen al JSON que descargues.

```json
{
  "id": "miniatura3",
  "textos": { "titular": "CHINA ASCIENDE" },
  "imagenes": { "fondo": "imagenes/marcha.webp" },
  "colores": { "texto": "#fff8ea", "acento": "#ce2020" }
}
```

Ejemplo de firma en texto con la paleta de Nodeconomy y los recursos de la muestra de aranceles.

```json
{
  "id": "miniatura29",
  "marca": "texto",
  "textos": { "marca": "NODECONOMY", "linea1": "¿QUIÉN PAGA", "linea2": "LOS ARANCELES?" },
  "imagenes": { "fondo": "imagenes/economia-puerto.webp", "personaje": "imagenes/trump.webp" }
}
```

Ejemplo de Contraste sin titular. Los ejes X e Y indican qué porcentaje del espacio sobrante se recorta antes de la zona visible. Con una imagen de 8:9 ajustada al tamaño de la mitad, aumenta el zoom de 1 a un máximo de 3 para desplazar el encuadre. Si usas dos fotos completas de 16:9 con el rostro centrado, empieza por estos valores.

```json
{
  "id": "miniatura30",
  "textos": { "titular": "" },
  "imagenes": { "izquierda": "imagenes/retrato-ayer.webp", "derecha": "imagenes/retrato-hoy.webp" },
  "encuadre": {
    "izquierda": { "x": 0, "y": 50, "zoom": 1 },
    "derecha": { "x": 100, "y": 50, "zoom": 1 }
  }
}
```

En la página, el método `NodeAtlas.crear(datos)` devuelve una promesa con el canvas a resolución completa. Para reutilizarlo en otra página del mismo directorio, carga `galeria.css` y `motor.js` y sirve los archivos por HTTP. Con la receta ya cargada puedes llamar a `NodeAtlas.render(plantilla, datos)` con el ID y los campos que quieras cambiar.

```js
const datos = await fetch('ejemplo.json').then(respuesta => respuesta.json())
const canvas = await NodeAtlas.crear(datos)
document.body.append(canvas)
```

## Actualizar el paquete

Al servir la carpeta por HTTP, la página lee los JSON y las imágenes directamente. Para probarlo desde esta carpeta, ejecuta `python3 -m http.server 8080 --bind 127.0.0.1` y abre `http://127.0.0.1:8080/`.

La apertura por doble clic utiliza `portatil.js`, una copia generada de los datos y las imágenes para los navegadores que restringen la lectura de archivos locales. Después de modificar las recetas, las imágenes o el catálogo en disco, ejecuta `node empaquetar.mjs` para actualizar esa copia. Los cambios que importes con el botón de la galería se muestran directamente.

Consulta [recursos.json](recursos.json) para ver el origen de las fotografías, ilustraciones, obras y mapas. Las licencias de las tipografías están en [fuentes](fuentes/).

