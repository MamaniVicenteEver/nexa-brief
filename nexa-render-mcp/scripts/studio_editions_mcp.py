"""Private stdio MCP for one Studio video selected by a host operator."""

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Literal

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP


EditionLocale = Literal["en-US", "pt-BR", "zh-CN"]

# Run inside the already configured API container. The API authenticates the
# request normally. Its internal credential never crosses the stdio transport.
_API_REQUEST = """
import json, sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from src.config.settings import settings

request = json.load(sys.stdin)
headers = {"Content-Type": "application/json", "X-Nexa-Internal": settings.nexa_internal_token or ""}
body = request.get("body")
data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
try:
    response = urlopen(Request("http://127.0.0.1:8000" + request["path"], data=data,
                              method=request["method"], headers=headers), timeout=120)
except HTTPError as exc:
    print(json.dumps({"status": exc.code, "body": json.load(exc)}))
else:
    with response:
        print(json.dumps({"status": response.status, "body": json.load(response)}, ensure_ascii=False))
"""


def create_server(video_id: str):
    server = FastMCP("Nexa Studio editions (local operator)")
    base = f"/api/v1/explainer/videos/{video_id}/localizations"
    read = {"readOnlyHint": True, "openWorldHint": False, "destructiveHint": False}

    async def request(method, suffix="", body=None):
        proc = await asyncio.create_subprocess_exec(
            "docker", "exec", "-i", "nexa-brief-api-1", "/app/.venv/bin/python", "-c", _API_REQUEST,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        payload = json.dumps({"method": method, "path": base + suffix, "body": body}).encode()
        stdout, _ = await proc.communicate(payload)
        if proc.returncode:
            raise RuntimeError("No se pudo consultar la API de Studio en el contenedor local")
        result = json.loads(stdout)
        if result["status"] >= 400:
            raise RuntimeError(f"Studio HTTP {result['status']}: {result['body'].get('detail')}")
        return result["body"]

    @server.tool(annotations=read)
    async def v2_get_language_context(locale: EditionLocale) -> dict:
        """Read the selected Studio video's frozen source and the editorial delivery schema."""
        return await request("GET", f"/{locale}/editorial-context")

    @server.tool(annotations={**read, "readOnlyHint": False})
    async def v2_submit_language_edition(locale: EditionLocale, source_revision: str, source_hash: str, output: dict) -> dict:
        """Validate and queue the new language edition in the shared Studio producer."""
        return await request("POST", f"/{locale}/editorial-delivery", {
            "source_revision": source_revision, "source_hash": source_hash, "output": output,
        })

    @server.tool(annotations=read)
    async def v2_get_language_edition(locale: EditionLocale) -> dict:
        """Inspect the state of the selected video's language edition."""
        result = await request("GET")
        for edition in result["locales"]:
            if edition["locale"] == locale:
                return edition
        raise ValueError("La edición solicitada no está disponible para este video")

    return server


async def call(video_id, tool, arguments):
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).resolve()), video_id, "serve"])
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            result = await session.call_tool(tool, arguments)
            if result.isError:
                raise SystemExit("\n".join(part.text for part in result.content if part.type == "text"))
            value = result.structuredContent
            if value is None:
                value = json.loads(result.content[0].text)
            print(json.dumps(value, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video_id")
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("serve")
    client = modes.add_parser("call")
    client.add_argument("tool", choices=("v2_get_language_context", "v2_submit_language_edition", "v2_get_language_edition"))
    client.add_argument("arguments", help="JSON arguments or - to read stdin")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", args.video_id):
        parser.error("video_id inválido")
    if args.mode == "serve":
        create_server(args.video_id).run(transport="stdio")
    else:
        arguments = json.load(sys.stdin) if args.arguments == "-" else json.loads(args.arguments)
        asyncio.run(call(args.video_id, args.tool, arguments))


if __name__ == "__main__":
    main()
