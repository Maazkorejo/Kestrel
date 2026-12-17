"""
Kestrel AI - Internal Authentication & User Session Router.
Handles PBKDF2 credentials, local sessions, guest access, and device account switching.
"""
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Request

from backend.models import (
    RegisterRequest,
    LoginCredentialsRequest,
    AuthResponse
)
from backend.services.auth_service import (
    register_user,
    login_with_credentials,
    validate_session_token,
    invalidate_session_token,
    create_guest_session,
    get_saved_accounts,
    quick_switch_account
)

router = APIRouter(prefix="/auth", tags=["Internal - Auth"])


@router.get("/me")
async def get_auth_me(request: Request):
    """Returns the currently active user profile by token or active session."""
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        user = validate_session_token(token)
        if user:
            return user
    raise HTTPException(status_code=401, detail="Valid local session required")


@router.post("/register", response_model=AuthResponse)
async def register_endpoint(req: RegisterRequest):
    """Registers a new user with PBKDF2 password hashing and returns profile and session token."""
    try:
        result = register_user(
            email=req.email,
            password=req.password,
            name=req.name or "",
            role="DEVSECOPS",
            provider="credentials"
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="Registration failed.")


@router.post("/login-credentials", response_model=AuthResponse)
async def login_credentials_endpoint(req: LoginCredentialsRequest):
    """Authenticates email and password against PBKDF2 hash and returns session token."""
    try:
        result = login_with_credentials(email=req.email, password=req.password, provider=req.provider)
        return result
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="Authentication failed.")


@router.post("/guest")
async def guest_session_endpoint():
    """Creates and returns an offline guest session."""
    guest = create_guest_session()
    return {"status": "ok", "user": guest, "token": guest.get("token")}


@router.post("/login")
async def login_endpoint(payload: Dict[str, Any]):
    """
    Logs in a user via OAuth or credential provider.
    Accepts provider ('google' or 'github'), name, email, and optional avatar_url.
    """
    raise HTTPException(status_code=410, detail="Unverified provider login is disabled. Complete the OAuth authorization flow or use credential login.")


@router.post("/logout")
async def logout_endpoint(request: Request):
    """Clears the active authenticated user profile and revokes token."""
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        invalidate_session_token(token)
    guest_profile = create_guest_session()
    return {"status": "ok", "user": guest_profile, "token": guest_profile.get("token")}


@router.get("/saved-accounts")
async def get_saved_accounts_endpoint():
    """Returns previously registered or signed-in accounts on this device."""
    return {"accounts": [a for a in get_saved_accounts() if a.get("provider") != "guest"]}


@router.post("/switch-account")
async def switch_account_endpoint(payload: Dict[str, Any]):
    """Switches active session to a previously saved account."""
    user_id = payload.get("user_id")
    password = payload.get("password")
    if not user_id:
        raise HTTPException(status_code=400, detail="User ID is required.")
    if not isinstance(password, str) or not password:
        raise HTTPException(status_code=400, detail="Account password is required.")
    try:
        account = next((a for a in get_saved_accounts() if a["id"] == user_id), None)
        if not account or account.get("provider") == "guest":
            raise ValueError("Account not found.")
        return quick_switch_account(user_id, password)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception:
        raise HTTPException(status_code=500, detail="Account switch failed.")
