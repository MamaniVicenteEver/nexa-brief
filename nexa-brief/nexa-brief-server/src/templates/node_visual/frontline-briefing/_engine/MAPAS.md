# Frontline · Plano de calles

Usa **Plano de calles** para mostrar un sector urbano desde arriba con el acercamiento y la inclinación de Frontline. La capa es `layers.shape-streets` y la receta de guion es `city_plan`. Puedes cambiar el mapa en cada escena y reutilizar un recurso en varios videos.

## Crear video

En el contrato de escenas del agente, añade un plano `type: city_plan`. Usa `map: {source: current, name, bbox}` para que el servidor prepare las calles, o `map: {source: prepared, resource_id}` para recuperar un mapa del perfil. El agente elige `darkness` entre `0.65` y `0.75` según la legibilidad. La cámara recorre el sector de forma continua durante `seconds`; cinco segundos son un punto de partida.

## Usar un mapa de Showcase

La ficha publica un [guion de dos tramos](showcase/street-maps.story.json) con Berlín y París actuales. Copia el tramo, ajusta sus tiempos absolutos y dale un ID propio. Este es el mínimo para la escena:

```json
{
  "id": "berlin",
  "recipe": "city_plan",
  "t0": 0,
  "t1": 5,
  "data": {
    "streetMap": {
      "src": "engine:showcase/street-maps/berlin.webp",
      "era": "current",
      "attribution": "© OpenStreetMap contributors"
    },
    "darkness": 0.65
  }
}
```

- `src` apunta a una imagen preparada. Usa una ruta relativa a `story.json` y `scene.json`; `engine:` identifica recursos incluidos en el motor. La preparación y el render del episodio se ejecutan con la copia local.
- `era` admite `current` y `historical`. Para `historical`, `year` es obligatorio. Los dos mapas de Showcase muestran la cartografía actual. OSM, recortes de diciembre de 2026, ODbL. <https://www.openstreetmap.org/copyright>
- `creditPlacement` es `credits` por defecto en `city_plan`. Incluye la fuente y el enlace de licencia en los créditos o la descripción del video cuando el mapa sea de apoyo. Usa `map` para una muestra centrada en el mapa, con atribución en pantalla. [Guía de atribución para video](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines#TV,_film,_or_video_productions)
- `darkness` es la opacidad de la capa oscura, de `0` a `1`. El valor por defecto es `0.65`. `label` (opcional) añade un rótulo sobre el plano.
- `portrait.width` permite encuadrar el sector en vertical. Empieza con el valor por defecto y revisa la toma completa en ambos formatos.
- Para un encuadre de autoría fuera del flujo, `data.approach` admite `start` y `target` como pares de coordenadas en píxeles del plano. Sin estos valores, el acercamiento se dirige al centro del recorte.
- La cuadrícula ilustrativa antigua se selecciona al omitir `streetMap`.

## Preparar o reutilizar otro sector

Desde `nexa-brief-server`, usa el entorno de Python de la aplicación. La herramienta usa el extractor de Protomaps y MapLibre que Nexa comparte con Atlas.

```sh
.venv/bin/python src/templates/node_visual/frontline-briefing/_engine/tools/prepare_street_map.py \
  --name 'Berlín · Reichstag' --bbox 13.3658 52.5139 13.3969 52.52455
```

El orden de las coordenadas es **oeste, sur, este, norte**. El comando devuelve la ruta de la imagen, su ficha de fuente y licencia, el ID y un objeto `streetMap` para pegar en el guion. Coloca o enlaza la imagen en `assets/maps/<id>.png` del proyecto, según la ruta que devuelve. Repite el mismo recorte y `--build YYYYMMDD.pmtiles` para recuperar exactamente la misma versión del recurso. Puedes usar `--resources` para un piloto aislado. Si lo omites, usa `resources/map` del perfil activo.

Para cartografía de época usa `--historical-image` con el archivo oficial descargado y recortado, y añade `--year`, `--source`, `--credit` y `--license`. Comprueba que el archivo corresponde al lugar y año del guion. Para Berlín hay planos de 1940 y daños de 1945 en el [Geoportal de Berlín](https://daten.berlin.de/datensaetze/stadtebauliche-entwicklung-wms-3ce4848c).

Valida y compila con `python3 _engine/kit/build_scene.py assets/story.json --check` y después el mismo comando sin `--check`. Para un HTML independiente, monta el `scene.json` con `player.js` del motor existente y los recursos del proyecto. Revisa inicio, mitad y final en `16x9` y `9x16`; conserva también el crédito de la fuente en la publicación.
