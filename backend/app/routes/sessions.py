from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..models import APIError, CreatedSession, Session
from ..services.session_service import SessionService


SESSION_ERRORS = {
    401: {"model": APIError, "description": "Bearer token required"},
    404: {"model": APIError, "description": "Session not found"},
    422: {"model": APIError, "description": "Invalid request parameters"},
    503: {"model": APIError, "description": "Local storage unavailable"},
}

router = APIRouter(prefix="/sessions", tags=["sessions"])
bearer = HTTPBearer(auto_error=False, description="Access token issued for this session.")


def require_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials is None:
        raise HTTPException(401, "Bearer token required", headers={"WWW-Authenticate": "Bearer"})
    return credentials.credentials


def get_session_service(request: Request) -> SessionService:
    return request.app.state.sessions


Token = Annotated[str, Depends(require_token)]
Sessions = Annotated[SessionService, Depends(get_session_service)]


@router.post("", status_code=201, responses={503: SESSION_ERRORS[503]})
def create_session(sessions: Sessions) -> CreatedSession:
    return sessions.create()


@router.get("/{session_id}", responses=SESSION_ERRORS)
def get_session(session_id: UUID, token: Token, sessions: Sessions) -> Session:
    return sessions.get(session_id, token)


@router.delete("/{session_id}", status_code=204, responses=SESSION_ERRORS)
def delete_session(session_id: UUID, token: Token, sessions: Sessions) -> Response:
    sessions.delete(session_id, token)
    return Response(status_code=204)
