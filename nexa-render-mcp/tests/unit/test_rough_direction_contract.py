import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from mcp.server.fastmcp import FastMCP

from nexa_render_mcp.store.jobs import Store
from nexa_render_mcp.tools import production, v2


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["entregar_direccion", "v2_submit_direction"])
async def test_direction_to_research_uses_current_job_and_preserves_editorial_plan(tmp_path, name):
    store = Store(tmp_path / "mcp.db")
    job_id = store.new_job("owner", "internal-123")
    backend = SimpleNamespace(json=AsyncMock(return_value={
        "estado": "needs_input", "etapa": "investigacion", "siguiente": "entregar_investigacion",
    }))
    server = FastMCP("test")
    ctx = SimpleNamespace(user=lambda scope: "owner", store=store, backend=backend)
    v2.register(server, ctx)
    production.register(server, ctx)
    direction = {
        "angles": [
            {"angle": "Cómo detectar duplicados", "audience": "Dueños de tiendas",
             "curiosity": 4, "usefulness": 5, "demonstration": 5},
            {"angle": "Historia de las tiendas", "audience": "Público general",
             "curiosity": 3, "usefulness": 2, "demonstration": 3},
        ],
        "chosen": 1, "why": "Podemos repetir la prueba", "promise": "¿Se repite el cobro?",
        "example": "Dos clics sobre el mismo botón", "investigate": ["¿Qué muestra el registro?"],
        "omit": ["Historia de los pagos"], "cover": "Dos recibos de un mismo pedido",
    }
    raw = await server.call_tool(name, {"job_id": job_id, "direction": direction})
    result = raw if isinstance(raw, dict) else json.loads(raw[0].text)
    backend.json.assert_awaited_once_with("POST", "/jobs/internal-123/direccion", direction)
    assert result["job_id"] == job_id
    if name.startswith("v2_"):
        assert result["next_tool"] == "v2_submit_research"
        assert result["stage"] == "research"
    else:
        assert result["siguiente"] == "entregar_investigacion"
        assert result["etapa"] == "investigacion"
