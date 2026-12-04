# Silhouette Sequence · estándar visual

Este documento manda sobre el aspecto de **todo** lo que se haga con el motor Stencil: componentes nuevos, videos nuevos y temas nuevos. Su objetivo es que cien videos distintos parezcan hechos por el mismo estudio. Si algo nuevo no cumple una regla, se corrige lo nuevo; el estándar no se relaja para que quepa.

Cifras medidas en el video de referencia y en los 28 componentes actuales. El cuadro de trabajo mide **1920 × 804 px** (banda 2.39:1); toda medida en px está en esa escala y los componentes la expresan como fracción de `c.W` o `c.H`.

Documentos hermanos:

- `COMPONENTES.md`: cómo se programa un componente nuevo.
- `README.md`: esquema de los JSON, parámetros de URL y uso.

---

## 1. La idea en una frase

**Recortes de papel a dos tintas con un acento, movidos por una cámara lenta, con un solo protagonista y un solo crédito por cuadro.**

Todo lo demás sale de ahí. Si un componente nuevo no se puede describir con esa frase, no pertenece a esta plantilla.

## 2. Color

| Rol | Para qué | Cuánto |
|---|---|---|
| `paper` | Fondo claro con viñeta (centro claro, borde `paperEdge`) | Fondo del 55 a 65 % de las escenas (demo: 20 de 34) |
| `ink` | Siluetas, fondos oscuros, barras, marcos | Fondo del 30 a 35 % de las escenas (demo: 11 de 34) y casi todas las formas |
| `accent` | Fondo de escenas de máxima tensión; detalles mínimos | Fondo en 15 % de las escenas como máximo (demo: 3 de 34); como detalle, menos del 3 % del cuadro |
| `detail` | Trazos finos de circuito o marca pequeña | Solo líneas finas o marcas; nunca relleno grande |

Reglas:

1. **Tres colores por cuadro como máximo**: `paper`, `ink` y uno de `accent` o `detail`. La viñeta no cuenta como color.
2. **Nunca colores literales** (`#ff0000`) en componentes ni en líneas de tiempo. Siempre roles (`c.ink`, `c.paper`, `c.accent`, `c.detail`, `c.fill("paper")`). Así cada componente funciona en los cuatro temas y en los que se agreguen. `qa.html` lo rechaza automáticamente.
3. **Una silueta, un color.** Una figura, un emblema o una máquina es de un solo color. Los detalles internos (correas, franjas de la insignia, bordes del parche) se dibujan con el color del fondo opuesto, como si fueran cortes en el papel.
4. **El acento se gana.** Va donde la música sube. Dos escenas seguidas con fondo de acento como máximo (en la demo: túnel y salto).
5. **Los degradados solo existen en el fondo** (`bg-paper` y `bg-accent`, la viñeta). Ninguna forma lleva degradado.
6. Un tema nuevo se define con los mismos roles en `config.json → themes`. Contraste mínimo de texto: el de `textOn` (oscuro sobre claro, claro sobre negro).

## 3. Forma

1. **Siluetas planas y sólidas.** Sin contornos alrededor de las figuras, sin sombras suaves, sin brillos, sin texturas, sin fotos.
2. **Dos familias de forma:**
   - **Orgánica** para personas, bustos y vehículos: **siluetas PNG de la biblioteca** (`SILUETAS.md`), pintadas con un solo color del tema. Las figuras vectoriales por pose (`c.fig` sin `sil`) quedan solo como respaldo cuando falta la imagen.
   - **Geométrica** para todo lo demás: polígonos de aristas vivas, diagonales, quiebres. Arquitectura, barras, marcos, máquinas, astillas.
3. **Diagonales con intención.** Las diagonales del entorno van entre 30° y 50° (barras de 42°, quiebres de las franjas). Nada de ángulos al azar en elementos grandes; el azar (con semilla) solo en astillas, grietas y fragmentos pequeños.
4. **Grosores fijos:**

