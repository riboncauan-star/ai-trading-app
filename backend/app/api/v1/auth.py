"""/api/v1/auth — 登録・ログイン・ログアウト・トークン更新・パスワード管理。"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Body, Cookie, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.deps import CurrentAuth, DbSession, Notifier, get_client_ip, get_user_agent
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    PasswordChangeRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
)
from app.schemas.user import RegisterResponse, UserResponse
from app.services import auth_service, token_service
from app.services.auth_service import (
    AccountLockedError,
    AuthError,
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    InvalidResetTokenError,
)
from app.services.token_service import RefreshTokenError

router = APIRouter(prefix="/auth", tags=["auth"])

# 未登録メールかどうかを外部から判別できないよう、常に同一の文言を返す。
GENERIC_RESET_MESSAGE = "パスワード再設定用のメールを送信しました（登録がある場合）"


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        max_age=settings.refresh_token_ttl_seconds,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path=settings.refresh_cookie_path,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path=settings.refresh_cookie_path,
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, response: Response, db: DbSession):
    try:
        result = await auth_service.register_user(
            db,
            email=payload.email,
            password=payload.password,
            device_label=payload.device_label,
            user_agent=get_user_agent(request),
            ip_address=get_client_ip(request),
        )
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=exc.message)

    _set_refresh_cookie(response, result.tokens.refresh_token)
    return RegisterResponse(
        user=UserResponse.model_validate(result.user),
        access_token=result.tokens.access_token,
        refresh_token=result.tokens.refresh_token,
        expires_in=result.tokens.expires_in,
        session_id=result.tokens.session.id,
    )


@router.post("/login", response_model=TokenPairResponse)
async def login(payload: LoginRequest, request: Request, response: Response, db: DbSession):
    try:
        result = await auth_service.authenticate_user(
            db,
            email=payload.email,
            password=payload.password,
            device_label=payload.device_label,
            user_agent=get_user_agent(request),
            ip_address=get_client_ip(request),
        )
    except AccountLockedError as exc:
        raise HTTPException(status_code=status.HTTP_423_LOCKED, detail=exc.message)
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=exc.message)

    _set_refresh_cookie(response, result.tokens.refresh_token)
    return TokenPairResponse(
        access_token=result.tokens.access_token,
        refresh_token=result.tokens.refresh_token,
        expires_in=result.tokens.expires_in,
        session_id=result.tokens.session.id,
    )


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    response: Response,
    db: DbSession,
    payload: RefreshRequest = Body(default=RefreshRequest()),
    refresh_token_cookie: Optional[str] = Cookie(default=None, alias=settings.refresh_cookie_name),
):
    token = payload.refresh_token or refresh_token_cookie
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="リフレッシュトークンがありません"
        )

    try:
        tokens = await token_service.rotate_session(db, refresh_token=token)
    except RefreshTokenError as exc:
        await db.commit()  # 再利用検知時の全セッション失効を確定させる
        _clear_refresh_cookie(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    await db.commit()
    _set_refresh_cookie(response, tokens.refresh_token)
    return TokenPairResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.expires_in,
        session_id=tokens.session.id,
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    auth: CurrentAuth,
    db: DbSession,
    payload: LogoutRequest = Body(default=LogoutRequest()),
    refresh_token_cookie: Optional[str] = Cookie(default=None, alias=settings.refresh_cookie_name),
):
    revoked = await auth_service.logout(
        db,
        user_id=auth.user_id,
        refresh_token=payload.refresh_token or refresh_token_cookie,
        session_id=auth.session_id,
        all_devices=payload.all_devices,
    )
    _clear_refresh_cookie(response)
    detail = "全端末からログアウトしました" if payload.all_devices else "ログアウトしました"
    if revoked == 0:
        detail = "有効なセッションはありませんでした"
    return MessageResponse(message=detail)


@router.post("/password/forgot", response_model=MessageResponse)
async def password_forgot(payload: PasswordForgotRequest, db: DbSession, notifier: Notifier):
    issued = await auth_service.create_password_reset_token(db, email=payload.email)
    if issued is not None:
        user, token = issued
        await notifier.send(
            email=user.email,
            token=token.plain,
            expires_in=settings.password_reset_ttl_seconds,
        )
    return MessageResponse(message=GENERIC_RESET_MESSAGE)


@router.post("/password/reset", response_model=MessageResponse)
async def password_reset(payload: PasswordResetRequest, response: Response, db: DbSession):
    try:
        await auth_service.reset_password(db, token=payload.token, new_password=payload.new_password)
    except InvalidResetTokenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)
    _clear_refresh_cookie(response)
    return MessageResponse(message="パスワードを再設定しました。再度ログインしてください")


@router.post("/password/change", response_model=MessageResponse)
async def password_change(
    payload: PasswordChangeRequest,
    auth: CurrentAuth,
    db: DbSession,
):
    try:
        await auth_service.change_password(
            db,
            user=auth.user,
            current_password=payload.current_password,
            new_password=payload.new_password,
            keep_session_id=auth.session_id,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message)
    return MessageResponse(message="パスワードを変更しました。他の端末は再ログインが必要です")
