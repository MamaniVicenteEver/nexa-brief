### 3. Qué imágenes necesita cada noticia (la lista de medios)
Plantilla mental por noticia.

| necesidad | cuándo | pieza | de dónde sale |
|---|---|---|---|
| **retrato de la persona** (presidentes, ministros, negociadores, líderes de oposición) | cada persona nombrada con cargo que sea protagonista | `portrait` (`src`, `name`, `role`) | Wikimedia Commons: foto oficial del gobierno/presidencia (dominio público o CC) |
| **lugar o edificio** (Capitolio, Kremlin, sede de la ONU, refinería, estrecho) | una por cada 3–4 noticias o cuando el lugar es el hecho | `photo-frame` (`src`, `caption`) | Commons; Pexels/Pixabay solo para escenas genéricas |
| **mapa / zona** | siempre que haya un lugar | `highlight` + `city` | dataset geográfico del motor (no se descarga) |
| **objeto o evento** (dron, misil, urna, reunión) | solo si no hay pieza de icono que lo cuente | `chip` con icono (`drone`, `shield`, `bolt`, `drop`, `gavel`, `vote`…) | iconos vectoriales del motor |

Prioridad cuando no alcanza la cuota de fotos: **1)** retratos de protagonistas, **2)** foto del lugar clave de la noticia principal, **3)** bandera,
**4)** logo. El demo usó 8 imágenes distintas (5 retratos de 5 personas y 3 fotos de apoyo) para 14 segmentos.

#### Criterios de una buena foto
- **Retrato**: frontal o 3/4, cara completa y centrada, fondo limpio, ≥ 600 px de lado menor, **reciente** (≤ 2 años: la gente cambia), foto oficial si existe,
  sin marcas de agua ni texto superpuesto. Verifica a ojo que es la persona correcta (el nombre del archivo y la descripción de Commons a veces fallan).
- **Lugar**: horizontal (los marcos son 3:2), reconocible, sin gente identificable en primer plano si el tema es sensible.
- **Prohibido**: imágenes generadas por IA presentadas como reales, capturas de redes sociales, fotos de medios con copyright, fair use, NC/ND.
  Para una persona sin foto libre: `portrait` **sin `src`** (dibuja una silueta) y avísalo en el reporte; no inventes una foto.
- No se dibuja sobre el video.