"""Offline contract check of gateway v2 tools against the installed FastAPI router."""
from __future__ import annotations

import asyncio
import importlib
import importlib.util
import json
import sys
import types
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI, Header, HTTPException
from httpx import ASGITransport, AsyncClient
import pytest


REVIEW_ROOT = Path(__file__).absolute().parents[2]
BACKEND_ROOT = REVIEW_ROOT.parent / "nexa-brief" / "nexa-brief-server"
ROUTER_FILE = BACKEND_ROOT / "src/presentation/api/routers/agente.py"
CATALOG_FILE = BACKEND_ROOT / "src/core/agente/catalog.py"


class _FakeProducer:
    def __init__(self):
        self.records = []

    async def recover_interrupted(self):
        return None

    async def submit(self, *, mcp_creation_key=None, mcp_request_digest=None):
        raise NotImplementedError("The integration fixture replaces flow.create")

    def _col(self):
        return SimpleNamespace(list=lambda: list(self.records))

    async def _update(self, production_id, **fields):
        self.get(production_id).update(fields)

    def get(self, production_id):
        return next((row for row in self.records if row["production_id"] == production_id), None)


async def _compatible_adapter_create(*, creation_key=None, request_digest=None):
    raise NotImplementedError("The integration fixture replaces flow.create")


@contextmanager
def _gateway_test_imports():
    """Import gateway handlers and restore any MCP test shims afterward.

    It exercises the gateway's actual v2 tool handlers, not the MCP wire server.
    A normal gateway environment uses the real MCP package instead.
    """
    saved = {
        name: module for name, module in sys.modules.items()
        if name == "mcp" or name.startswith("mcp.")
        or name == "nexa_render_mcp" or name.startswith("nexa_render_mcp.")
    }
    for name in tuple(saved):
        if name == "nexa_render_mcp" or name.startswith("nexa_render_mcp."):
            sys.modules.pop(name, None)

    needs_mcp_shim = False
    try:
        importlib.import_module("mcp.server.fastmcp.exceptions")
    except ModuleNotFoundError:
        needs_mcp_shim = True

    package_names = (
        "mcp",
        "mcp.server",
        "mcp.server.auth",
        "mcp.server.auth.middleware",
        "mcp.server.auth.middleware.auth_context",
        "mcp.server.fastmcp",
        "mcp.server.fastmcp.exceptions",
    )
    if needs_mcp_shim:
        for name in tuple(sys.modules):
            if name == "mcp" or name.startswith("mcp."):
                sys.modules.pop(name, None)
        modules = {name: types.ModuleType(name) for name in package_names}
        for name in package_names[:-1]:
            modules[name].__path__ = []
        modules["mcp.server.auth.middleware.auth_context"].get_access_token = lambda: None
        modules["mcp.server.fastmcp.exceptions"].ToolError = type("ToolError", (Exception,), {})
        sys.modules.update(modules)

    try:
        yield
    finally:
        for name in tuple(sys.modules):
            if name == "nexa_render_mcp" or name.startswith("nexa_render_mcp."):
                sys.modules.pop(name, None)
            if name == "mcp" or name.startswith("mcp."):
                sys.modules.pop(name, None)
        sys.modules.update(saved)


