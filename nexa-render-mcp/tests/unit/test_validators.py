"""Tests for alias formats and free text without dangerous characters."""
import pytest

from nexa_render_mcp.security.validators import alias_ok, text_ok


@pytest.mark.parametrize(
    ("kind", "valid_alias"),
    [
        ("categoria", "cat_0a1b2c"),
        ("diseno", "tpl_ffffff"),
        ("personaje", "per_000000"),
        ("job", "job_0123456789"),
    ],
)
def test_alias_with_valid_shape_is_accepted(kind, valid_alias):
    assert alias_ok(kind, valid_alias)


@pytest.mark.parametrize(
    ("kind", "invalid_alias"),
    [
        ("categoria", "cat_0a1b2"),  # 5 hex digits
        ("categoria", "cat_0a1b2c3"),  # 7 hex digits
        ("categoria", "cat_0a1b2g"),  # Character outside the hex range.
        ("categoria", "cat_0A1B2C"),  # Uppercase letters.
        ("categoria", "tpl_0a1b2c"),  # Prefix for another kind.
        ("categoria", " cat_0a1b2c"),  # Leading space.
        ("categoria", ""),
        ("diseno", "tpl_12345"),
        ("diseno", "cat_123456"),
        ("personaje", "per_12345z"),
        ("personaje", "per-123456"),
        ("job", "job_0123456789a"),  # 11 hex digits
        ("job", "job_012345678"),  # 9 hex digits
        ("job", "job_0123456xyz"),
    ],
)
def test_alias_with_invalid_shape_is_rejected(kind, invalid_alias):
    assert not alias_ok(kind, invalid_alias)


def test_alias_with_trailing_newline_is_rejected():
    assert not alias_ok("categoria", "cat_0a1b2c\n")


@pytest.mark.parametrize(
    "text",
    [
        "a < b",
        "<script>alert(1)</script>",
        "solo >",
        "con <b>negrita</b>",
    ],
)
def test_text_ok_rejects_angle_brackets(text):
    assert not text_ok(text)


@pytest.mark.parametrize(
    "text",
    [
        "texto\x00oculto",
        "campana\x07",
        "escape\x1b[31m",
        "borrado\x7f",
    ],
)
def test_text_ok_rejects_control_characters(text):
    assert not text_ok(text)


def test_text_ok_accepts_normal_text_with_accents():
    assert text_ok("Canción de niños: ¡qué buen día, Ñandú! 100% más & menos.")
