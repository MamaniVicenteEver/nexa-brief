# Cómo crear un componente nuevo en Silhouette Sequence

Guía obligatoria para cualquier persona o agente que agregue un componente al motor Stencil. Va junto con `DESIGN.md`, el estándar visual que manda sobre el aspecto. Esta guía explica cómo se programa. Si las dos chocan, manda `DESIGN.md`.

Un componente bien hecho cumple tres condiciones:

1. Se ve como si siempre hubiera estado en la plantilla.
2. Funciona en los cuatro temas sin cambiar una línea.
3. Todo lo que se puede ajustar está en JSON.

---

## 1. Antes de escribir código

1. **¿Ya existe?** Revisar `data/components.json` y probar en `preview.html`. Muchas ideas nuevas son una escena existente con otros parámetros:
   - `figure` cubre cualquier persona en cualquier pose, con sombra, barras y piso.
   - `roundel` cubre cualquier emblema.
   - `plain` con `stars` cubre un crédito con adorno mínimo.
   - Si alcanza con parámetros, no se crea un componente: se agrega una escena al JSON.
2. **¿Falta solo una pieza?**
   - Una persona, busto, vehículo u objeto nuevo es una **silueta PNG** de la biblioteca: se crea con `SILUETAS.md §3` y se usa con `sil`.
   - Una pose vectorial de respaldo va en `data/shapes.json → poses`.
   - Un contorno nuevo (busto, objeto, máquina) va en `data/shapes.json → paths`.
   - Un glifo nuevo de emblema va en `engine/kit.js → K.glyph`.
   - Las tres sirven para todos los componentes.
3. **Describirlo en una frase** con la idea de `DESIGN.md §1`: qué silueta es la protagonista, sobre qué fondo, qué hace la cámara. Si la frase necesita "y además", son dos componentes.
4. **Elegir el fondo** (`paper`, `ink` o `accent`) y dónde irá el crédito (el lado vacío).

## 2. El contrato

Cada componente es un archivo `components/<tipo>.js` que llama a `Stencil.register`:

```js
/* <tipo> — qué dibuja y cómo se mueve, en una frase. */
Stencil.register("<tipo>", {
  label: "Nombre corto en español",
  defaults: { /* todos los parámetros, con valores que ya se vean bien */ },
  render(c) { /* devuelve un string SVG */ },
});
```

`render(c)` es una **función pura del tiempo**: con el mismo `c.t` devuelve exactamente el mismo SVG. El motor la llama una vez por cuadro, y también al saltar a cualquier instante, al grabar y en `qa.html`.

### Lo que trae `c`

| Campo | Qué es |
|---|---|
| `c.t` | Segundos desde el inicio de la escena (puede pasar de `c.d` durante una transición) |
| `c.d`, `c.p` | Duración de la escena y progreso de 0 a 1 |
| `c.W`, `c.H` | Ancho y alto del cuadro (1920 × 804 en 16:9 de cine). **Toda medida se expresa en fracción de `c.W` o `c.H`** |
| `c.u` | `c.H / 804`, para medidas finas (grosores de línea) |
| `c.P` | Parámetros: los `defaults` mezclados con los `params` de la escena |
| `c.K` | El kit de dibujo (ver §4) |
| `c.S` | Formas de `shapes.json` (`c.S.paths`, `c.S.poses`, `c.S.builds`) |
| `c.ink`, `c.paper`, `c.accent`, `c.detail` | Colores del tema activo |
| `c.fill("paper")`, `c.fill("accent")` | Relleno con viñeta (solo para fondos grandes) |
| `c.c(rol)` | Color a partir de un nombre de rol que viene del JSON |
| `c.sil(id, x, y, alto, color, opciones)` | Silueta PNG de la biblioteca, pintada con un color del tema (`flip`, `rot`, `opacity`, `w`, `anchor`) |
| `c.silItem(id)`, `c.silBox(id, x, y, alto)` | Entrada del catálogo (aspecto, `anchor`, `holes`) y su caja en píxeles |
| `c.fig(pose, opciones)` | Persona: la silueta PNG de `opciones.sil` si existe; si no, figura vectorial por pose |
| `c.shape(nombre, x, y, alto, color, opciones)` | Contorno: la silueta PNG de `opciones.sil` (o del propio nombre) si existe; si no, el trazo de `shapes.json` |
| `c.cam(svg, zoom, cx, cy, dx, dy, giro)` | Cámara: envuelve todo el dibujo |
| `c.id` | Prefijo único para los `id` internos del SVG (`clipPath`, `mask`) |

