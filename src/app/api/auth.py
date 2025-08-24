from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.mongo import get_users_repo
from app.db.repositories import UsersRepository
from app.models.users import TokenResponse, UserCreate, UserOut

router = APIRouter()


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(user: UserCreate, users: UsersRepository = Depends(get_users_repo)):
    existing = await users.get_by_email(user.email)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    try:
        created = await users.create(email=user.email, password_hash=hash_password(user.password))
    except Exception:
        # Если уникальный индекс сработал
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    return UserOut(id=created["id"], email=created["email"])


@router.post("/login", response_model=TokenResponse)
async def login(user: UserCreate, users: UsersRepository = Depends(get_users_repo)):
    db_user = await users.get_by_email(user.email)
    if not db_user or not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(db_user["id"])
    return TokenResponse(
        access_token=token,
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
    )
