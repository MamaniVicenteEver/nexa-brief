# Integrar un diseño al modo asistente

El catálogo actual contiene Cara a Cara, Rough y cinco diseños NodeAtlas. Cada adaptador mantiene su contrato; las pruebas reales de producción por diseño siguen pendientes.

## 1. La regla

La IA elige; el servidor arma. El asistente externo recibe las instrucciones de la etapa y el catálogo de piezas del diseño, y entrega datos. No escribe código, JSON de escena ni rutas. El servidor pone la voz, arma la escena, valida y deja el video en Preparación.

## 2. Qué hay y dónde vive (una sola copia de cada cosa)

| Qué | Dónde | Quién lo edita |
|---|---|---|
| Flujo común (etapas, estado, investigación, descarga de imágenes, reintentos, cierre en Preparación) | `src/core/agente/flow.py` | solo cuando cambia el flujo de todos |
| Lo propio de cada diseño (instrucciones, validación, voz, escena) | `src/core/agente/designs/<adaptador>.py` | el que integra el diseño |
| Qué diseños se pueden pedir y con qué adaptador | `src/core/agente/enabled.json` | el que integra el diseño |
| Texto de las instrucciones del noticiero | documentos del propio kit (`GUION.md`, `INVESTIGACION.md`, `AGENTE.md`, `MENU.md`) | quien mantiene el diseño |
| Qué secciones de esos documentos se muestran y los límites | `noticiero/agente.json` (solo datos) | quien mantiene el diseño |
| Piezas disponibles y sus campos | `noticiero/componentes.json` (catálogo del motor) | quien mantiene el motor |
| Controles de calidad | `noticiero/tools/check.py` y `prepare_scene` del Showcase | los mismos de la app |
| Esquema de herramientas MCP | `nexa-render-mcp/src/.../tools/production.py` | casi nunca |

Si cambia un prompt del noticiero, se edita su documento y el MCP lo muestra en la siguiente petición. No hay copias en el servidor del MCP ni en el flujo.

`src/core/agente/designs/docs.py` lee las secciones indicadas de un documento y quita lo que no debe ver un cliente externo: bloques de código y frases con comandos, rutas, herramientas internas o nombres de roles. Una prueba comprueba que ninguna instrucción filtre esos términos.

## 3. Flujo común

| Etapa | Entrega la IA | Lo que hace el servidor |
|---|---|---|
| 1 `entregar_investigacion` | Markdown y fuentes | mínimos del diseño; guarda |
| 2 `entregar_guion` | segmentos y textos de publicación | valida con las reglas del diseño; genera voz y transcripción |
| 3 `entregar_medios` | imágenes con URL, licencia y crédito | descarga segura, formato, tamaño |
| 4 `entregar_escenas` | la composición, con la forma que indica el diseño | arma, valida y deja el video en Preparación |

Todas las herramientas son las mismas para cualquier diseño. `entregar_escenas` recibe un objeto cuya forma explican las instrucciones de la etapa. `entregar_guion` solo exige `id` y `text` por segmento; `act`, `tone` e `intensity` los pide cada diseño cuando los necesita.

## 4. Agregar un diseño nuevo

1. Escribir `designs/<adaptador>.py` con las funciones que lista el docstring de `designs/__init__.py`: `characters`, `durations`, `plan_request`, `create`, `research_limits`, `media_limits`, `brief`, `scene_context`, `deliver_script`, `audio`, `deliver_scene`, `progress`.
2. Si el diseño se escribe en documentos, crear su `agente.json` (límites y secciones por etapa) y leerlo con `docs.read`. No copiar texto.
3. Si el diseño tiene catálogo de piezas, ofrecerlo desde el catálogo del motor, no a mano.
4. Añadir la entrada en `enabled.json` con `"adaptador"` (y `"contrato"`).
5. Reiniciar el API del servidor.

Las particularidades de un diseño (personaje, voz propia, forma de escena distinta) caben en su adaptador sin tocar el flujo común ni el MCP.

## 5. Atlas noticiero en el modo asistente

