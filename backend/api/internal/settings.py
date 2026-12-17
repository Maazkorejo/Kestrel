"""
Kestrel AI - Internal Settings & Extensions Router.
Manages IDE preferences, model provider selection, and marketplace extensions.
"""
import os
import asyncio
from pathlib import Path
from typing import Dict, Any
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException

from backend.services.workspace import get_active_workspace
from backend.services.auth_service import save_oauth_config
from backend.services.marketplace import (
    search_marketplace,
    install_extension,
    uninstall_extension
)

router = APIRouter(tags=["Internal - Settings"])


@router.get("/settings/current")
async def get_current_settings():
    """Returns active model and masked API credentials."""
    nebius_key = os.getenv("NEBIUS_API_KEY", "")
    tavily_key = os.getenv("TAVILY_API_KEY", "")
    masked_nebius = f"sk-...{nebius_key[-4:]}" if len(nebius_key) > 6 else ("Configured" if nebius_key else "")
    masked_tavily = f"tvly-...{tavily_key[-4:]}" if len(tavily_key) > 6 else ("Configured" if tavily_key else "")

    return {
        "model": os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning:free"),
        "nebius_key_masked": masked_nebius,
        "tavily_key_masked": masked_tavily,
        "llm_provider": os.getenv("LLM_PROVIDER", "nebius"),
        "ollama_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        "ollama_model": os.getenv("OLLAMA_MODEL", "nemotron-mini"),
        "offline_mode": os.getenv("OFFLINE_MODE", "false").lower() == "true",
        "active_workspace": str(get_active_workspace())
    }


@router.post("/settings/save")
async def save_settings_endpoint(payload: Dict[str, Any]):
    """Updates runtime credentials and model configuration."""
    for field, value in payload.items():
        if field in {"nebius_key", "tavily_key", "model", "llm_provider", "ollama_url", "ollama_model"}:
            if not isinstance(value, str) or "\n" in value or "\r" in value:
                raise HTTPException(status_code=400, detail=f"Invalid value for {field}.")
    if payload.get("llm_provider") and payload["llm_provider"].strip().lower() not in {"nebius", "ollama"}:
        raise HTTPException(status_code=400, detail="Unsupported model provider.")
    if payload.get("ollama_url"):
        parsed = urlsplit(payload["ollama_url"].strip())
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"localhost", "127.0.0.1", "::1"} or parsed.username or parsed.password:
            raise HTTPException(status_code=400, detail="Ollama must use a loopback URL.")
    if "nebius_key" in payload and payload["nebius_key"].strip():
        os.environ["NEBIUS_API_KEY"] = payload["nebius_key"].strip()
    if "tavily_key" in payload and payload["tavily_key"].strip():
        os.environ["TAVILY_API_KEY"] = payload["tavily_key"].strip()
    if "model" in payload and payload["model"].strip():
        os.environ["NVIDIA_MODEL"] = payload["model"].strip()
    if "llm_provider" in payload and payload["llm_provider"].strip():
        os.environ["LLM_PROVIDER"] = payload["llm_provider"].strip().lower()
    if "ollama_url" in payload and payload["ollama_url"].strip():
        os.environ["OLLAMA_BASE_URL"] = payload["ollama_url"].strip()
    if "ollama_model" in payload and payload["ollama_model"].strip():
        os.environ["OLLAMA_MODEL"] = payload["ollama_model"].strip()
    if "offline_mode" in payload:
        os.environ["OFFLINE_MODE"] = "true" if payload["offline_mode"] else "false"

    field_to_key = {
        "nebius_key": "NEBIUS_API_KEY", "tavily_key": "TAVILY_API_KEY", "model": "NVIDIA_MODEL",
        "llm_provider": "LLM_PROVIDER", "ollama_url": "OLLAMA_BASE_URL", "ollama_model": "OLLAMA_MODEL",
        "offline_mode": "OFFLINE_MODE"
    }
    updates = {key: os.environ[key] for field, key in field_to_key.items()
               if field in payload and not (field in ("nebius_key", "tavily_key") and not str(payload[field]).strip())}
    config_dir = Path(os.getenv("APPDATA") or os.getenv("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "Kestrel"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "settings.env"
    existing = config_file.read_text(encoding="utf-8").splitlines() if config_file.exists() else []
    for key, value in updates.items():
        existing = [line for line in existing if not line.startswith(f"{key}=")]
        existing.append(f"{key}={value}")
    config_file.write_text("\n".join(existing) + "\n", encoding="utf-8")
    if os.name != "nt":
        os.chmod(config_file, 0o600)

    return {"status": "ok", "message": "Settings updated successfully."}
