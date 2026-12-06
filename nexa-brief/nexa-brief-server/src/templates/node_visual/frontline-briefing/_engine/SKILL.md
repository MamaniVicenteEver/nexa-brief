# Frontline · cómo producir un video nuevo

Para cualquier persona o IA que arme un video con este diseño. Antes de empezar, leer `FRONTLINE.md` (motor) y `BIBLIOTECA.md` (recetas y beats). El video demo `../assets/story.json` es el ejemplo completo: 48 escenas, 79 planos, 265,9 s.

## 1. Proyecto

1. Crear la carpeta del video (en el perfil, `productions/node_visual/<id>/`) con:
   - `index.html` copiado de la plantilla (`../index.html`): ya carga el motor por su ruta pública `/api/v1/explainer/files/bundled/node_visual/frontline-briefing/_engine/player.js`.
   - `assets/config.json` igual al de la plantilla.
   - `assets/art/` con las láminas que se usen (copiar las del demo y añadir nuevas) y su `_art.json`.
   - `assets/song.mp3` con la música (y su licencia).
2. Nunca editar el motor desde un proyecto: si falta una pieza, se añade al motor como componente con su demo en el Showcase.

## 2. Guion con tiempos de la música

1. Escuchar la pista y marcar los golpes: cada corte de escena cae en un golpe o en un cambio de frase. Anotar los tiempos absolutos (segundos).
2. Escribir `assets/story.json` (esquema `schema/story.schema.json`): una escena por tramo, sin huecos.
3. Elegir la receta según la función de la escena:
   - contexto geográfico, avances, batallas → `globe_sequence` (territorio, emblemas, fichas, flechas, paneles de archivo);
   - momentos de ciudad, ejército, defensa → `stage_sequence` (telón `dio-*` + títulos 3D, banderas, paneles, humo, cohetes, ciudad);
   - plano urbano real con calles y río → `city_plan`. Consulta [MAPAS.md](MAPAS.md) para preparar el recorte, elegir su época y pasar `data.streetMap`;
   - golpes cortos de música → `footage`, `bars_title`, `sunburst_title`, `stencil_collage`, `emblem_stamp`;
   - aperturas y cierres → `insignia`, `finale`.
4. Patrón del video de referencia: apertura con insignia, globo desde el espacio, tinta roja que avanza, paneles de batalla con fecha, maquetas con rótulo tecleado, cifras en pantalla, montajes de archivo de 1 a 2 s por plano, títulos de barras o rayos en los golpes fuertes y final en sepia.
5. Transiciones (`in` de cada escena): `fog` y `clouds` para entrar o salir del globo, `cloth` y `bars` para escenas de cartel, `flash` en explosiones, `dip` para cambios de capítulo, cortes secos dentro del archivo.
6. Subtítulos en `captions.items` (frases cortas, máximo 2 líneas). Los datos históricos deben ser verificables: fechas, cifras y nombres con fuente. No inventar personas reales.

## 3. Cámara de globo

- `dist` 120 a 240 = planeta entero; 20 a 40 = país; 3 a 8 = región con fichas legibles.
- `tilt` 0 mira desde arriba; 70 a 86 se acerca al horizonte para los paneles de batalla. Con paneles altos sumar `oy` 0.3 a 0.5 para que entren enteros.
- Para un panel: poner el objetivo de cámara 1° de latitud al sur del panel, `dist` 4 a 6, `tilt` 82 a 86.
- Encadenar tramos con `ease: inOut` y dejar `linear` en los tramos de deriva.

## 4. Construir y revisar

```bash
python3 _engine/kit/build_scene.py assets/story.json --check   # valida
python3 _engine/kit/build_scene.py assets/story.json           # escribe assets/scene.json
```

- Vista previa: `index.html?t=<s>` congela un cuadro; `?aspect=9x16` para vertical; `?mute`.
- Hoja de control: `node _engine/tools/capture.cjs <url index.html> <carpeta> "0.5,2.5,…" [16x9|9x16] [960]` y luego `python3 _engine/tools/contact_sheet.py <carpeta> <salida.jpg>`.
- Revisar en cada escena: textos tapados o cortados (sobre todo al final de cada escena y en vertical), paneles completos, flechas visibles, tiempos de los cortes con la música.
- Si en vertical se corta un rótulo lateral, añadir a la escena `"portrait": {"fovScale": 1.7 a 2.5}` (globo y maqueta) o `{"width": 1800 a 2200}` (pantalla).
- En el globo, las fichas (`tag`) deben quedar más cerca de la cámara que los paneles: si un panel está delante de una ficha, la tapa. Poner los paneles en una fila detrás.

## 5. Arte nuevo

- Prompts en `kit/arte/` (estilos + lotes). Generar en la máquina local con `kit/arte/gen.sh <id>` (Codex `gpt-6.1-terra`, xhigh); en el servidor el image_gen está bloqueado.
- `python3 _engine/tools/prep_art.py <raw> assets/art` convierte a WebP y escribe `_art.json`.
- Revisar cada imagen: sin texto, sin símbolos extremistas reales, sin parecido con personas reales, manos correctas.

## 6. Entrega

- `licencias.json` y `LICENCIAS.md` del video (música, imágenes, mapas, fuentes).
- `publish.json` v2 completo antes de dejarlo en Preparación.
- Sin grabar ni publicar sin pedido explícito.
