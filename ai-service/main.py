# -*- coding: utf-8 -*-
"""AgentScope sidecar entrypoint for RuoYi-FastAPI."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))

import uvicorn  # noqa: E402

from ai_service.app import build_app  # noqa: E402
from ai_service.config import get_settings  # noqa: E402


def main() -> None:
    """Start the sidecar on the configured loopback address."""
    settings = get_settings()
    uvicorn.run(
        build_app(settings),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        access_log=False,
        workers=1,
    )


if __name__ == '__main__':
    main()
