# Uso de los contratos de componentes NodeVisual

Estos ejemplos muestran la entrada disponible en el checkout del servidor. **La API de producción del MCP aún no incluye el nuevo código Python**; consulta [el estado de integración](nodevisual-avance-reutilizacion.md) antes de usarla para un trabajo real. Los IDs de este documento son marcadores: registra o selecciona recursos autorizados para el proyecto antes de enviar la escena.

El creador consulta `GET /api/v1/agente/design-context/{diseno}/components` y `GET /api/v1/agente/design-context/{diseno}/components/{id}`. El contexto de la etapa de escenas devuelve el esquema completo y los componentes admitidos. La composición se envía a `POST /api/v1/agente/jobs/{id}/escenas`. `component` es un ID de catálogo dentro de JSON; no es una ruta de archivo ni una importación de código.

## Sovereign: imagen, clip, música y letras

Los nombres a la izquierda de `assets` y `clips` son alias de la composición; sus valores son IDs de medios del proyecto. `music.asset_id` es un ID de la biblioteca de música. Todos los tiempos son segundos; los tiempos de capas son locales al plano y los de letras y transiciones son globales. Los dos planos cubren todo el intervalo del fundido.

```json
{
  "component_schema": "sovereign-components-v1",
  "engine": "sovereign",
  "duration": 8,
  "assets": {"foto_a": "foto-nueva-a", "foto_b": "foto-nueva-b"},
  "clips": {"clip_a": "clip-nuevo-a"},
  "music": {"asset_id": "musica-del-proyecto", "start": 0, "end": 8, "volume": 0.8},
  "finish": {"component": "sovereign-reel.finish.sepia", "data": {}},
  "shots": [
    {"id": "a", "t0": 0, "t1": 4.5, "layers": [
      {"component": "sovereign-reel.layers.image", "data": {"asset": "foto_a", "fit": "cover"}},
      {"component": "sovereign-reel.layers.video", "data": {"asset": "clip_a", "t0": 1, "t1": 3, "source_in": 0, "source_out": 2, "audio": "mute"}}
    ]},
    {"id": "b", "t0": 3.5, "t1": 8, "layers": [
      {"component": "sovereign-reel.layers.image", "data": {"asset": "foto_b", "fit": "cover"}},
      {"component": "sovereign-reel.layers.text", "data": {"text": "Una historia nueva", "h": 1}}
    ]}
  ],
  "transitions": [{"component": "sovereign-reel.transitions.crossfade", "data": {"from": "a", "to": "b", "t0": 3.5, "t1": 4.5}}],
  "lyrics": {"mode": "word", "segments": [
    {"start": 1, "end": 2.4, "text": "Nuevo video", "words": [
      {"start": 1, "end": 1.7, "word": "Nuevo"},
      {"start": 1.7, "end": 2.4, "word": "video"}
    ]}
  ]}
}
```

El clip se prepara actualmente sin su audio. Para omitir música o letras, elimina su campo; una composición nueva sin música no conserva la pista anterior. La entrada de clips existente acepta sus proveedores habilitados: la carga directa de un archivo local propio todavía debe integrarse y probarse.

## Silhouette: tema, transición y crédito

Este motor está validado en 16:9. El fundido de entrada empieza en el inicio de la segunda escena; la anterior se mantiene disponible durante el intervalo.

```json
{
  "component_schema": "stencil-components-v1",
  "engine": "stencil",
  "duration": 8,
  "theme": {"component": "promo-silhouette.themes.blue-black", "data": {}},
  "scenes": [
    {"id": "a", "start": 0, "end": 4.5, "bg": "paper", "visual": {"component": "promo-silhouette.scenes.plain", "data": {}}},
    {"id": "b", "start": 3.5, "end": 8, "bg": "accent", "visual": {"component": "promo-silhouette.scenes.plain", "data": {}},
     "in": {"component": "promo-silhouette.transitions.fade", "data": {"dur": 1}}}
  ],
  "credits": [{"start": 1, "end": 3, "lines": [{"text": "Una historia nueva", "style": "name"}]}]
}
```

Este contrato no incorpora todavía música ni imágenes del proyecto a Silhouette. Los temas no equivalen a los acabados de posprocesado de los otros motores.

## Frontline: filtro y transición entre archivos

El plan existente de Frontline exige entre 8 y 72 planos, duración total de 120–600 segundos y un cierre. En este ejemplo el trabajo debe haberse creado para dos minutos. `shot_index` empieza en cero: `1` aplica la entrada al segundo plano. Solo se admiten estas transiciones entre dos planos `archive`.

```json
{
  "component_schema": "frontline-components-v1",
  "finish": {"component": "frontline-briefing.finish.sepia", "data": {}},
  "transitions": [{"component": "frontline-briefing.transitions.crossfade", "data": {"shot_index": 1, "dur": 0.6}}],
  "plan": {
    "narration": false,
    "shots": [
      {"type": "archive", "seconds": 15, "image": "arc-foto-a"},
      {"type": "archive", "seconds": 15, "image": "arc-foto-b"},
      {"type": "archive", "seconds": 15, "image": "arc-foto-a"},
      {"type": "archive", "seconds": 15, "image": "arc-foto-b"},
      {"type": "archive", "seconds": 15, "image": "arc-foto-a"},
      {"type": "archive", "seconds": 15, "image": "arc-foto-b"},
      {"type": "archive", "seconds": 15, "image": "arc-foto-a"},
      {"type": "finale", "seconds": 15, "title": "Nuevo cierre", "image": "arc-foto-b"}
    ]
  }
}
```

El acabado explícito se aplica a todo el video y sustituye los acabados de las recetas individuales. Los IDs entre diseños son diferentes: la portabilidad de un mismo ID entre motores sigue pendiente.
