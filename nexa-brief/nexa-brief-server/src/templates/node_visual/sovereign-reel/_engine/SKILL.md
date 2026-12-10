# SKILL · Producir un tráiler Sovereign para otra nación, imperio o partido

Guía para que cualquier agente haga un video nuevo con el motor **sin tocar código**. Leer antes:
`SOVEREIGN.md` (modelo de escena, reglas de calidad, trampas), `BIBLIOTECA.md` (todo lo que ya existe) y
`catalog.json` (parámetros). Un video nuevo cambia **qué** se ve y **cómo suena**, no la fórmula.

## 0. Lo que no se negocia

- Nada se graba, se publica ni se sube a git sin autorización del usuario.
- Personas reales: solo fotos de archivo de dominio público (Wikimedia Commons), nunca generadas por IA.
- Sin símbolos extremistas reales ni banderas del bando enemigo; el rival es el águila genérica (`eagle-bird`,
  `token-eagle`), una serpiente o una sombra.
- Sin texto dentro de las láminas generadas; los textos van en capas `text` o en `textures`.
- Tono de NodePolitics: hechos cerrados, sin juzgar bandos vivos (`../AGENTS.md` §1–2).
- Cada medio queda en `licencias.json` + `LICENCIAS.md` del proyecto.
- No se crea un componente nuevo si `BIBLIOTECA.md` ya tiene uno que sirve. Si hace falta uno nuevo: código en
  `layers/` o `fx/`, entrada en `tools/build_catalog.py`, demo en `tools/build_showcase.py`, fila en `BIBLIOTECA.md`.

## 1. Elegir el molde

| molde | duración | planos | cuándo |
|---|---|---|---|
| `sovereign-reel` | 58,6 s | 18 | réplica corta de la referencia HOI4; música de ~60 s |
| `sovereign-usa` | 81 s | 23 | **por defecto**: fórmula completa (apertura con redoble, sección lenta, clímax, noche de victoria, rótulo final) |
| `sovereign-oriente` | 58,7 s | 25 | montaje rápido tipo «edit»: prismáticos, bombardero, lemas en relieve (CJK y cirílico), tanque en llamas, estatua que se derrumba, montaje de 0,5 s con fallos de señal; acabado `cortometraje` |

La fórmula de 23 planos (tiempos del molde de EE. UU.; se mueven a los golpes de la música nueva):

| plano | s | qué cuenta | tramo de la música |
|---|---|---|---|
| s01 medallas | 4,1 | apertura con redoble y foco | antes de la música |
| s02 bandera y capital | 5,2 | la nación al atardecer | primera frase |
| s03 habitación | 12,4 | ventana → radio → foto → retrato del líder → cartel con lema | primera parte |
| s04 pueblo | 4,5 | pueblo y monumento | |
| s05 soldado vs águila | 2,5 | el rival ataca | |
| s06 obrero/a vs serpiente | 2,6 | resistencia | |
| s07 tinta | 3,0 | combate en siluetas de dos colores | |
| s08 líder | 6,0 | retrato oval + banderas que suben | entra la parte lenta |
| s09 buque | 4,0 | mar al atardecer, cazas | lenta |
| s10 submarino | 3,5 | bajo el agua | lenta |
| s11 manos | 4,9 | objetos simbólicos | crecida |
| s12 fábrica | 4,2 | producción | fuerte |
| s13 máquina | 2,8 | andanada con sacudida | fuerte |
| s14 cielo de bombarderos | 2,7 | aire | fuerte |
| s15 insignia y tanques | 2,7 | emblema nacional | fuerte |
| s16 desembarco/asalto | 2,7 | tropa en acción | fuerte |
| s17–s18 artillería | 3,7 | dotación y disparo | clímax |
| s19 izado de bandera | 3,1 | la victoria en la cima | clímax |
| s20 tablero | 3,7 | ofensiva en el mapa, la ficha rival se rompe | clímax |
| s21 noche de victoria | 3,8 | reflectores + fuegos en el acorde final | acorde final |
| s22 figura heroica | 3,4 | obrero y soldado al horizonte | cola |
| s23 monumento + rótulo | 4,8 | nombre de la nación y años, campana | después de la música |

## 2. Pasos (con comandos)

Rutas: motor en el repo `src/templates/sandbox/nodepolitics/_engine/`; proyectos en el perfil
`~/.local/share/nexa-brief/profiles/profesional/sandbox/nodepolitics/<id>/`. Los comandos van desde la carpeta
`nodepolitics/` que tiene `_engine/` y los proyectos uno al lado del otro.

1. **Proyecto.** Crear `<id>/` con `index.html` y `assets/config.json` copiados del molde (genéricos, no se editan),
   y `assets/{art,media,audio}`, `work/{arte,results}`. Copiar `kit/build_scene.molde.py` a `<id>/work/build_scene.py`.
2. **Paleta.** Elegir o agregar una en `presets/palettes.json` (`red` = acento principal, `blue` = segundo color).
   Banderas de tres colores: acabado `poster-rwb`; de un color: `poster`.
3. **Música.** Pieza de dominio público (Commons) → `assets/audio/music.wav`. Medir:
   `python3 _engine/tools/beats.py <id>/assets/audio/music.wav --offset -3 --json <id>/work/results/beats.json`.
   Con `offset` negativo la música entra en t = -offset (deja la apertura con redoble). Poner los planos lentos en
   los tramos «suave» y la acción en los «fuerte»; cada corte (fin de transición) sobre un golpe.