@contextmanager
def _candidate_backend_imports():
    """Import `src.*` only from the configured backend project, never a checkout on sys.path."""
    assert not BACKEND_ROOT.is_symlink()
    assert ROUTER_FILE.is_file() and not ROUTER_FILE.is_symlink()
    assert CATALOG_FILE.is_file() and not CATALOG_FILE.is_symlink()

    saved_src = {name: module for name, module in sys.modules.items()
                 if name == "src" or name.startswith("src.")}
    saved_structlog = {name: module for name, module in sys.modules.items()
                       if name == "structlog" or name.startswith("structlog.")}
    for name in saved_src:
        sys.modules.pop(name, None)
    old_path = list(sys.path)
    sys.path.insert(0, str(BACKEND_ROOT))
    # The gateway also has a src directory; pin backend namespace imports.
    backend_src = types.ModuleType("src")
    backend_src.__path__ = [str(BACKEND_ROOT / "src")]
    sys.modules["src"] = backend_src

    structlog_stub = None
    if "structlog" not in sys.modules and importlib.util.find_spec("structlog") is None:
        structlog_stub = types.ModuleType("structlog")
        structlog_stub.get_logger = lambda *a, **k: SimpleNamespace(
            error=lambda *a, **k: None,
            warning=lambda *a, **k: None,
        )
        sys.modules["structlog"] = structlog_stub

    # This test isolates the full app's producer router. The
    # catalog route does not use it, so supply only its import-time symbol.
    explainer_name = "src.presentation.api.routers.explainer"
    explainer_stub = types.ModuleType(explainer_name)
    explainer_stub.get_producer = lambda: None
    sys.modules[explainer_name] = explainer_stub

    locks = {}
    runtime_stub = types.ModuleType("src.core.explainer.runtime")

    @asynccontextmanager
    async def named_lock(name):
        async with locks.setdefault(name, asyncio.Lock()):
            yield

    runtime_stub.named_lock = named_lock
    sys.modules[runtime_stub.__name__] = runtime_stub

    try:
        agente = importlib.import_module("src.presentation.api.routers.agente")
        catalog = importlib.import_module("src.core.agente.catalog")
        assert Path(agente.__file__).absolute() == ROUTER_FILE.absolute()
        assert Path(catalog.__file__).absolute() == CATALOG_FILE.absolute()
        yield agente
    finally:
        for name in tuple(sys.modules):
            if name == "src" or name.startswith("src."):
                sys.modules.pop(name, None)
        sys.modules.update(saved_src)
        sys.path[:] = old_path
        for name in tuple(sys.modules):
            if name == "structlog" or name.startswith("structlog."):
                sys.modules.pop(name, None)
        sys.modules.update(saved_structlog)


def _modules_with_prefixes(*prefixes: str) -> dict[str, types.ModuleType]:
    return {
        name: module for name, module in sys.modules.items()
        if any(name == prefix or name.startswith(f"{prefix}.") for prefix in prefixes)
    }


def _mcp_result_payload(result) -> dict:
    """Read structured results when offered, with the SDK's text JSON fallback."""
    if result.structuredContent is not None:
        return result.structuredContent
    assert result.content and result.content[0].type == "text"
    return json.loads(result.content[0].text)


class _ToolCollector:
    """Collect registered handlers so this test needs no running MCP server."""

    def __init__(self):
        self.handlers = {}

    def tool(self, *, name: str, annotations=None):
        def register(handler):
            self.handlers[name] = handler
            return handler
        return register


def test_lost_create_response_reuses_backend_production(tmp_path, monkeypatch):
    with _gateway_test_imports():
        from nexa_render_mcp.gateway.backend_client import Backend
        from nexa_render_mcp.security.error_mask import ApiError
        from nexa_render_mcp.store.jobs import Store
        from nexa_render_mcp.tools.admission import create_owned_job

        with _candidate_backend_imports() as agente:
            producer = _FakeProducer()
            monkeypatch.setattr(agente, "get_producer", lambda: producer)
            monkeypatch.setattr(agente.catalog, "find", lambda *_: (None, {"id": "rough", "requiere_personaje": False}))
            monkeypatch.setattr(agente.catalog, "load", lambda: {"categorias": [{"disenos": [{"id": "rough"}]}]})
            monkeypatch.setattr(agente.design_adapters, "optional", lambda _: SimpleNamespace(
                plan_request=lambda x: (x, False, []), create=_compatible_adapter_create))
            monkeypatch.setattr(agente.flow, "brief", lambda *_: {})

            async def fake_create(_producer, **options):
                record = {"production_id": "existing-production", "mcp_creation_key": options["creation_key"],
                          "mcp_request_digest": options["request_digest"], "mcp_creation_complete": False}
                producer.records.append(record)
                return record

            monkeypatch.setattr(agente.flow, "create", fake_create)
            app = FastAPI()
            app.include_router(agente.router, prefix="/api/v1")
            app.dependency_overrides[agente.require_agent] = lambda: None

            class LostResponseBackend(Backend):
                def __init__(self):
                    self._settings = SimpleNamespace(backend_url="http://test", backend_token_file=tmp_path / "unused")
                    self._client = AsyncClient(base_url="http://test/api/v1/agente", transport=ASGITransport(app=app))
                    self.lost = False

                def _token(self):
                    return "test-only"

                async def json(self, method, path, body=None, params=None, *, idempotency_key=None):
                    result = await super().json(method, path, body, params, idempotency_key=idempotency_key)
                    if path == "/jobs" and not self.lost:
                        self.lost = True
                        raise ApiError("ERR_UNAVAILABLE")
                    return result

            async def exercise():
                backend = LostResponseBackend()
                store = Store(tmp_path / "gateway.db")
                context = SimpleNamespace(store=store, backend=backend,
                                          settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0))
                body = {"categoria": "node_tech", "diseno": "rough", "tema": "Example topic"}
                try:
                    with pytest.raises(ApiError):
                        await create_owned_job(context, "owner", body)
                    assert len(producer.records) == 1 and store.pending_count("owner") == 1
                    job_id, _ = await create_owned_job(context, "owner", body)
                    assert len(producer.records) == 1 and store.pending_count("owner") == 0
                    assert store.job(job_id, "owner")["production_id"] == "existing-production"
                finally:
                    await backend._client.aclose()
                    store._db.close()

            asyncio.run(exercise())


