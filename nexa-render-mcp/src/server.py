"""Register the MCP tools. This server exposes no resources, prompts, or diagnostics."""
from __future__ import annotations

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .auth.oauth import NexaOAuthProvider
from .auth.tokens import ApiKeyVerifier
from .config import Settings
from .context import RequestContext
from .gateway.backend_client import Backend
from .security.rate_limit import RateLimiter
from .store.jobs import Store
from .tools import catalog, production, v2

INSTRUCTIONS = (
    "Use this MCP to request videos. It exposes two compatible workflows; keep each workflow's "
    "tools and field names together. For the English v2 workflow, call `v2_list_categories`, "
    "`v2_list_designs`, and `v2_create_video`, then follow `v2_get_stage_instructions`, submit "
    "each requested stage with its `v2_submit_*` tool, check `v2_get_job_status` as needed, and "
    "call `v2_get_result` when complete. Existing clients may continue using the legacy Spanish "
    "workflow beginning with `listar_categorias`, `listar_disenos`, and `crear_video`, then its "
    "unversioned stage tools. In v2, use the English scene structure supplied by "
    "`v2_get_stage_instructions`; native component parameters and editorial text keep their "
    "design-specific values. For Atlas en Movimiento scenes, search the paginated "
    "component index and retrieve each selected component contract first: use "
    "`v2_search_atlas_components` and `v2_get_atlas_component` in v2, or "
    "`buscar_componentes_atlas` and `consultar_componente_atlas` in the legacy workflow. "
    "Videos remain ready for human review; this MCP does "
    "not record or publish them."
)


def build(settings: Settings) -> FastMCP:
    ctx = RequestContext(settings=settings, store=Store(settings.data_dir / "mcp.db"),
                         backend=Backend(settings), limiter=RateLimiter(settings.requests_per_minute))
    provider = NexaOAuthProvider(settings.data_dir / "oauth.db", ApiKeyVerifier(settings.api_keys_file),
                                 settings.public_url)
    scopes = ["video:create", "video:read"]
    mcp = FastMCP(
        "nexabrief-render",
        instructions=INSTRUCTIONS,
        host=settings.host,
        port=settings.port,
        stateless_http=True,
        json_response=True,
        auth_server_provider=provider,
        auth=AuthSettings(
            issuer_url=settings.public_url,
            resource_server_url=f"{settings.public_url}/mcp",
            validate_token_resource=True,
            client_registration_options=ClientRegistrationOptions(enabled=True, valid_scopes=scopes, default_scopes=scopes),
            revocation_options=RevocationOptions(enabled=True),
        ),
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=settings.allowed_hosts(),
            allowed_origins=["*"],
        ),
    )
    @mcp.custom_route("/consent", methods=["GET", "POST"], include_in_schema=False)
    async def consent(request):
        return await provider.handle_consent(request)

    catalog.register(mcp, ctx)
    production.register(mcp, ctx)
    v2.register(mcp, ctx)
    return mcp
