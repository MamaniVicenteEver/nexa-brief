Antes: [CALIDAD.md](../../../../../skills/CALIDAD.md) (manda) y, si orquestas, [ORQUESTACION.md](../../../../../skills/ORQUESTACION.md).
Al delegar: [PLANTILLA-BRIEF.md](../../../../../skills/PLANTILLA-BRIEF.md). Al entregar: [PLANTILLA-INFORME.md](../../../../../skills/PLANTILLA-INFORME.md) como `INFORME.md`.

## Específico de esta skill

# binary · NODEHISTORY — hoja rápida

> GENERADO por `tools/catalog.py`. No editar a mano. Detalle completo de cada parámetro: `CATALOG.md`.
> Beat: `{ "at": "palabras ancla exactas de la voz", "use": "componente", "params": {…} }`; el 1.º en `"t": 0`.

## Componentes de binary

- **`binary.title`** — Título de apertura GIGANTE hecho de 0 y 1 (~80% del cuadro, estilo cartel: cada renglón ocupa todo el ancho) con antetítulo y línea; las partículas convergen desde el polvo. Parámetros: text*, textPortrait, kicker, treatment(classic|clear), fit(lines|block), font, fill, morph
  `{"use": "binary.title", "params": {"text": "LA NOCHE\nQUE CAMBIÓ\nBERLÍN", "textPortrait": "LA NOCHE\nQUE CAMBIÓ\nBERLÍN", "kicker": "BERLÍN · 1989", "fill": 0.93, "treatment": "clear"}}`
- **`binary.word`** — Palabra o número grande hecho de glifos. Parámetros: text*, kicker, note, textPortrait, treatment(classic|clear), size, font, morph
  `{"use": "binary.word", "params": {"text": "LA SEÑAL\nSE APAGÓ", "kicker": "ATLÁNTICO · 1858", "note": "EL CABLE DEJÓ DE RESPONDER", "treatment": "clear"}}`
- **`binary.portrait`** — Retrato en glifos 0 y 1. Parámetros: src*, caption, portraitShape(classic|circle|square), zoom, focusX, focusY, sub, size, contrast, brightness, threshold, counter, cell, morph
  `{"use": "binary.portrait", "params": {"src": "assets/media/turing.jpg", "caption": "Alan Turing", "sub": "RETRATO DE JUVENTUD", "portraitShape": "circle", "zoom": 1.45, "focusX": 0.51, "focusY": 0.3, "cell": 1.35, "contrast": 1.18}}`
- **`binary.icon`** — Construye un objeto con 0 y 1. Parámetros: icon*, size, tag, caption, treatment(classic|clear), outline, spin, morph, callouts
  `{"use": "binary.icon", "params": {"icon": "cableShip", "tag": "BUQUE CABLERO", "caption": "ESQUEMA DE UN BARCO PARA TENDER CABLE", "size": 0.97, "treatment": "clear", "callouts": [{"label": "RODILLO", "x": 0.14, "y": 0.69}, {"label": "BRAZO DE CARGA", "x": 0.76, "y": 0.52}]}}`
- **`binary.orbit`** — Ciclo: forma central de glifos dentro de un anillo punteado con 2-6 etapas alrededor; un punto recorre el anillo y la etapa activa se ilumina. Parámetros: icon, labels, tags, treatment(classic|clear), period, morph
  `{"use": "binary.orbit", "params": {"icon": "gear", "labels": ["PROBAR", "MEDIR", "AJUSTAR", "REPETIR"], "tags": ["CICLO DE PRUEBAS"], "period": 4, "treatment": "clear"}}`
- **`binary.grid`** — Un tablero modular ensambla y enciende copias de un objeto. Parámetros: icon, count, label, revealSec, morph
  `{"use": "binary.grid", "params": {"icon": "waves", "count": 12, "label": "ESTACIONES DE RELEVO", "revealSec": 3.2}}`
