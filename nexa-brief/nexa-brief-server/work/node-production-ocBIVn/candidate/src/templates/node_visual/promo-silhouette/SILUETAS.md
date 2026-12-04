# Siluetas de imagen (componentes PNG) · estándar

Las personas, bustos, aviones, naves y objetos de Silhouette Sequence son **imágenes PNG sin fondo** de una biblioteca compartida. El motor no las dibuja a mano. Así se ven con anatomía y proporciones reales, y la misma silueta sirve para cientos de videos de temas distintos.

Este documento manda sobre cómo se crean, se guardan y se usan. Va junto con `DESIGN.md` (aspecto) y `COMPONENTES.md` (código).

---

## 1. Dónde vive cada cosa

| Qué | Dónde | Por qué |
|---|---|---|
| PNG listos, catálogo y originales | Perfil: `resources/siluetas/` → `png/<id>.png`, `catalogo.json`, `raw/<id>.png`, `logs/` | Los medios viven en el perfil, nunca en `src/` |
| Descripción de cada silueta y estilo común | Plantilla: `tools/siluetas/specs.json` y `tools/siluetas/estilo.txt` | Son JSON y texto: se versionan con la plantilla |
| Herramientas | Plantilla: `tools/siluetas/gen.sh`, `process.py`, `sheet.py` | Solo código |
| Uso en escenas | Parámetro `sil` (o `portraitSil`, `chairSil`) en `defaults` o en el JSON de la escena | Toda la configuración en JSON |

El motor encuentra la biblioteca por `config.json → library.base` (por defecto `/biblioteca/siluetas/`, que publica `serve.py`). Con `?lib=<url>` se usa otra.

## 2. Cómo es una silueta válida

1. **Negro puro con transparencia.** Sin fondo, sin grises, sin degradados, sin texturas, sin sombra en el suelo. El motor la pinta con un solo color del tema usando su transparencia como máscara, así que el color del PNG no importa: lo que cuenta es la forma.
2. **Maciza, como un recorte de papel.** Sin líneas de músculos, costuras, cinturones, pliegues ni rasgos de cara. El blanco (que queda transparente) aparece solo:
   - entre miembros separados y el cuerpo;
   - en los pocos detalles pedidos a propósito: los anillos del escudo, las líneas del pecho del busto con insignia, el collar, la cinta del parche, las ventanas del helicóptero.
3. **La pose se lee solo por el contorno**, incluso pequeña. Si hay que mirar dentro de la silueta para entenderla, no sirve.
4. **Anatomía y proporciones reales**, manos y pies naturales, estilo de secuencia de títulos de cine de los años sesenta.
5. **Anónima.** Ninguna persona real ni personaje de una franquicia. Sin emblemas, logos ni insignias de terceros.
6. **Encuadre.** Sujeto completo con margen. Solo los bustos se cortan, y solo por abajo, en recta.
7. **Una dirección clara** (`facing` en el catálogo). Para mirar al otro lado se usa `flip` en el JSON; no se genera otra imagen.

Lo que rechaza la revisión (cualquiera basta): líneas internas decorativas, aspecto de cómic o de icono de stock, fondo gris o con viñeta, piezas cortadas por el borde, dedos o pies deformes, dos sujetos, un objeto que parece otra cosa (por ejemplo, un parche blanco que parece gafas).

## 3. Crear una silueta nueva

1. **Describirla** en `tools/siluetas/specs.json`, con una entrada por silueta:

   ```json
   "person-wave": {
     "kind": "person",
     "label": "Persona saludando",
     "facing": "front",
     "tags": ["política"],
     "size": "1024x1536",
     "subject": "a woman in a suit standing in front view waving with one raised open hand, other arm relaxed, clear white gaps between arms and body"
   }
   ```

   | Campo | Valores |
   |---|---|
   | `id` (la clave) | inglés, en minúsculas y con guiones: `person-…`, `bust-…`, `jet-…`, `ship-…`, `chair-…`. Nunca se renombra una vez usada |
   | `kind` | `person`, `bust`, `vehicle`, `object-ground` |
   | `facing` | `left`, `right`, `front`, `none` |
   | `size` | `1024x1536` (vertical: personas, bustos, objetos altos) o `1536x1024` (horizontal: vehículos, figuras en vuelo o en carrera) |
   | `anchor` (opcional) | `center` para vehículos y figuras en vuelo; `top` para una figura colgada. Sin `anchor`, el punto de apoyo es el suelo (centro de masa abajo) |
   | `subject` | la pose en inglés, concreta: vista (de perfil, de frente, tres cuartos), hacia dónde mira, qué hace cada brazo y pierna, peinado, ropa, y qué huecos blancos se quieren |

   El estilo común (`estilo.txt`) se agrega solo. No se repite en `subject` ni se cambia para una silueta: si cambia, cambia para todas.