def test_v2_catalog_create_and_style_voice_validation_in_memory(tmp_path, monkeypatch):
    assert not tmp_path.is_symlink()
    before_imports = _modules_with_prefixes("mcp", "nexa_render_mcp", "src")
    before_structlog = sys.modules.get("structlog")
    with _gateway_test_imports():
        from mcp.server.fastmcp.exceptions import ToolError
        from nexa_render_mcp.config import Settings
        from nexa_render_mcp.gateway.backend_client import Backend
        from nexa_render_mcp.store.jobs import Store
        from nexa_render_mcp.tools import v2

        temp_dir = tmp_path
        token_file = temp_dir / "test-only-agent-token"
        token_file.write_text("test-only-token", encoding="utf-8")
        settings = Settings(
            backend_url="http://in-process.test",
            backend_token_file=token_file,
            api_keys_file=temp_dir / "unused-api-keys",
            data_dir=temp_dir,
            host="127.0.0.1",
            port=8780,
            public_host="",
            daily_video_limit=0,
            concurrent_job_limit=0,
            requests_per_minute=0,
        )

        with _candidate_backend_imports() as agente:
            monkey_catalog = {
                "categorias": [{
                    "id": "node_test",
                    "nombre": "Node Test",
                    "disenos": [{
                        "id": "test-design",
                        "nombre": "Test Design",
                        "descripcion": "Offline integration fixture",
                        "formato": "16:9",
                        "requiere_personaje": False,
                        "adaptador": "test_adapter",
                    }],
                }],
                "duraciones": {"short": 2},
            }
            created_options = []

            producer = _FakeProducer()
            adapter = SimpleNamespace(
                create=_compatible_adapter_create,
                characters=lambda: [],
                durations=lambda: [2],
                plan_request=lambda _minutes: (2.0, False, []),
                styles=lambda: {
                    "styles": [{"id": "test-style", "name": "Test Style", "description": "Fixture style"}],
                    "default": "test-style",
                },
                voices=lambda: {
                    "voices": [{"id": "Orus", "name": "Orus", "description": "Fixture voice"}],
                    "default": "Orus",
                },
            )

            async def fake_create(_producer, **options):
                created_options.append({k: v for k, v in options.items() if k not in {"creation_key", "request_digest"}})
                record = {"production_id": "in-memory-production", "mcp_creation_key": options["creation_key"],
                          "mcp_request_digest": options["request_digest"], "mcp_creation_complete": False}
                producer.records.append(record)
                return record

            monkeypatch.setattr(agente.catalog, "load", lambda: monkey_catalog)
            monkeypatch.setattr(agente.design_adapters, "optional", lambda _design_id: adapter)
            monkeypatch.setattr(agente.flow, "create", fake_create)
            monkeypatch.setattr(agente.flow, "brief", lambda _record, _stage: {})
            monkeypatch.setattr(agente, "get_producer", lambda: producer)
            monkeypatch.setattr(agente, "TOKEN_FILE", token_file)
            monkeypatch.setitem(agente._token_cache, "mtime", None)
            monkeypatch.setitem(agente._token_cache, "value", "")

            app = FastAPI()
            app.include_router(agente.router, prefix="/api/v1")

            async def test_credential(x_nexa_agente: str | None = Header(default=None, alias="X-Nexa-Agente")):
                if x_nexa_agente != "test-only-token":
                    raise HTTPException(status_code=403)

            # Test-only credential check: no real secret file is read, but the
            # gateway must send its configured test token to the backend route.
            app.dependency_overrides[agente.require_agente] = test_credential

            async def exercise() -> None:
                gateway_backend = Backend(settings)
                await gateway_backend._client.aclose()
                gateway_backend._client = AsyncClient(
                    base_url=f"{settings.backend_url}/api/v1/agente",
                    transport=ASGITransport(app=app),
                )
                store = Store(temp_dir / "gateway.db")
                try:
                    gateway = _ToolCollector()
                    context = SimpleNamespace(
                        user=lambda _scope: "offline-integration-user",
                        store=store,
                        backend=gateway_backend,
                        settings=SimpleNamespace(daily_video_limit=0, concurrent_job_limit=0),
                    )
                    v2.register(gateway, context)

                    categories = await asyncio.wait_for(gateway.handlers["v2_list_categories"](), timeout=5)
                    category_id = categories["categories"][0]["category_id"]
                    designs = await asyncio.wait_for(gateway.handlers["v2_list_designs"](category_id), timeout=5)

                    assert categories["categories"][0]["name"] == "Node Test"
                    assert categories["next_tool"] == "v2_list_designs"
                    assert designs["designs"][0]["name"] == "Test Design"
                    assert designs["designs"][0]["format"] == "16:9"
                    assert designs["designs"][0]["styles"][0]["id"] == "test-style"
                    assert designs["designs"][0]["default_style_id"] == "test-style"
                    assert designs["designs"][0]["voices"][0]["id"] == "Orus"
                    assert designs["designs"][0]["default_voice_id"] == "Orus"
                    assert designs["next_tool"] == "v2_create_video"

                    design_id = designs["designs"][0]["design_id"]
                    created = await asyncio.wait_for(gateway.handlers["v2_create_video"](
                        category_id=category_id,
                        design_id=design_id,
                        topic="A test topic for the in-memory workflow",
                        style_id="test-style",
                        voice_id="Orus",
                    ), timeout=5)
                    assert created["state"] == "needs_input"
                    assert created["stage"] == "research"
                    assert created["next_tool"] == "v2_submit_research"
                    assert created["job_id"].startswith("job_")
                    assert "in-memory-production" not in json.dumps(created)
                    assert created_options == [{
                        "category": "node_test",
                        "design": "test-design",
                        "topic": "A test topic for the in-memory workflow",
                        "description": "",
                        "minutes": 2.0,
                        "short": False,
                        "character": None,
                        "style": "test-style",
                        "voice": "Orus",
                    }]

                    for invalid_field, invalid_options in (
                        ("style_id", {"style_id": "unknown-style", "voice_id": "Orus"}),
                        ("voice_id", {"style_id": "test-style", "voice_id": "UnknownVoice"}),
                    ):
                        with pytest.raises(ToolError) as error:
                            await asyncio.wait_for(gateway.handlers["v2_create_video"](
                                category_id=category_id,
                                design_id=design_id,
                                topic="A test topic rejected by the backend",
                                **invalid_options,
                            ), timeout=5)
                        payload = json.loads(str(error.value))
                        assert payload["code"] == "ERR_INVALID_INPUT"
                        assert any(item.get("field") == invalid_field for item in payload["fields"])
                    assert len(created_options) == 1
                finally:
                    await gateway_backend._client.aclose()
                    store._db.close()

            asyncio.run(exercise())
    assert _modules_with_prefixes("mcp", "nexa_render_mcp", "src") == before_imports
    assert sys.modules.get("structlog") is before_structlog


