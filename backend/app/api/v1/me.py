"""/api/v1/me — 認証済みユーザー自身の情報とセッション一覧。"""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, HTTPException, status

from app.core.deps import CurrentAuth, DbSession
from app.schemas.auth import MessageResponse, SessionResponse
from app.schemas.user import UserResponse
from app.services import token_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("", response_model=UserResponse)
async def read_me(auth: CurrentAuth) -> UserResponse:
    return UserResponse.model_validate(auth.user)


@router.get("/sessions", response_model=List[SessionResponse])
async def list_sessions(auth: CurrentAuth, db: DbSession) -> List[SessionResponse]:
    """ログイン中の端末一覧。マルチデバイス利用状況の確認に使う。"""

    sessions = await token_service.list_active_sessions(db, user_id=auth.user_id)
    return [
        SessionResponse(
            id=session.id,
            device_label=session.device_label,
            user_agent=session.user_agent,
            ip_address=session.ip_address,
            created_at=session.created_at,
            last_used_at=session.last_used_at,
            expires_at=session.expires_at,
            is_current=session.id == auth.session_id,
        )
        for session in sessions
    ]


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
async def revoke_session(session_id: uuid.UUID, auth: CurrentAuth, db: DbSession) -> MessageResponse:
    revoked = await token_service.revoke_session_by_id(
        db, user_id=auth.user_id, session_id=session_id
    )
    if not revoked:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="対象のセッションが見つかりません"
        )
    await db.commit()
    return MessageResponse(message="対象端末のセッションを失効させました")
