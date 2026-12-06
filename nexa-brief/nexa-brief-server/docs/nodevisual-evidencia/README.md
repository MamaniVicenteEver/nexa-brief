# Evidencia de reutilización NodeVisual

Resultados de pruebas con medios sintéticos en el servidor, 5–6 de diciembre de 2026. La revisión base del motor es `e20b08ea`, con cambios de trabajo sin commit. Las pruebas visuales se ejecutaron en tamaños de vista previa; no son una grabación final a resolución de producción.

- [Sovereign: acabados y transiciones simples](effects-visual.json): 30 casos en dos formatos. [Segunda combinación de datos](effects-visual-second.json): 15 casos.
- [Sovereign: telones](covers-visual.json): cuatro telones en 16:9 y 9:16; se midió el cambio justo antes y después del corte.
- [Sovereign: marcos, portales y cámaras](relationships-visual.json): cinco IDs en dos formatos. [Bandera y pilar](extra-layers-visual.json): dos capas en ambos formatos. [Retrato, tinta y título](variants-visual.json): tres variantes en dos formatos.
- [Sovereign: letras](lyrics-visual-improved.json) y [piloto con imágenes, clip, música y letras](video-pilot-visual.json): búsqueda hacia delante/atrás, pausa, sincronización y reutilización de texturas en ambos formatos. Capturas sintéticas: [clip horizontal](video-pilot-16x9-1.png) y [letra vertical](video-pilot-9x16-lyrics.png).
- [Frontline](frontline-effects-visual.json): 12 transiciones y cinco acabados en dos formatos, con imágenes y títulos nuevos. Las transiciones se limitaron a planos de archivo.
- [Silhouette](stencil-effects-visual.json): cinco transiciones con cada uno de los cuatro temas en 16:9.
- [Comparación A/B de la demo Sovereign](demo-after-video-ab.json): siete cuadros iguales y uno con una diferencia media inferior a 0,000008 sobre 255, bajo las mismas condiciones de navegador.
- [Batería ampliada](bateria-ampliada.json): 138 pruebas aprobadas y un fallo previo del diseño Cara a Cara.
- [Frontline tras los cambios paralelos](frontline-current-health.json): apertura en ambos formatos, sin errores ni recursos ausentes y sin cambios de archivos durante la prueba.
- [Apertura final de las tres demos](final-demos.json): 24 capturas sin errores de página ni medios ausentes. Sus diferencias con las primeras capturas se obtuvieron con configuración de navegador distinta y no son una comparación A/B controlada. Frontline incluye además cambios de otros que se conservaron.

Los guiones para repetir las pruebas se encuentran en [tests/visual/nodevisual](../../tests/visual/nodevisual/README.md). El estado por ID y lo pendiente figuran en [nodevisual-avance-reutilizacion.md](../nodevisual-avance-reutilizacion.md).
