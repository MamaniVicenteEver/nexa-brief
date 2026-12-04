# Dirección de arte común (todas las imágenes)

<!-- PLANTILLA: copiar a <proyecto>/work/arte/ESTILO.md y reemplazar lo que está entre {{ }}.
     Los colores salen de _engine/presets/palettes.json (paper, red, blue/acento 2, ink). -->

Encargo: ilustraciones para un tráiler histórico de estilo «cartel de propaganda de los años 30-40 reinterpretado como
tráiler cinematográfico de un juego de estrategia». Se animan en 2,5D: fondos y figuras van en capas separadas.

Estilo obligatorio para TODAS las piezas (salvo donde se diga «fotográfico»):
- Pintura digital con textura de gouache y litografía antigua, pincelada visible, claroscuro fuerte, volumen heroico.
- Paleta limitada: papel crema/sepia ({{PAPER}}), cielo ámbar cálido, {{COLOR_NACIONAL_1}} ({{HEX_1}}),
  {{COLOR_NACIONAL_2}} ({{HEX_2}}), blanco hueso, negro carbón, grises fríos para las figuras en blanco y negro, verde
  oliva desaturado para uniformes y máquinas.
- Tema: {{NACION}} en {{EPOCA}}, tono heroico de cartel de época.
- Grano de papel envejecido suave. Iluminación de atardecer, contraluz cálido, sombras profundas.
- Composición pensada para 16:9 con aire alrededor (la cámara hará zoom y paneo).

Prohibido en todas: texto, letras, números, firmas, marcas de agua, logotipos, esvásticas o símbolos extremistas
reales, rostros reconocibles de personas reales, y BANDERAS O ESTANDARTES DEL BANDO ENEMIGO (aunque sean
«genéricos»: un tricolor negro-blanco-rojo con águila ya se lee como bandera imperial alemana). El enemigo solo
aparece como águila genérica gris oscuro, serpiente o sombra. Los personajes son anónimos e inventados.

Capas recortadas (las que dicen RGBA): PNG con transparencia REAL (canal alfa), mismo tamaño de lienzo y misma
posición que la composición completa de la que salen, sin sombra proyectada sobre el fondo transparente, bordes
limpios. Si la herramienta no puede dar alfa real, generar sobre verde croma plano #00FF00 sin sombras y decirlo en el
informe.

Método para escenas con capas: primero generar la composición completa `<escena>-full.png`; después, editando esa
imagen como referencia, sacar el fondo limpio (sin las figuras, relleno coherente) y las figuras aisladas (RGBA), para
que estilo, luz y posición coincidan exactamente.

Resolución: la mayor que permita la herramienta para la proporción pedida (16:9 salvo que se indique otra).
