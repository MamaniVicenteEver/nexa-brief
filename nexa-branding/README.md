# Nexa Branding · NODE Media Network

Sitio institucional de marcas, canales y recursos de identidad. Implementado en **Astro 7**, TypeScript y CSS con tokens semánticos. Salida estática; no utiliza Next.js, React ni un backend en ejecución.

## Ubicación y comandos

El proyecto de trabajo está en `alfred-server`:

```sh
ssh alfred-server
cd ~/Projects/Git-Projects/nexa-brief/nexa-branding
npm ci
npm run dev
```

Vista de desarrollo: `http://192.168.20.2:4321/`. Para comprobar y construir:

```sh
npm run check
npm test
npm run build
npm start
```

`npm start` sirve `dist/` con `sirv` en el puerto 4321. No debe ejecutarse al mismo tiempo que desarrollo en ese puerto. `PUBLIC_SITE_URL=https://dominio-confirmado.example npm run build` establece las URL canónicas y de Open Graph; sin esa variable se utiliza la dirección LAN. No se modifica el túnel ni la aplicación Nexa Brief.

## Contenido

- `/`: red NODE en español.
- `/en/`: versión inglesa.
- `/canales/<id>/`: propósito, perfiles y recursos de cada canal.
- `/en/channels/<id>/`: versión inglesa de la ficha.
- `/identidad/`: guía visual navegable de componentes y fundamentos.
- `/?canal=nodeatlas&red=youtube`: vista previa enlazable de un canal y una plataforma.
- `/visual-branding/index-marca.html`: acceso compatible que redirige a la portada nueva.

Los siete perfiles de YouTube proceden de la captura y el texto suministrados por el propietario el 2 de noviembre de 2026. No se importan tokens, sesiones, correos, IDs internos ni estadísticas del administrador. Los identificadores de Instagram proceden de la misma fuente. Solo TikTok de NODETECH tiene un enlace confirmado. Los perfiles de Facebook quedan pendientes porque nombres como `pagina_2` son IDs internos y no una URL pública validada.

## Documentación

- [Arquitectura y extensibilidad](docs/architecture.md)
- [Sistema de diseño](docs/design-system.md)
- [Contenido y canales](docs/content.md)
- [Imágenes y generación](docs/assets.md)
- [Operación y migración](docs/operations.md)
- [Verificación](docs/verification.md)

Los archivos históricos y exploraciones gráficas se conservan como recursos; la fuente activa de los canales es `src/features/channels/data/channels.json`. El código de la aplicación antigua se respalda fuera del proyecto antes de retirarlo.

## Configuración visual

La página `/configuracion/` permite elegir, por canal, una portada y una imagen de perfil. El diseño y el emblema actuales son los valores predeterminados. El nombre del canal se adapta a la plantilla; los colores y las imágenes siguen correspondiendo al modelo elegido. Los cambios se guardan en `data/visual-settings.json` y se comparten con quienes acceden al sitio. Esta instalación no dispone de autenticación de edición: cualquier persona con acceso al sitio puede cambiar la configuración.

La aplicación se sirve con `npm start`, que ofrece el sitio compilado y la API de configuración. Después de modificar JSON de plantilla o el catálogo de canales, `npm run render:banners` regenera las imágenes por canal con Chrome/Chromium; después ejecuta `npm run build` para actualizar los archivos públicos. El laboratorio de formatos está en `/banners/youtube/`. Con `npm run dev` solo se ejecuta Astro y la API compartida no está disponible.
