"""Host the seekable Cara a Cara player inside a HyperFrames composition."""
from __future__ import annotations

import json
import math
import re
from urllib.parse import urlencode


def composition_html(
    html: str,
    *,
    duration: float,
    width: int,
    height: int,
    audio: str | None,
    query: dict[str, str],
    source_offset: float = 0,
) -> str:
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("El reproductor no declara una duración válida")
    if not math.isfinite(source_offset) or source_offset < 0:
        raise ValueError("El desplazamiento del reproductor no es válido")
    if audio is not None and not re.fullmatch(r"_recording_audio\.[a-zA-Z0-9]+", audio):
        raise ValueError("La pista del reproductor no es válida")

    # The player reads the URL when its first script loads. Giving it a fixed
    # headless clock also keeps its interactive controls out of the capture.
    search = json.dumps("?" + urlencode({**query, "t": "0", "headless": "1"}))
    bridge = f"""
<script>
(() => {{
  history.replaceState(history.state, "", location.pathname + {search});
  const started = performance.now();
  const ready = new Promise((resolve, reject) => {{
    const check = () => {{
      if (window.__nexaProtoControl?.setTime) return resolve(window.__nexaProtoControl);
      if (performance.now() - started > 30000) return reject(new Error("nexa_player_not_ready"));
      setTimeout(check, 25);
    }};
    check();
  }});
  window.__hf ??= {{}};
  window.__hf.buildReady ??= {{}};
  window.__hf.buildReady.nexaPlayer = ready;
  window.addEventListener("hf-seek", event => {{
    event.detail.waitUntil(ready.then(player => player.setTime(event.detail.time + {source_offset}, true)));
  }});
}})();
</script>"""
    html, nhead = re.subn(r"<head\b[^>]*>", lambda m: m.group() + bridge, html, count=1, flags=re.I)
    if not nhead:
        html = re.sub(r"<html\b[^>]*>", lambda m: m.group() + "<head>" + bridge + "</head>", html, count=1, flags=re.I)
        if bridge not in html:
            html = "<!doctype html><html><head>" + bridge + "</head>" + html + "</html>"

    attributes = (
        f' data-composition-id="nexa-player" data-no-timeline data-start="0"'
        f' data-width="{width}" data-height="{height}" data-duration="{duration:.6f}" data-fps="30"'
    )
    mix = ""
    if audio:
        mix = (
            f'<audio id="nexa-hf-track" src="{audio}" data-start="0"'
            f' data-duration="{duration:.6f}" data-media-start="{source_offset:.6f}"'
            ' data-track-index="1" preload="auto"></audio>'
        )
    html, nbody = re.subn(r"(<body\b[^>]*?)>", lambda m: m[1] + attributes + ">" + mix, html, count=1, flags=re.I)
    if not nbody:
        html = re.sub(r"</head\s*>", "</head><body" + attributes + ">" + mix, html, count=1, flags=re.I)
        html = re.sub(r"</html\s*>", "</body></html>", html, count=1, flags=re.I)
    return html