## 3. Paso a paso

1. **Copiar la plantilla:**

   ```bash
   cp components/_plantilla.js components/<tipo>.js
   ```

   Cambiar el tipo en `Stencil.register("<tipo>", …)`, el `label` y la primera línea del comentario.
2. **Escribir los `defaults`** antes que el dibujo. Reglas:
   - **Posiciones** en fracción del cuadro (`x: 0.62`) y **tamaños** en fracción del alto (`h: 0.6`). Nunca píxeles fijos.
   - **Colores** por rol (`"ink"`, `"paper"`, `"accent"`, `"detail"`) y en el dibujo `c.c(P.color)`. Nunca `#rrggbb`.
   - **Tiempos** en segundos locales. Los movimientos van como pistas `[[t, valor, "curva"], ...]` y se leen con `K.track(P.zoom, t)`.
   - **Azar** con semilla (`seed: 7` y `K.rng(P.seed)`).
   - **Nombres de parámetros** en inglés y cortos, iguales a los de otros componentes cuando signifiquen lo mismo:
     - `x`, `y`, `h`, `r`: posición y tamaño;
     - `color`, `fill`: color;
     - `zoom`, `focus`, `pan`, `rot`: cámara;
     - `enter`, `exit`, `at`, `dur`: tiempos;
     - `seed`, `figure`, `figures`: semilla y figuras;
     - `glyph`, `shape`, `pose`, `build`, `hair`, `props`: forma de figuras y emblemas.
   - Los `defaults` deben dar una escena que ya se vea bien sin `params`.
3. **Dibujar por capas, en este orden:**
   1. Entorno geométrico: bloques, diagonales, marcos.
   2. Protagonista: una silueta de un solo color. Personas, bustos, vehículos y objetos siempre con `sil` (PNG de la biblioteca) y su versión vectorial como respaldo.
   3. Detalles cortados: líneas del color opuesto dentro de la silueta.
   4. Fragmentos o circuitos, si hacen falta.
   5. Cámara: un solo `c.cam(...)` al final, que envuelve todo.

   El fondo de la escena lo pone el motor (`bg` en el JSON); no dibujar un rectángulo de fondo salvo que el componente cambie de fondo a mitad de escena (como `frame-lines`).
4. **Medir el movimiento con la tabla de `DESIGN.md §5`.**
   - Deriva lineal del 5 al 12 %.
   - Entradas de 0,35 a 0,9 s con `out`.
   - `outBack` solo para estrellas y emblemas.
   - Salida con `inExpo` en el último tramo.
5. **Registrarlo en el catálogo.** Agregar la entrada a `data/components.json → components` (el motor solo carga lo que está ahí):

   ```json
   { "type": "<tipo>", "file": "components/<tipo>.js", "label": "Nombre corto", "description": "Lo mismo que la primera línea del comentario." }
   ```
6. **Probarlo solo.** Crear una línea de tiempo de prueba en `examples/` con una escena:

   ```json
   {
     "name": "Prueba de <tipo>",
     "theme": "noir-crimson",
     "duration": 4,
     "scenes": [{ "id": "p1", "type": "<tipo>", "start": 0, "end": 4, "bg": "paper" }],
     "credits": [{ "start": 0.4, "end": 3.6, "x": 0.25, "y": 0.5, "lines": [{ "t": "función", "s": "role" }, "NOMBRE APELLIDO"] }]
   }
   ```

   Abrirla con `preview.html?timeline=examples/<archivo>.json` y marcar «Repetir la escena elegida». O directo: `index.html?timeline=examples/<archivo>.json&loop=1`.
