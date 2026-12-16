# Opciones de NODEATLAS en la identidad de canal

- El JSON registra las opciones de Workplan. Usa el ID canónico en `id`, el nombre completo en `name`, el rótulo del modal en `card` y un nombre corto en `tile` para los cuadrados del mosaico. Los colores, estilos y tipografías quedan como referencia para trabajos futuros.
- El emblema abre Canal. Las opciones aparecen con el mouse o con el botón de capas en móvil o teclado. El enlace `/?canal=nodeatlas&plantilla=atlas-en-movimiento` activa la opción en el mismo modal.
- De momento todas las opciones reutilizan las vistas, descargas, portada y perfil de la categoría. Cuando una opción tenga su propio canal, vincula su ID con el registro de canales. Resuelve sus recursos desde ese registro y conserva el canal padre como valor de respaldo.
- Verifica el hover, la pulsación en móvil, el teclado, el cierre con Escape, los enlaces directos y la vuelta al canal. Comprueba que las opciones reutilizan la misma vista por red hasta que tengan recursos asignados.
