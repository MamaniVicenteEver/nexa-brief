"""Register the MCP tools. This server exposes no resources, prompts, or diagnostics."""
from __future__ import annotations

import asyncio

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .auth.oauth import NexaOAuthProvider
from .auth.tokens import ApiKeyVerifier
from .config import Settings
from .context import RequestContext
from .gateway.backend_client import Backend
from .gateway.schedule_client import ScheduleBackend
from .security.rate_limit import RateLimiter
from .store.jobs import Store
from .store.uploads import UploadError, Uploads
from .tools import catalog, production, v2, image_posts, schedule
from .tools import visual_identity

INSTRUCTIONS = (
    "Use v2_get_visual_identity for a template's palette, typography, visual styles and piece recipes, or to list categories and templates. "
    "Request include_components=true only when you need components. "
    "Use this MCP to request videos and image posts. Call v2_get_catalog for the unified, permission-scoped catalog of designs, languages and styles. Call v2_list_content_types "
    "to see the category and design tools for each medium. For an image post call "
    "v2_list_image_categories, v2_list_image_designs and v2_create_image_post. "
    "Use post_type=carousel for a five-slide carousel with licensed photographs when the design supports it. "
    "Then get the current instructions with v2_get_image_post_instructions, perform research "
    "and the other editorial work yourself, and submit each stage with v2_submit_image_post_stage. "
    "After the last stage call v2_render_image_post, poll v2_get_image_post_status no more than "
    "once every ten seconds per job and inspect "
    "the image with v2_get_image_post_asset. For several separate stories, create one job per story. "
    "If a tool returns ERR_RATE_LIMIT, wait 60 seconds before making another request. "
    "Image posts remain for human review and are not automatically published. "
    "The MCP exposes two video workflows; keep each workflow's "
    "tools and field names together. For the English v2 workflow, call `v2_list_categories`, "
    "`v2_list_designs`, and `v2_create_video`, then follow `v2_get_stage_instructions`, submit "
    "each requested stage with its `v2_submit_*` tool, including the final editorial package when requested. "
    "After each submission, follow `next_tool` and poll `v2_get_job_status` during background work, "
    "including final review and thumbnail preparation. For a recoverable failure call `v2_retry_job` "
    "on the same job. Report delivery only after `v2_get_result` confirms `ready_to_record`. "
    "Existing clients may continue using the legacy Spanish "
    "workflow beginning with `listar_categorias`, `listar_disenos`, and `crear_video`, then its "
    "unversioned stage tools. In v2, use the English scene structure supplied by "
    "`v2_get_stage_instructions`; native component parameters and editorial text keep their "
    "design-specific values. For Atlas en Movimiento scenes, search the paginated "
    "component index and retrieve each selected component contract first: use "
    "`v2_search_atlas_components` and `v2_get_atlas_component` in v2, or "
    "`buscar_componentes_atlas` and `consultar_componente_atlas` in the legacy workflow. "
    "For a durable original and all compatible editions use v2_create_video with editions=all_supported. "
    "For an existing finished job use v2_prepare_all_language_editions. Follow both with v2_get_edition_batch_status. "
    "For a completed video use v2_find_videos, v2_get_language_context, v2_submit_language_edition "
    "and v2_get_language_edition. NodeTech Rough supports en-US, pt-BR and zh-CN. "
    "For Mandarin use zh-CN (simplified), zh-TW (traditional) or zh-both (both) with the external language tools. For a Studio handoff code, use v2_get_studio_edition_context, v2_submit_studio_edition and v2_get_studio_edition_status. "
    "To submit a local image use v2_request_media_upload and v2_submit_media. "
    "Follow each design's review requirements. Schedule recording and publication separately with explicit permissions."
    "For a general status update, overnight recording recovery, or publication incidents, use estado_operativo when available."
)


def build(settings: Settings) -> FastMCP:
    ctx = RequestContext(settings=settings, store=Store(settings.data_dir / "mcp.db"),
                         backend=Backend(settings), limiter=RateLimiter(settings.requests_per_minute),
                         uploads=Uploads(settings.data_dir / "uploads"))
    provider = NexaOAuthProvider(settings.data_dir / "oauth.db", ApiKeyVerifier(settings.api_keys_file),
                                 settings.public_url)
    default_scopes = ["video:create", "video:read", "image:create", "image:read"]
    scopes = default_scopes + [
        "schedule:read", "schedule:write", "schedule:publish",
        "schedule:image:read", "schedule:image:publish",
    ]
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
            client_registration_options=ClientRegistrationOptions(enabled=True, valid_scopes=scopes,
                                                                  default_scopes=default_scopes),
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

    @mcp.custom_route("/uploads/{upload_id}", methods=["PUT"], include_in_schema=False)
    async def upload(request):
        """Receive one image for an upload slot. The unguessable slot ID is the credential."""
        from starlette.responses import JSONResponse
        limit = ctx.uploads.max_bytes
        declared = request.headers.get("content-length")
        if declared is not None and (not declared.isdigit() or int(declared) > limit):
            return JSONResponse({"error": "ERR_TOO_LARGE"}, status_code=413)
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > limit:
                return JSONResponse({"error": "ERR_TOO_LARGE"}, status_code=413)
        try:
            result = await asyncio.to_thread(ctx.uploads.receive, request.path_params["upload_id"], bytes(body))
        except UploadError as exc:
            return JSONResponse({"error": "ERR_INVALID_INPUT", "issue": str(exc)}, status_code=400)
        return JSONResponse({"ok": True, **result})

    catalog.register(mcp, ctx)
    production.register(mcp, ctx)
    v2.register(mcp, ctx)
    image_posts.register(mcp, ctx)
    schedule.register(mcp, ctx, ScheduleBackend(settings))
    visual_identity.register(mcp, ctx)
    return mcp
