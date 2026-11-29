#!/usr/bin/env bash
# Usage: ./scripts/mcp_cli.sh tools | call <tool> '<json>'
cd "$(dirname "$0")/.." && exec ~/.local/bin/uv run --quiet --with "mcp==1.30.0" python -I scripts/mcp_cli.py "$@"
