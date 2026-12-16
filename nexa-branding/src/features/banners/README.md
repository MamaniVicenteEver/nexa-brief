# Portadas de canal

La opción de portada alternativa de Configuración usa esta funcionalidad cuando existe un JSON con el identificador del canal. La selección compartida conserva la clave `v1`. La imagen de perfil tiene su propio control y sus propios archivos.

```text
src/
├── features/banners/
│   ├── components/
│   │   ├── Banner.ts              composición y salida JPG
│   │   ├── NodeTech.ts           capa Rough de NODETECH
│   │   ├── Panel.ts               fotografía, máscara, separador y etiqueta
│   │   ├── Wordmark.ts            marca, línea y categoría
│   │   └── BannerPreview.astro    vistas, ampliación y descarga
│   ├── data/
│   │   ├── channels/
│   │   │   ├── nodehistory.json
│   │   │   └── nodetech.json
│   │   ├── formats.json           dimensiones, recortes y peso por red
│   │   └── layouts.json           geometría compartida
│   └── lib/
│       ├── catalog.ts             registro de los JSON y rutas
│       ├── preview.ts             selección de red y encuadre
│       └── print.ts               grano del papel y tratamiento de color
└── pages/banners/[channel]/[platform].jpg.ts
```

## Uso

En Configuración, selecciona NODEHISTORY e Identidad clásica, o NODETECH y Pulso digital. Los enlaces `/configuracion/?canal=nodehistory&portada=v1` y `/configuracion/?canal=nodetech&portada=v1` preparan una vista previa. Solo Guardar cambios escribe la selección compartida. Cambiar de red o ampliar la portada es local. Descargar JPG siempre entrega el archivo completo de la red seleccionada.

En el código, la ruta estática invoca `await Banner(channel, platform)` al compilar. Para mostrar un archivo usa `bannerURL('nodehistory', 'youtube')` desde `@/features/banners/lib/catalog`. El navegador recibe JPG estáticos. Las rutas siguen el patrón `/banners/{canal}/{red}.jpg`.

## Cómo editar

1. El nombre del JSON en `data/channels/` coincide con el id del catálogo de canales. Se registra automáticamente. La propiedad `name` da nombre al botón en los tres idiomas. `brand` y `topic` son los dos rótulos. La paleta admite colores hexadecimales de seis cifras. `accent` pinta las líneas y los rectángulos. Las fuentes se leen de `public/banners/youtube/fonts/`.
2. Define seis elementos en `panels`, en orden de lectura. En horizontal se reparten tres a cada lado. En vertical los tres primeros van arriba. `image` apunta a un archivo en `public/banners/youtube/img/{canal}/`. Mantén los créditos y licencias de los originales. `focus` es el punto de la imagen que se alinea con `position` en el panel. Ambos son pares de fracciones [x, y]. `zoom` controla la ampliación en la franja panorámica. `tagY` es el desplazamiento vertical de la etiqueta respecto del centro. `curve` permite graduar una foto monocroma con niveles de 0 a 255 y `soften` reduce la resolución de muestreo antes de aplicar la curva.
3. Ajusta la geometría en `layouts.json` o sobrescribe solo los campos necesarios en el bloque `layouts` de un canal. Por ejemplo, NODETECH ajusta el ancho del título, la inclinación y el grosor de los separadores. Las coordenadas parten del borde izquierdo y del centro vertical. `artWidth` es el ancho de diseño. `edges` contiene las seis líneas de la composición horizontal o los dos cortes de cada fila vertical. `anchors` indica el lado que sostiene cada etiqueta. `treatment` controla textura, contraste, saturación, mezcla con el papel, grosor de los textos y semilla.
4. En `formats.json`, `width` y `height` definen el JPG, `maxBytes` limita su peso y `preview` y `mobile` definen vistas centradas. YouTube usa 2560 × 1440 y muestra en escritorio la franja central de 2560 × 423. Facebook usa 851 × 315. TikTok e Instagram comparten una composición vertical de video de 1080 × 1920. Las vistas por dispositivo son aproximadas.
5. Desde nexa-branding con las dependencias de npm instaladas, ejecuta `npm run check`, `npm test` y `npm run build`. Los ocho archivos se generan en `dist/banners/`. El editor anterior de plantillas y su script de regeneración permanecen independientes.

[YouTube](https://support.google.com/youtube/answer/10456525?hl=es) · [Facebook](https://en-gb.facebook.com/business/learn/lessons/facebook-creator-page) · [TikTok](https://ads.tiktok.com/business/en-US/blog/7-ways-to-make-your-videos-tiktok-friendly) · [Instagram Reels](https://en-gb.facebook.com/business/ads-guide/update/image/instagram-reels/engagement)

## NODETECH · Pulso digital

El bloque opcional `rough` de `data/channels/nodetech.json` activa el componente hijo `NodeTech.ts`. El padre conserva la composición de los seis paneles y la exportación. El hijo dibuja la retícula (`grid`), el circuito (`trace`), los trazos de código y cursor (`sketch`), las etiquetas (`tag`) y la cinta de TECH (`tapeAngle`, en radianes). Usa Inter 900 en el nombre y JetBrains Mono 600 en las etiquetas.

Los seis motivos se leen de una lámina local a color. Cada panel define `source` en píxeles [izquierda, arriba, ancho, alto]. Se puede sustituir una sola foto cambiando su `image` y quitando `source` y `bleed`. El margen `bleed` prolonga los bordes laterales de la imagen [izquierdo, derecho] para permitir el ajuste del foco en cortes diagonales. Las etiquetas de cada panel admiten ajustes por composición en `labels`. En Facebook, por ejemplo, CHIP y MÓVIL evitan palabras partidas en el recorte móvil. La saturación se ajusta en `treatment.saturation` (0 para escala de grises y 1 para el color original).