- **`binary.chart`** — Curva de datos hecha de glifos que se dibuja de izquierda a derecha sobre ejes finos; etiqueta en el punto final ('DÍAS → HORAS'). Parámetros: curve(decay|growth|linear|s), startLabel, endLabel, axisX, axisY, treatment(classic|clear), drawSec, morph
  `{"use": "binary.chart", "params": {"curve": "decay", "startLabel": "SEÑAL FUERTE", "endLabel": "SEÑAL DÉBIL", "axisX": "DISTANCIA · ESQUEMA", "treatment": "clear"}}`
- **`binary.tunnel`** — Anillos de 0 y 1 avanzan hacia la cámara. Parámetros: rings, speed, text, morph
  `{"use": "binary.tunnel", "params": {"rings": 14, "text": "A TRAVÉS DEL TIEMPO"}}`
- **`binary.rays`** — Un pulso viaja por circuitos de 0 y 1 hasta terminales visibles. Parámetros: mode(fan|x|burst), count, highlight, label, drawSec, morph
  `{"use": "binary.rays", "params": {"mode": "fan", "count": 7, "highlight": 4, "label": "UNA SEÑAL, SIETE RUTAS", "drawSec": 2.25}}`
- **`binary.frame`** — Foto documental en blanco y negro rodeada por dígitos. Parámetros: src*, title, sub, ar, treatment(classic|archive), fit(cover|contain), focusX, focusY, size, tilt, morph, logo, logoName, logoPos(auto|top-left|top-right|bottom-left|bottom-right), logoSize, logoInvert
  `{"use": "binary.frame", "params": {"src": "assets/media/bletchley.jpg", "title": "Bletchley Park", "sub": "INGLATERRA · ARCHIVO", "treatment": "archive", "fit": "contain", "size": 0.88}}`
- **`binary.bubble`** — Globo de diálogo trazado en dígitos blancos. Parámetros: text, size, morph
  `{"use": "binary.bubble", "params": {"text": "¿ALGUIEN\nNOS ESCUCHA?", "size": 0.9}}`
- **`binary.floor`** — Un piso en perspectiva de 0 y 1 fluye desde el horizonte. Parámetros: text, speed, morph
  `{"use": "binary.floor", "params": {"text": "¿QUÉ QUEDÓ DESPUÉS?"}}`
- **`binary.introv1`** — Miniatura de solo texto en el estilo monocromo de binary: el título hecho de partículas 0/1, en blanco puro, con la fecha en letras blancas encima. Parámetros: text*, textPortrait, kicker, fit(lines|block), font, fill, morph, highlight, sub, glow
  `{"use": "binary.introv1", "params": {"text": "EL HOMBRE\nQUE ROMPIÓ\nENIGMA", "kicker": "ALAN TURING · 1940", "highlight": "ENIGMA"}}`
- **`binary.introv2`** — Título y retrato construidos con 0 y 1. Parámetros: text*, textPortrait, kicker, highlight, sub, src, video, poster, start, rate, loop, imageSide(auto|left|right), zoom, focusX, focusY, imageCell, treatment(classic|clear), portraitShape(oval|circle|square), contrast, gamma, threshold, glow, morph, logo, logoName, logoPos(auto|top-left|top-right|bottom-left|bottom-right), logoSize, logoInvert
  `{"use": "binary.introv2", "params": {"text": "ELLA LO\nPREVIÓ", "kicker": "APOLO 11 · 1969", "src": "assets/media/hamilton.jpg", "imageSide": "right", "treatment": "clear", "portraitShape": "circle", "zoom": 3, "focusX": 0.408, "focusY": 0.165, "imageCell": 1.36, "contrast": 1.24, "threshold": 0.1}}`
- **`binary.reveal`** — Reconstruye una foto en 0 y 1. Parámetros: src*, caption, ending(photo|glyphs), cell, morph
  `{"use": "binary.reveal", "params": {"src": "assets/media/brandenburgo.jpg", "caption": "PUERTA DE BRANDEBURGO", "ending": "photo"}}`
- **`binary.document`** — El documento se arma con dígitos, revela el archivo original y se acerca a la línea indicada. Parámetros: src*, title, focus, morph
  `{"use": "binary.document", "params": {"src": "assets/media/nota.jpg", "title": "LA NOTA DE SCHABOWSKI", "focus": {"x": 0.49, "y": 0.55, "w": 0.54, "h": 0.12}}}`