2. **Generarla** con Codex (modelo `gpt-6-luna`, esfuerzo `xhigh`, herramienta nativa de imágenes, sin clave de API):

   ```bash
   cd src/templates/nodemotion/commercial/promo-silhouette/tools/siluetas
   ./gen.sh person-wave                 # una
   ./gen.sh person-wave person-salute   # varias en paralelo
   ```

   Requiere `codex login status` = sesión de ChatGPT. La imagen se copia desde la carpeta de **esa** sesión de Codex (identificador de la sesión), nunca de otra. Resultado en `logs/_hecho.txt` (`OK` o `FALLO`). Para usar Terra: `MODEL=gpt-6.1-terra EFFORT=high ./gen.sh …`.
3. **Revisar el original** (`raw/<id>.png`) con la lista del §2 y una hoja de contactos:

   ```bash
   python3 sheet.py "$LIB/raw" /tmp/hoja.jpg person-wave,person-salute
   ```

   Si no cumple, se corrige el `subject` (más concreto: qué no debe aparecer) y se vuelve a generar. No se retoca a mano.
4. **Procesarla** (transparencia, recorte, punto de apoyo, huecos y catálogo):

   ```bash
   python3 process.py "$LIB/raw" "$LIB" specs.json
   ```

   - Transparencia: cuanto más oscuro el píxel, más opaco (se conserva el borde suave). Se quitan motas sueltas.
   - Recorte al contorno con 6 px de aire; lo que se apoya queda al ras abajo. Lado mayor de 1400 px como máximo.
   - `anchor`: punto que el motor coloca en `(x, y)`.
   - `holes`: huecos cerrados (posición y radio en fracciones), por ejemplo los aros de las turbinas, para dibujar piezas móviles dentro.
   - Se escriben `sha256`, origen y licencia en `catalogo.json`.
5. **Probarla en una escena** (ver §4) en los cuatro temas y pasar `qa.html`.

## 4. Usarla en una escena

En el JSON de la escena o en los `defaults` del componente:

```json
{ "id": "s40", "type": "figure", "start": 0, "end": 3.5, "bg": "paper",
  "params": { "figures": [{ "pose": "stand", "sil": "person-wave", "x": 0.68, "y": 0.9, "h": 0.66, "flip": true }] } }
```

| Parámetro | Qué hace |
|---|---|
| `sil` | id de la biblioteca. Si no existe o la biblioteca no cargó, el componente usa su versión vectorial (`pose`, `shape`) |
| `x`, `y` | punto de apoyo en fracción del cuadro (suelo para personas; centro para vehículos) |
| `h` | alto de la imagen en fracción del alto del cuadro |
| `silScale` | multiplica `h` solo para la imagen (ajuste fino sin tocar el resto de la escena) |
| `flip`, `rot` | espejo horizontal y giro en grados |
| `fill` | rol de color (`ink` por defecto). Nunca un color literal |

En código (ver `COMPONENTES.md`):

- `c.sil(id, x, y, alto, color, {flip, rot, opacity, w, anchor})`;
- `c.fig(pose, {…, sil})` y `c.shape(nombre, …, {sil})`, que usan la imagen si existe;
- `c.silItem(id)` (entrada del catálogo) y `c.silBox(id, x, y, alto)` (caja en píxeles, para ubicar piezas en `holes`).

Reglas de uso:

1. **Una silueta, un color**, siempre por rol del tema. La QA rechaza imágenes que no vengan de la biblioteca.
2. **Escala del protagonista** según `DESIGN.md §4`: cuerpo entero entre 13 % y 66 % del alto; planos cercanos entre 110 % y 160 %.
3. **Movimiento**: la silueta se desplaza, entra o escala; no se deforma ni se anima por partes. Las piezas que giran (turbinas) se dibujan en vector dentro de sus `holes`.
4. **Crédito en el lado vacío.** Mirar el primer y el último cuadro del crédito.

## 5. Biblioteca actual (32 siluetas)

| Grupo | Siluetas |
|---|---|
| Personas en acción | `person-run`, `person-run-shield`, `person-leap-shield`, `person-throw`, `person-kick`, `person-glide-wings`, `person-hang`, `person-ready-woman`, `person-aim-woman` |
| Personas de pie | `person-stand`, `person-stand-woman`, `person-stand-shield`, `person-hands-hips-woman` |
| Política y discurso | `person-stride`, `person-speaker-podium`, `person-raised-fist`, `person-flag-bearer` |
| Bustos de perfil | `bust-profile-man`, `bust-profile-insignia`, `bust-profile-eyepatch`, `bust-profile-woman-bun`, `bust-profile-woman-gun` |
| Bustos de frente | `bust-front-soldier`, `bust-front-woman`, `bust-suit-man` |
| Vehículos | `jet-side`, `jet-top`, `helicopter-side`, `warship-side`, `carrier-flying` (con 2 huecos de turbina) |
| Objetos | `chair-office`, `skyline-city` |

La lista viva está en `catalogo.json` del perfil.

## 6. Licencia

Imágenes generadas para Nexa Brief con Codex, sin material de terceros. En `catalogo.json` cada una lleva `origin`, `license` y `sha256`. En el `licencias.json` de cada video se declaran como «propia (imagen generada)».
