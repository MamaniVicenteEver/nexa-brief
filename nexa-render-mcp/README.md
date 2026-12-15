# nexa-render-mcp

MCP gateway for requesting Nexa Brief videos from an external assistant. The gateway coordinates requests; production, templates and private prompts remain on the server.

In this monorepo, MCP lives in `nexa-render-mcp/` and its Backend in `nexa-brief/nexa-brief-server/`.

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
MCP client -> hostname -> tunnel -> MCP on 127.0.0.1:8780
                                   -> Backend /api/v1/agente on 127.0.0.1:8002
```

This diagram describes the Alfred installation. The container uses Python 3.12, a nonprivileged user, a read-only filesystem, dropped capabilities and resource limits. Its Compose uses host networking with a loopback listener. Backend credentials and client key hashes are mounted from the private configuration directory. OAuth supports dynamic registration, key-backed consent and refresh. Direct keys are also supported. The backend router and `src/core/agente/enabled.json` define the available designs.

See [access and revocation](docs/ACCESO-Y-REVOCACION.md) for account administration.

## Setup

This section starts MCP as a separate service for an existing Backend. The Compose expects the Backend on port `8002` and host networking on the Docker host. It mounts `agente.token` and `api_keys.json` from `~/.config/nexabrief-render-mcp/`. Configure the same agent token in the Backend, use the script below to create a client key, and set `PUBLIC_HOST` to the installation's own hostname. For a fresh clone of the three-service project, see the [installation guide](../DEPLOY.md#primera-instalación-desde-un-clon).

From the repository root, after preparing those prerequisites, start MCP with:

```bash
cd nexa-render-mcp
python3 scripts/create_key.py operador-equipo \
  --output "$HOME/.config/nexabrief-render-mcp/keys/operador-equipo.key"
PUBLIC_HOST=mcp.example.com docker compose up -d --build
docker compose logs -f
```

Configure a Cloudflare tunnel hostname pointing to `http://127.0.0.1:8780`. A compatible client connects to `https://<hostname>/mcp` and completes the consent flow with an access key.

To integrate a design, implement its backend adapter, register it in `enabled.json`, and validate its design-specific scene contract. Restart or rebuild the relevant services only after checking active work and compatibility.

## Visual identity

`v2_get_visual_identity` uses the backend's `/api/v1/visual-identity/categories` API. It reads a template's palette, typography, visual styles, and piece recipes with the account's existing read scopes. Use the public IDs returned by this tool rather than the aliases used for video creation.

| Request | Tool arguments |
|---|---|
| All available categories and templates | `{}` |
| One category | `{"category_id":"node_tech"}` |
| One template | `{"category_id":"node_atlas","template_id":"atlas-en-movimiento"}` |
| Filter by category and template lists | `{"category_ids":["node_tech","node_atlas"],"template_ids":["rough","atlas-en-movimiento"]}` |
| One visual style with its component catalogue | `{"category_id":"node_atlas","template_id":"atlas-en-movimiento","style_id":"v3-cine","format":"16:9","include_components":true}` |

Component fields are omitted by default. Selecting categories or specific templates returns their full visual identity. Use `detail=false` for a compact category listing, or `detail=true` to expand the entire catalog.

## Tests

```bash
uv run --group dev pytest
```

## Current limitations

The current service supports short tests of one to two minutes and standard durations of five to thirty minutes. Schema validation errors may mention library argument names. Image downloads are limited to 15 MB and some hosts may reject them. Media, styles, voices, character selection, and visual review depend on the selected adapter. Verify each design with real media before production. Atlas noticiero excludes `flag-fill` pending dedicated visual review and uses NodeAtlas publication title rules.