async def _exercise_fastmcp_memory_transport_to_candidate_asgi_and_temp_store(tmp_path, monkeypatch):
    """Exercise MCP JSON-RPC tools through the SDK's in-memory client transport.

    The installed FastAPI router is real, but its producer seam is persisted only
    beneath pytest's temporary directory; this test never records or publishes.
    """
    assert not tmp_path.is_symlink()
    assert tmp_path.resolve().is_relative_to(Path("/tmp"))
    before_imports = _modules_with_prefixes("mcp", "nexa_render_mcp", "src")
    before_structlog = sys.modules.get("structlog")

    with _gateway_test_imports():
        from httpx import ASGITransport, AsyncClient
        from mcp.server.auth.provider import AccessToken
        from mcp.shared.memory import create_connected_server_and_client_session
        from nexa_render_mcp import context as gateway_context
        from nexa_render_mcp import server as gateway_server
        from nexa_render_mcp.config import Settings
        from nexa_render_mcp.gateway.backend_client import Backend as GatewayBackend
        from nexa_render_mcp.store.jobs import Store

        data_dir = tmp_path / "gateway-data"
        token_file = tmp_path / "test-only-agent-token"
        token_file.write_text("offline-candidate-token", encoding="utf-8")
        settings = Settings(
            backend_url="http://candidate.invalid",
            backend_token_file=token_file,
            api_keys_file=tmp_path / "unused-api-keys.json",
            data_dir=data_dir,
            host="127.0.0.1",
            port=8780,
            public_host="",
            daily_video_limit=0,
            concurrent_job_limit=0,
            requests_per_minute=0,
        )

        with _candidate_backend_imports() as agente:
            fixture_catalog = {
                "categorias": [{
                    "id": "node_test",
                    "nombre": "Node Test",
                    "disenos": [{
                        "id": "test-design",
                        "nombre": "Test Design",
                        "descripcion": "Offline MCP transport fixture",
                        "formato": "16:9",
                        "requiere_personaje": False,
                        "adaptador": "test_adapter",
                    }],
                }],
                "duraciones": {"short": 2},
            }
            adapter = SimpleNamespace(
                create=_compatible_adapter_create,
                characters=lambda: [],
                durations=lambda: [2],
                plan_request=lambda _minutes: (2.0, False, []),
                styles=lambda: {
                    "styles": [{"id": "test-style", "name": "Test Style", "description": "Fixture style"}],
                    "default": "test-style",
                },
                voices=lambda: {
                    "voices": [{"id": "Orus", "name": "Fixture voice", "description": "Fixture voice"}],
                    "default": "Orus",
                },
            )
            candidate_records = tmp_path / "candidate-backend-records.json"
            created_options = []
            backend_requests = []
            backend_clients = []
            gateway_stores = []
            oauth_providers = []
            OAuthProvider = gateway_server.NexaOAuthProvider

            producer = _FakeProducer()

            async def fake_create(_producer, **options):
                created_options.append({k: v for k, v in options.items() if k not in {"creation_key", "request_digest"}})
                rows = json.loads(candidate_records.read_text(encoding="utf-8")) if candidate_records.exists() else []
                rows.append({"production_id": "candidate-production-0001", "options": created_options[-1]})
                candidate_records.write_text(json.dumps(rows), encoding="utf-8")
                record = {"production_id": "candidate-production-0001", "mcp_creation_key": options["creation_key"],
                          "mcp_request_digest": options["request_digest"], "mcp_creation_complete": False}
                producer.records.append(record)
                return record

            monkeypatch.setattr(agente.catalog, "load", lambda: fixture_catalog)
            monkeypatch.setattr(agente.design_adapters, "optional", lambda _design_id: adapter)
            monkeypatch.setattr(agente.flow, "create", fake_create)
            monkeypatch.setattr(agente.flow, "brief", lambda _record, _stage: {})
            monkeypatch.setattr(agente, "get_producer", lambda: producer)
            monkeypatch.setattr(agente, "TOKEN_FILE", token_file)
            monkeypatch.setitem(agente._token_cache, "mtime", None)
            monkeypatch.setitem(agente._token_cache, "value", "")

            app = FastAPI()

            @app.middleware("http")
            async def track_backend_requests(request, call_next):
                backend_requests.append((request.method, request.url.path))
                return await call_next(request)

            app.include_router(agente.router, prefix="/api/v1")

            async def test_credential(x_nexa_agente: str | None = Header(default=None, alias="X-Nexa-Agente")):
                if x_nexa_agente != "offline-candidate-token":
                    raise HTTPException(status_code=403)

            app.dependency_overrides[agente.require_agente] = test_credential

            class ASGIGatewayBackend(GatewayBackend):
                def __init__(self, configured_settings):
                    self._settings = configured_settings
                    self._client = AsyncClient(
                        base_url=f"{configured_settings.backend_url}/api/v1/agente",
                        transport=ASGITransport(app=app),
                    )
                    backend_clients.append(self._client)

            def capture_store(path):
                store = Store(path)
                gateway_stores.append(store)
                return store

            def capture_oauth_provider(*args, **kwargs):
                provider = OAuthProvider(*args, **kwargs)
                oauth_providers.append(provider)
                return provider

            monkeypatch.setattr(gateway_server, "Backend", ASGIGatewayBackend)
            monkeypatch.setattr(gateway_server, "Store", capture_store)
            monkeypatch.setattr(gateway_server, "NexaOAuthProvider", capture_oauth_provider)

            class SubjectAccessToken(AccessToken):
                subject: str | None = None

            full_access_token = SubjectAccessToken(
                token="test-only-mcp-token",
                client_id="offline-mcp-client",
                scopes=["video:create", "video:read"],
                subject="offline-integration-user",
            )

            monkeypatch.setattr(
                gateway_context,
                "get_access_token",
                lambda: full_access_token,
            )

            mcp_server = gateway_server.build(settings)
            try:
                async with create_connected_server_and_client_session(mcp_server) as client:
                    listed = await client.list_tools()
                    tools = {tool.name: tool for tool in listed.tools}
                    assert {"v2_list_categories", "v2_list_designs", "v2_create_video"} <= set(tools)
                    assert {"listar_categorias", "listar_disenos", "crear_video"} <= set(tools)
                    assert len(tools) >= 30
                    assert tools["v2_list_categories"].annotations.readOnlyHint is True
                    assert tools["v2_list_categories"].annotations.destructiveHint is False
                    assert tools["v2_list_categories"].annotations.openWorldHint is False
                    assert tools["v2_create_video"].annotations.readOnlyHint is False
                    assert tools["v2_create_video"].annotations.destructiveHint is False
                    assert tools["v2_create_video"].annotations.openWorldHint is False
                    assert "style_id" in tools["v2_create_video"].inputSchema["properties"]
                    assert "voice_id" in tools["v2_create_video"].inputSchema["properties"]
                    assert (await client.list_resources()).resources == []
                    assert (await client.list_prompts()).prompts == []

                    categories_result = await client.call_tool("v2_list_categories")
                    assert not categories_result.isError
                    categories = _mcp_result_payload(categories_result)
                    assert categories["categories"][0]["name"] == "Node Test"
                    assert categories["next_tool"] == "v2_list_designs"

                    designs_result = await client.call_tool("v2_list_designs", {
                        "category_id": categories["categories"][0]["category_id"],
                    })
                    assert not designs_result.isError
                    design = _mcp_result_payload(designs_result)["designs"][0]
                    assert design["name"] == "Test Design"
                    assert design["styles"][0]["id"] == "test-style"
                    assert design["voices"][0]["id"] == "Orus"

                    read_only_token = SubjectAccessToken(
                        token="test-only-read-token",
                        client_id="offline-mcp-client",
                        scopes=["video:read"],
                        subject="offline-integration-user",
                    )
                    monkeypatch.setattr(gateway_context, "get_access_token", lambda: read_only_token)
                    denied = await client.call_tool("v2_create_video", {
                        "category_id": categories["categories"][0]["category_id"],
                        "design_id": design["design_id"],
                        "topic": "A test topic without create scope",
                    })
                    assert denied.isError
                    denied_text = denied.content[0].text
                    denied_error = json.loads(denied_text[denied_text.index("{"):])
                    assert denied_error["code"] == "ERR_FORBIDDEN"
                    monkeypatch.setattr(gateway_context, "get_access_token", lambda: full_access_token)

                    # The candidate route rejects unknown options through its real
                    # 422 response; FastMCP delivers the gateway's masked v2 error.
                    invalid = await client.call_tool("v2_create_video", {
                        "category_id": categories["categories"][0]["category_id"],
                        "design_id": design["design_id"],
                        "topic": "A test topic rejected over MCP",
                        "style_id": "unknown-style",
                        "voice_id": "Orus",
                    })
                    assert invalid.isError
                    error_text = invalid.content[0].text
                    invalid_error = json.loads(error_text[error_text.index("{"):])
                    assert invalid_error["code"] == "ERR_INVALID_INPUT"
                    assert invalid_error["fields"][0]["field"] == "style_id"

                    created_result = await client.call_tool("v2_create_video", {
                        "category_id": categories["categories"][0]["category_id"],
                        "design_id": design["design_id"],
                        "topic": "A test topic created over MCP",
                        "style_id": "test-style",
                        "voice_id": "Orus",
                    })
                    assert not created_result.isError
                    created = _mcp_result_payload(created_result)
                    assert created["state"] == "needs_input"
                    assert created["stage"] == "research"
                    assert created["next_tool"] == "v2_submit_research"
                    assert created["job_id"].startswith("job_")
                    assert "candidate-production-0001" not in json.dumps(created)
                    assert "production_id" not in created and "video_id" not in created

                assert created_options == [{
                    "category": "node_test",
                    "design": "test-design",
                    "topic": "A test topic created over MCP",
                    "description": "",
                    "minutes": 2.0,
                    "short": False,
                    "character": None,
                    "style": "test-style",
                    "voice": "Orus",
                }]
                assert json.loads(candidate_records.read_text(encoding="utf-8"))[0]["options"] == created_options[0]
                assert all(method == "GET" and (path.endswith("/catalogo") or path.endswith("/capabilities")) or
                           method == "POST" and (path.endswith("/jobs") or path.endswith("/creation-status"))
                           for method, path in backend_requests)
                assert not any(path.endswith("/publicacion") or path.endswith("/resultado")
                               for _method, path in backend_requests)

                job_id = created["job_id"]
                assert gateway_stores[0].job(job_id, "offline-integration-user") == {
                    "production_id": "candidate-production-0001",
                    "last_state": "needs_input",
                }
            finally:
                for backend_client in backend_clients:
                    await backend_client.aclose()
                for store in gateway_stores:
                    store._db.close()
                for provider in oauth_providers:
                    provider._db.close()

            # Reopen the gateway database to prove the temporary job record is
            # persistent without retaining a live handle after this test.
            reopened = Store(data_dir / "mcp.db")
            try:
                assert reopened.job(created["job_id"], "offline-integration-user") == {
                    "production_id": "candidate-production-0001",
                    "last_state": "needs_input",
                }
            finally:
                reopened._db.close()

    assert _modules_with_prefixes("mcp", "nexa_render_mcp", "src") == before_imports
    assert sys.modules.get("structlog") is before_structlog