| Elemento | Grosor (px en 1920 × 804) |
|---|---|
| Línea fina (grietas, circuitos, sombras en línea) | 2 a 4 |
| Detalle interno de una silueta (correa, borde del parche) | 1 a 2 en la escala de la forma |
| Marco o barra estructural | 11 a 60 (0,6 a 3 % del ancho) |
| Banda o columna | 70 a 350 |

   No hay grosores intermedios entre línea fina y marco estructural: o es una línea o es un bloque.
5. **Personas sin identidad.** Las figuras no tienen rasgos de cara, logos ni prendas reconocibles. Se distinguen por la pose, el peinado y el objeto que llevan, todo dentro del contorno de la silueta PNG.
7. **Siluetas macizas.** Una silueta PNG no lleva líneas internas decorativas (músculos, costuras, cinturones). Los únicos huecos son los que separan miembros y los detalles pedidos a propósito. Estándar completo en `SILUETAS.md §2`.
6. **Emblemas genéricos.** Círculo con anillos y glifo del kit: `star`, `chevrons`, `arrow`, `sun`, `laurel`, `bars`. Un glifo nuevo se agrega al kit y vale para todos los emblemas. Nunca se dibujan logotipos, escudos ni banderas reales completas de terceros.

## 4. Composición

1. **Un protagonista por cuadro**: una figura, un emblema, una máquina o un grupo leído como uno (fila de bustos, formación de aviones).
2. **Posiciones del protagonista** (fracción del ancho): 0,25, 0,5 o entre 0,6 y 0,75. El crédito va en el lado vacío; nunca encima del protagonista.
3. **Escala del protagonista.** Figuras de cuerpo entero entre 13 % y 66 % del alto. Planos cercanos entre 110 % y 160 % del alto, cortados por el borde a propósito. Nada de tamaños medios indecisos (alrededor del 85 %).
4. **Horizonte y piso:** horizonte en 0,51; pisos y bases entre 0,72 y 0,88 del alto.
5. **Márgenes:** nada importante en el 4 % de cada borde de la banda; el texto empieza a 5 % del ancho como mínimo.
6. **Cantidad de cosas:** como máximo tres capas en movimiento a la vez (cámara, protagonista y un elemento secundario: barras, astillas o circuitos). Si hay más, el cuadro se ve recargado.
7. **Espacio vacío.** Al menos un tercio del cuadro queda limpio (fondo liso) en el punto medio de la escena. Es lo que da el aspecto profesional.

## 5. Movimiento

Curvas disponibles (`K.ease`): `linear`, `in`, `out`, `inOut`, `inQuad`, `outQuad`, `inOutQuad`, `outExpo`, `inExpo`, `inOutExpo`, `outBack`. Cada movimiento tiene una sola función:

| Movimiento | Curva | Duración | Amplitud |
|---|---|---|---|
| Deriva de cámara durante la escena | `linear` | toda la escena | 5 a 12 % de acercamiento, o 2 a 8 % de desplazamiento |
| Entrada de un elemento | `out` u `outExpo` | 0,35 a 0,9 s | desde fuera del cuadro o desde escala 0 |
| Aparición con rebote | `outBack` | 0,3 a 0,4 s | solo estrellas, emblemas y la apertura del relicario |
| Salida que empuja a la escena siguiente | `in` o `inExpo` | 0,4 a 1,4 s al final | acercamiento hasta 2,6 a 2,8 veces, o salida completa del cuadro |
| Cámara que se abre de un detalle a la escena | `inOut` u `outExpo` | 0,6 a 2,6 s | de 1,6 a 4,1 veces a 1 vez |
| Giro continuo | `linear` | toda la escena | 6 a 40 °/s; hasta 70 °/s solo en piezas mecánicas (turbinas) |

Reglas:

