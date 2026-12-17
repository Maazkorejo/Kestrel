# FIXES: main.py (line 59)
#   API session-checking middleware accepted ANY live session token, including
#   guest tokens, for workspace writes, settings, Git ops, and sandbox execution.
#   There was no mechanism to distinguish guest from full-account sessions.
#
# WIRE-IN:
#   Requires session_model.py's `session_type` column (see phase2-high/session_model.py).
#   In your FastAPI routers, replace the generic `Depends(get_current_session)`
#   with `Depends(require_full_account)` on every route that should NOT be
#   reachable by a guest session:
#     - workspace write endpoints
#     - settings endpoints
#     - git_service-backed endpoints
#     - sandbox execution endpoints
#
#   Example:
#     @router.post("/workspace/write")
#     def write_file(payload: WritePayload, session: Session = Depends(require_full_account)):
#         ...

from __future__ import annotations

from fastapi import Depends, HTTPException, Header, status

from session_model import Session, SessionStore, SessionType


def get_session_store() -> SessionStore:
    # Wire this to your actual DB connection / dependency injection setup.
    raise NotImplementedError("Provide your SessionStore instance here")


def get_current_session(
    authorization: str = Header(...),
    store: SessionStore = Depends(get_session_store),
) -> Session:
    token = authorization.removeprefix("Bearer ").strip()
    session = store.get_session(token)
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    return session


def require_full_account(session: Session = Depends(get_current_session)) -> Session:
    """THE FIX: explicit, fail-closed check. A guest session raises 403 here
    instead of silently being allowed through because no check existed.
    """
    if session.session_type != SessionType.FULL:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This action requires a full account; guest sessions are restricted.",
        )
    return session


def allow_any_session(session: Session = Depends(get_current_session)) -> Session:
    """Explicit opt-in for routes that genuinely should allow guests
    (e.g. read-only scan endpoints), so the distinction is visible in the
    route signature rather than implicit from "no dependency = unrestricted".
    """
    return session
