# Almacenamiento de renders en un disco dedicado

## Selección

La variable `NEXA_VIDEO_STORAGE_DIR` elige dónde quedan los medios generados:

- `profile`: usa `renders/` dentro del perfil activo, normalmente el SSD.
- Una ruta absoluta montada, por ejemplo `/mnt/nexa-videos`: usa ese volumen.
  Cada perfil queda aislado en `profiles/<id-del-perfil>/renders/`.

Para Alfred, el volumen verificado es `/dev/sdb1` (ext4), montado en
`/mnt/nexa-videos`. Configura `NEXA_VIDEO_STORAGE_DIR=/mnt/nexa-videos` en el
entorno del servicio API y reinícialo cuando no haya trabajos activos. Si el
montaje no está activo o el servicio no puede escribir, la API falla al iniciar;
no crea una carpeta sustituta en el SSD.

## Qué se guarda en cada disco

- El MP4 final y los medios derivados del render quedan en el directorio elegido.
- HTML, audio de entrada, configuración, trabajos, logs e índices JSON permanecen
  bajo el perfil activo, actualmente en el SSD.
- Las claves que conserva la base JSON son lógicas (`renders/videos/...`); no
  exponen la ruta física. Biblioteca y publicación resuelven esas claves usando
  el volumen activo y mantienen el acceso a los renders históricos del SSD.
- El render trabaja primero en el directorio temporal del perfil. Al terminar,
  se transfiere al destino final con reemplazo atómico; una copia incompleta no
  aparece como video terminado.

## Cambiar de disco

Para volver al SSD del perfil, cambia solo la variable a
`NEXA_VIDEO_STORAGE_DIR=profile`. Para seleccionar otro HDD, cambia su valor a
la ruta absoluta de su punto de montaje. Reinicia el servicio sin grabaciones
activas.

Los renders históricos que ya estaban en el SSD se conservan y siguen siendo
resolubles desde sus claves existentes. Esta selección no los migra ni los borra;
los renders nuevos se escriben en el volumen elegido. Al seleccionar otro HDD,
el volumen anterior debe seguir montado para abrir sus renders antiguos o estos
deben migrarse antes del cambio.
