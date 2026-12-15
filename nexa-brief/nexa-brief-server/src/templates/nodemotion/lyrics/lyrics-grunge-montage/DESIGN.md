# Grunge Montaje · identidad visual

ID `lyrics-grunge-montage` · NodeMotion / letras. El ejemplo usa metraje urbano en blanco y negro, papel rasgado, tiza, pincel y texto erosionado con golpes, ecos y cortes scan. El rojo destaca palabras y marcas sobre el contraste monocromo.

## Identidad y fuente

La configuración activa de la demo está en [assets/config.json](assets/config.json), `configs[id=default]`. El uso de medios y el estado editorial están en [info.json](info.json) y [CREDITS.md](CREDITS.md). Los valores siguientes describen esa configuración; otro episodio puede cambiarlos.

| Rol | Color |
|---|---|
| Acento rojo | `#E8292E` |
| Blanco para texto | `#F1F1EF` |
| Fondo negro / tinta | `#070707` / `#101010` |
| Papel / tiza | `#EDEDEA` / `#F5F5F2` |
| Gradación de fotos B/N | sombras `#040404`, luces `#EDEDED`, contraste `1.55` |

Las familias declaradas son Anton, Archivo variable y Oswald. La miniatura usa Anton; el peso, tamaño y ajuste dependen de la composición concreta. Las fuentes declaradas de la demo son remotas, consulta `fonts.googleUrl` en la configuración antes de reproducirla.

## Crear una pieza

- **Miniatura A, implementada en la guía de estilo:** título en Anton macizo y segunda fila en contorno. **B:** alterna filas en contorno y relleno. El grosor de contorno declarado es `0.02` y su unidad debe resolverse en el renderer. Ambas usan el fotograma de 12 s, con línea roja y pincel sobre metraje B/N, más la capa negra común al 20 %. Fuente: [thumbnail-style.json](thumbnail-style.json). La legibilidad y los tamaños finales necesitan revisión en la salida real.
- **Portada de plantilla, propuesta:** elegir un fotograma representativo con el marco de pincel y un titular corto. Conservar contraste B/N, acento rojo y texto erosionado. Verificar encuadre y lectura en cada formato antes de aprobar.
- **Intro:** la demo activa `intro.enabled`, usa título y artista configurables; su primera escena declarada va de 0 a 1,44 s. El contenido de ejemplo se sustituye por los datos de la pieza. Consultar `timeline[0]` y `intro` en la configuración.
- **Promoción, propuesta:** alternar tomas monocromas y textos golpeados, con intervenciones de papel rasgado y tiza. Mantener la sincronía con el audio y reservar el cierre para la marca aprobada.

## Movimiento y formatos

El catálogo declara golpes de texto, pilas, rejillas, pincel, papel y cortes scan; los cierres `v1` y `v2` se seleccionan mediante `outro.version` o `?outro=v1|v2`. La letra y los cortes siguen el reloj del audio y la línea de tiempo de la demo. [Catálogo de componentes](showcase/components.json).

La demo describe comprobaciones anteriores en 16:9 y 9:16 en [INFORME.md](INFORME.md). Las cajas, mínimos tipográficos, zonas seguras y tiempos de una portada promocional concreta quedan pendientes de medición y revisión visual; no asumir que el encuadre horizontal se traslada sin recomposición.

La [tarjeta existente](assets/card-poster.webp) muestra texto rojo erosionado sobre una escena monocroma con grano y un borde blanco rasgado. Sirve como referencia de identidad; la composición A/B de miniaturas se define en `thumbnail-style.json`.

## Identidad aplicada a miniaturas y promoción

Ficha para `lyrics-grunge-montage`. Los valores de esta sección describen las entradas predeterminadas del renderer de miniaturas. La configuración activa y los ajustes de cada opción pueden cambiar el resultado. [Tokens de NodeMotion](../../design-tokens.json) · [Guía común](../../DESIGN.md) · [Configuración](assets/config.json).

| Parámetro | A | B |
|---|---|---|
| Fuente declarada | Anton | Anton |
| Peso | 400 | 400 |
| Estilo tipográfico | normal | normal |
- **Roles compartidos:** `{"background": "black", "foreground": "white", "accent": "red", "subtitle": "red"}`.
- **Estilo del renderer:** `grunge`.
- **Tratamiento propio:** [thumbnail-style.json](thumbnail-style.json).
- **Dirección A/B:** A: título en Anton macizo como las palabras golpeadas del video, segunda fila en contorno como los fantasmas. B: alterna contorno y relleno, como las pilas repetidas. Fondo: fotograma del video a los 12 s (línea roja con marco de pincel sobre metraje B/N) con la capa negra común al 20%..
- **Tratamiento de filas:** `{"A": ["solid", "outline"], "B": ["outline", "solid", "outline", "solid"]}`.
- **Contorno declarado:** `0.02`.
- **Referencia visual existente:** [tarjeta de la demo](assets/card-poster.webp).
- **Piezas e intros:** [catálogo de componentes](showcase/components.json).

Para miniatura horizontal, el renderer común usa lienzo de referencia 1280 × 720. En su composición genérica, A admite hasta dos líneas y tamaño inicial máximo de 190 px, y B hasta cuatro líneas y 138 px. Las composiciones y capturas específicas de cada estilo pueden usar otras cajas y límites. La fuente, el encuadre y el contraste se verifican en la salida real.

**Portada y promoción, propuesta:** conservar la paleta, tipografías, composición y tratamiento de imagen documentados arriba. Cambiar título y medios según el encargo. Para una intro, consultar la configuración activa y el componente de la plantilla; usar los tiempos y movimientos que éste declara. Comprobar por separado 16:9 y 9:16 cuando ambos se necesiten.

- **Ajustes declarados de movimiento** en la configuración activa de la demo: `{"intro": {"enabled": true}, "outro": {"enabled": true, "version": "v1"}}`. Los parámetros son entradas de configuración; consulta el componente para su significado, precedencia y temporización efectiva.
