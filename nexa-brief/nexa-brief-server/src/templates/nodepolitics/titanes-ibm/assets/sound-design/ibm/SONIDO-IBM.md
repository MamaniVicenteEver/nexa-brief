# Ajuste de mezcla del 14-11-2026 — estado vigente

El montaje musical se conserva en Recursos (ID `2361ee19`); las rutas locales de música mencionadas más abajo son históricas.

No se cumplieron dos objetivos: −16,8 LUFS integrados (objetivo −16 ±0,5) y 23,6 LU de diferencia en el clímax (objetivo 18–22). El validador del mezclador limita cada cue a −12 dB; el cue del clímax está en ese máximo. No se aplicó ganancia o compresión a la voz para compensar. El pico verdadero es −4,8 dBTP. Sigue pendiente escucha humana de inteligibilidad, mezcla y finales de frase; los créditos deben incorporarse a la publicación. El checker exige aún audio.src de voz limpia y reporta error ante la mezcla solicitada.

Ganancias actuales por cue: −14,7; −12; −12; −12; −12; −12,5; −15 dB. Ventanas de 20 s, voz/música/diferencia: inicio −17,1/−37,1/20,0; clímax −16,2/−39,8/23,6; legado −16,2/−36,2/20,0 LUFS/LU. Detalle y hashes en mediciones.json. Se regeneró desde la voz limpia con regenerar.sh y medir.sh; el stem de efectos conserva su hash previo y la suma del máster presenta residual máximo 2,37e−7.

La configuración activa apunta a assets/sound-design/ibm/mezcla.mp3 y conserva la voz en audio.narrationSrc. soundDesign documenta planes, stems y créditos. Los archivos de esa carpeta son copias verificadas. La sección siguiente registra la versión anterior y sus medidas y configuración son históricas; para valores vigentes manda esta nota y plan.json.

---

# Sonido IBM

## Lo que no se cumplió

- La mezcla mide −16,8 LUFS: queda 0,8 LU por debajo de −16 LUFS; se preservó la rama de voz sin normalizar ni comprimir. El pico verdadero sí cumple.
- No se realizó escucha perceptiva: confirmar a oído inteligibilidad, mezcla, progresión y que cada recorte termine en una frase musical. Los fundidos y las medidas no demuestran el final de frase.
- Whisper muestra diferencias en legado: WER 0,067 en voz y 0,111 en mezcla contra lyrics sin normalizar números; en la mezcla aparecen un fragmento cortado al inicio y «eniega» frente a «niega». No demuestra inteligibilidad idéntica.
- El servidor bloquea rutas `work/` en previews: el coordinador debe copiar los artefactos a `assets/sound-design/ibm/`, comprobar su reproducción y colocar los créditos en la publicación; no se editó la configuración.

## Música por acto

| Inicio–fin (s) | Recurso y recorte de origen (s) | Ganancia de entrada | Propósito |
|---|---|---:|---|
| 0.00–190.00 | Crypto `74435fc0`, 4.00–194.00 | -19 dB | Golpe y origen, intriga contenida |
| 193.78–348.78 | Crypto `74435fc0`, 38.00–193.00 | -19 dB | Ascenso y trono |
| 352.24–432.24 | Crypto `74435fc0`, 112.00–192.00 | -19 dB | Grieta, con respiro antes de la caída |
| 436.18–559.18 | Dark Times `48921743`, 0.00–123.00 | -19 dB | Tres años en rojo y consecuencias |
| 563.06–635.06 | Dark Times `48921743`, 105.00–177.00 | -19 dB | Máquinas que ganan, gente que pierde |
| 644.00–689.00 | Crypto `74435fc0`, 138.00–183.00 | -26 dB | Legado: cama reducida y salida al silencio |
| 729.78–760.18 | Crypto `74435fc0`, 173.00–203.40 | -22 dB | Cierre y despedida |

Fundidos: 2,5 s de entrada y 3 s de salida. Hay pausas intencionadas; el cierre llega hasta 760,18 s y el audio termina a 760,2207 s. Ganancias anteriores al ducking y al limitador exclusivo del bus.

## Efectos anclados

| Tiempo (s) | Palabra exacta | Recurso | Ganancia de entrada | Motivo |
|---:|---|---|---:|---|
| 2.00 | 1993. | Golpe de cifra `9ce07e5719534307aeefb5de0975891a` | -20 dB | Año de la caída inicial |
| 2.00 | 1993. | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Golpe |
| 19.30 | 8,100 | Golpe de cifra `9ce07e5719534307aeefb5de0975891a` | -20 dB | Pérdida inicial |
| 23.82 | menos | Quiebre de bolsa `6091f58fc6084df992f4ff616be5c7db` | -25 dB | Acción por debajo de una cuarta parte |
| 71.82 | Todo | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Origen |
| 80.74 | perforaciones | Teletipo / tarjeta `ad661aece4964992b262eef15a2dbefe` | -25 dB | Tarjeta perforada |
| 88.28 | cifra | Tic mecánico `36ebbf2007df46beb0d025b65b84946d` | -25 dB | Contador mecánico |
| 193.78 | Después | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Ascenso |
| 253.30 | Empieza | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Trono |
| 324.04 | 405,000 | Tic mecánico `36ebbf2007df46beb0d025b65b84946d` | -25 dB | Contador de plantilla |
| 352.24 | 12 | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Grieta |
| 436.18 | 1991. | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Caída |
| 448.68 | 1993. | Golpe de cifra `9ce07e5719534307aeefb5de0975891a` | -20 dB | Año de pérdida |
| 450.30 | 8.100 | Golpe de cifra `9ce07e5719534307aeefb5de0975891a` | -20 dB | Pérdida récord |
| 458.60 | cae | Quiebre de bolsa `6091f58fc6084df992f4ff616be5c7db` | -25 dB | Caída de la acción |
| 471.58 | centavos. | Latido `553278559e414872a7ea1f7ac77336e8` | -26 dB | Latido antes del clímax s36 |
| 482.26 | despidos | Papel que cae `ee9b55662cb8453eb11efaa649a93699` | -24 dB | Papel: despidos |
| 499.34 | 220,000 | Tic mecánico `36ebbf2007df46beb0d025b65b84946d` | -25 dB | Contador de plantilla |
| 513.40 | El | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Gerstner |
| 563.06 | Al | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Máquinas y personas |
| 638.44 | ¿Qué | Barrido `cfb8fdc77a744a5e86eda8d42f90f06b` | -28 dB | Cambio de capítulo: Legado |

