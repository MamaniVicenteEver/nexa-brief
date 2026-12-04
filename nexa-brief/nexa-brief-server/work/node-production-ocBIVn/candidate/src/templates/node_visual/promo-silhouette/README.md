# Silhouette Sequence (`promo-silhouette`) · motor Stencil

Plantilla de secuencia de créditos en siluetas planas, a dos tintas y un acento. Réplica de la estructura, los tiempos y el tipo de movimiento del video de referencia (113,9 s, 34 escenas). Sirve para presentar personas, equipos, propuestas o cierres: créditos de una producción, presentación de una candidatura, cierre de campaña, informe institucional.

El motor **Stencil** es nuevo y no depende de otros motores del repo. Todo lo que cambia entre un video y otro está en JSON.

## Documentos (leer en este orden)

| Documento | Para qué |
|---|---|
| `README.md` (este) | Qué es, cómo se ve, esquema de los JSON y parámetros de URL |
| `DESIGN.md` | **Estándar visual obligatorio**: color, forma, composición, movimiento, tipografía, ritmo y lo que nunca se hace |
| `COMPONENTES.md` | **Cómo crear un componente nuevo**: contrato, paso a paso, kit, errores frecuentes y lista de aceptación |
| `SILUETAS.md` | **Siluetas de imagen (PNG sin fondo)**: personas, bustos, vehículos y objetos; cómo se crean con Codex, se procesan, se guardan en el perfil y se usan |
| `components/_plantilla.js` | Archivo de partida para un componente nuevo (no se carga) |

## Cómo se ve

```text
preview.html                       vista previa con controles y música: video, tema, formato, sonido, escenas, repetir una escena
index.html                         demo de 114 s, tema noir-crimson
index.html?theme=red-black         mismo video en rojo y negro
index.html?theme=white-black       blanco y negro
index.html?timeline=examples/campana-rojo-negro.json
index.html?timeline=examples/institucional-blanco-negro.json
index.html?t=45.5                  un cuadro fijo (para capturas y QA)
index.html?format=9x16             vertical (experimental, ver más abajo)
index.html?controls=1              se engancha al reproductor de Nexa (_tools/player/bridge.js)
index.html?audio=/musica/<id>/<archivo>.mp3  reloj por audio (si no carga, sigue con el reloj interno)
index.html?lib=<url>               otra biblioteca de siluetas (por defecto config.json → library.base)
index.html?scene=s13-tunnel        repite una sola escena (por id o por tipo de componente)
index.html?loop=1                  repite el video entero
index.html?autoplay=0              no arranca solo
qa.html                            recorre todos los cuadros: errores, determinismo, colores fuera del tema, otra tipografía, filtros, imágenes fuera de la biblioteca
```

Para probar: `python3 serve.py --bind 0.0.0.0 --port 8799` dentro de esta carpeta y abrir `http://<servidor>:8799/preview.html`. `serve.py` publica en el mismo origen la plantilla, la biblioteca de siluetas del perfil (`/biblioteca/siluetas/`) y la música del perfil (`/musica/`). Sin la biblioteca, el motor dibuja las figuras vectoriales de respaldo.

## Archivos

```text
index.html                 cargador: kit, núcleo y arranque
engine/kit.js              funciones de dibujo puras (SVG): curvas, polígonos, estrellas, emblemas, figuras por pose, circuitos
engine/core.js             reloj, escenas, transiciones, créditos, temas, formatos, puente del reproductor
components/*.js            28 componentes de escena (uno por archivo)
data/config.json           temas, tipografía, formatos, banda de cine
data/shapes.json           formas genéricas (bustos, perfiles, avión, silla, mapa, ciudad), poses y complexiones
data/components.json       catálogo: tipo, archivo, descripción; y las transiciones
data/timeline.json         la demo: 34 escenas y 34 créditos con los tiempos de la referencia
examples/*.json            reutilizan la demo con "extends" y cambian tema, textos y parámetros
preview.html               vista previa con controles
qa.html                    control de calidad automático (técnico y de estilo)
serve.py                   servidor de vista previa: plantilla + siluetas + música del perfil
tools/siluetas/            generar (gen.sh, Codex), procesar (process.py) y revisar (sheet.py) siluetas PNG; specs.json y estilo.txt
DESIGN.md                  estándar visual obligatorio
COMPONENTES.md             guía para crear componentes
SILUETAS.md                estándar de las siluetas de imagen
components/_plantilla.js   punto de partida de un componente nuevo
```

En esta carpeta no hay imágenes, videos, audio ni fuentes. Las siluetas PNG están en el perfil (`resources/siluetas/`) y la música en `resources/music/`. La fuente (Barlow Condensed, OFL) se carga de Google Fonts y el motor espera a que esté lista antes del primer cuadro.

## Línea de tiempo (`timeline.json`)

```json
{
  "name": "…",
  "theme": "noir-crimson",
  "format": "16x9",
  "duration": 114,
  "audio": null,
  "scenes": [
    { "id": "s04-door", "type": "doorway", "start": 8.0, "end": 12.8, "bg": "paper",
      "params": { "figure": { "x": 0.7 } },
      "in": { "type": "iris", "shape": "star", "dur": 0.5 } }
  ],
  "credits": [
    { "start": 9.6, "end": 12.25, "x": 0.17, "y": 0.42, "align": "center",
      "lines": [{ "t": "executive producer", "s": "role" }, "NOMBRE APELLIDO"] }
  ]
}
```

