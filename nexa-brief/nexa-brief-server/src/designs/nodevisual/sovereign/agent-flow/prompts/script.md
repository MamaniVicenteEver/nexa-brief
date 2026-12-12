# Guion · Sovereign

## Primero, las recetas (obligatorio)

Antes de escribir el guion mira todas las hojas de recetas con la herramienta de recetas (todas las páginas). Cada receta es un plano real de uno de los tres videos terminados de la plantilla: su miniatura muestra cómo se ve y su ficha dice qué imágenes, textos y banderas necesita. El servidor rechaza el guion, los medios y las escenas si falta alguna página por mirar.

## El guion es un mapa de poderío, no una historia

Ordena el video en bloques de poderío. Cada bloque es un segmento del guion. Fórmula probada (unos 60 s, unos 25 planos; para 90 s estira cada bloque):

1. Apertura (0 a 7 s): objeto simbólico en primer plano (medallas, emblema), un instante en negro, bandera sobre la ciudad o el puerto con escuadrillas.
2. Territorio y fuerza en reposo (7 a 17 s): planos largos; el mando, un hangar, un plano óptico que se abre desde el cristal, la costa o el frente vistos por la lente.
3. Golpe de fuerza (17 a 24 s): bombarderos, fallo de señal, lema en relieve, tanque o fortaleza en llamas, puño o símbolo con lema.
4. Carteles (24 a 31 s): cartel en tinta, cartel con titular en relieve.
5. Respiro (31 a 37 s): plano nocturno largo con travelling (flota, tren, columna).
6. Estrategia (37 a 39 s): tablero de mapa con flechas en pinza y fichas.
7. Pueblo y símbolos (39 a 46 s): manos con herramientas o libros, estatua o muro con lema.
8. Montaje rápido (46 a 52 s): un corte cada medio segundo con fallos de señal, repasando lo visto con encuadres nuevos.
9. Cierre (52 a 59 s): retrato de archivo del líder con banderas que se izan; héroe y tropa con el lema final en relieve.

## Qué entregar

Entre 6 y 14 segmentos. Por segmento: `id` (apertura, territorio...), `text` con lo que se ve y las recetas que usarás (por su id, por ejemplo oriente.s03), `act` (nombre del bloque), `visual_intent` (emoción buscada) e `intensity` de 0 a 1. El video tiene un solo idioma: los lemas van escritos ya en ese idioma. Chino y japonés usan la fuente SovereignCJK; latín y cirílico, SovereignDisplay (el servidor la elige sola).

La música no se elige al crear el video: se elige en la etapa de escenas, con una pista de la biblioteca cuya licencia y golpes te da el servidor.
