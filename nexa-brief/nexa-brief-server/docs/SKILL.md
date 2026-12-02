# Guía para mantener la documentación técnica

Usa esta guía cuando documentes o mantengas el sistema de publicaciones de imagen.

## Orden de consulta

1. Lee este índice y los documentos de arquitectura, datos y flujo que correspondan al cambio.
2. Comprueba el código actual en **src/core/image_posts/**, los routers, adaptadores, modelos y paquete de diseño afectado.
3. Para permisos del contenedor, revisa el montaje vigente en **docker-compose.yml** y las guardas en código. No deduzcas permisos del nombre de una carpeta.
4. Usa investigaciones fechadas como evidencia o contexto, no como contrato vigente.

## Reglas editoriales

- Escribe la documentación explicativa en español y conserva en inglés los nombres de clases, funciones, rutas, IDs y campos de API.
- Distingue **post_id** (publicación de imagen que agrupa revisiones), **publication_id** (un registro/revisión) y **record_version** (control de concurrencia).
- Distingue el flujo de la interfaz **/api/v1/image-posts** del flujo de agente **/api/v1/agente/images**. No los describas como un único endpoint ni como integración MCP si el código no la muestra.
- Describe rutas físicas como ejemplos dependientes del perfil. El dominio usa **storage_key** lógico, no una ruta local suministrada por el cliente.
- Separa diseño declarativo, motor compartido, datos del perfil y datos de entrega remota.
- La generación automática y el estado técnico no sustituyen la revisión humana. No describas una pieza como aprobada, programada o publicada sin verificar el estado correspondiente.
- No incluyas tokens, archivos de conexión, datos privados de perfiles, nombres de cuentas reales ni copias de medios privados.
- Al cambiar una ruta, esquema, estado o paso del flujo, actualiza solo el documento afectado y sus enlaces. Mantén intactos los informes históricos y archívalos solo mediante una migración autorizada.

## Límites y actualización

Estos documentos explican el sistema; no son otra implementación del motor ni otra fuente de datos. Los contratos ejecutables siguen en modelos, routers, adaptadores, diseños y esquemas de API. Si un documento y el código difieren, registra la discrepancia y actualiza la documentación después de confirmar el comportamiento en el código.
