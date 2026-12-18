"""Single-process entry point. Production mode requires HTTP authentication."""

import os
import sys

import uvicorn

if __name__ == "__main__":
    if "--production" in sys.argv:
        os.environ["APP_ENV"] = "production"
    production = os.getenv("APP_ENV") == "production"
    host = os.getenv("BIND_HOST", "0.0.0.0") if production else "127.0.0.1"
    uvicorn.run(
        "app.main:app",
        host=host,
        port=int(os.getenv("PORT", "8103")),
        access_log=False,
        server_header=False,
        timeout_graceful_shutdown=15,
    )
