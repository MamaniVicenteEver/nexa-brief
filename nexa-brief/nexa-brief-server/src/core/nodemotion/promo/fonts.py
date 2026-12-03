"""Use the existing Montserrat font files for Trendy's default project font."""

from base64 import b64encode
from functools import cache
from pathlib import Path

_TEMPLATES = Path(__file__).resolve().parents[3] / "templates"
_STYLESHEET = (
    b'<link href="https://fonts.googleapis.com/css2?family=Montserrat:ital,wght@1,800;1,900&display=swap" rel="stylesheet">'
)
_PRECONNECT = b'<link rel="preconnect" href="https://fonts.googleapis.com">'
_FONTS = {
    800: _TEMPLATES / "nodeatlas/_atlas/assets/fonts/montserrat-italic-800.ttf",
    900: _TEMPLATES / "nodemotion/assets/fonts/montserrat-italic-900.ttf",
}


@cache
def _local_stylesheet() -> bytes:
    rules = []
    for weight, path in _FONTS.items():
        font = b64encode(path.read_bytes()).decode("ascii")
        rules.append(
            f'@font-face{{font-family:"Montserrat";font-style:italic;font-weight:{weight};'
            f'font-display:swap;src:url("data:font/ttf;base64,{font}") format("truetype");}}'
        )
    return ("<style>" + "".join(rules) + "</style>").encode("ascii")


def embed_trendy_default_fonts(html: bytes) -> bytes:
    if _STYLESHEET not in html:
        return html
    return html.replace(_PRECONNECT, b"", 1).replace(_STYLESHEET, _local_stylesheet(), 1)
