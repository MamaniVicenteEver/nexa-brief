# Escenas · Sovereign

No escribes el JSON de la escena. Entregas un plan por recetas (`plan_schema: sovereign-plan-v1`) y el servidor arma la escena con la cámara, las capas, los efectos y las transiciones de cada receta, ajusta su velocidad a la duración del plano y comprueba los mínimos de calidad. Cada error vuelve con su campo exacto: corrígelo y entrega otra vez.

## El plan

- `duracion`: segundos del video (de 40 a 130; si usas música, la duración de la pista o del tramo elegido).
- `titulo`, `acabado` (look: cortometraje, poster, poster-rwb, trailer, red-black, noir, sepia, clean), `paleta` (soviet, usa, empire, mono, default) y `colores` opcionales para corregir tonos de la paleta (red, gold, paper, ink... en #rrggbb).
- `bandera`: la bandera del país para los huecos de bandera y el telón (`field`, `stripes`, `stripesDir`, `canton` con estrellas, `emblems` hammer-sickle o star-outline, `ratio`, o `image` con el id de una imagen propia de la bandera).
- `musica` (obligatoria): `asset_id` de una pista de la lista de esta etapa, `desde` (segundo de la pista donde empieza el video) y `volumen` opcional (0,2 a 1,5). La pista tiene que cubrir todo el video.
- `final`: fade para fundir a negro al final.
- `planos`: lista en orden. Cada plano: `id` (p01, p02...), `receta`, `inicio` y `fin` (contiguos: cada plano empieza donde termina el anterior y el último termina en duracion), `imagenes` (hueco a id de tu imagen), `textos` (todos los huecos de texto de la receta; cadena vacía lo oculta), `banderas` (opcional, si un hueco lleva otra bandera), `planos` (para recetas de lente o portal: qué otro plano se ve dentro), `transicion` de entrada.
- Ajustes después de mirar la revisión: `vertical` (x, y, zoom del encuadre 9:16), `capas` (índice de capa de la receta a parámetros: x, y, h, s, color, anim...), `camara` (reemplaza la cámara), `titular` (añade un titular: texto, estilo relieve o plano, y, alto, color).

La velocidad de cada receta se ajusta sola: un plano puede durar entre 0,4 y 2,5 veces la duración de su receta. Si te sales, el error dice el rango.

## Ritmo y música

La herramienta de música da el pulso y los golpes de una pista, medidos por el servidor en segundos de la pista (resta `desde`). Pon los cortes en los golpes: planos de 2 a 6 s en los bloques de poderío y de 0,5 s en el montaje rápido. Entre bloques usa glitch o zoomflash; varía las transiciones (no tres iguales seguidas).

## Mínimos que exige el servidor

Se calculan con la duración y vienen en `minimos` de esta etapa: planos, recetas distintas, imágenes propias distintas, recortes con transparencia, tipos de capa, capas de poderío (escuadrillas, bombas, llamas, relieve, lente, mapa, derrumbe, agua, bandera, reflectores, humo, rayos, estrella...), tipos de transición y planos con texto. El ejemplo de esta etapa es el video del Lejano Oriente completo escrito como plan: úsalo como medida del nivel, no como contenido.

## Textos

Un solo idioma. Lemas cortos y fuertes, nunca más largos que el límite de su hueco. Ningún texto sobre rostros.

## Después de entregar

El servidor revisa el video en el navegador y arma hojas de contacto con un cuadro por plano en 16:9 y en 9:16. Tendrás que mirarlas todas antes de aprobar o corregir.
