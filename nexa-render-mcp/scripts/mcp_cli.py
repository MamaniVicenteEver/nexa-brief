"""MCP command-line client for testing assistant workflows.

  mcp_cli.py tools                        list tools and their input schemas
  mcp_cli.py call <tool> '<json>'         call a tool with JSON arguments
  mcp_cli.py call <tool> -                read JSON arguments from standard input
  mcp_cli.py call <tool> '<json>' --save /tmp/scene.jpg

The access key is read from MCP_KEY_FILE (default: ~/.config/nexabrief-render-mcp/prueba.key).
"""
import asyncio
import base64
import json
import os
import pathlib
import sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = os.environ.get("MCP_URL", "http://127.0.0.1:8780/mcp")
KEY_FILE = pathlib.Path(os.environ.get("MCP_KEY_FILE", pathlib.Path.home() / ".config/nexabrief-render-mcp/prueba.key"))


async def main(argv: list[str]) -> None:
    failed = False
    save = None
    argv = list(argv)
    for option in ("--save", "--guardar"):
        if option in argv:
            i = argv.index(option)
            if i + 1 >= len(argv):
                raise SystemExit(f"{option} requires a file path")
            save = argv[i + 1]
            argv = argv[:i] + argv[i + 2:]
    if not argv or argv[0] not in {"tools", "call"} or (argv[0] == "call" and len(argv) < 2):
        raise SystemExit("Usage: mcp_cli.py tools | call <tool> [<json>|-] [--save <path>]")
    key = KEY_FILE.read_text(encoding="utf-8").strip()
    async with streamablehttp_client(URL, headers={"Authorization": f"Bearer {key}"}) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            if argv[0] == "tools":
                for tool in (await session.list_tools()).tools:
                    print(json.dumps({"name": tool.name, "description": tool.description, "inputSchema": tool.inputSchema}, ensure_ascii=False))
            elif argv[0] == "call":
                args = json.loads(sys.stdin.read() if len(argv) > 2 and argv[2] == '-' else (argv[2] if len(argv) > 2 else '{}'))
                result = await session.call_tool(argv[1], args)
                for content in result.content:
                    if content.type == "text":
                        print(content.text)
                    elif content.type == "image":
                        path = save or "/tmp/imagen.jpg"
                        pathlib.Path(path).write_bytes(base64.b64decode(content.data))
                        print(f"Image saved to {path}")
                failed = result.isError
    if failed:
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
