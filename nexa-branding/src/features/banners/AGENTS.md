# Portadas de Configuración

Trabaja en nexa-branding de alfred-server. Consulta las reglas de la raíz del proyecto y el árbol de esta funcionalidad en README.md. Usa `node scripts/visual-prompt.mjs banner nodetech` desde la raíz. Cambia el id para obtener la dirección de arte, paleta, intervención gráfica y seis escenas de otro canal.

## Elegir los recursos

1. Para una propuesta edita `src/features/channels/data/visual-drafts/<id>.json`. Usa nodeatlas.json como ejemplo. Define seis pares de etiqueta y motivo, cada uno con un sujeto distinto y un foco claro. Coordina colores y gesto con el perfil. Reserva la marca, etiquetas, líneas y tipografía para los componentes.
2. `prompts/base.md` incluye una instrucción por escena. Sustituye motivo e identidad para generar cada imagen. Si empleas una lámina, delimita las seis celdas en coordenadas de píxeles. Comprueba bordes, manos, rostros, anatomía, continuidad y foco en cada recorte. En historia verifica fechas y fuentes. Conserva la procedencia y los permisos en public/banners/youtube/LICENCIAS.md y licencias.json, y el prompt real del material generado junto a las imágenes.
3. Muestra una propuesta antes de activar el diseño cuando se solicite revisión. Conserva los borradores fuera de data/channels. Para activar, guarda los recursos en `public/banners/youtube/img/<id>/` y la dirección artística en `prompts/<id>.json` con seis motivos en el orden de lectura.

## Componer y ampliar

- Copia `data/channels/nodehistory.json` como punto de partida para la base editorial. Estudia `nodetech.json` para una intervención gráfica específica. Ajusta nombre en tres idiomas, marca, tema, paleta, fuentes locales, seis paneles y tratamiento. El nombre de archivo coincide con el id del catálogo. `lib/catalog.ts` lo registra y `src/pages/banners/[channel]/[platform].jpg.ts` produce cuatro JPG.
- `Banner.ts` organiza la geometría y la exportación. `Panel.ts` enmascara cada imagen y aplica `treatment.photoOverlay` antes de dibujar etiquetas y líneas. En NODETECH el color es #080a0e al 50 %. `Wordmark.ts` define el título común. `lib/print.ts` controla color y grano. Gradúa primero focus, position y zoom. Ajusta las etiquetas por composición con labels y sobrescribe solo la geometría necesaria en layouts.
- El bloque rough activa `components/NodeTech.ts`. Para una identidad nueva con dibujo propio, crea su hijo con sus parámetros tipados en `lib/catalog.ts` y enlázalo en Banner.ts. Reutiliza los puntos de extensión background, divider, label y wordmark. Preserva el motor de recorte y salida. Deja rough fuera de los canales que usan la base.
- `data/formats.json` fija medidas, vistas seguras y límites de peso. YouTube requiere comprobar lienzo completo, franja de escritorio y centro móvil. Facebook requiere revisar el recorte móvil. TikTok e Instagram usan portadas verticales de vídeo. Conserva el título visible, los sujetos reconocibles y los textos enteros. Revisa el conjunto con el avatar a 48 px.

## Verificación

Ejecuta `npm run check`, `npm test`, `npm run build`. Revisa los JPG de `dist/banners/<id>/` y la URL `/configuracion/?canal=nodetech&portada=v1&perfil=v1`. Comprueba cambios de red, selección independiente del perfil, ampliación por teclado, descarga, tamaños y peso. Compara las salidas de otros canales con sus originales. La página antigua public/banners/youtube/index.html tiene su propio generador. Para las portadas de Configuración usa la compilación de Astro.
