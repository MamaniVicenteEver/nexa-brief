"""Servidor local de recursos usado durante el render de imágenes."""

import functools
import http.server
import os
from pathlib import Path
import sys
import threading


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from http_media import MediaRequestHandler, ProfileContentMixin  # noqa: E402


CHROMIUM = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") or None


class ContentHandler(ProfileContentMixin, MediaRequestHandler):
    pass


def serve(root: Path) -> http.server.ThreadingHTTPServer:
    handler = functools.partial(ContentHandler, directory=str(root))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
