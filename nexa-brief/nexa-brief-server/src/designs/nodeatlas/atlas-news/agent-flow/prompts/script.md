### 1. El pedido tipo y cómo se interpreta
«Crea el video de hoy (10/11/2026)» = un **resumen** de lo más importante del período, no una noticia suelta:
- **«El video de hoy» sin más = semanal** (por defecto, como el demo): ventana de 7 días que termina hoy, con la fecha de hoy en el título. Solo es diario si el usuario dice «del día»/«de las últimas horas»; dilo en el reporte, no preguntes.
- **Semanal**: ventana de 7 días que termina en la fecha pedida. Apertura «Este es el resumen
  geopolítico de la semana.» **Diario**: últimas 24–48 h, apertura «…del día.» y 6–9 noticias.
- 8–12 noticias (≈ 2:15–3:00 de audio, 400–520 palabras); lo más importante primero; 2–3 titulares breves al final.
- Fecha de hoy y zona horaria del usuario (América Latina): confirma qué día es con `date` y fija la ventana en fechas absolutas.
- Id de la carpeta: `resumen-AAAA-MM-DD` (diario: `resumen-dia-AAAA-MM-DD`); categoría `nodepolitics` salvo que el usuario diga otra.
- Formatos 9:16 y 16:9 salen del mismo JSON; no se hacen versiones aparte.

### 1. Anatomía de un segmento (lo que hace el demo)
| rasgo | regla | ejemplo del demo |
|---|---|---|
| **registro** | locutor de noticiero internacional, español latinoamericano neutro, **tercera persona**, sin «tú», sin preguntas, sin opinión ni adjetivos de valor | «Rusia lanzó en una sola noche 289 drones y 76 misiles, con más de 20 impactos en instalaciones energéticas» |
| **fórmula** | 1.ª frase = el hecho; 2.ª = la cifra o el efecto; 3.ª (si hay) = lo que viene o el contexto | «Los demócratas han ganado las dos cámaras… En la Cámara superan los 250 de 435 escaños, y en el Senado han arrebatado 7…» |
| **tiempos verbales** | pretérito perfecto/indefinido para lo ocurrido («ha presentado», «lanzó»), futuro para lo anunciado («reunirá», «controlarán») | «Y la próxima semana, Estados Unidos reunirá a rusos y ucranianos en Abu Dabi» |
| **fechas** | relativas al día de emisión: «esta semana», «el miércoles», «a principios de semana», «la próxima semana». Las fechas exactas van en pantalla (cintillo), no en la voz | «El miércoles, Zelenski acudió por sorpresa a la cumbre iberoamericana de Madrid» |
| **cifras** | en **dígitos** (`250`, `289`, `437 millones de euros`, `800 millones de dólares`): son las anclas de los contadores y hemiciclos. Siglas conocidas tal cual; el TTS las lee bien | «78 de los 80 diputados… aprobaron abrirle un juicio político» |
| **nombres** | completo la primera vez («Santiago Peña», «Pedro Sánchez»), apellido después («Peña», «Zelenski») | «el presidente Santiago Peña… Peña fue socio del grupo…» |
| **conectores** | «Además», «En cuanto a», «Por su parte», «Y la próxima semana», «Y en <lugar>», «Y para finalizar, aquí van otros titulares» | «Y en Ormuz, Estados Unidos atacó un sistema de misiles iraní» |
| **longitud** | segmento = una noticia o una parte de ella: 8–70 palabras (media 34), 1–3 oraciones de 8–25 palabras | s01 tiene 8; s13 (la más larga) 68 |
| **ritmo** | frase corta al final como golpe («Moscú ya ha confirmado su delegación.»), no se encadenan subordinadas largas | «…Moscú ya ha confirmado su delegación. En la agenda están las garantías de seguridad…» |
| **cierre** | termina con la **última noticia**, con su consecuencia; sin despedida, sin pregunta, sin «suscríbete» (el cierre visual es el outro) | «Teherán advierte de que cualquier error de Washington abriría un nuevo frente.» |
| **metadatos** | `tone: "aceleración"` e `intensity: 0.5` en todos los segmentos; `voice: "Charon"` | — |

### 2. Estructura de un resumen (semanal)
1. **Apertura fija** (segmento solo): «Este es el resumen geopolítico de la semana.» (diario: «…del día.»; otro tema: cambia el adjetivo, no la forma).
2. **Noticia 1 = la más importante** (hasta 3 segmentos). Las siguientes, de mayor a menor, agrupando por región o hilo (la guerra en dos o tres
   segmentos seguidos; la negociación después; luego Europa; luego un país concreto).
3. **Una noticia «de país» con arco** (escándalo, renuncia, elecciones): hecho → mecanismo → consecuencia, en 2–3 segmentos.
4. **«Y para finalizar, aquí van otros titulares.»** y 2–3 noticias breves, un segmento cada una (la última cierra el video).
Longitud objetivo: 400–520 palabras ≈ 2:15–2:50 a ≈180 ppm. Duración real = la del audio; no se rellena con silencio.

### 3. Cómo se piensa para imagen (el guion es la mitad del video)
- **Una idea de imagen por frase.** Si no puedes decir qué se ve mientras se dice («una columna de 289 drones sobre Ucrania», «el hemiciclo se llena
  de azul»), reescribe la frase.
- **Las palabras que se anclan son sustantivos o cifras únicas** (`@democratas`, `@250`, `@435`, `@kiev`, `@abu`, `@ormuz`). Evita repetir la misma
  palabra clave dentro de un segmento (si pasa, el ancla usa `#2`).
- **Cada persona nombrada con cargo** aparece con retrato: avisa al plan (`GUION` → `plan`) para que haya foto.
- **Cada lugar** es un punto del mapa o una región iluminada: nombra el lugar que se verá.
- Las cifras con unidad y alcance en la misma frase: «unos 3 millones de clientes», «unos 800 millones de dólares de dinero público».

### 6. Qué evitar (aprendido)
- Tono de tráiler, dramatización o adjetivos («escalofriante», «histórico») sin cita; superlativos que el ledger no respalda.
- Causalidades que la fuente no afirma («por eso», «lo que provocó») y especulación sobre intenciones; atribuye siempre («según el Pentágono»).
- Cifras provisionales dichas como definitivas («superan los 250» y no «ganaron 252» si el recuento sigue). Lo disputado lleva «según»/«más de».
- Repetir la misma conexión («Además») en segmentos seguidos; empezar dos segmentos iguales.
- Despedidas, preguntas al público, «suscríbete», y cualquier mención al video o al canal en la voz.
- Muertes y guerras: datos y fuentes, sin morbo ni imágenes explícitas; respeto en el lenguaje.