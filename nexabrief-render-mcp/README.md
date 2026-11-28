# nexabrief-render-mcp

Pasarela MCP para pedir videos a Nexa Brief desde un asistente externo (ChatGPT u otro cliente MCP). Solo orquesta: el pipeline, las plantillas y los prompts quedan en el servidor privado y nunca se exponen.

Ubicación en el servidor: `~/Projects/Git-Projects/nexa-brief/nexabrief-render-mcp/` (repo hermano, fuera de `nexa-brief-server`).

## Qué hace

El asistente que llama al MCP hace todo el trabajo creativo; el servidor no lanza ningún agente. Solo valida cada entrega, guarda los archivos y ejecuta lo mecánico (voz y transcripción). Doce herramientas, sin resources ni prompts:

| Herramienta | Para qué |
|---|---|
| `listar_categorias`, `listar_disenos` | categorías, diseños y personajes (ids opacos `cat_`, `tpl_`, `per_`) |
| `crear_video` | abre el video; devuelve las instrucciones de la etapa 1 |
| `ver_instrucciones` | relee las instrucciones y límites de la etapa actual |
| `entregar_investigacion` | etapa 1: Markdown con fuentes |
| `entregar_guion` | etapa 2: segmentos hablados y textos de publicación; al aceptarse el servidor genera la voz |
| `entregar_medios` | etapa 3: direcciones de imágenes con licencia y crédito; el servidor las descarga y valida |
| `entregar_escenas` | etapa 4: composición de escenas con la forma que indican las instrucciones del diseño (cada diseño tiene la suya); el servidor valida y deja el video en Preparación |
| `entregar_publicacion` | etapa final (noticiero): títulos, miniatura, descripción, etiquetas y comentario fijado, con el contexto de `ver_instrucciones`. El servidor arma el paquete v2, lo valida con las reglas de la app (errores por campo), renderiza las miniaturas y deja el video listo para grabar |
| `consultar_trabajo` | needs_input, processing, completed o failed, y la siguiente herramienta |
| `reintentar_trabajo` | reintenta voz y transcripción si fallaron |
| `resultado`, `ver_avance` | título y ubicación (Biblioteca); lista de planos compuestos |

Cada entrega rechazada devuelve errores por campo para corregir. El video queda en Preparación para revisión humana; no se graba ni se publica desde aquí. Hoy funcionan Cara a Cara (NodeNews) y Resumen geopolítico · Atlas noticiero (NodeAtlas). El noticiero tiene una etapa de publicación propia; el resto publica con el guion. Cómo se integra un diseño nuevo: [`docs/INTEGRACION-DISENOS.md`](docs/INTEGRACION-DISENOS.md).

Límites (`config/limits.json`, ver `config/LIMITES.md`): 0 = sin límite; un número = ese límite. Hoy todos en 0.

## Cómo está armado

```
cliente MCP -> subdominio -> tunel -> contenedor (127.0.0.1:8780) -> /api/v1/agente (nexa-brief-server :8000)
```

- Contenedor propio (uv + Python 3.12), usuario sin privilegios, `read_only`, `cap_drop ALL`, límites de CPU y memoria.
- Red del host con escucha solo en 127.0.0.1 (el firewall del servidor bloquea de los puentes de Docker al host).
- Credencial propia hacia el backend: `~/.config/nexabrief-render-mcp/agente.token`, montada como secreto. No es el token interno principal.
- Autenticación del cliente: OAuth (registro dinámico, consentimiento con clave, refresco) o clave directa. Las claves viven como hash en `~/.config/nexabrief-render-mcp/api_keys.json`.
- Del lado del servidor: `src/presentation/api/routers/agente.py` y `src/core/agente/` (`enabled.json` define qué categorías y diseños se pueden pedir).

La guía de administración por cuenta —alias, creación, rotación, fecha, scopes y revocación OAuth— está en [`docs/ACCESO-Y-REVOCACION.md`](docs/ACCESO-Y-REVOCACION.md).

## Puesta en marcha

```bash
cd ~/Projects/Git-Projects/nexa-brief/nexabrief-render-mcp
uv lock                                   # una vez, o al cambiar dependencias
python3 scripts/nueva_clave.py <usuario>  # imprime la clave una sola vez; guarda solo el hash
PUBLIC_HOST=mcp.tudominio.com docker compose up -d --build
docker compose logs -f
```

Subdominio: en el panel de Cloudflare, añade un hostname público al túnel existente apuntando a `http://127.0.0.1:8780`. Sin `PUBLIC_HOST` el servidor funciona solo en local.

Conexión desde ChatGPT: conector personalizado con la URL `https://<subdominio>/mcp`. Al conectar abre la pantalla de consentimiento; pega allí una de tus claves de acceso. (Hay que confirmar en tu plan qué superficies aceptan conectores propios.)

## Habilitar otra categoría o diseño

1. Escribe el adaptador del diseño en `nexa-brief-server/src/core/agente/designs/<adaptador>.py` (ver el docstring de `designs/__init__.py`).
2. Añade la entrada en `nexa-brief-server/src/core/agente/enabled.json` con `"adaptador": "<adaptador>"` (y `"contrato"` si el diseño tiene `agente.json`).
3. No hay que tocar el MCP: los ids opacos se generan solos al listar y `entregar_escenas` acepta la forma de cada diseño.
4. Reiniciar el API del servidor (no recarga solo) y, si cambió el esquema de alguna herramienta, reconstruir el contenedor.

## Pruebas

```bash
uv run --group dev pytest
```

## Límites conocidos

- Duración: el pipeline acepta 1 a 2 minutos (prueba corta) o 5 a 30. No hay 3 ni 4 minutos.
- Los errores de validación de esquema que genera la propia librería MCP antes de llamar a la herramienta pueden nombrar el argumento inválido y la librería.
- Imágenes: el servidor descarga las direcciones que entrega el asistente (sin redes internas, máximo 15 MB); algunos sitios, como Wikimedia, a veces rechazan la descarga.
- Solo imágenes fijas (sin clips de video). Solo Cara a Cara y Atlas noticiero; NodeTech/Prototipo aún no está disponible en este modo.
- La revisión visual (capturas automáticas por escena) no está; `ver_avance` lista titulares (y poses en Cara a Cara).
- Atlas noticiero: no se ofrece la capa `flag-fill` (pide revisión visual propia) y la estrategia de títulos de publicación es la de la categoría NodeAtlas.
