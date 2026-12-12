from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_user, login_rate_limiter
from app.config import Settings, get_settings
from app.db import get_db
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse
from app.security.auth import (
    clear_auth_cookie,
    create_access_token,
    set_auth_cookie,
)
from app.security.csrf import (
    clear_csrf_cookie,
    generate_csrf_token,
    set_csrf_cookie,
    verify_csrf,
)
from app.security.passwords import hash_password, verify_password
from app.services.audit import record_audit_log

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/csrf")
async def get_csrf(
    response: Response, settings: Settings = Depends(get_settings)
) -> dict[str, str]:
    token = generate_csrf_token()
    set_csrf_cookie(response, token, settings)
    return {"csrf_token": token}


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    ip = get_client_ip(request)
    await login_rate_limiter.check_rate_limit(
        f"register:{ip}", limit=settings.rate_limit_login_per_min, window_seconds=60
    )

    email = payload.email.lower().strip()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    await db.flush()

    await record_audit_log(
        db,
        action="user.register",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        ip_address=ip,
    )
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(user.id, user.role, settings)
    csrf_token = generate_csrf_token()
    set_auth_cookie(response, access_token, settings)
    set_csrf_cookie(response, csrf_token, settings)

    return AuthResponse(user=UserResponse.model_validate(user), csrf_token=csrf_token)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    ip = get_client_ip(request)
    email = payload.email.lower().strip()
    await login_rate_limiter.check_rate_limit(
        f"login:{ip}:{email}", limit=settings.rate_limit_login_per_min, window_seconds=60
    )

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        await record_audit_log(
            db,
            action="user.login_failed",
            resource_type="user",
            user_id=user.id if user else None,
            ip_address=ip,
            metadata={"email": email},
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    await record_audit_log(
        db,
        action="user.login",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        ip_address=ip,
    )
    await db.commit()

    access_token = create_access_token(user.id, user.role, settings)
    csrf_token = generate_csrf_token()
    set_auth_cookie(response, access_token, settings)
    set_csrf_cookie(response, csrf_token, settings)

    return AuthResponse(user=UserResponse.model_validate(user), csrf_token=csrf_token)


@router.post("/logout", dependencies=[Depends(verify_csrf)])
async def logout(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    await record_audit_log(
        db,
        action="user.logout",
        resource_type="user",
        user_id=user.id,
        resource_id=str(user.id),
        ip_address=get_client_ip(request),
    )
    await db.commit()
    clear_auth_cookie(response, settings)
    clear_csrf_cookie(response, settings)
    return {"status": "logged_out"}


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(user)