7. **Pasar la QA en los cuatro temas:**

   ```text
   qa.html?timeline=examples/<archivo>.json&theme=noir-crimson
   qa.html?timeline=examples/<archivo>.json&theme=red-black
   qa.html?timeline=examples/<archivo>.json&theme=white-black
   qa.html?timeline=examples/<archivo>.json&theme=blue-black
   ```

   Las cuatro deben decir **APROBADO**. La QA rechaza:
   - errores y `NaN`;
   - cuadros no deterministas;
   - colores que no son del tema;
   - otra tipografía;
   - filtros (brillo, desenfoque, sombras);
   - degradados que no sean la viñeta del fondo;
   - imágenes que no vengan de la biblioteca de siluetas, o siluetas que no cargaron.
8. **Revisión visual** (la QA no ve el diseño). Capturar el punto de entrada, el punto medio y el último cuadro (`index.html?timeline=...&t=<segundos>`) y compararlos contra la lista del §6.
9. **Documentarlo:**
   - una línea en `README.md → Componentes` si es de uso general;
   - las piezas nuevas (pose, contorno, glifo) en la sección del README que corresponda.

## 4. El kit (`engine/kit.js`)

Usar el kit en vez de escribir SVG a mano. Así los números salen redondeados y el estilo queda uniforme.

| Función | Para qué |
|---|---|
| `K.seg(t, a, b)` | Progreso 0 a 1 de `t` entre `a` y `b` |
| `K.ease.<curva>(p)`, `K.ez(nombre)` | Curvas de movimiento (lista en `DESIGN.md §5`) |
| `K.track(claves, t)` | Pista de claves `[[t, valor, "curva"], ...]` (números o listas) |
| `K.lerp`, `K.mixPt`, `K.clamp`, `K.rad` | Matemática básica |
| `K.rng(semilla)` | Azar determinista |
| `K.poly(puntos, color)`, `K.rect`, `K.circle`, `K.ellipse`, `K.path`, `K.line` | Formas básicas |
| `K.g(svg, transform)` | Agrupar y transformar |
| `K.star(cx, cy, R, color, giro)`, `K.starPts` | Estrellas |
| `K.roundel(cx, cy, R, {fg, bg, rings, glyph, rot})` | Emblema circular |
| `K.glyph(nombre, cx, cy, r, color)` | Glifos: `star`, `chevrons`, `arrow`, `sun`, `laurel`, `bars` |
| `K.figure(pose, opciones)` (usar `c.fig`) | Figura humana: `x`, `y` (suelo), `h`, `fill`, `flip`, `rot`, `build`, `hair`, `props` |
| `K.capsule(a, b, r1, r2)` | Miembro redondeado (para formas orgánicas propias) |
| `K.shape(...)` (usar `c.shape`) | Contorno de `shapes.json` |
| `K.circuits({...})` | Trazos de circuito que se dibujan solos |
| `K.esc(texto)` | Escapar texto |

Piezas disponibles:

- **Siluetas PNG** (biblioteca del perfil, lista en `SILUETAS.md §5`): 32 entre personas, bustos, vehículos y objetos. Es la primera opción.

- **Poses** (`shapes.json → poses`): `stand`, `stand-guard`, `hands-hips`, `run`, `leap`, `ready`, `aim`, `throw`, `dive`, `glide`, `hang`, `stride`, `kick`.
- **Complexiones** (`builds`): `hero`, `slim`, `suit`, `default`.
- **Accesorios** (`props`): `disc`, `pistol`, `wings`, `cape`.
- **Contornos** (`paths`): `bust-front`, `bust-soldier`, `head-profile`, `head-profile-bun`, `suit-bust`, `jet`, `chair`, `world`, `skyline`.

