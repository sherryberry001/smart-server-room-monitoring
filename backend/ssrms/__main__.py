"""Startar servern: python -m ssrms (körs från katalogen backend/)."""

from __future__ import annotations

import logging
from pathlib import Path

import uvicorn

from .api import create_app
from .config import Settings, load_env_file


def main() -> None:
    load_env_file(Path(".env"))
    settings = Settings.from_env()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    uvicorn.run(
        create_app(settings),
        host=settings.http_host,
        port=settings.http_port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
