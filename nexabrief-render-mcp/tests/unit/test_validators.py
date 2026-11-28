"""Pruebas de security/validators.py: formas fijas de alias y texto libre sin caracteres peligrosos."""
import pytest

from nexabrief_render_mcp.security.validators import alias_ok, text_ok


@pytest.mark.parametrize(
    ("kind", "valido"),
    [
        ("categoria", "cat_0a1b2c"),
        ("diseno", "tpl_ffffff"),
        ("personaje", "per_000000"),
        ("job", "job_0123456789"),
    ],
)
def test_alias_con_forma_correcta_es_valido(kind, valido):
    assert alias_ok(kind, valido)


@pytest.mark.parametrize(
    ("kind", "invalido"),
    [
        ("categoria", "cat_0a1b2"),  # 5 hex
        ("categoria", "cat_0a1b2c3"),  # 7 hex
        ("categoria", "cat_0a1b2g"),  # caracter fuera de hex
        ("categoria", "cat_0A1B2C"),  # mayusculas
        ("categoria", "tpl_0a1b2c"),  # prefijo de otro tipo
        ("categoria", " cat_0a1b2c"),  # espacio al inicio
        ("categoria", ""),
        ("diseno", "tpl_12345"),
        ("diseno", "cat_123456"),
        ("personaje", "per_12345z"),
        ("personaje", "per-123456"),
        ("job", "job_0123456789a"),  # 11 hex
        ("job", "job_012345678"),  # 9 hex
        ("job", "job_0123456xyz"),
    ],
)
def test_alias_con_forma_incorrecta_es_invalido(kind, invalido):
    assert not alias_ok(kind, invalido)


def test_alias_con_salto_de_linea_final_es_invalido():
    assert not alias_ok("categoria", "cat_0a1b2c\n")


@pytest.mark.parametrize(
    "texto",
    [
        "a < b",
        "<script>alert(1)</script>",
        "solo >",
        "con <b>negrita</b>",
    ],
)
def test_text_ok_rechaza_menor_y_mayor_que(texto):
    assert not text_ok(texto)


@pytest.mark.parametrize(
    "texto",
    [
        "texto\x00oculto",
        "campana\x07",
        "escape\x1b[31m",
        "borrado\x7f",
    ],
)
def test_text_ok_rechaza_caracteres_de_control(texto):
    assert not text_ok(texto)


def test_text_ok_acepta_texto_normal_con_acentos():
    assert text_ok("Canción de niños: ¡qué buen día, Ñandú! 100% más & menos.")
