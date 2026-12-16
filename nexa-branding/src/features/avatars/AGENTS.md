# Imágenes de perfil de Configuración

Trabaja en nexa-branding de alfred-server. Ejecuta los comandos desde la raíz de ese proyecto. Lee también AGENTS.md de la raíz. Esta funcionalidad gestiona el arte cuadrado. El directorio hermano profiles contiene la ficha social que lo consume.

## Preparar una propuesta

1. Ejecuta `node scripts/visual-prompt.mjs perfil nodeatlas` cambiando el identificador. El resultado combina `prompts/base.md`, los datos del canal y la ruta del PNG transparente. Adjunta ese PNG a la herramienta de imagen. El campo `symbol` de `src/features/channels/data/channels.json` es la referencia, incluso si el archivo se llama logo-bg.png. Comprueba la transparencia sobre fondo claro y oscuro.
2. Para una categoría nueva, registra primero su ficha en el catálogo. Copia `src/features/channels/data/visual-drafts/nodeatlas.json` con el nuevo id. Ajusta la dirección de arte, los colores, el símbolo y el gesto de perfil. Las escenas del banner se guardan en el mismo borrador. Los ejemplos son propuestas editables y no activan opciones públicas.
3. Inspecciona la silueta original. Elige una intervención que nazca del símbolo y su portada. NODEHISTORY invierte la tinta de un asta sobre papel rasgado. NODETECH dibuja el pulso en el espacio negativo entre los tres dragones. Busca otra solución para cada marca. Comprueba el contorno, las puntas y el contraste en un cuadrado, en círculo y a 48 px. Si se exige geometría idéntica, conserva la máscara original al componer. La generación puede alterar los contornos.
4. Muestra la propuesta en cuadrado y círculo junto al banner. Cuando se apruebe una imagen, reutiliza exactamente ese archivo.

## Publicar la variante

- Guarda el PNG cuadrado a sangre en `public/avatars/<id>.png`. Las dos primeras imágenes aprobadas tienen 1254 × 1254 px. Si sustituyes una variante conserva el archivo anterior y usa una ruta versionada para la nueva.
- Copia `data/channels/nodehistory.json` a `data/channels/<id>.json`. Completa `profile.name` en es, en y pt-BR, `profile.image` con la URL pública y `prompt` con los datos usados para crear la imagen. Mantén el nombre de la identidad coherente con la portada. El JSON documenta la creación. Para cambiar el arte se necesita un PNG nuevo.
- `lib/catalog.ts` registra automáticamente los archivos de data/channels. La elección default usa el medallón del catálogo. v1 elige el PNG. Para selecciones anteriores o canales sin diseño activo se conserva la ruta heredada. `components/AvatarPreview.astro` y `lib/preview.ts` controlan la vista circular, el diálogo y la descarga. `profiles/lib/preview.ts` y `profiles/lib/downloads.ts` aplican el mismo diseño guardado.
- Conserva el símbolo transparente y el medallón base. Mantén independientes las dos selecciones. La URL `/configuracion/?canal=nodehistory&perfil=v1&portada=v1` prepara una vista local. Solo Guardar cambios modifica la selección compartida.

## Verificación

Ejecuta `npm run check`, `npm test` y `npm run build`. Prueba los dos botones de perfil, otra categoría, teclado y Escape, ampliación y descarga desde Configuración. Compara el PNG descargado con el aprobado. Para probar persistencia y las cuatro redes usa un archivo temporal con `NEXA_VISUAL_SETTINGS_PATH` y un puerto de prueba. Revisa móvil, escritorio y los tres idiomas. La publicación incluye los PNG, los módulos generados en dist/_astro y las páginas que hacen referencia a esos módulos.