- Pedido: `crear_video` en NodeAtlas. La duración la fija el diseño (voz de 120 a 200 s); no se elige.
- Investigación: mínimo 8 fuentes. Instrucciones: secciones 1 y 2 de `INVESTIGACION.md`.
- Guion: 8 a 16 segmentos, 400 a 520 palabras, hasta 70 por segmento. El tono (aceleración), la intensidad (0,5) y la voz (Charon) los pone el servidor. Instrucciones: `AGENTE.md` §1 y `GUION.md` §1, 2, 3 y 6. Sin arco narrativo ni nivel de título (el kit pide estilo noticiero).
- Voz: perfil fijo del kit (`voz.json`). Si el ritmo, el error de transcripción o la duración salen fuera de tolerancia, el video vuelve a la etapa de guion con un mensaje. Después se transcribe y se añaden 7,2 s de silencio para el cierre visual.
- Imágenes: mínimo 4, máximo 16. Instrucciones: `INVESTIGACION.md` §3.
- Escenas: el asistente entrega un plan. Por segmento: cámara y piezas del catálogo con sus campos y la palabra de la voz donde entran. Las imágenes se nombran por su id. Los lugares se declaran con longitud y latitud, y las regiones propias como listas de países o estados del mapa.
- El servidor comprueba piezas y campos contra el catálogo, que cada ancla sea una palabra del segmento, que existan imágenes, lugares y regiones, arma la escena con la biblioteca del kit y la pasa por `check.py` y por `prepare_scene`. Los errores vuelven con su ubicación en el plan (`segmentos[3].piezas[2].t`). Si no se indica `out`, la pieza sale cuando empieza el segmento siguiente.
- Entrada HTML (`index.html`): se copia de `noticiero/plantilla/index.html`, el mismo archivo que usa el demo. Nunca se escribe a mano. Al cerrar cada video se vuelve a copiar, y dos pruebas (`tests/unit/test_agente_designs.py`, `-k news_index`) comprueban que es idéntico a la plantilla y que no hay un `canvas` suelto que tape el HUD.
- Resultado: video en Preparación, sin grabar ni publicar.

## 6. Verificado y pendiente

Verificado:
- El plan reconstruido a partir del demo reproduce la escena del demo (86 piezas de pantalla, 11 arcos, 18 cámaras) y pasa `check.py` con 0 errores y `prepare_scene`.
- Rechazos por campo: pieza desconocida, campo no permitido, ancla fuera del segmento o inexistente, imagen no entregada, lugar sin declarar, tipo de dato incorrecto, segmento faltante.
- Las instrucciones de las cuatro etapas del noticiero no contienen rutas, comandos ni nombres de roles.
- Las instrucciones de Cara a Cara son idénticas a las del flujo anterior (3 personajes, 4 etapas).
- 18 pruebas nuevas (`tests/unit/test_agente_designs.py`) y 71 del MCP pasan.
- 2026-11-25: los videos de NodeAtlas hechos antes tenían una entrada HTML escrita a mano con una regla de CSS que dejaba el mapa encima del HUD. Se regeneró solo su `index.html`; se comprobó en navegador a t=2 y t=20 s.

Pendiente:
- Reiniciar el API del servidor y probar un video completo por el MCP (voz real).
- Decidir la estrategia de títulos de publicación para NodeAtlas (hoy la de la categoría) y la categoría de publicación (`node_atlas` o `node_politics`).
- Capturas para revisión visual: no se generan hasta que se autoricen.
- Miniaturas y capítulos del paquete de publicación completo: siguen en la app (`publishing check`).
- `flag-fill` no se ofrece hasta definir su revisión visual.


## 7. Revisión final, miniatura y estado listo (2026-11-25)

- Después de `entregar_escenas` el video no queda listo de inmediato. El servidor corre la revisión final en segundo plano (`src/core/agente/revision.py`), entre 2 y 4 minutos. Mientras tanto `consultar_trabajo` devuelve `processing` con etapa "revision".
- Revisión: saca cuadros del video en tres instantes (la portada a los 6 s, la mitad y casi el final). Compara cada cuadro con y sin los canvas que no son del HUD. Si el cuadro cambia, algo tapa el texto: el video no queda listo y el motivo va al asistente. `reintentar_trabajo` vuelve a intentarlo.
- Miniatura: solo si el diseño tiene `"miniatura": true` en `enabled.json` (noticiero y prototipo sí; Cara a Cara no). Se escribe la miniatura A desde el título de YouTube (lo que va antes de «|», con la última palabra en acento) sobre el cuadro limpio de la portada.
- No se dejan notas de «revisión pendiente». El estado listo llega solo cuando la revisión pasa.
- Una revisión a la vez en el servidor, porque cada una abre Chromium.
- Verificado: calibración en un video real (página correcta: ningún tapado; página con el error de antes: tapado detectado). Pruebas con copia temporal y productor falso: listo sin observaciones, fallo con motivo, y los diseños sin miniatura no generan póster.
- Pendiente: el paquete editorial v2 («Antes de publicar»). Requiere decidir la estrategia de títulos y textos para NodeAtlas. La categoría usa hoy `title_alarmista_v1` y `thumb_two_modes_v1`, que exige una miniatura B con foto. También hace falta que la etapa de publicación pida las piezas del paquete v2.