- **`binary.lyric`** — Las palabras de una frase breve se encienden en 0 y 1 al ritmo de la voz. Parámetros: text, label
  `{"use": "binary.lyric", "params": {"text": "UNA SEÑAL CAMBIÓ TODO", "label": "EL MOMENTO DEL GIRO"}}`
- **`binary.route`** — Traza una ruta de 0 y 1 entre paradas. Parámetros: stops*, title, drawSec, morph
  `{"use": "binary.route", "params": {"title": "RUTA DEL CABLE · ESQUEMA", "stops": [{"label": "IRLANDA", "x": 0, "y": 0.22}, {"label": "ATLÁNTICO", "x": 0.52, "y": 0.68}, {"label": "TERRANOVA", "x": 1, "y": 0.4}]}}`
- **`binary.cutaway`** — Diagrama de capas concéntricas. Parámetros: layers*, title, stepSec, morph
  `{"use": "binary.cutaway", "params": {"title": "CORTE DEL CABLE · ESQUEMA", "layers": ["BLINDAJE", "AISLAMIENTO", "CONDUCTOR"]}}`
- **`binary.signal`** — Una señal recorre el cuadro en dígitos. Parámetros: mode(pass|drop), title, origin, destination, drawSec, morph
  `{"use": "binary.signal", "params": {"title": "UN PULSO A TRAVÉS DEL OCÉANO", "mode": "drop", "origin": "EMISOR", "destination": "RECEPTOR"}}`
- **`binary.compare`** — Enfrenta dos archivos en mosaicos de 0 y 1. Parámetros: left*, right*, first, second, title, switchAt, morph
  `{"use": "binary.compare", "params": {"left": "assets/media/mauerbau.jpg", "right": "assets/media/mauerspecht.jpg", "first": "LEVANTAR EL MURO", "second": "ABRIR EL MURO", "title": "BERLÍN · EL MURO EN DOS MOMENTOS"}}`
- **`binary.scan`** — Un barrido de luz enciende los dígitos del archivo y marca un detalle con un recuadro. Parámetros: src*, title, detail, focusX, focusY, sweep, morph
  `{"use": "binary.scan", "params": {"src": "assets/media/bletchley.jpg", "title": "BLETCHLEY PARK", "detail": "FACHADA PRINCIPAL", "focusX": 0.56, "focusY": 0.57}}`
- **`binary.delta`** — Barras de 0 y 1 comparan cantidades y terminan con sus cifras visibles. Parámetros: items*, title, drawSec, morph
  `{"use": "binary.delta", "params": {"title": "RESULTADOS · EJEMPLO", "items": [{"label": "PRIMERA PRUEBA", "value": 24}, {"label": "SEGUNDA PRUEBA", "value": 48}, {"label": "TERCERA PRUEBA", "value": 72}]}}`
- **`binary.sequence`** — Una secuencia de hasta tres figuras de 0 y 1 muestra cómo avanza un proceso. Parámetros: steps*, title, stepSec, morph
  `{"use": "binary.sequence", "params": {"title": "DE EXTREMO A EXTREMO", "steps": [{"icon": "envelope", "label": "MENSAJE"}, {"icon": "waves", "label": "PULSO"}, {"icon": "check", "label": "RECEPCIÓN"}]}}`
- **`binary.wipe`** — Un barrido de luz transforma una silueta de 0 y 1 en otra en el centro del cuadro. Parámetros: from*, to*, first, second, at, duration
  `{"use": "binary.wipe", "params": {"from": "envelope", "to": "radio", "first": "CARTA", "second": "RADIO"}}`
- **`binary.share`** — Ilumina la parte de un total en una matriz de 100 dígitos. Parámetros: title, value, label, note
  `{"use": "binary.share", "params": {"title": "BIBLIOTECA DIGITAL", "value": 64, "label": "DEL ARCHIVO DIGITALIZADO", "note": "EJEMPLO ILUSTRATIVO"}}`
- **`binary.rank`** — Reordena hasta cuatro filas según su valor. Parámetros: title, items*, unit
  `{"use": "binary.rank", "params": {"title": "PRÉSTAMOS POR SECCIÓN · EJEMPLO", "items": [{"label": "ARTE", "value": 29}, {"label": "HISTORIA", "value": 76}, {"label": "CIENCIA", "value": 51}, {"label": "LITERATURA", "value": 93}], "unit": ""}}`