Efectos: síntesis propia de Nexa Brief con `sfx_synth.py`; licencia propia. Los valores son ganancia del archivo de origen, antes del ducking y limitador, no nivel medido respecto de la voz.

## Medidas

- MP3: -16.8 LUFS integrados, -4.9 dBTP; voz original: -16.5 LUFS y -1.9 dBTP. FFmpeg EBU R128, pico verdadero.
- Duración decodificada: voz y mezcla 760,2206875 s a 48 kHz, estéreo (diferencia 0 muestras). Fuente original mono a 44,1 kHz: el adaptador convierte a estéreo con atenuación de 3 dB por canal, sin compresión ni cambio de tiempo. El MP3 final es con pérdida.
- Residual máximo master WAV − voz convertida − efectos − música: 2.37e-07 de amplitud lineal (RMS 6.59e-08); compatible con cuantización de los archivos. No prueba una escucha perceptiva.

| Ventana de 20 s | Voz LUFS | Música LUFS | Voz − música | Mezcla LUFS |
|---|---:|---:|---:|---:|
| inicio | -17.1 | -41.4 | 24.3 LU | -17.3 |
| climax | -16.2 | -46.8 | 30.6 LU | -16.4 |
| legado | -16.2 | -49.7 | 33.5 LU | -16.5 |

Sonoridad integrada por ventana de cada stem; incluye pausas y fundidos, por lo que no mide cada instante ni garantiza que un efecto no tape una consonante.

## Whisper small

Cada tramo de 20 s se transcribió por separado en la voz y en la mezcla, en CPU int8, sin pasar el guion como prompt. Las cifras del WER son orientativas: el texto no normaliza números escritos como dígitos/palabras y puede cortar palabras al inicio o final. Referencias y transcripciones íntegras en `whisper-small.json`.

| Tramo | WER voz / lyrics | WER mezcla / lyrics | WER mezcla / voz |
|---|---:|---:|---:|
| inicio | 0.047 | 0.047 | 0.000 |
| climax | 0.049 | 0.049 | 0.000 |
| legado | 0.067 | 0.111 | 0.065 |

## Atribuciones exactas

- “Crypto” Kevin MacLeod (incompetech.com), CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Obra: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1600013. Cambios: recortada, atenuada, fundidos y ducking.
- “Dark Times” Kevin MacLeod (incompetech.com), CC BY 4.0, https://creativecommons.org/licenses/by/4.0/. Obra: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100747. Cambios: recortada, atenuada, fundidos y ducking.

## Regenerar

Desde el repositorio, sin usar una mezcla anterior:

```bash
bash /home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/sonido/regenerar.sh
bash /home/alfred/.local/share/nexa-brief/profiles/profesional/sandbox/nodeeconomy/titanes-ibm/work/sonido/medir.sh
```

`plan.json` reúne ambos planes y anclas; `efectos-plan.json` y `musica-plan.json` son las formas v1 separadas que consumen el mezclador y el inventario de licencias. `regenerar.sh` valida fichas y hashes, usa `FFmpegSoundMixer` y `cinematic_audio.mix_music_bus`, y parte siempre de la voz limpia.

## Configuración propuesta al coordinador

En el caso activo de `configs`:

```json
{
  "audio": {
    "src": "assets/sound-design/ibm/mezcla.mp3",
    "narrationSrc": "assets/song-with-outro.mp3"
  },
  "soundDesign": {
    "version": 1,
    "planUrl": "assets/sound-design/ibm/efectos-plan.json",
    "effectsSrc": "assets/sound-design/ibm/voz-efectos-effects.wav"
  },
  "musicDesign": {
    "version": 1,
    "planUrl": "assets/sound-design/ibm/musica-plan.json",
    "musicSrc": "assets/sound-design/ibm/musica.flac",
    "masterSrc": "assets/sound-design/ibm/master.wav",
    "creditsUrl": "assets/sound-design/ibm/SONIDO-IBM.md",
    "voiceUnchanged": true,
    "effectsUnchanged": true,
    "ducking": true
  }
}
```

El coordinador debe copiar `mezcla.mp3`, `efectos-plan.json`, `voz-efectos-effects.wav`, `musica-plan.json`, `musica.flac`, `master.wav` y `SONIDO-IBM.md` desde esta carpeta a `assets/sound-design/ibm/`, verificar las copias y la reproducción, y recién después aplicar las rutas. El servidor rechaza `work/` por `is_private_content_key`; no se proponen rutas inaccesibles. No sumar stems al reproducir `audio.src`: ya contiene voz, efectos y música.