1. **Todo se mueve un poco, nada se mueve mucho.** Ningún cuadro está congelado (siempre hay deriva), pero ninguna deriva pasa del 12 % por escena.
2. **Nada de temblores, sacudidas, parpadeos ni rebotes repetidos.** `outBack` se usa una sola vez por elemento, al entrar.
3. **El tiempo es local a la escena** y en segundos. Las claves se escriben como pistas `[[t, valor, "curva"], ...]` en los `defaults`, para poder ajustarlas desde el JSON.
4. **Las transiciones entre escenas son cortes secos** salvo dos o tres por video (`iris` con estrella, `wipe`). El cambio de escena coincide con un golpe de la música.
5. **Determinismo.** El mismo instante da siempre el mismo cuadro. El azar sale de `K.rng(semilla)`; nada de `Math.random`, `Date` ni contadores de cuadros.

## 6. Tipografía y créditos

- Una sola familia: Barlow Condensed (`config.json → typography.family`). `qa.html` rechaza cualquier otra.
- Estilos fijos (px en 1920 × 804):

| Estilo | Uso | Tamaño | Peso | Caja |
|---|---|---|---|---|
| `role` | función ("dirección", "candidata a") | 29 | 400 | minúscula |
| `name` | nombre o dato principal | 54 | 600 | mayúscula |
| `amp` | "&" entre nombres | 27 | 400 | tal cual |
| `note` | aclaración ("como el Director") | 25 | 400 | tal cual |
| `studio` | firma del estudio o partido | 50 | 600 | mayúscula |

- El texto lo pone el motor (pista `credits`), no los componentes. Única excepción: el título final (`title-roundel`) y letras que son parte de un objeto (las de la brújula).
- Entrada y salida por fundido de 0,35 s. Sin animar letra por letra, sin girar, sin rebotar, sin subrayados ni cajas detrás del texto.
- Un crédito dura entre 1,3 y 3,4 s. Un solo crédito en pantalla a la vez.
- Hasta cuatro nombres por bloque. Si hay más, se reparten en dos créditos.
- El color del crédito contrasta con el fondo sobre el que cae. Si el bloque cruza el horizonte, cada línea lleva su `on` (ver horizonte en la demo).

## 7. Ritmo del video

- Escena media de 3,35 s (mínima 1,55 s, máxima 7,8 s en la demo).
- Alternar fondos: no más de tres escenas seguidas con el mismo fondo, y nunca dos seguidas con el mismo fondo y la misma composición.
- La escena más larga lleva un cambio interno (crédito que cambia, cámara que se abre) para no estancarse.
- Cierre fijo: firma (`plain` con `studio`) de 1,5 a 2 s y título sobre emblema de 2 s.

## 8. Lo que nunca se hace

Esta lista es la que evita que el video se vea recargado o carnavalesco. Cualquier punto basta para rechazar un componente.

- Más de tres colores en un cuadro, colores literales, arcoíris, neón, colores pastel o colores sacados de una foto.
- Degradados en formas, brillos, resplandores, desenfoques, sombras paralelas o cualquier `filter` de SVG.
- Contornos alrededor de siluetas (salvo el título final, que tiene contorno doble a propósito).
- Fotos, texturas, ruido, imágenes de bancos, iconos de bibliotecas de iconos o emojis. Las únicas imágenes permitidas son las siluetas de la biblioteca, siempre pintadas por máscara con un color del tema.
- Siluetas con aspecto de cómic o de icono de stock: líneas internas, músculos marcados, contornos dobles.
- Otra tipografía, cursivas, texto con sombra, texto en curva, texto que gira o salta.
- Partículas sin propósito (confeti, chispas, brillos), más de 40 fragmentos a la vez.
- Movimientos de cámara bruscos, temblor, zoom de ida y vuelta, giros de más de 70 °/s.
- Más de un protagonista o más de un crédito en el mismo cuadro.
- Logotipos, escudos o personajes reales de terceros.