4. **Láminas.** Seis lotes según `kit/arte/LOTES.md`. Por lote, una carpeta con `COMUN.md` (`kit/arte/COMUN.md`),
   `ESTILO.md` (`kit/arte/ESTILO.plantilla.md` con la paleta) y `LOTE.md`. Con Codex (solo si el usuario lo
   autorizó para imágenes), un proceso por lote:
   `codex exec -m gpt-6.1-terra -c model_reasoning_effort="xhigh" -s workspace-write -c sandbox_workspace_write.network_access=true --skip-git-repo-check -C <lote> "Lee COMUN.md, ESTILO.md y LOTE.md de esta carpeta y cumple el encargo completo: genera todas las imágenes del lote con image_gen y escribe INFORME.md."`
   Los lotes tardan ~10 min en paralelo.
5. **Revisar el arte.** `python3 _engine/tools/contact_sheet.py hoja.png <lote>/` y mirar la hoja: texto, símbolos,
   banderas enemigas en fondos lejanos, manos, alfa real. Arreglar o regenerar antes de seguir.
6. **Preparar.** Juntar los PNG finales y
   `python3 _engine/tools/prep_art.py <png> <id>/assets/art --crop "token-*,sprite-*,hands-*"`; copiar las
   láminas reutilizables de `sovereign-reel/assets/art/` (lista en `BIBLIOTECA.md`). Retrato del líder en
   `assets/media/` (WebP).
7. **Escena.** En `work/build_scene.py`: nombres de láminas, bandera (`stripes`, `canton`, `emblems`), titular del
   cartel (`textures.poster-main.headline`), grupos y flechas del mapa (nombres de Natural Earth), rótulo final,
   tiempos de las transiciones y efectos de `audio.sfx` (los planos toman t0/t1 de sus transiciones).
   `python3 <id>/work/build_scene.py` → `assets/scene.json`; validar contra `schema/scene.schema.json`.
8. **Sonido.** `python3 _engine/tools/mix.py <id>` → `assets/song.mp3`. Apertura del molde: `snare` + `timpani`
   (`roll`) + `cymbal` (`swell`) que rematan cuando entra la música; `firework` 0,7 s antes de cada estallido;
   `bell` al terminar la música.
9. **Revisión sin grabar.** Cuadros congelados (`index.html?paused&t=<s>`) en el medio de cada plano y en cada
   transición, en 16:9 y en 9:16 (`&aspect=9x16`). En vertical se ve una franja de 5 x 9: corregir con
   `portrait: {x, zoom}` del plano y `portrait: {...}` de cada capa (reflectores, fuegos, banderas). Consola
   limpia y `showcase.html?only=sets.<id>.<plano>` para cada plano.
10. **Showcase.** `python3 _engine/tools/build_showcase.py sovereign-reel/assets/scene.json sovereign-usa/assets/scene.json <id>/assets/scene.json`
    suma los planos del proyecto como `sets.<id>.*`. No activar `previewReady`: lo decide el usuario.
11. **Cierre.** `info.json` (engine `nodepolitics/_engine`, `catalog`), `licencias.json`, `LICENCIAS.md`,
    `work/results/entrega-produccion.md`, informe del video en la carpeta de informes local, lecciones nuevas en
    `../AGENTS.md` §7.

## 3. Medidas que ya funcionaron

- Habitación: exterior `portal` fijo a pantalla; cámara de zoom 3,6 a 1,55 en 2,25 s con el borde derecho de la
  ventana clavado; la habitación arranca oscura (`anim.bright` -0,45 → 0 en 3,4 s).
- Medallas: foco que entra y sale (`anim.bias` 3 → 0 → 3).
- Bandera de la ciudad: `amp` 0,42, `freq` 1,55, `curl` 0,35, `light` 1,6, mástil inclinado `rot` -14.
- Bandera de EE. UU. de la guerra: 13 franjas, cantón `w` 0,4, `h` 7/13, estrellas 6 x 8.
- Izado: `flag` con `pivot` en el pie del mástil y `anim.r` -62 → -4 en 1,6 s (`outCubic`).
- Fuegos: `speed` 4,2, `size` 0,07, `count` 170, `life` 2,4; el primero sobre el acorde final.
- Reflectores: 4 haces desde la línea de edificios, `sweep.amp` 9–12°, `freq` 0,18–0,24.
- Telones: tela 0,5 s (`switch` 0,5), pilar 0,42 s, olas 0,42 s (`switch` 0,55), franjas 0,6 s lineal.
- Tablero en 9:16: `portrait.zoom` 0,55 para que entren las dos fichas.
- Disparo de obús: dibujar el humo (`debris`) antes que el `flash`, si no tapa el centro del fogonazo.

## 4. Arte con Codex y recorte de verde (desde sovereign-oriente)

- `kit/arte/gen.sh <carpeta-del-video> [id ...]` genera cada pieza de `work/arte/specs.json` con Codex (estilo en
  `work/arte/estilo.txt`) y la deja en `work/arte/raw/<id>.png`. Codex corre en la máquina local; con `HOST=alfred-server`
  sube el resultado al servidor. Piezas con `"chroma": true`: sujeto sobre verde #00FF00.
- `tools/prep_art.py work/arte/raw assets/art --key 'sprite-*,...' --crop 'sprite-*,...'`: pasa el verde a alfa con
  despill y recorta al contenido. Revisar con `tools/contact_sheet.py` sobre fondos de color.
- En paisajes, empezar la petición con «SIN NINGUNA PERSONA NI FIGURA HUMANA»; donde va un titular, pedir la zona vacía.
  Nada de soles con rayos rojos y blancos (bandera del sol naciente): estrella o haces dorados.
- `tools/frames.py <url index.html> salida.jpg --shots [--aspect 9x16]`: un cuadro por plano sin grabar, con los
  errores de consola. En vertical la franja visible mide unas 5 unidades: ajustar `portrait` de los titulares.
- Por MCP el recorte es automático: el servidor detecta el borde verde al subir la imagen en la etapa de medios.