- **`binary.range`** — Abre un intervalo alrededor de una estimación. Parámetros: title, low, estimate, high, scaleMax, unit
  `{"use": "binary.range", "params": {"title": "ESTIMACIÓN DE ASISTENCIA · EJEMPLO", "low": 70, "estimate": 92, "high": 120, "scaleMax": 150, "unit": "PERSONAS"}}`
- **`binary.scatter`** — Coloca observaciones como 0 y 1 en ejes X/Y. Parámetros: title, points*, axisX, axisY, maxX, maxY, focus
  `{"use": "binary.scatter", "params": {"title": "ENSAYOS DE RADIO · EJEMPLO", "axisX": "DISTANCIA · KM", "axisY": "INTENSIDAD · %", "maxX": 10, "maxY": 100, "points": [[0.8, 96], [1.7, 82], [2.2, 78], [2.8, 72], [3.5, 72], [4.1, 62], [4.5, 68], [5, 50], [5.3, 54], [6, 31], [6.5, 40], [7, 28], [7.8, 35], [8.8, 24], [9.4, 19]], "focus": 9}}`
- **`binary.magnitude`** — Expande una unidad a 10 y 100 dígitos en tres paneles. Parámetros: title, unit
  `{"use": "binary.magnitude", "params": {"title": "CUÁNTO CRECE UN ARCHIVO", "unit": "CAJAS"}}`
- **`binary.network`** — Una señal en 0 y 1 parte de un nodo y viaja a sus conexiones. Parámetros: title, hub, nodes*
  `{"use": "binary.network", "params": {"title": "RED DE RELEVO · ESQUEMA", "hub": "CENTRAL", "nodes": ["COSTA", "NORTE", "MONTAÑA", "PUERTO", "ISLA"]}}`
- **`binary.bottleneck`** — Muestra cómo se forma una cola cuando llegan más unidades de las que un paso puede procesar. Parámetros: title, input, gate, output, lanes
  `{"use": "binary.bottleneck", "params": {"title": "CONTROL DE EQUIPAJE · ESQUEMA", "input": "LLEGADAS", "gate": "ESCÁNER", "output": "SALIDAS", "lanes": 4}}`
- **`binary.stack`** — Construye la jerarquía de un sistema desde la base y numera cada nivel. Parámetros: title, layers*
  `{"use": "binary.stack", "params": {"title": "CÓMO SE ENTREGA UN MENSAJE", "layers": ["INFRAESTRUCTURA", "TRANSPORTE", "SERVICIO", "MENSAJE"]}}`
- **`binary.gears`** — Dos ruedas dentadas de 0 y 1 giran en sentidos opuestos. Parámetros: title, driver, driven, teeth
  `{"use": "binary.gears", "params": {"title": "TRANSMISIÓN POR ENGRANAJES", "driver": "MOTOR", "driven": "SALIDA", "teeth": 16}}`
- **`binary.cascade`** — Propaga una alerta desde su origen a las dependencias. Parámetros: title, nodes*, event
  `{"use": "binary.cascade", "params": {"title": "¿CÓMO SE PROPAGA UNA AVERÍA?", "nodes": ["ENERGÍA", "SERVIDOR", "RED", "USUARIOS"], "event": "SE INTERRUMPE EL SERVICIO"}}`
- **`binary.archiveStack`** — Pasa por tres fichas de archivo en glifos. Parámetros: title, first*, second*, third*, labels*
  `{"use": "binary.archiveStack", "params": {"title": "ARCHIVO · EL MURO DE BERLÍN", "first": "assets/media/mauerbau.jpg", "second": "assets/media/nota.jpg", "third": "assets/media/brandenburgo.jpg", "labels": ["LA CONSTRUCCIÓN", "EL ANUNCIO", "LA PUERTA DE BRANDEBURGO"]}}`
