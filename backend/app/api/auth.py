"""Auth routes: signup, login, profile, MCP token, and eval token."""
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, verify_password
from app.database.base import get_db
from app.models.user import MCPToken, User, UserProfile
from app.repositories.user import (
    create_mcp_token,
    create_user,
    get_or_create_profile,
    get_user_by_email,
    update_profile,
)
from app.schemas.user import (
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileResponse,
    ProfileUpdate,
    SignupRequest,
    TokenResponse,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
eval_router = APIRouter(prefix="/api/eval", tags=["eval"])


def _profile_response(user: User, profile: UserProfile, db: Session) -> ProfileResponse:
    mcp_tok = (
        db.query(MCPToken)
        .filter(MCPToken.user_id == user.id, MCPToken.is_active == True)  # noqa: E712
        .order_by(MCPToken.created_at.desc())
        .first()
    )
    return ProfileResponse(
        user_id=user.id,
        email=user.email,
        name=profile.name,
        city=profile.city,
        diet=profile.diet,
        allergens=profile.allergen_list(),
        default_budget=profile.default_budget,
        address_text=profile.address_text,
        address_lat=profile.address_lat,
        address_lng=profile.address_lng,
        mcp_token=mcp_tok.token if mcp_tok else None,
    )


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(req: SignupRequest, db: Session = Depends(get_db)):
    if get_user_by_email(db, req.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    user = create_user(
        db,
        email=req.email,
        password=req.password,
        name=req.name,
        city=req.city,
        diet=req.diet,
        allergens=req.allergens,
        default_budget=req.default_budget,
        address_text=req.address_text,
        address_lat=req.address_lat,
        address_lng=req.address_lng,
    )
    mcp_rec = create_mcp_token(db, user.id)
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(
        user_id=user.id,
        email=user.email,
        access_token=token,
        token_type="bearer",
        mcp_token=mcp_rec.token,
    )


@router.post("/login", response_model=TokenResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = get_user_by_email(db, req.email)
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    mcp_rec = (
        db.query(MCPToken)
        .filter(MCPToken.user_id == user.id, MCPToken.is_active == True)  # noqa: E712
        .order_by(MCPToken.created_at.desc())
        .first()
    )
    if not mcp_rec:
        mcp_rec = create_mcp_token(db, user.id)
    token = create_access_token({"sub": str(user.id), "email": user.email})
    return TokenResponse(
        user_id=user.id,
        email=user.email,
        access_token=token,
        token_type="bearer",
        mcp_token=mcp_rec.token,
    )


@router.get("/me", response_model=ProfileResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, current_user.id)
    return _profile_response(current_user, profile, db)


@router.put("/me", response_model=ProfileResponse)
def update_me(
    req: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updates = req.model_dump(exclude_unset=True)
    profile = update_profile(db, current_user.id, **updates)
    return _profile_response(current_user, profile, db)


@router.post("/mcp-token/rotate")
def rotate_mcp_token(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(MCPToken).filter(MCPToken.user_id == current_user.id).update({"is_active": False})
    db.commit()
    mcp_rec = create_mcp_token(db, current_user.id)
    return {"mcp_token": mcp_rec.token}


@eval_router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(req: EvalTokenRequest, db: Session = Depends(get_db)):
    """
    Creates a fresh ephemeral user with the supplied profile and returns
    a bearer token for MCP. Used by the evaluation script (M6).
    Every call creates an isolated user and unique token.
    """
    if not settings.ENABLE_EVAL_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Eval token endpoint is disabled in this environment.",
        )
    suffix = secrets.token_hex(6)
    email = f"eval_{suffix}@twiggy-eval.internal"
    password = secrets.token_urlsafe(16)
    user = create_user(
        db,
        email=email,
        password=password,
        name=f"Eval User {suffix}",
        city=req.city,
        diet=req.diet,
        allergens=req.allergens,
        default_budget=req.budget,
    )
    mcp_rec = create_mcp_token(db, user.id)
    return EvalTokenResponse(
        token=mcp_rec.token,
        user_id=user.id,
        diet=req.diet,
        allergens=req.allergens,
        city=req.city,
        budget=req.budget,
    )
