# FIXES: main.py (line 102)
#   The backend catchall always proxies to 127.0.0.1:8080 (the dev Vite
#   server), even in packaged Electron builds where the frontend is served
#   from an embedded bundle instead. Direct backend-root requests in packaged
#   mode fail or show a "connecting to Vite" placeholder page.
#
# WIRE-IN:
#   Set APP_MODE=packaged (or development) via environment variable/config at
#   build time. Replace the hardcoded proxy target in your catchall route with
#   get_frontend_target(), and route accordingly: proxy in dev, serve static
#   files directly in packaged mode.

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from starlette.responses import FileResponse, RedirectResponse


def get_app_mode() -> str:
    return os.environ.get("APP_MODE", "development")


def register_catchall(app: FastAPI, packaged_frontend_dir: str = "frontend/dist") -> None:
    mode = get_app_mode()

    if mode == "packaged":
        static_dir = Path(packaged_frontend_dir)

        @app.get("/{full_path:path}")
        async def serve_packaged_frontend(full_path: str):
            # THE FIX: serve the embedded bundle directly instead of proxying
            # to a dev server that doesn't exist in packaged builds.
            candidate = static_dir / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            # SPA fallback — serve index.html for client-side routed paths.
            return FileResponse(static_dir / "index.html")

    else:

        @app.get("/{full_path:path}")
        async def proxy_to_dev_server(request: Request, full_path: str):
            # Existing dev-mode behavior preserved, just now explicitly gated
            # on APP_MODE rather than being the unconditional default.
            return RedirectResponse(url=f"http://127.0.0.1:8080/{full_path}")
