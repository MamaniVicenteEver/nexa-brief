"""Load settings and serve the MCP over streamable HTTP."""
from __future__ import annotations

import logging

from . import config
from .server import build


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build(config.load_settings()).run(transport="streamable-http")


if __name__ == "__main__":
    main()
