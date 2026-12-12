# Plantillas NODE para redes

Cuatro plantillas editables en JSON comparten un motor HTML, CSS y JavaScript. Las tres primeras muestran NODEHISTORY; V4 muestra NODETECH. El lienzo maestro es de 2560 × 1440 px. Cada red obtiene un archivo del tamaño indicado en `plataformas.json` mediante un encuadre proporcionado, sin deformar el diseño.

## Abrir la vista previa

Desde esta carpeta:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
```

Abre `http://127.0.0.1:8765/index.html`. Es necesario utilizar un servidor local porque el navegador debe cargar los JSON. Selecciona V1–V4, una plataforma y una vista. Los enlaces JPG y PNG corresponden al archivo de subida de la vista elegida: algunas vistas son simulaciones de recorte del mismo archivo. Por ejemplo, `?v=4&red=instagram&vista=perfil` abre la vista circular de V4. Los recortes son guías visuales, no una réplica exacta de la interfaz de cada red.

## Formatos y fuentes

| Red | Archivo preparado | Vistas | Alcance de la medida |
| --- | --- | --- | --- |
| YouTube | Banner 2560 × 1440 | Completo (TV), escritorio aproximado y zona segura móvil | [YouTube](https://support.google.com/youtube/answer/10456525?hl=es) recomienda 2560 × 1440; su zona segura es 1235 × 338 en el tamaño mínimo de 2048 × 1152. Aquí se escala aproximadamente a 1544 × 423. Límite: 6 MB. |
| Facebook | Portada de página 851 × 315 | Archivo completo, escritorio y móvil aproximado | [Meta](https://en-gb.facebook.com/business/learn/lessons/facebook-creator-page) recomienda JPG sRGB 851 × 315 y menos de 100 kB; mínimo 400 × 150. El recorte móvil mostrado es una simulación 16:9, no una garantía de la plataforma. |
| TikTok | Foto de perfil 1080 × 1080 | Cuadrado y círculo | [TikTok](https://support.tiktok.com/en/getting-started/setting-up-your-profile/adding-a-profile-photo-or-video) permite añadir y recortar una foto de perfil. 1080 × 1080 es una elección de trabajo, no una medida oficial obligatoria. No se presenta como banner de perfil. |
| Bilibili | Cabecera web 1920 × 300 y fondo móvil 1125 × 504 | Escritorio y móvil | [Referencia de terceros](https://toolun.com/tool/cheat-social-sizes). Son medidas orientativas: no se encontró una especificación oficial inequívoca, las fuentes difieren y la opción de fondo puede depender de la cuenta. Comprobar la pantalla de carga y el recorte antes de publicar. |
| Instagram | Foto de perfil 1080 × 1080 | Cuadrado y círculo | [Meta](https://en-gb.facebook.com/business/learn/lessons/setting-up-instagram-business-account) describe el uso de una foto de perfil. 1080 × 1080 es una elección de trabajo, no una medida oficial obligatoria. No se presenta como banner de perfil. |

En las fotos de perfil se ocultan las etiquetas pequeñas para mejorar la lectura. El archivo descargado es cuadrado; la vista circular muestra el recorte aproximado. Las zonas exteriores y etiquetas de los banners pueden quedar fuera de los recortes móviles. El usuario debe comprobar la previsualización de la propia plataforma antes de subir.

## Exportar

Requiere Node.js 22 o superior y Chrome/Chromium instalado. No requiere paquetes npm. Desde esta carpeta:

```sh
node render.mjs                         # las cuatro plantillas y todas las redes
node render.mjs 4                       # V4 para todas las redes
node render.mjs 1 3 --platform youtube  # V1 y V3 para YouTube
node render.mjs --platform facebook    # las cuatro para Facebook
```

Los archivos se guardan en `out/`, que está ignorado por Git. Cada formato se genera como PNG y JPG. El JPG de Facebook se comprime hasta quedar por debajo de 100 kB; el de YouTube queda por debajo de 6 MB. Si un PNG de YouTube supera 6 MB, utiliza el JPG. Se puede definir `CHROME=/ruta/al/navegador`. Volver a exportar después de editar JSON: la vista previa lee los cambios al recargar, pero los archivos de descarga no se regeneran solos.

## Editar una plantilla

- `plantillas/index.json` enumera las plantillas disponibles.
- `plantillas/v1.json` a `plantillas/v4.json` contienen cada nombre, canal, colores, textos, tipografías y fuentes, geometría y paneles con sus imágenes, etiquetas, filtros y encuadres. Cada panel es una entrada en `panels`.
- `plataformas.json` contiene formatos, vistas, áreas de recorte, tamaños, notas y fuentes. Para mantener la proporción, el área `source` de cada archivo debe tener la misma relación ancho/alto que su tamaño de salida.
- Las imágenes están en `img/`; las fuentes en `fonts/`. Al añadir o sustituir recursos, conserva los originales y actualiza `licencias.json` y `LICENCIAS.md`.

En `attributes`, `brand` y `topic` son los textos centrales; `accent`, `paper`, `title-color`, `box-bg`, `tag-bg` y `line-color` controlan los colores. `title-font`, `title-weight`, `topic-font`, `topic-weight`, `tag-font` y `tag-weight` deben corresponder a una entrada en `fonts`. `left-lines` y `right-lines` definen los separadores, `strip-top` y `strip-bottom` los bordes de la franja, y `rough`, `grade` y `seed` la textura y el tratamiento visual. Las coordenadas se expresan en píxeles del lienzo maestro.

Cada panel define `side`, `year` (el texto de la etiqueta), `label` (descripción) y `src` (imagen). `focus` y `zoom` ajustan el encuadre automático; `pin`, `at` e `img-h` permiten una colocación precisa. También se pueden configurar `grade`, `shade`, `tag-at`, `tag-anchor`, `connector` (longitud individual de la línea de la etiqueta) y los atributos `wash-*`. Los paneles se escriben de fuera hacia el título en el lado izquierdo y del título hacia fuera en el derecho. Tras guardar, recarga la página y revisa cada vista.
