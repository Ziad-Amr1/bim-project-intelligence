"""Entry point for PyInstaller-packaged REKA API executable."""

import os
import sys

import uvicorn


def main() -> None:
    port = int(os.environ.get("REKA_API_PORT", "8000"))
    host = os.environ.get("REKA_HOST", "127.0.0.1")
    # app.main:app reads AppSettings from environment at import time.
    from app.main import app

    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
