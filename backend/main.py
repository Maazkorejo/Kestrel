"""
Kestrel AI - Backend Server Entrypoint.
FastAPI orchestration layer mounting internal and external API modules,
health checks, and desktop reverse proxying. Hunt flaws. Ship armor.
"""
import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, Response
import httpx

_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
if _ENV_PATH.exists():
    load_dotenv(dotenv_path=_ENV_PATH)
_CONFIG_ENV = Path(os.getenv("APPDATA") or os.getenv("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "Kestrel" / "settings.env"
if _CONFIG_ENV.exists():
    load_dotenv(dotenv_path=_CONFIG_ENV, override=True)

from .models import HealthResponse
from .api import internal_router, external_router
from .services.auth_service import is_valid_local_session, get_local_session_role

app = FastAPI(
    title="Kestrel AI Engine",
    description="Deterministic DevSecOps IDE backend powered by NVIDIA Nemotron and Tavily Search. Hunt flaws. Ship armor.",
    version="1.0.0"
)

# Enable CORS for local development and desktop clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8080", "http://localhost:8080", "http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def limit_request_body(request: Request, call_next):
    """Reject oversized API bodies before downstream JSON parsing and analysis."""
    if request.url.path.startswith("/api/"):
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > 600 * 1024:
                    return Response("Request body too large", status_code=413)
            except ValueError:
                return Response("Invalid Content-Length", status_code=400)
        original_receive = request._receive
        received = 0

        async def limited_receive():
            nonlocal received
            message = await original_receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > 600 * 1024:
                    raise RequestBodyTooLarge()
            return message

        request._receive = limited_receive
        try:
            return await call_next(request)
        except RequestBodyTooLarge:
            return Response("Request body too large", status_code=413)
    return await call_next(request)


class RequestBodyTooLarge(Exception):
    pass


@app.middleware("http")
async def require_local_session_for_sensitive_routes(request: Request, call_next):
    """Require a local session for routes that expose or mutate host resources."""
    path = request.url.path
    sensitive = (
        path.startswith("/api/")
        and path not in ("/api/health", "/api/auth/guest", "/api/auth/register", "/api/auth/login-credentials",
                         "/api/auth/login", "/api/auth/github/start", "/api/auth/github/callback",
                         "/api/auth/google/start", "/api/auth/google/callback", "/api/auth/providers",
                         "/api/auth/oauth-config", "/api/scan/static",
                         "/api/extensions/search", "/api/extensions/installed"))
    if sensitive:
        auth = request.headers.get("authorization", "")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        if not is_valid_local_session(token):
            return Response('{"detail":"Valid local session required"}', status_code=401, media_type="application/json")
        role = get_local_session_role(token)
        guest_blocked = (path.startswith(("/api/git/", "/api/sandbox/", "/api/simulator/"))
                         or path in {"/api/settings/save", "/api/auth/oauth-config/save", "/api/cicd/generate",
                                     "/api/extensions/install", "/api/extensions/uninstall", "/api/workspace/clear-cache"})
        if role == "GUEST" and guest_blocked:
            return Response('{"detail":"Sign in to use this feature"}', status_code=403, media_type="application/json")
    return await call_next(request)

# Health status and configuration check
@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Health status and configuration check."""
    nebius_key = os.getenv("NEBIUS_API_KEY", "").strip()
    tavily_key = os.getenv("TAVILY_API_KEY", "").strip()
    model = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning:free")

    return HealthResponse(
        status="ok",
        service="Kestrel AI Backend",
        model=model,
        tavily_configured=bool(tavily_key and tavily_key != "your_tavily_api_key_here"),
        openrouter_configured=bool(nebius_key and nebius_key != "your_nebius_api_key_here"),
    )

# Mount internal and external modular API routers
app.include_router(internal_router, prefix="/api")
app.include_router(external_router, prefix="/api")


# Reverse proxy to local Vite development server
FRONTEND_DEV_URL = "http://127.0.0.1:8080"


async def proxy_to_frontend(request: Request, path: str = ""):
    url = f"{FRONTEND_DEV_URL}/{path}" if path else FRONTEND_DEV_URL
    if request.url.query:
        url += f"?{request.url.query}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            req_content = await request.body()
            resp = await client.request(
                method=request.method,
                url=url,
                headers={k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")},
                content=req_content
            )
            excluded = {"content-encoding", "content-length", "transfer-encoding", "connection"}
            headers = {k: v for k, v in resp.headers.items() if k.lower() not in excluded}
            return Response(content=resp.content, status_code=resp.status_code, headers=headers)
        except Exception:
            return HTMLResponse(
                """<!DOCTYPE html>
                <html>
                <head>
                    <title>Kestrel AI - Launching</title>
                    <meta http-equiv="refresh" content="2">
                </head>
                <body style="background:#0B0B0D; color:#22c55e; font-family:system-ui,sans-serif; display:flex; flex-direction:column; align-items:center; justify-content:center; height:100vh; margin:0;">
                    <div style="background:#121215; border:1px solid #27272a; border-radius:12px; padding:32px; max-width:480px; text-align:center; box-shadow:0 10px 25px rgba(0,0,0,0.5);">
                        <div style="font-size:32px; margin-bottom:12px;">🛡️</div>
                        <h2 style="color:#ffffff; margin:0 0 8px 0; font-size:18px;">Kestrel AI Frontend</h2>
                        <p style="color:#a1a1aa; font-size:13px; margin:0 0 16px 0;">Connecting to the Vite development server on port 8080...</p>
                        <div style="display:inline-block; border:2px solid #22c55e; border-top-color:transparent; border-radius:50%; width:20px; height:20px; animation:spin 1s linear infinite;"></div>
                        <style>@keyframes spin { to { transform: rotate(360deg); } }</style>
                    </div>
                </body>
                </html>""",
                status_code=503
            )


@app.get("/")
async def serve_root(request: Request):
    """Serves root by proxying directly to Kestrel frontend."""
    return await proxy_to_frontend(request, "")


@app.api_route("/{full_path:path}", methods=["GET", "HEAD", "POST", "PUT", "DELETE", "OPTIONS"])
async def catchall_frontend_proxy(request: Request, full_path: str):
    """Proxies any non-API web asset request to Kestrel frontend."""
    if full_path.startswith("api/") or full_path in ("docs", "openapi.json", "redoc"):
        raise HTTPException(status_code=404, detail="Not Found")
    return await proxy_to_frontend(request, full_path)
