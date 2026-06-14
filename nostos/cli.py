"""`nostos` command-line entrypoint — runs the server with uvicorn."""

from __future__ import annotations

import uvicorn

from nostos.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "nostos.app:app",
        host=settings.app_bind,
        port=settings.app_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
