# Dirección de arte común (todas las imágenes)

Encargo: ilustraciones para un tráiler histórico de estilo «cartel de propaganda de los años 30-40 reinterpretado como
tráiler cinematográfico de un juego de estrategia». Se animan en 2,5D: fondos y figuras van en capas separadas.

Estilo obligatorio para TODAS las piezas (salvo donde se diga «fotográfico»):
- Pintura digital con textura de gouache y litografía antigua, pincelada visible, claroscuro fuerte, volumen heroico.
- Paleta limitada: papel crema/sepia (#E9D3A8), cielo ámbar cálido, rojo señal (#C8201C), negro carbón, grises fríos
  para las figuras en blanco y negro, caqui/oliva desaturado para uniformes y máquinas.
- Grano de papel envejecido suave. Iluminación de atardecer, contraluz cálido, sombras profundas.
- Composición pensada para 16:9 con aire alrededor (la cámara hará zoom y paneo).

Prohibido en todas: texto, letras, números, firmas, marcas de agua, logotipos, esvásticas o símbolos extremistas
reales, rostros reconocibles de personas reales. Los personajes son anónimos e inventados.

Capas recortadas (las que dicen RGBA): PNG con transparencia REAL (canal alfa), mismo tamaño de lienzo y misma
posición que la composición completa de la que salen, sin sombra proyectada sobre el fondo transparente, bordes
limpios. Si la herramienta no puede dar alfa real, generar sobre verde croma plano #00FF00 sin sombras y decirlo en el
informe.

Método para escenas con capas: primero generar la composición completa `<escena>-full.png`; después, editando esa
imagen como referencia, sacar el fondo limpio (sin las figuras, relleno coherente) y las figuras aisladas (RGBA), para
que estilo, luz y posición coincidan exactamente.

Resolución: la mayor que permita la herramienta para la proporción pedida (16:9 salvo que se indique otra).
