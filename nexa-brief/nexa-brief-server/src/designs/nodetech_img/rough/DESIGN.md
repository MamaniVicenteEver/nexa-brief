# Rough · imagen NodeTech

Esta variante de imagen presenta explicaciones breves de tecnología con una apariencia de trazos manuales. El [perfil de estilo](profiles/style.json) determina los componentes admitidos, sus formatos, composición, tono y recursos tipográficos; el [paquete](design.json) identifica la variante y su estado de desarrollo.

## Puntos clave

- Utilizar los componentes y formatos declarados por el perfil y el paquete, y reservar espacio para la jerarquía de titular y texto según sus límites de composición.
- Mantener el acento para destacar información puntual; consultar `palette`, `alarm` y `tone` en el perfil para los roles y límites efectivos.
- La retícula, márgenes y zona segura se leen de `grid`. Los roles y archivos de fuente se leen de `fonts`, con sus pesos y licencias; no se deben inferir tamaños de la variante de video.
- Explicar la jerga y atribuir las cifras según las reglas de `tone`. Adaptar fotografías con el tratamiento de `composition`.

## Fuentes y límites

[profiles/style.json](profiles/style.json) es la fuente de valores de esta variante; no hereda dinámicamente el perfil de video. La disposición final depende del componente y del contenido. El paquete no registra una demo ni una vista previa; una propuesta de portada u otro formato requiere validación visual propia.