def test_fastmcp_memory_transport_to_candidate_asgi_and_temp_store(tmp_path, monkeypatch):
    asyncio.run(_exercise_fastmcp_memory_transport_to_candidate_asgi_and_temp_store(tmp_path, monkeypatch))


def test_subject_access_token_subclass_survives_auth_context_middleware():
    before_imports = _modules_with_prefixes("mcp")
    with _gateway_test_imports():
        from httpx import ASGITransport, AsyncClient
        from mcp.server.auth.middleware.auth_context import AuthContextMiddleware, get_access_token
        from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
        from mcp.server.auth.provider import AccessToken
        from starlette.applications import Starlette
        from starlette.middleware.authentication import AuthenticationMiddleware
        from starlette.responses import JSONResponse
        from starlette.routing import Route

        class SubjectAccessToken(AccessToken):
            subject: str | None = None

        issued = SubjectAccessToken(
            token="offline-subject-token",
            client_id="offline-client",
            scopes=["video:create", "video:read"],
            subject="offline-user",
        )

        class Verifier:
            async def verify_token(self, token: str):
                return issued if token == issued.token else None

        async def inspect_token(_request):
            token = get_access_token()
            return JSONResponse({
                "subject": token.subject if token else None,
                "scopes": token.scopes if token else [],
                "same_instance": token is issued,
            })

        starlette_app = Starlette(routes=[Route("/probe", inspect_token)])
        app = AuthenticationMiddleware(
            AuthContextMiddleware(starlette_app),
            backend=BearerAuthBackend(Verifier()),
        )

        async def request_through_auth_middleware():
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://mcp.test") as client:
                response = await client.get(
                    "/probe", headers={"Authorization": "Bearer offline-subject-token"},
                )
            assert response.status_code == 200
            assert response.json() == {
                "subject": "offline-user",
                "scopes": ["video:create", "video:read"],
                "same_instance": True,
            }
            assert get_access_token() is None

        asyncio.run(request_through_auth_middleware())

    assert _modules_with_prefixes("mcp") == before_imports
