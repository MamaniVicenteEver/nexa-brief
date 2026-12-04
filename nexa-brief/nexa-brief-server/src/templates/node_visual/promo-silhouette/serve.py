#!/usr/bin/env python3
"""Vista previa local de Silhouette Sequence: plantilla + biblioteca de siluetas + música, en un solo origen.

    python3 serve.py [--port 8799] [--bind 0.0.0.0] [--profile ~/.local/share/nexa-brief/profiles/profesional]

Rutas:
    /                     esta carpeta (index.html, preview.html, qa.html, data/, components/, engine/)
    /biblioteca/siluetas/ <perfil>/resources/siluetas/   (catalogo.json + png/)
    /musica/              <perfil>/resources/music/      (solo lectura)

Los medios viven en el perfil, nunca en src/. Este archivo es solo código.
"""
import argparse
import os
import posixpath
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    mounts: dict = {}
    soundtrack: Path

    def translate_path(self, path):
        path = posixpath.normpath(unquote(urlsplit(path).path))
        parts = [p for p in path.split("/") if p and p not in (".", "..")]
        clean = "/" + "/".join(parts)
        if clean == "/api/v1/library/music/c51a11eb/file":
            return str(self.soundtrack)
        for prefix, root in self.mounts.items():
            if clean == prefix.rstrip("/") or clean.startswith(prefix):
                return str(Path(root, *clean[len(prefix):].split("/")))
        return str(Path(HERE, *parts))

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def send_head(self):
        """Respuestas parciales (Range): sin esto el navegador no puede saltar dentro del audio."""
        rng = self.headers.get("Range", "")
        path = self.translate_path(self.path)
        if not rng.startswith("bytes=") or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        a, _, b = rng[6:].split(",")[0].partition("-")
        try:
            start = int(a) if a else max(0, size - int(b))
            end = min(int(b), size - 1) if a and b else size - 1
        except ValueError:
            return super().send_head()
        if start >= size or start > end:
            self.send_error(416)
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        n = getattr(self, "_remaining", None)
        if n is None:
            return super().copyfile(source, outputfile)
        self._remaining = None
        while n > 0:
            chunk = source.read(min(64 * 1024, n))
            if not chunk:
                break
            outputfile.write(chunk)
            n -= len(chunk)

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--profile", default=os.environ.get("NEXA_PROFILE_DIR",
                    str(Path.home() / ".local/share/nexa-brief/profiles/profesional")))
    a = ap.parse_args()
    prof = Path(a.profile).expanduser()
    Handler.soundtrack = prof / "resources/music/be5cb7c4/undaunted-114s.mp3"
    Handler.mounts = {"/biblioteca/siluetas/": prof / "resources/siluetas", "/musica/": prof / "resources/music"}
    srv = ThreadingHTTPServer((a.bind, a.port), partial(Handler, directory=str(HERE)))
    print(f"http://{a.bind}:{a.port}/preview.html  (perfil: {prof})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