- **`binary.annotation`** — Vincula hasta tres detalles de una fotografía o documento en glifos con sus respectivas notas. Parámetros: title, src*, notes*
  `{"use": "binary.annotation", "params": {"title": "ANATOMÍA DE UNA PUERTA", "src": "assets/media/brandenburgo.jpg", "notes": [{"x": 0.54, "y": 0.16, "label": "CUADRIGA"}, {"x": 0.66, "y": 0.54, "label": "COLUMNAS"}, {"x": 0.33, "y": 0.74, "label": "PASO CENTRAL"}]}}`
- **`binary.locations`** — Sitúa varios lugares en una cuadrícula de orientación. Parámetros: title, places*
  `{"use": "binary.locations", "params": {"title": "PUNTOS DE OBSERVACIÓN · ESQUEMA", "places": [{"label": "OBSERVATORIO", "x": 0.22, "y": 0.23}, {"label": "ESTACIÓN", "x": 0.72, "y": 0.34}, {"label": "PUENTE", "x": 0.37, "y": 0.66}, {"label": "PUERTO", "x": 0.78, "y": 0.78}]}}`
- **`binary.fragments`** — Ensamble de fragmentos de una imagen convertida a 0 y 1. Parámetros: title, src*, caption, tiles
  `{"use": "binary.fragments", "params": {"title": "EL MURO EN CONSTRUCCIÓN", "src": "assets/media/mauerbau.jpg", "caption": "BERLÍN · 1961", "tiles": 6}}`
- **`binary.panorama`** — Desplaza una ventana sobre una foto en glifos. Parámetros: title, src*, caption, from, to
  `{"use": "binary.panorama", "params": {"title": "PANORÁMICA · BERLÍN", "src": "assets/media/brandenburgo.jpg", "caption": "PUERTA DE BRANDEBURGO", "from": 0, "to": 1}}`
- **`binary.threshold`** — Una lectura recorre una escala de 0 y 1. Parámetros: title, start, end, threshold, max, unit, normal, alert
  `{"use": "binary.threshold", "params": {"title": "MONITOREO DEL RÍO · EJEMPLO", "start": 43, "end": 88, "threshold": 75, "max": 100, "unit": "CM", "normal": "NIVEL ESTABLE", "alert": "SUPERA EL UMBRAL"}}`
- **`binary.resonance`** — Expande ondas de dígitos desde un emisor y activa un receptor al llegar la primera. Parámetros: title, source, receiver, distance, pulses
  `{"use": "binary.resonance", "params": {"title": "CÓMO VIAJA UNA ONDA", "source": "EMISOR", "receiver": "RECEPTOR", "distance": "MAYOR DISTANCIA · MAYOR DEMORA", "pulses": 4}}`
- **`binary.shutter`** — Alterna dos imágenes en glifos por bandas escalonadas. Parámetros: title, before*, after*, beforeLabel, afterLabel, stripes
  `{"use": "binary.shutter", "params": {"title": "BERLÍN · DOS MOMENTOS", "before": "assets/media/mauerbau.jpg", "after": "assets/media/mauerspecht.jpg", "beforeLabel": "LEVANTAR EL MURO", "afterLabel": "DESMONTAR EL MURO", "stripes": 7}}`
- **`binary.splitPath`** — Explora tres ramas de una decisión. Parámetros: title, origin, options*, selected
  `{"use": "binary.splitPath", "params": {"title": "CÓMO ENTREGAR EL SUMINISTRO", "origin": "PUNTO DE PARTIDA", "options": [{"label": "RUTA NORTE", "reason": "PUENTE CERRADO"}, {"label": "RUTA CENTRO", "reason": "PASO DISPONIBLE"}, {"label": "RUTA SUR", "reason": "EXCEDE EL PLAZO"}], "selected": 1}}`
- **`binary.clock`** — Un contador en 0 y 1 vacía su anillo al marcar una fecha, un plazo o una cuenta regresiva. Parámetros: title, count, ending
  `{"use": "binary.clock", "params": {"title": "INICIO DE LA TRANSMISIÓN", "count": 5, "ending": "AL AIRE"}}`
- **`binary.counter`** — Contador con cierre opcional en glifos 0 y 1. Parámetros: value*, mode(slot|count), from, treatment(classic|glyphs), dur, label, note, size, morph
  `{"use": "binary.counter", "params": {"value": "1866", "label": "EL CABLE VUELVE", "note": "CONEXIÓN DURADERA", "mode": "slot", "treatment": "glyphs"}}`