## 8. Publicación (paquete v2) del noticiero (2026-11-25)

- Después de la revisión final, el video espera la etapa `publicacion`. Ahí la IA entrega títulos, miniatura, descripción, etiquetas y comentario fijado con `entregar_publicacion`. El video no queda listo hasta que el paquete pasa las reglas.
- Contexto (`ver_instrucciones` en esa etapa): las reglas vigentes de las estrategias de la categoría (títulos, miniaturas, descripción, plataformas, etiquetas, comentario fijado y agradecimiento), los tres componentes de miniatura del Showcase del diseño, los medios con su licencia, los segmentos con su tiempo de inicio y un ejemplo con marcadores (sin hechos del video).
- Miniaturas: A = `noticiero.miniatura-texto`, B = `noticiero.miniatura-texto-imagen`, C = `noticiero.miniatura-tabloide`. Las tres son el componente `common.tabloid` del Atlas con distintos parámetros, como en la demo. Se documentan en el catálogo del Showcase del noticiero.
- El servidor calcula lo que no es texto: los capítulos con tiempos reales (a partir del segmento elegido), las fuentes del ledger y los créditos de los medios. Después valida el paquete con `check_package` y lo guarda con `save_package`.
- Si la validación falla, devuelve los errores por campo (por ejemplo `titulos.youtube`, `miniatura.texto_imagen`, `descripcion.capitulos`) y la IA corrige y vuelve a entregar.
- Al validar bien, renderiza las miniaturas A, B y C (y C solo si hay tabloide) en segundo plano y deja el video listo. Si el render falla, el estado queda en error y `reintentar_trabajo` vuelve a intentarlo.
- La categoría de publicación viene de `agente.json` (`publicacion.categoria`, hoy `node_politics`, como la demo). Las etiquetas obligatorias de esa categoría (por ejemplo `#historia` en TikTok y `#Historia` en Facebook) las recibe la IA en el contexto.
- Diseños: `PUBLISHES_BY_STAGE = True` en el adaptador del noticiero. Cara a Cara no lo tiene y publica como antes.
- Verificado: 32 pruebas de la publicación, la revisión y el flujo; el contexto se generó con datos reales del video de ChatGPT (11 segmentos, 9 medios, 3 componentes y etiquetas obligatorias).

## 9. NodeTech · Rough (modo asistente)

El diseño `rough` usa el flujo por etapas del agente y el productor existente del kit. El servidor crea el episodio en el perfil activo con el mismo comando y configuración de la aplicación; la IA entrega investigación, guion, medios y un plan de planos. No escribe código ni rutas del servidor.

- Investigación: tabla de hechos numerados, cada uno con fuente entregada; mínimo ocho o dos por minuto, lo que sea mayor.
- Guion: rangos y actos de la narrativa elegida; la voz y la transcripción las genera el productor. Un resultado de voz con error aproximado superior a 0,25 vuelve a guion.
- Medios: imágenes y clips identificados, con crédito y licencia. La descarga de clips admite HTTPS de Pexels y Pixabay, limita tamaño y redirecciones y prepara H.264 de hasta 20 s con el presupuesto de herramientas pesadas. Solo se usan medios aprobados en el episodio. La preparación de medios de Rough corre en segundo plano; consultar el trabajo indica cuándo terminó y detalla cualquier rechazo. Tras una interrupción, se vuelven a entregar los medios pendientes.
- Escenas: componentes canónicos de `design-definitions/rough/catalog.json`, parámetros validados y anclas de la transcripción. Se ejecuta el `check_storyboard.py` existente. Los videos largos siguen exigiendo cuatro piezas específicas distintas; el flujo asistido puede usar piezas compartidas marcadas como específicas o configuradas con los datos concretos del tema, ligadas con una explicación a una frase del guion, sin copiar componentes al episodio.
- Revisión: se comprueban tres cuadros, errores del reproductor, cuadros uniformes y posibles tapados. Al entregar el paquete v2, la miniatura elegida se sincroniza con la apertura, se comprueba otra vez la escena y se revisan los cuadros antes de las miniaturas. El paquete guardado debe pasar las mismas reglas que la revisión de la aplicación antes de marcar el video listo.
- El MCP admite hasta 150 segmentos y entrega de imágenes y clips en varias llamadas. Al cambiar este esquema hay que reconstruir la pasarela y actualizar el conector de ChatGPT para que vea los nuevos campos.

La salida es un video en Preparación, sin grabación ni publicación automáticas. La generación real de voz y la descarga real de clips dependen de sus proveedores y requieren pruebas operativas con un pedido autorizado.