- **Escena.** `type` es un componente del catálogo. `start` y `end` en segundos. `bg`: `paper` (fondo claro con viñeta), `ink` (negro), `accent` (acento con viñeta) o `none`. `params` sobrescribe los `defaults` del componente; se mezcla en profundidad.
- **Transición de entrada** (`in`): `cut` (por defecto), `fade`, `wipe` (`angle`), `iris` (`shape` star o circle, `mode` close u open, `reach`, `spin`), `bars` (`count`). `dur` en segundos, `ease` opcional.
- **Créditos.** Van en su propia pista, independiente de las escenas (en la referencia el texto cambia dentro de una misma escena). `x` e `y` en fracción del cuadro, `y` es el centro del bloque. `align`: left, center o right.
  - Estilos de línea (`s`): `role` (minúscula fina), `name` (por defecto, mayúscula), `amp`, `note`, `studio`. Tamaños en `config.json → typography.styles`.
  - Texto pequeño dentro de una línea: `"NOMBRE{, p.g.a.}"` o `"ANA {and} JUAN"`.
  - Color: por defecto contrasta con el fondo de la escena activa. `"on": "ink"` fuerza el color del texto que va sobre negro; también por línea (en el horizonte, el rol va sobre claro y el nombre sobre negro).
  - `fade` (s) y `rise` (px) opcionales.
- **Tiempos de componentes.** Muchos parámetros son pistas de claves `[[t, valor, "ease"], …]` con `t` en segundos locales de la escena. Ejemplo: `"zoom": [[0, 1], [4.2, 1.1, "linear"], [4.8, 2.6, "inExpo"]]`. Easings: linear, in, out, inOut, inQuad, outQuad, inOutQuad, outExpo, inExpo, inOutExpo, outBack.
- **Colores en parámetros.** Nombres de rol (`ink`, `paper`, `accent`, `detail`) o un color literal `#rrggbb`. Con roles, el componente funciona en cualquier tema.

### Reutilizar sin copiar (`extends`)

```json
{
  "extends": "../data/timeline.json",
  "theme": "red-black",
  "sceneOverrides": { "s34-title": { "params": { "title": "FRENTE CÍVICO", "subtitle": "VOTA EL 12 DE ABRIL" } } },
  "credits": [ … ]
}
```

`extends` toma escenas y créditos de otra línea de tiempo. `sceneOverrides` cambia escenas por `id`. Si se da `credits` o `scenes`, reemplazan a los de la base.

## Temas (`config.json → themes`)

Cada tema define roles, no colores sueltos: `paper` y `paperEdge` (fondo claro y su borde de viñeta), `ink`, `accent` y `accentEdge`, `detail` (circuitos, marcas) y `textOn` (color del texto sobre cada fondo). Incluidos: `noir-crimson` (la referencia: crema, negro y rojo), `red-black`, `white-black` y `blue-black`. Para un partido o marca nueva se agrega un tema; no se toca ningún componente.

## Formatos (`config.json → formats`)

- `16x9`: cuadro 1920×1080 con banda de cine 2.39:1, como la referencia. Es el formato validado.
- `16x9-full`: sin barras.
- `9x16`: cuadro 1080×1920 con banda cuadrada. **Experimental**: las escenas se adaptan porque usan proporciones del cuadro, pero los créditos largos se pisan con las figuras. Para vertical hace falta una línea de tiempo propia con posiciones y tamaños de crédito ajustados (`scale` en cada crédito).

## Componentes

Lista completa con descripción en `data/components.json`. Los más reutilizables:

- `figure`: una o varias figuras en pose (`shapes.json → poses`), con sombra proyectada (opcionalmente con estrellas), barras diagonales, piso en cuña, cuerda y cámara. Las poses son ángulos en grados; una pose nueva es una línea de JSON.
- `roundel`: emblema circular con anillos y glifo (`star`, `chevrons`, `arrow`, `sun`, `laurel`, `bars`); entra de cerca, cambia de color y gira de canto.
- `plain`: fondo liso para créditos solos.
- `horizon`, `doorway`, `frame-lines`, `bar-sweep`, `crack-split`, `gear`: fondos con movimiento de cámara que sirven para cualquier tema.

### Agregar un componente

Se sigue `COMPONENTES.md` (contrato, paso a paso, kit y lista de aceptación) y se respeta `DESIGN.md`. Resumen: copiar `components/_plantilla.js`, registrarlo en `data/components.json`, probarlo en `preview.html` con una línea de tiempo de una escena y pasar `qa.html` en los cuatro temas.

## Reloj y grabación

- Con audio: el reloj es `audio.currentTime`. Sin audio: reloj interno con `performance.now`.
- `window.__promo`: `duration()`, `currentTime()`, `play()`, `pause()`, `seek(t)`, `setVolume(v)`, `onEnded(cb)`, `render(t)` (devuelve el SVG de ese instante sin dibujarlo).
- `window.__promoInfo`: motor, plantilla, tema, formato, duración, lista de escenas, paleta del tema (`palette`), tipografía (`font`) y `setRange(inicio, fin)` para repetir un tramo (`setRange(null)` lo quita).
- `document.documentElement.dataset.ready` vale `"1"` cuando el primer cuadro está dibujado, o `"error"`.

## Pendiente de integración en la app

No está registrada en la app. Falta, con autorización:

1. Entrada en `src/templates/templates.json` (carpeta, `index_html`, `config_json`, `runtime_assets: ["engine", "components", "data", "examples"]`, `inputs` sin medios obligatorios).
2. Ruta `/api/v1/templates/promo-silhouette/source` sirviendo este `index.html` con las rutas relativas resueltas (los prototipos del perfil cargan la plantilla así).
3. Nicho en `niches.json` del perfil (inactivo hasta aprobar), `showcase/components.json` y captura de tarjeta en recursos compartidos.
4. Validación en HyperFrames (render de prueba) y canción con licencia.
