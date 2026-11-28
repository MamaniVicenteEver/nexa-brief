"""Pruebas de store/jobs.py: alias opacos y estado de jobs sobre un sqlite temporal."""
import re
from types import SimpleNamespace

import pytest

from nexabrief_render_mcp.security.validators import alias_ok
from nexabrief_render_mcp.store import jobs
from nexabrief_render_mcp.store.jobs import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "estado" / "mcp.sqlite")


@pytest.fixture
def reloj(monkeypatch):
    """Reemplaza time.time dentro de store/jobs.py para fijar created_at."""
    estado = {"t": 100.0}
    monkeypatch.setattr(jobs, "time", SimpleNamespace(time=lambda: estado["t"]))
    return estado


# alias opacos ---------------------------------------------------------------

def test_mismo_real_devuelve_mismo_alias(store):
    primero = store.alias_for("diseno", "plantilla-real-1", "tpl")
    segundo = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert primero == segundo


def test_reales_distintos_tienen_alias_distintos(store):
    a = store.alias_for("diseno", "plantilla-real-1", "tpl")
    b = store.alias_for("diseno", "plantilla-real-2", "tpl")
    assert a != b


def test_alias_tiene_prefijo_y_seis_hex(store):
    alias = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert re.fullmatch(r"tpl_[0-9a-f]{6}", alias)


@pytest.mark.parametrize(("kind", "prefijo"), [("categoria", "cat"), ("diseno", "tpl"), ("personaje", "per")])
def test_alias_cumple_el_formato_que_valida_security(store, kind, prefijo):
    alias = store.alias_for(kind, f"real-de-{kind}", prefijo)
    assert alias_ok(kind, alias)


def test_real_for_devuelve_el_real(store):
    alias = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert store.real_for("diseno", alias) == "plantilla-real-1"


def test_real_for_alias_desconocido_devuelve_none(store):
    assert store.real_for("diseno", "tpl_000000") is None


def test_real_for_respeta_el_tipo(store):
    alias = store.alias_for("diseno", "plantilla-real-1", "tpl")
    assert store.real_for("categoria", alias) is None


# jobs -----------------------------------------------------------------------

def test_new_job_tiene_formato_job_mas_diez_hex(store):
    job_id = store.new_job("ana", "prod-1")
    assert re.fullmatch(r"job_[0-9a-f]{10}", job_id)
    assert alias_ok("job", job_id)


def test_job_devuelve_production_id_al_dueno(store):
    job_id = store.new_job("ana", "prod-1")
    datos = store.job(job_id, "ana")
    assert datos["production_id"] == "prod-1"
    assert datos["last_state"] == "queued"


def test_job_de_otro_owner_devuelve_none(store):
    job_id = store.new_job("ana", "prod-1")
    assert store.job(job_id, "bob") is None


def test_job_inexistente_devuelve_none(store):
    assert store.job("job_0123456789", "ana") is None


def test_set_state_actualiza_el_estado(store):
    job_id = store.new_job("ana", "prod-1")
    store.set_state(job_id, "processing")
    assert store.job(job_id, "ana")["last_state"] == "processing"


def test_created_since_cuenta_solo_al_owner_desde_la_fecha(store, reloj):
    reloj["t"] = 100.0
    store.new_job("ana", "prod-1")
    reloj["t"] = 200.0
    store.new_job("ana", "prod-2")
    reloj["t"] = 300.0
    store.new_job("bob", "prod-3")

    assert store.created_since("ana", 0) == 2
    assert store.created_since("ana", 150) == 1
    assert store.created_since("ana", 200) == 1  # el limite es inclusivo
    assert store.created_since("ana", 201) == 0
    assert store.created_since("bob", 0) == 1


def test_active_jobs_incluye_estados_no_terminales(store):
    en_cola = store.new_job("ana", "prod-cola")
    en_proceso = store.new_job("ana", "prod-proceso")
    store.set_state(en_proceso, "processing")

    assert set(store.active_jobs("ana")) == {(en_cola, "prod-cola"), (en_proceso, "prod-proceso")}


@pytest.mark.parametrize("estado_final", ["completed", "failed", "needs_review"])
def test_active_jobs_excluye_estados_terminales(store, estado_final):
    activo = store.new_job("ana", "prod-activo")
    terminado = store.new_job("ana", "prod-final")
    store.set_state(terminado, estado_final)

    assert store.active_jobs("ana") == [(activo, "prod-activo")]


def test_active_jobs_solo_muestra_los_del_owner(store):
    store.new_job("ana", "prod-ana")
    bob = store.new_job("bob", "prod-bob")

    assert store.active_jobs("bob") == [(bob, "prod-bob")]