## 9. Lista de control de un video antes de darlo por listo

1. `qa.html` con la línea de tiempo y el tema del video dice **APROBADO**. Eso significa:
   - 0 errores y 0 `NaN`;
   - 0 cuadros no deterministas;
   - 0 colores fuera del tema;
   - 0 tipografías ajenas;
   - 0 efectos prohibidos.
2. Hoja de contactos con un cuadro por escena en su punto medio, más el primer y el último cuadro de cada crédito. Ningún crédito tapado ni cortado por el borde.
3. Cada crédito dura de 1,3 a 3,4 s.
4. El tema existe en `config.json`.
5. La música tiene licencia y su atribución está en `licencias.json` y `LICENCIAS.md` del video.
6. Vertical (`9x16`) solo con una línea de tiempo revisada para ese formato.

## 10. Correspondencia con la referencia

| Tiempo | Escena | Componente |
|---|---|---|
| 0,0–1,5 | Crédito sobre negro | `plain` |
| 1,5–5,0 | Estrella negra que se cierra y deja el fondo claro; crédito arriba | `plain` + transición `iris` |
| 5,0–8,0 | Estrellas que estallan junto al crédito | `star-burst` |
| 8,0–12,8 | Vanos de luz y figura con disco; la cámara atraviesa el marco | `doorway` |
| 12,8–15,6 | Panel claro inclinado y emblema | `angled-panel` |
| 15,6–23,4 | Horizonte, reflejo, emblemas y ciudad que crece | `horizon` |
| 23,4–25,6 | Máquina gigante con turbinas | `carrier` |
| 25,6–29,0 | Barras que barren y forman banda | `bar-sweep` |
| 29,0–32,2 | Aviones con estela | `jets` |
| 32,2–35,7 | Grieta negra | `crack-split` |
| 35,7–40,1 | Engranajes en primer plano | `gear` |
| 40,1–44,0 | Emblema que entra de cerca y se vuelve rojo | `roundel` |
| 44,0–48,0 | Túnel rojo en espiral con figura corriendo | `spiral-tunnel` |
| 48,0–51,0 | Salto que rompe el vidrio | `shatter` |
| 51,0–54,0 | Pasillo de marcos y disco lanzado | `corridor` |
| 54,0–57,0 | Vidrio agrietado en línea | `glass-lines` |
| 57,0–60,0 | Estallido con estrella | `shard-star` |
| 60,0–61,8 | Emblema que gira de canto | `roundel` |
| 61,8–66,0 | Busto con insignia | `hero-bust` |
| 66,0–75,6 | Figuras en pose (de pie, en guardia, carrera en rojo, alas) | `figure` |
| 75,6–79,0 | Perfil con arma y columnas | `profile-bust` |
| 79,0–82,0 | Fila de bustos | `bust-row` |
| 82,0–84,4 | Apunta con sombra larga | `aim-shadow` |
| 84,4–87,4 | Relicario | `locket` |
| 87,4–92,0 | Máquinas de cinta | `reel` |
| 92,0–96,0 | Ventanales | `windows` |
| 96,0–103,2 | Marcos inclinados, inversión de colores | `frame-lines` |
| 103,2–108,0 | Bandera, escudo, circuitos y figura de traje | `flag-crest` |
| 108,0–110,3 | Retrato de perfil con parche | `profile-portrait` |
| 110,3–112,0 | Estudio presenta | `plain` |
| 112,0–114,0 | Título sobre emblema | `title-roundel` |

## 11. Qué no se copió de la referencia y por qué

La referencia son los créditos finales de una película comercial. Se replicaron estructura, tiempos, paleta, tipografía equivalente y tipos de movimiento. No se replicaron, por derechos de autor y de marca, el título, los logotipos y escudos de organizaciones ficticias de la película, las siluetas reconocibles de sus personajes ni la música. Los nombres de la demo son inventados.
