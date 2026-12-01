### 5. Referencia mínima de calidad (medida en el demo)
| medida | demo | mínimo para entregar |
|---|---|---|
| segmentos / palabras | 14 / 470 | 8–16 / 400–520 |
| piezas HUD | 86 (≈ 6 por segmento) | ≥ 4 por segmento de media |
| resaltados de región | 17 | ≥ 1 por noticia con país/estado |
| arcos | 11 | los trayectos y ataques que cuenta el guion |
| retratos | 9 (6 personas) | uno por cada persona nombrada con cargo (o silueta, avisada) |
| fotos de apoyo | 3 | ≥ 1 por cada 3–4 noticias |
| cámara | 18 poses | una pose por noticia, con intención |
| tipos de pieza distintos | 10 de 11 | ≥ 7 |

**Regla de oro:** cada hecho del guion se ve (un país que se ilumina, una cifra que sube, una persona con nombre y cargo, un hemiciclo que se llena, un arco que viaja). El texto (cintillo, nota) acompaña; nunca es lo único.

**Reglas de pantalla** (las comprueba la revisión visual, no el validador): un `topic` por franja (`slot`) a la vez; el cintillo arriba a la
izquierda, los hemiciclos arriba (y≈.25), contadores en el centro-bajo (y≈.62), subtítulos abajo (y≈.9): no pongas piezas ahí.
Textos cortos (el cintillo más largo del demo tiene 37 caracteres). Datos dudosos rotulados como tales («aproximado»). Todo lo que aparece sale del ledger.

### 2. Recetas: tipo de noticia → piezas (copiadas del demo)
| tipo | piezas (en este orden de entrada) |
|---|---|
| **Desastre natural / explosión** | `topic` → `city` del epicentro → `pulse` (ondas repetidas) → `range-ring` (`rings:[50,100,200]` km) → `counter` para magnitud/afectados → `timeline` de alerta, evacuación y asistencia |
| **Sanciones y aranceles** | `topic` → `choropleth` (`values` por ISO2, una sola capa; `scale` y `domain`) → `bar-compare` para los principales socios → `delta` para la variación → `route-icon` si cambia una ruta comercial |
| **Cumbre con acuerdo** | `highlight` anfitrión → `topic` → `city` sede → `timeline` con anclas en apertura, negociación y firma → `quote-card` atribuida → `counter` con la cifra del acuerdo |
| **Comparaciones económicas** | `topic` → `bar-compare` (2–6 barras, horizontal o vertical; `highlight` por etiqueta) → `delta` para explicar la variación |
| **Inflación / precio / evolución** | `topic` → `line-series` (1–3 series; `marker.t:"@palabra"`) → `delta` (`good:"down"` cuando una caída es favorable) |
| **Clasificación de países o sectores** | `topic` → `ranking` (3–5 nombres, bandera `flag` o `icon`) → `counter` con la primera cifra |
| **Reparto de resultados / presupuesto** | `topic` → `stacked-bar` (`parts`, `total`; leyenda para partes pequeñas) → `hemicycle` si son escaños |
| **Resumen de mercados** | `topic` → `ticker` (`items:[{label,value,change,unit}]`, hasta 6; franja fija, sin marquesina) |
| **Identidad de países / instituciones** | `flag-chip` (`code`) o `logo-chip` (`src`) → `topic` → `counter`; biblioteca de pictogramas en `icon-grid` por categoría |
| **Elecciones / votación** (EE. UU.) | `highlight` país en blanco → `topic` «FECHA · ELECCIONES» → `hemicycle` Cámara (`steps` por cifra) + `hemicycle` Senado → `chip` glifos de partido → `highlight` de los estados que cambian (`region_union`) |
| **Lo que podrá hacer / medidas** | `topic` → `photo-frame` del edificio → fila de 3 `chip` con icono (`db`, `eye`, `gavel`) con `y≈.62` |
| **Veto / mayoría cualificada** | `portrait` del presidente → `chip` `doc` con `badge:"red"` → 2 `hemicycle` pequeños + 2 `counter` `text:"2/3"` |
| **Ataque / guerra** | `highlight` país atacado (yellow) y atacante (red) → `highlight` `hatch-red` territorio ocupado → `topic` → `city` capitales → 2 `counter` (drones/misiles) → `glow` en los puntos de impacto → `arc` desde el atacante a cada ciudad (`tail`, `keep:False`) → `chip` icono (`bolt`, `drop`) con `badge:"red"` |
| **Ataque a una instalación** | `topic` «FECHA · LUGAR» → `city` con `pulse` → `arc` con `head:"dot"` desde el origen (`keep:True`) → `chip` icono → `chip` `drone` |
| **Cumbre / visita** | `highlight` país anfitrión → `topic` → `city` → 2 `portrait` junto a la ciudad (`dx`,`dy` opuestos) → `chip` de lo pedido → `counter` con `text` del acuerdo («437 M€») |
| **Negociación** | `highlight` de los países → `topic` + `topic` slots 1–3 (agenda) → `city` sede (`pulse`) → `arc` `dashed` desde cada capital a la sede → `portrait` del negociador |
| **Un bloque pide algo** (UE) | `highlight` del bloque (`region_union`) → `topic` → `chip` `glyph:"UE"` → `note` «Sin representación» |
| **Escándalo / renuncia** | `highlight` país → `topic` → `portrait` presidente → `counter` clientes/dinero (`suffix`) → `chip` `lock`/`chart` → `note` («Socio hasta 2025») → `hemicycle` de la votación → `topic` «RENUNCIA» → `portrait` sucesor |
| **Misión / veto cruzado / titulares** | `highlight` `hatch-orange` zona → `topic` «OTROS TITULARES» → `photo-frame` → 2 `chip` `ban` con país → `note` → segunda `photo-frame` |
| **Ataque puntual y advertencia** | `highlight` país (red) → `topic` → `city` con `pulse` → `note` del estrecho → `arc` `head:"arrow"` → `glow` |

Las seis piezas de datos usan `t` y `steps:[{t:"@palabra",…datos}]`; cada paso hereda el anterior y sustituye arrays completos. `count` controla el conteo/trazo y `stagger` la entrada por orden. `locale:"es-ES"`, `decimals` y `unit` controlan las cifras (`1.234,5`). Los paneles se ajustan completos por encima de y=.8. Demos y contratos exactos.

### 3. Cámara y colocación
- **Globo entero** (apertura y titulares): `center:[-32,14]`, `span` 125–200, `pitch` 0–15.
- **País**: `focus:[lon,lat]`, `span` 40–62, `pitch` 50–58, `dur` 3. **Ciudad / región**: `span` 14–24, `pitch` 48–58.
- Una pose por noticia, cuando empieza (`"@ancla"`); `dur` 2–3.6 s para el vuelo. Un acercamiento extra para el detalle (Kiev dentro de Ucrania).
- Posición de una pieza: **`at` (lugar) + `dx`,`dy` en px de diseño** si debe seguir al mapa; **`x`,`y` (fracción del cuadro)** si debe quedarse fija.
- Zonas del cuadro: cintillo arriba-izquierda (y≈.10 en 9:16, .155 en 16:9), hemiciclos y fotos arriba (y≈.21–.36), contadores y chips al centro-bajo
  (y≈.52–.64), subtítulos abajo (y≈.9). No coloques nada más abajo de y=.8.
- Retratos: máximo 2–3 a la vez; separa con `dx`,`dy` opuestos. Contadores: en pareja a x=.27 y x=.73.