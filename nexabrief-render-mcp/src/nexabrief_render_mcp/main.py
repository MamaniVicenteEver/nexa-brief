"""Arranque: lee la configuracion y sirve el MCP por HTTP en streamable-http."""
from __future__ import annotations

import logging

from . import config
from .server import build


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build(config.load()).run(transport="streamable-http")


if __name__ == "__main__":
    main()
