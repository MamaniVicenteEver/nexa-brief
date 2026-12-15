# nexa-render-mcp

MCP gateway for requesting Nexa Brief videos from an external assistant. The gateway coordinates requests; production, templates and private prompts remain on the server.

The server project currently lives at `~/Projects/Git-Projects/nexa-brief/nexa-render-mcp/`, alongside `nexa-brief-server`.

## Workflow

The assistant researches and submits the content. The backend validates each submission, saves the production and performs mechanical tasks such as voice generation and transcription. The English v2 interface provides 15 tools, beginning with `v2_list_categories`, `v2_list_designs`, and `v2_create_video`, followed by stage-specific submissions and status checks. Existing MCP clients can continue using the 15 legacy tools:

| Tools | Purpose |
| --- | --- |
| `listar_categorias`, `listar_disenos` | List categories, designs and characters using opaque IDs. |
| `crear_video` | Start a production and get its first-stage instructions. |
| `ver_instrucciones` | Read the current stage's instructions and limits. |
| `entregar_investigacion` | Submit research and sources. |
| `entregar_guion` | Submit spoken segments and publication text; the backend generates the voice. |
| `entregar_medios` | Submit image links, licenses and credits for download and validation. |
| `entregar_escenas` | Submit the design-specific scene plan for validation. |
| `entregar_publicacion` | Submit titles, thumbnail, description, tags and pinned comment for designs with a separate publication stage. |
| `consultar_trabajo`, `reintentar_trabajo` | Check the state or retry a failed background step. |
| `resultado`, `ver_avance` | Retrieve the prepared result and inspect progress. |

Rejected submissions include field errors. The result remains in preparation for human review; this gateway does not record or publish it. The catalog includes Cara a Cara, Rough, and five NodeAtlas designs. Atlas Neón and the other updated flows still require real production and visual verification. Design integration is described in [the Spanish guide](docs/INTEGRACION-DISENOS.md).

Limits are configured in `config/limits.json`; zero means unlimited. See [the limits guide](docs/LIMITS.md).

## Architecture

```text
MCP client -> hostname -> tunnel -> container (127.0.0.1:8780)
           -> private backend /api/v1/agente (127.0.0.1:8000)
```

The container uses Python 3.12, a nonprivileged user, a read-only filesystem, dropped capabilities and resource limits. Host networking is restricted to loopback; the server firewall blocks access from Docker bridges. Backend credentials and client key hashes are mounted from the existing private configuration directory. OAuth supports dynamic registration, key-backed consent and refresh; direct keys are also supported. The backend router and `src/core/agente/enabled.json` define the available designs.

See [access and revocation](docs/ACCESO-Y-REVOCACION.md) for account administration.

## Setup

```bash
cd ~/Projects/Git-Projects/nexa-brief/nexa-render-mcp
uv lock
python3 scripts/create_key.py <user>
PUBLIC_HOST=mcp.example.com docker compose up -d --build
docker compose logs -f
```

Configure a Cloudflare tunnel hostname pointing to `http://127.0.0.1:8780`. A compatible client connects to `https://<hostname>/mcp` and completes the consent flow with an access key.

To integrate a design, implement its backend adapter, register it in `enabled.json`, and validate its design-specific scene contract. Restart or rebuild the relevant services only after checking active work and compatibility.

## Visual identity

The `v2_get_visual_identity` tool queries the backend visual identity API. It accepts
a category, a template, or lists of either. Components are included only when
`include_components=true`. Category requests include full identity by default. Use `detail=false` for a compact listing. Examples and the Alfred deployment record are in
[Identidad visual en Alfred](docs/DESPLIEGUE-IDENTIDAD-VISUAL-ALFRED.md).

## Tests

```bash
uv run --group dev pytest
```

## Current limitations

The current service supports short tests of one to two minutes and standard durations of five to thirty minutes. Schema validation errors may mention library argument names. Image downloads are limited to 15 MB and some hosts may reject them. Media, styles, voices, character selection, and visual review depend on the selected adapter. Verify each design with real media before production. Atlas noticiero excludes `flag-fill` pending dedicated visual review and uses NodeAtlas publication title rules.

### Schedule MCP integration

Schedule tools use the same Schedule API as the web. They require explicit OAuth
scopes: `schedule:read` for queries and previews, `schedule:write` for changes,
and `schedule:publish` in addition for publication actions. Existing default
scopes are unchanged; access requires a new consent and an access key authorized
for the relevant scopes. The backend separately restricts allowed OAuth subjects
and the active profile; the gateway does not grant access by selecting a profile.

Configure `NEXA_SCHEDULE_TOKEN_FILE` to a mounted, dedicated service credential.
The API must receive the same credential in its own mounted file, with
`SCHEDULE_MCP_ACTORS` and `SCHEDULE_MCP_PROFILE` configured for the intended
actors and active profile. Missing or mismatched configuration fails closed.
For Docker Compose, add a `schedule_token` secret to the service and mount its
file at the configured path; do not embed the credential in Compose or source.
Adding the mount is an operator action and is not performed by this repository
change. The HTTP service must only be reachable across the intended trusted
boundary. The existing editorial agent credential remains separate.

Use a new stable `request_id` per intended creation and reuse it when retrying an
uncertain result. Do not interpret a preview as authorization to publish. The
backend enforces eligibility and authorization again when a change is saved.

#### Programación de imágenes

`schedule_list_image_posts` incluye encargos MCP en preparación y publicaciones
ya disponibles. Usa el `publication_id` que devuelve para consultar las cuentas
con `schedule_list_image_post_accounts`, programar con `schedule_image_post`
y cancelar entregas pendientes con `schedule_cancel_image_delivery`. Cada destino
requiere una fecha ISO 8601 con offset. Conserva el mismo UUID v4 de solicitud al
reintentar. La web permite aprobar la revisión y consulta la misma cola.

Para habilitar exclusivamente imágenes, concede `schedule:image:read` y
`schedule:image:publish` al sujeto OAuth autorizado. Añade ese sujeto a
`SCHEDULE_MCP_ACTORS` y como `mcp_subject` dentro de su entrada existente del ACL
`image-posts/access.json`. Se respetan las categorías y cuentas de esa entrada.
Los clientes existentes deben autorizar los nuevos scopes. Las entregas se
guardan aunque el publicador automático esté desactivado. El envío a la hora
indicada requiere un publicador activo para el perfil.