- **`binary.cipher`** — Mensaje que se cifra letra por letra: texto claro arriba, columna de glifos que 'pasa por la máquina' y letra cifrada abajo en caja. Parámetros: plain*, cipher, mode(encrypt|crib), stepSec, label, morph
  `{"use": "binary.cipher", "params": {"plain": "NADA QUE INFORMAR", "label": "TEXTO CLARO → CIFRADO"}}`
- **`binary.rotors`** — Rotores/tambores de glifos que giran a distinto ritmo: con pocos (1-5) muestran el abecedario y la letra activa en una ventana (Enigma); con muchos (6-120) forman una batería de tambores girando a la vez (la Bomba). Parámetros: count, speed, tags, label, morph
  `{"use": "binary.rotors", "params": {"count": 3, "tags": ["I", "II", "III"], "label": "ROTORES"}}`
- **`binary.timeline`** — Cronología de dígitos con hitos. Parámetros: items*, active, treatment(classic|clear), drawSec, label, morph
  `{"use": "binary.timeline", "params": {"label": "EL CABLE TRANSATLÁNTICO", "items": [{"year": "1858", "label": "PRIMER ENLACE"}, {"year": "1865", "label": "CABLE PERDIDO"}, {"year": "1866", "label": "ENLACE DURADERO"}], "active": 2, "treatment": "clear"}}`
- **`binary.versus`** — Dos formas enfrentadas (persona ↔ máquina, prisión ↔ tratamiento) con un símbolo en el medio ('?', 'VS', '='); lado a lado en 16:9, una sobre otra en 9:16. Parámetros: left*, right*, mid, pick(none|left|right), treatment(classic|clear), pickAt, morph
  `{"use": "binary.versus", "params": {"left": {"icon": "envelope", "label": "CARTA"}, "right": {"icon": "radio", "label": "SEÑAL"}, "mid": "VS", "pick": "right", "pickAt": 2.2, "treatment": "clear"}}`
- **`binary.convoy`** — Sigue un grupo de vehículos por una ruta de 0 y 1 con origen, destino y contactos opcionales. Parámetros: mode(attack|reroute|hunt|passage), ships, subs, label, tag, morph, from, to, convoyName, contactName, shipIcon, contactIcon
  `{"use": "binary.convoy", "params": {"mode": "reroute", "ships": 4, "subs": 1, "label": "CONVOY DE SUMINISTROS", "from": "PUERTO", "to": "CANAL", "contactName": "PASO CERRADO", "contactIcon": "barrier", "convoyName": "CARGUEROS", "tag": "DESVÍO COMPLETADO"}}`
- **`binary.banknote`** — Un billete hecho de glifos 0/1: marco doble, medallón ovalado con un retrato muestreado y el valor grande a la izquierda. Parámetros: src, value, currency, caption, morph
  `{"use": "binary.banknote", "params": {"src": "assets/media/turing.jpg", "value": "50", "currency": "£", "caption": "BILLETE DE 50 LIBRAS · 2021", "morph": 1}}`
- **`binary.wall`** — Muro de ladrillos hechos de glifos con alambre arriba. Parámetros: mode(build|stand|break), rows, buildSec, breakAt, label, sub, morph
  `{"use": "binary.wall", "params": {"mode": "break", "label": "28 AÑOS", "breakAt": 2.2}}`
- **`binary.chessboard`** — Diagrama de ajedrez con piezas vectoriales y jugadas UCI animadas; muestra aperturas y momentos concretos de una partida. Parámetros: fen, moves, notation, moveSec, animSec, delay, focus, label, note, morph
  `{"use": "binary.chessboard", "params": {"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "moves": ["e2e4", "c7c6", "d2d4", "d7d5"], "notation": ["1. e4", "1... c6", "2. d4", "2... d5"], "moveSec": 1.1, "label": "DEFENSA CARO-KANN", "note": "DIAGRAMA DE APERTURA"}}`
