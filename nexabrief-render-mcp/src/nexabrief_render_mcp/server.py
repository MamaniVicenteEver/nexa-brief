"""Registro de herramientas. Sin resources, sin prompts y sin diagnostico."""
from __future__ import annotations

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .auth.oauth import NexaOAuthProvider
from .auth.tokens import ApiKeyVerifier
from .config import Settings
from .context import Ctx
from .gateway.backend_client import Backend
from .security.rate_limit import RateLimiter
from .store.jobs import Store
from .tools import catalogo, produccion

INSTRUCTIONS = (
    "Sirve para pedir videos. Flujo: listar_categorias, listar_disenos, crear_video, "
    "consultar_trabajo hasta que termine, y resultado. Los videos quedan en preparacion para "
    "revision humana; esta herramienta no graba ni publica."
)


def build(settings: Settings) -> FastMCP:
    ctx = Ctx(settings=settings, store=Store(settings.data_dir / "mcp.db"),
              backend=Backend(settings), limiter=RateLimiter(settings.llamadas_por_minuto))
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

    catalogo.register(mcp, ctx)
    produccion.register(mcp, ctx)
    return mcp
