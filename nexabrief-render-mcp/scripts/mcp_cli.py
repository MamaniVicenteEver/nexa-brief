"""Cliente de linea de comandos del MCP, para pruebas: hace lo mismo que un asistente.

  mcp_cli.py tools                          lista herramientas con descripcion y esquema
  mcp_cli.py call <herramienta> '<json>'    llama a una herramienta (json = argumentos)
  mcp_cli.py call <herramienta> -           igual, con el json por entrada estandar (para entregas largas)
  mcp_cli.py call ver_avance '{"job_id":"..","escena":1}' --guardar /tmp/escena.jpg

La clave se lee de MCP_KEY_FILE (por defecto ~/.config/nexabrief-render-mcp/prueba.key).
"""
import asyncio, base64, json, os, pathlib, sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = os.environ.get("MCP_URL", "http://127.0.0.1:8780/mcp")
KEY = pathlib.Path(os.environ.get("MCP_KEY_FILE", pathlib.Path.home() / ".config/nexabrief-render-mcp/prueba.key")).read_text().strip()


async def main(argv):
    failed = False
    save = None
    if "--guardar" in argv:
        i = argv.index("--guardar"); save = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    async with streamablehttp_client(URL, headers={"Authorization": f"Bearer {KEY}"}) as (rd, wr, _):
        async with ClientSession(rd, wr) as s:
            await s.initialize()
            if argv[0] == "tools":
                for t in (await s.list_tools()).tools:
                    print(json.dumps({"name": t.name, "description": t.description, "inputSchema": t.inputSchema}, ensure_ascii=False))
            elif argv[0] == "call":
                args = json.loads(sys.stdin.read() if len(argv) > 2 and argv[2] == '-' else (argv[2] if len(argv) > 2 else '{}'))
                r = await s.call_tool(argv[1], args)
                for c in r.content:
                    if c.type == "text":
                        print(c.text)
                    elif c.type == "image":
                        path = save or "/tmp/imagen.jpg"
                        pathlib.Path(path).write_bytes(base64.b64decode(c.data)); print(f"imagen guardada en {path}")
                failed = r.isError
    if failed:
        sys.exit(1)

asyncio.run(main(sys.argv[1:]))