- **`binary.chesspiece`** — Pieza de ajedrez con siluetas SVG trazadas en dígitos 0/1 generados por Canvas; permite elegir entre los dos caballos de referencia. Parámetros: piece(pawn|knight|bishop|rook|queen|king), side(white|black), action(idle|advance|threatened|sacrifice), art(variable|referencia), srcVariable, srcReference, label, note, morph
  `{"use": "binary.chesspiece", "params": {"piece": "knight", "side": "white", "action": "threatened", "art": "variable", "label": "CABALLO BLANCO", "note": "EL PEÓN h6 AMENAZA g5"}}`
- **`binary.searchtree`** — Árbol esquemático de jugadas posibles con una ruta destacada; sirve para explicar búsqueda y evaluación sin afirmar que sea un registro literal del cálculo. Parámetros: depth, branching, focusPath, label, note, morph
  `{"use": "binary.searchtree", "params": {"depth": 4, "branching": 2, "focusPath": [1, 0, 1, 0], "label": "HARDWARE + BÚSQUEDA", "note": "ESQUEMA DE OPCIONES"}}`
- **`binary.outrov1`** — Cierre v1 para NODETECH: canal en glifos, LIKE plano que se activa y desaparece, suscripción y notificación directa. Parámetros: thanks, channel, cta, support, handle, morph, likeAt, subscribeAt, bellAt, supportAt
  `{"use": "binary.outrov1", "params": {"thanks": "GRACIAS POR VER", "channel": "NODETECH", "cta": "SUSCRÍBETE", "support": "Tu apoyo hace posible que sigamos trayendo nuevas historias y miradas sobre el pasado."}}`
- **`binary.outro`** — Cierre v1 para NODETECH: canal en glifos, LIKE plano que se activa y desaparece, suscripción y notificación directa. Parámetros: thanks, channel, cta, support, handle, morph, likeAt, subscribeAt, bellAt, supportAt
  `{"use": "binary.outro", "params": {"thanks": "GRACIAS POR VER", "channel": "NODETECH", "cta": "SUSCRÍBETE", "support": "Tu apoyo hace posible que sigamos trayendo nuevas historias y miradas sobre el pasado."}}`

## Comunes (todos los diseños)

- **`common.punch`** — Palabra o frase GIGANTE a pantalla (momento de alto impacto, como las plantillas de música): letras que caen con desenfoque y se asientan; '^palabra^' va en color de acento. Parámetros: text*, size, style(solid|outline|glitch), stagger, y, hideCaptions
  `{"use": "common.punch", "params": {"text": "MILLONES\nDE ^VIDAS^", "size": 0.9}}`
- **`common.tag`** — Rótulo de contexto (lugar · fecha · dato) en mono mayúsculas, arriba o abajo del cuadro; entra escribiéndose. Parámetros: text*, pos(top|bottom|center), boxed
  `{"use": "common.tag", "params": {"text": "BLETCHLEY PARK · 1940", "pos": "top"}}`
- **`common.flash`** — Destello de un instante (blanco o color de acento) para marcar un corte o un golpe de sonido. Parámetros: color, strength
  `{"use": "common.flash", "params": {"color": "palette.ink", "dur": 0.5}}`
- **`common.endcard`** — Tarjeta final sobria: frase de cierre grande, línea y firma de marca (canal / suscribirse). Parámetros: line, brand, cta
  `{"use": "common.endcard", "params": {"line": "SEGUIMOS\nPREGUNTANDO", "brand": "NEXA BRIEF", "cta": "SUSCRÍBETE"}}`
- **`common.lyric`** — Frase narrada en GRANDE como en las plantillas de música: las palabras dichas dentro del beat aparecen exactamente cuando la voz las dice (tiempos de la transcripción); la actual a pleno, las anteriores atenuadas; `accent` pinta palabras clave. Parámetros: text, accent, size, maxChars, dimPast, y
  `{"use": "common.lyric", "params": {"accent": ["vidas"], "size": 0.9}}`
