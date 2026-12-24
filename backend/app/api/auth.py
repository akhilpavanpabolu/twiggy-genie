"""Authentication, user profile, and evaluation token endpoints."""

import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import (
    create_auth_token,
    get_current_user,
    hash_password,
    revoke_token,
    verify_password,
)
from app.config import get_settings
from app.database.session import get_db
from app.guardrails.safety import normalize_allergens, normalize_diet
from app.models.user import User
from app.schemas.commerce import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    SignupRequest,
    UserProfileResponse,
)

router = APIRouter(prefix="/api", tags=["auth"])
_bearer_scheme = HTTPBearer(auto_error=False)


def _user_to_profile(user: User) -> UserProfileResponse:
    return UserProfileResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        city=user.city,
        address=user.address,
        latitude=user.latitude,
        longitude=user.longitude,
        diet=user.diet,
        allergens=user.allergens or [],
        default_budget=user.default_budget,
        created_at=user.created_at,
    )


@router.post("/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    try:
        diet = normalize_diet(payload.diet)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    user = User(
        name=payload.name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        city=payload.city.strip(),
        address=payload.address.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        diet=diet,
        allergens=normalize_allergens(payload.allergens),
        default_budget=payload.default_budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_auth_token(db, user)
    return AuthResponse(token=token, user=_user_to_profile(user))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_auth_token(db, user)
    return AuthResponse(token=token, user=_user_to_profile(user))


@router.post("/auth/logout")
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if credentials:
        revoke_token(db, credentials.credentials)
    return {"message": "Logged out successfully."}


@router.get("/profile", response_model=UserProfileResponse)
def get_profile(user: User = Depends(get_current_user)):
    return _user_to_profile(user)


@router.patch("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.city is not None:
        user.city = payload.city.strip()
    if payload.address is not None:
        user.address = payload.address.strip()
    if payload.latitude is not None:
        user.latitude = payload.latitude
    if payload.longitude is not None:
        user.longitude = payload.longitude
    if payload.diet is not None:
        try:
            user.diet = normalize_diet(payload.diet)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if payload.allergens is not None:
        user.allergens = normalize_allergens(payload.allergens)
    if payload.default_budget is not None:
        user.default_budget = payload.default_budget

    db.commit()
    db.refresh(user)
    return _user_to_profile(user)


@router.post("/eval/token", response_model=EvalTokenResponse)
def create_eval_token(
    payload: EvalTokenRequest,
    x_eval_key: str | None = Header(default=None, alias="X-Eval-Key"),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.ALLOW_EVAL_TOKEN:
        if not settings.EVAL_TOKEN_ADMIN_KEY or x_eval_key != settings.EVAL_TOKEN_ADMIN_KEY:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Evaluation token endpoint is restricted in this environment.",
            )

    uid = uuid.uuid4().hex[:12]
    city = payload.city.strip() or "Bengaluru"
    user = User(
        name=f"Eval User {uid}",
        email=f"eval_{uid}@twiggy-eval.local",
        password_hash=hash_password(uuid.uuid4().hex),
        city=city,
        address=payload.address.strip() if payload.address else f"{city} Central",
        diet=normalize_diet(payload.diet),
        allergens=normalize_allergens(payload.allergens),
        default_budget=payload.budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_auth_token(db, user)
    return EvalTokenResponse(token=token)
