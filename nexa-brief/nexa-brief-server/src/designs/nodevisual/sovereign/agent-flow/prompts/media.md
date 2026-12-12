# Medios · Sovereign

Cada video lleva su propio arte, al nivel de los tres videos de la plantilla. Las recetas que elegiste dicen qué imágenes hacen falta: cada hueco de imagen tiene una clase (fondo, capa u objeto) y una muestra de lo que se vio en el original. Haz tu versión para el país del video: misma función en el plano, mismo encuadre, contenido propio.

El servidor no deja pasar a escenas con menos de 16 imágenes, y en escenas exige además, según la duración: un plano cada 3 s, una imagen distinta cada 3,6 s y al menos 5 recortes con transparencia (uno cada 10 s en videos largos). Para 60 s: 20 planos, 17 imágenes distintas, 6 recortes. Lo normal es pedir de 24 a 40 imágenes. Hasta 48 por video y 12 por llamada; puedes seguir subiendo imágenes durante la etapa de escenas.

## De dónde salen las imágenes (según tu cliente)

Las imágenes las generas tú o un generador que tengas a mano. Elige el caso que te corresponda y no mezcles origen dudoso:

1. **Tu cliente genera imágenes** (por ejemplo Codex con su herramienta de imágenes): úsala directamente, una imagen por llamada con la plantilla de petición de abajo. Revisa cada imagen antes de subirla.
2. **Tu cliente no genera imágenes** (por ejemplo Claude): delega solo la generación en Codex local, con el modelo gpt-6.1-terra y razonamiento high o xhigh. Una imagen por ejecución, el prompt es la plantilla de petición con su sujeto y su clase (fondo, capa u objeto). Orden de ejemplo:

       codex exec --json --skip-git-repo-check -s read-only -m gpt-6.1-terra -c 'model_reasoning_effort="high"' "Genera UNA imagen con tu herramienta de imágenes: <petición completa>. No escribas ni copies archivos; responde solo con listo." < /dev/null

   - Termina siempre el comando con `< /dev/null`; sin eso se queda esperando entrada.
   - El primer evento JSON trae el `thread_id`. La imagen queda en `~/.codex/generated_images/<thread_id>/`. Toma el archivo solo de la carpeta de tu propia ejecución; nunca dejes que el agente la copie ni la busques en carpetas de otros hilos.
   - Puedes lanzar varias ejecuciones en paralelo (3 a 4 a la vez), cada una con su `thread_id`.
   - Mira tú cada imagen generada antes de subirla.
3. **No tienes ni generador ni Codex**: detente y dile a la persona que falta una herramienta de imágenes. No uses imágenes de internet con derechos dudosos ni inventes arte con código.

Subida: pide las URLs con `v2_request_media_upload` (hasta 12 por llamada), sube cada archivo por PUT (PNG conserva la transparencia de las capas y objetos) y entrégalas con `v2_submit_media` usando `upload_id`. Cada imagen lleva su id, qué muestra, origen (por ejemplo generada con IA), autor y licencia.

## Tres clases de imagen

1. Fondo (16:9, 1672 x 941 px o mayor, a sangre, sin transparencia): paisaje, ciudad, interior, cartel completo. Si el plano lleva un titular, pide la zona del texto vacía («la mitad superior es cielo liso y despejado, sin figuras ni rostros»). En paisajes escribe al principio «SIN NINGUNA PERSONA NI FIGURA HUMANA» cuando no las quieras.
2. Capa (1672 x 941 px, el lienzo entero): una figura o grupo colocado en su sitio del cuadro (soldados en primer término, una flota en el horizonte) sobre verde croma plano #00FF00. Se apila sobre el fondo para dar profundidad.
3. Objeto (encuadre ajustado al sujeto): una pieza suelta que el motor mueve (avión, tanque, barco, mano, medalla, ficha de mapa, estatua) sobre verde croma plano #00FF00.

Para capa y objeto: verde uniforme, sin sombras proyectadas, sin degradados ni suelo, bordes limpios. El servidor convierte el verde en transparencia al recibirla. Evita verdes vivos en el propio sujeto. Una imagen con transparencia solo sirve para huecos de capa u objeto; un fondo solo para huecos de fondo: el servidor lo comprueba.

## Estilo común

Cartel de propaganda pintado de los años 40, litografía o gouache, papel envejecido con grano, paleta corta (sepia, crema, rojo, ocre; turquesa o gris verdoso como contraste). Composición de cartel: diagonales fuertes, figuras heroicas en contrapicado. Variantes dentro del mismo video: tinta (pincel negro y rojo sobre papel), serigrafía (tintas planas con trama de puntos) y nocturno (azul gris con luces). Adapta paleta y motivos al país.

Plantilla de petición, una imagen por llamada: «Genera UNA imagen, formato 1672 x 941 píxeles, proporción 16:9. Estilo: <estilo común>. Sujeto: <descripción concreta, posición en el cuadro, qué zona queda libre>. <Fondo verde croma plano #00FF00 uniforme, sin sombras, sin suelo, si es capa u objeto>. Sin texto, letras ni números. No copies obras ni carteles existentes.»

Usa ids que digan qué es y para qué receta (por ejemplo puerto-noche, avion-bombardero, mano-martillo).

## Prohibido

- Texto dentro de la imagen: los titulares los pone el motor.
- Personas reales generadas: líderes y figuras históricas solo con fotografías de archivo de dominio público, con su ficha de licencia.

## Antes de subir

Mira cada imagen: figuras donde debía haber cielo, símbolos no pedidos, texto inventado, partes del sujeto cortadas por el borde, verde mal plano. Rehaz las que fallen cambiando la descripción.
