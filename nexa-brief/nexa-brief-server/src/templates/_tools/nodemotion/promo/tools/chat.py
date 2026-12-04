#!/usr/bin/env python3
"""Cliente del chat de promos; toda la producción pasa por la API local."""
from __future__ import annotations
import argparse
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

BASE = 'http://localhost:8000/api/v1/promos'


def call(method, path, payload=None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
    request = Request(BASE + path, data=data, method=method, headers={'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read())
    except HTTPError as exc:
        raise RuntimeError(f'API respondió HTTP {exc.code}: {exc.read(2048).decode("utf-8", errors="replace")}') from exc
    except URLError as exc:
        raise RuntimeError(f'API local no disponible: {exc.reason}') from exc


def agent_call(method: str, path: str, api_port: int, *, body: bytes | None = None,
               request_key: str | None = None) -> dict:
    if not 1 <= api_port <= 65535:
        raise ValueError("Puerto local inválido")
    token_path = Path(os.environ.get(
        "NEXA_AGENTE_TOKEN_FILE", str(Path.home() / ".config/nexabrief-render-mcp/agente.token")
    ))
    try:
        token = token_path.read_text(encoding="utf-8").strip()
    except OSError:
        raise RuntimeError("La credencial local de admisión no está disponible") from None
    if not token:
        raise RuntimeError("La credencial local de admisión no está disponible")
    headers = {"Content-Type": "application/json", "X-Nexa-Agente": token}
    if request_key:
        headers["Idempotency-Key"] = request_key
    client = HTTPConnection("127.0.0.1", api_port, timeout=30)
    try:
        client.request(method, "/api/v1/agente" + path, body, headers=headers)
        response = client.getresponse()
        result = json.loads(response.read())
        if response.status not in (200, 202):
            detail = result.get("detail") if isinstance(result, dict) else None
            code = detail.get("codigo") if isinstance(detail, dict) else None
            raise RuntimeError(f"API de Promos: HTTP {response.status} ({code or 'solicitud inválida'})")
        return result
    except OSError:
        raise RuntimeError("La API local no respondió. Repite la misma solicitud para recuperar su estado.") from None
    finally:
        client.close()


def submit(template: str, topic: str, details: str, plan_path: Path, api_port: int) -> dict:
    """Admit a Skill-authored plan through the same native boundary as MCP."""
    with plan_path.open("rb") as plan_file:
        raw = plan_file.read(80_001)
    if len(raw) > 80_000:
        raise ValueError("El plan supera el límite de 80 KB")
    plan = json.loads(raw)
    if not isinstance(plan, dict):
        raise ValueError("El plan debe ser un objeto")
    body = json.dumps(
        {"categoria": "node_motion", "diseno": template, "tema": topic,
         "detalles": details, "promo_plan": plan},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode()
    key = hashlib.sha256(b"promo-skill:" + body).hexdigest()[:48]
    result = agent_call("POST", "/jobs", api_port, body=body, request_key=key)
    return {**result, "session_id": result["job_id"].removeprefix("motion-p-")}



def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    listing = sub.add_parser('catalog', help='Lista categorías y diseños de video habilitados')
    listing.add_argument('--api-port', type=int, default=8000)
    create = sub.add_parser('create')
    create.add_argument('--template', required=True)
    create.add_argument('--message', required=True)
    create.add_argument('--provider', choices=('auto', 'codex', 'claude'), default='auto')
    authored = sub.add_parser('submit', help='Entrega un plan editorial preparado por Skill')
    authored.add_argument('--template', required=True)
    authored.add_argument('--topic', required=True)
    authored.add_argument('--details', default='')
    authored.add_argument('--plan', required=True, type=Path)
    authored.add_argument('--api-port', type=int, default=8000)
    stage = sub.add_parser('context', help='Consulta la etapa del mismo productor que usa MCP')
    stage.add_argument('--template', required=True)
    stage.add_argument('--stage', required=True, choices=('brief', 'research', 'script', 'media', 'publication'))
    stage.add_argument('--query', default='')
    stage.add_argument('--api-port', type=int, default=8000)
    for name in ('status', 'message', 'approve', 'usage', 'retry'):
        command = sub.add_parser(name)
        command.add_argument('--id', required=True)
        if name == 'message': command.add_argument('--message', required=True)
        if name == 'approve': command.add_argument('--revision', required=True, type=int)
    args = parser.parse_args(argv)
    try:
        if args.command == 'catalog':
            video = agent_call("GET", "/catalogo", args.api_port)
            categories = list(video["categorias"])
            if motion := video.get("motion_category"):
                categories.append(motion)
            result = {
                "categorias": [
                    {
                        "id": category["id"],
                        "nombre": category["nombre"],
                        "disenos": [
                            {
                                "id": design["id"],
                                "nombre": design["nombre"],
                                **({"grupo": design["motion"]["group"]} if "motion" in design else {}),
                            }
                            for design in category["disenos"]
                        ],
                    }
                    for category in categories
                ],
            }
        elif args.command == 'create':
            provider = call('GET', '/agents')['default_provider'] if args.provider == 'auto' else args.provider
            result = call('POST', '/sessions', {'template_id': args.template, 'message': args.message, 'provider': provider})
        elif args.command == 'submit':
            result = submit(args.template, args.topic, args.details, args.plan, args.api_port)
        elif args.command == 'context':
            path = f"/motion/context/{quote(args.template, safe='')}/{args.stage}"
            result = agent_call("GET", path + "?" + urlencode({"query": args.query}), args.api_port)
        else:
            path = '/sessions/' + quote(args.id, safe='')
            if args.command == 'message':
                result = call('POST', path + '/messages', {'message': args.message})
            elif args.command == 'retry':
                result = call('POST', path + '/retry', {})
            elif args.command == 'approve':
                result = call('POST', path + '/approve', {'revision': args.revision})
            else:
                result = call('GET', path)
                if args.command == 'usage': result = result['usage']
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (RuntimeError, KeyError, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