- **`common.logo`** — Obsoleto: el logo debe acompañar una foto o video con el parámetro logo del componente visual. Parámetros: src, name
- **`common.clip`** — Video mudo a pantalla completa con texto grande y acento del diseño, o dentro de un marco. Parámetros: src*, start, rate, loop, layout(auto|full|frame), size, ar, focus, zoom, tone(design|color), dim, caption, sub, textColor(ink|accent|mix), accentWords, textSide(left|right|bottom), textIn(slide|fade|none), logo, logoName, logoPos(auto|top-left|top-right|bottom-left|bottom-right), logoSize, logoInvert
  `{"use": "common.clip", "params": {"src": "assets/media/servidores.mp4", "layout": "full", "caption": "Una ^conversación^ digital", "textColor": "mix", "textSide": "left", "sub": "Una historia real"}}`
- **`common.tabloid`** — Miniatura e intro tabloide con foto o video mudo; focus protege la zona de interés del medio. Parámetros: text*, src, srcAfter, video, poster, start, rate, loop, muted, accent, bullet, bulletScale, beforeLabel, afterLabel, imageSide(auto|left|right), mode(impact|split), palette(brand|alert), strap, seal, tapeText, marker, focus, target, textIn(slam|slide|typewriter|none), stagger, accentIn(slam|slide|typewriter|none), bulletIn(slam|slide|typewriter|none), inDuration, logo, logoName, logoPos(auto|top-left|top-right|bottom-left|bottom-right), logoSize, logoInvert
  `{"use": "common.tabloid", "params": {"text": "TÚ ERES EL SIGUIENTE", "accent": "SIGUIENTE", "strap": "AMAZON · IA"}}`
- **`common.question`** — Tarjeta grande para la pregunta final del video; ocupa el acto completo y se adapta a 9:16 y 16:9. Parámetros: text*, y
  `{"use": "common.question", "params": {"text": "¿La IA te quita trabajo?"}}`

Iconos (`icon`): bulb · question · key · lock · ship · submarine · apple · gear · envelope · clock · globe · phone · gavel · heart · bell · chip · waves · check · cross · hourglass · eye · person · house · book · moon · radar · keyboard · banknote · flask · crown · bombe · soldier · wheat · fuel · microphone · document · tv · barrier · hammer · water · radio

## Plano preferido · texto grande + foto o video

`binary.introv2` combina `text` grande a un lado y `src` o `video` grande al otro. Ajustá `highlight`, `kicker` y `focusX`, `focusY`. El MP4 es siempre mudo; `poster` (o `src`) es el respaldo. Todo video visible dura al menos 8 s. En videos de ≥ 8 min, incluí al menos dos tramos de video de ≥ 12 s.

`{"t": 42, "dur": 12, "use": "binary.introv2", "params": {"text": "LA VERDAD", "video": "assets/media/archivo.mp4", "poster": "assets/media/archivo.jpg", "start": 2, "rate": 1, "loop": true, "focusX": 0.7, "focusY": 0.5, "logo": "assets/media/logos/marca.svg", "logoName": "Marca"}}`

## Marcas e instituciones

El logo aparece 1–2 veces por marca, siempre ACOMPAÑANDO una foto/video, nunca solo ni en tarjeta. Usá `logo`, `logoName`, `logoPos` y `logoSize` en el beat visual (`rough.photo`, `binary.frame`, `common.clip`, `rough.introv2`, `binary.introv2` o `common.tabloid`). `common.logo` está obsoleto. Preferí SVG; el PNG debe ser transparente.

## Apoyos visuales preferidos (política v5)

Repartí por todo el video y sin orden fijo: (1) miniatura `rough.introv2` o `binary.introv2` con foto/video y texto grande, (2) `common.clip` con `layout: full` y `caption` grande (`textColor: ink|accent|mix`, `accentWords`, `textSide: left|right|bottom`, `textIn`, `sub` y `logo` opcionales), (3) foto en cuadro como tercera opción. Cada apoyo muestra la frase narrada. Imagen visible 5–10 s; video 8–16 s; cada archivo como máximo dos usos. Cada tercio necesita una miniatura o un video completo. Consultá `kit.py library` antes de crear componentes propios.

`{"use":"common.clip","dur":12,"params":{"src":"assets/media/archivo.mp4","layout":"full","caption":"Una ^conversación^ digital","textColor":"mix","textSide":"left","textIn":"slide"}}`