### Agregar una pose

Una pose son ángulos en grados:

- 0 apunta hacia abajo; positivo es hacia adelante.
- Brazos y piernas llevan `[ángulo del segmento superior, flexión del inferior]`.
- `lean` inclina el torso y `head` la cabeza.
- `view` va de 0,3 (perfil) a 1 (frente).

```json
"wave": { "view": 0.8, "armF": [150, 20], "armB": [-10, 8], "legF": [4, 0], "legB": [-4, 0], "head": -4 }
```

Probarla con una escena `figure` antes de usarla en otro componente.

### Agregar un contorno

Un camino SVG cerrado en su propia caja (`box: [ancho, alto]`), con `anchor` en el punto que se apoya (normalmente `[0.5, 1]`, el centro de la base). Puede llevar:

- `line`: detalle en línea, con su `lineWidth`, que se pinta del color opuesto con `lineFill`;
- `cut`: recorte, que se pinta con `cutFill`.

Siluetas genéricas: sin rasgos ni marcas reconocibles.

## 5. Errores frecuentes

| Error | Síntoma | Arreglo |
|---|---|---|
| Unir varias formas en un solo `path` con arcos en sentidos distintos | Huecos en las uniones | Un `path` por forma, o usar `c.fig` y `K.capsule` |
| `id` fijo en `clipPath` o `mask` | Durante una transición la escena anterior toma el recorte de la nueva | Prefijo `c.id + "-nombre"` |
| Medidas en píxeles | Se rompe en 9:16 o sin barras | Fracciones de `c.W` y `c.H` |
| Crédito tapado | La forma cruza el texto a mitad de escena | Revisar el primer y el último cuadro del crédito; desvanecer o encoger la forma en esa zona (como la boca del túnel) |
| `Math.random()` | La QA marca cuadros no deterministas | `K.rng(P.seed)` |
| `<image>` escrito a mano o imagen fuera de la biblioteca | La QA marca «imagen fuera de la biblioteca»; la imagen sale con su color original | `c.sil(...)` con un id del catálogo |
| Silueta que no aparece | La escena muestra la figura vectorial | El id no está en `catalogo.json` o la biblioteca no cargó: ver `__promoInfo.library` y `libraryFailed` |
| Silueta mal apoyada o cortada | Flota sobre el suelo o se sale del cuadro | Revisar `anchor` del catálogo; ajustar `y`, `h` o `silScale` en el JSON |
| Ritmo raro con `t` mayor que `c.d` | Saltos al final durante una transición | Usar `K.seg` y `K.track`, que se quedan en el último valor |
| Texto dentro del componente | Créditos con otro tamaño u otro color | El texto va en la pista `credits` del JSON |

## 6. Lista de aceptación de un componente

Se acepta solo si todo está marcado:

- [ ] Primera línea del comentario con el tipo y la frase. `label` en español.
- [ ] Todos los parámetros en `defaults`. Ninguna medida en píxeles fijos. Ningún color literal.
- [ ] Movimientos como pistas de claves editables desde el JSON, dentro de los rangos de `DESIGN.md §5`.
- [ ] Un protagonista, de un solo color. Como máximo tres capas en movimiento.
- [ ] Personas, bustos, vehículos y objetos con silueta PNG de la biblioteca (`sil`), con su respaldo vectorial.
- [ ] Al menos un tercio del cuadro libre en el punto medio, del lado donde va el crédito.
- [ ] Sin filtros, sombras, brillos, degradados propios, fotos, iconos, emojis ni otra tipografía.
- [ ] `qa.html` **APROBADO** en `noir-crimson`, `red-black`, `white-black` y `blue-black`.
- [ ] Revisado en captura de entrada, mitad y final. Se ve como parte de la demo puesta al lado de las otras escenas.
- [ ] Entrada en `data/components.json`. Piezas nuevas documentadas.
