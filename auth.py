import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import HTTPException, Request, status

load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET", "ems-textile-iso50001-super-secret-key-2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = 12
COOKIE_NAME = "ems_token"


def _hash_password(plain: str) -> bytes:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt())


def _verify_password(plain: str, hashed: bytes) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed)


# 3 seeded users with bcrypt-hashed passwords
SEEDED_USERS = {
    "admin": {
        "username": "admin",
        "full_name": "Karim Benali",
        "role": "admin",
        "role_label": "Administrateur",
        "password_hash": _hash_password("Admin@2026"),
    },
    "operateur": {
        "username": "operateur",
        "full_name": "Salma El Fassi",
        "role": "operateur",
        "role_label": "Opérateur",
        "password_hash": _hash_password("Oper@2026"),
    },
    "auditeur": {
        "username": "auditeur",
        "full_name": "Youssef Tazi",
        "role": "auditeur",
        "role_label": "Auditeur ISO 50001",
        "password_hash": _hash_password("Audit@2026"),
    },
}


def authenticate_user(username: str, password: str) -> Optional[dict]:
    user = SEEDED_USERS.get(username.strip().lower())
    if not user:
        return None
    if not _verify_password(password, user["password_hash"]):
        return None
    return {
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "role_label": user["role_label"],
    }


def create_access_token(user_data: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_data["username"],
        "full_name": user_data["full_name"],
        "role": user_data["role"],
        "role_label": user_data["role_label"],
        "iat": now,
        "exp": now + timedelta(hours=JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return {
            "username": payload["sub"],
            "full_name": payload.get("full_name", payload["sub"]),
            "role": payload["role"],
            "role_label": payload.get("role_label", payload["role"]),
        }
    except jwt.PyJWTError:
        return None


def get_current_user_from_request(request: Request) -> Optional[dict]:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    return decode_token(token)


def require_api_user(request: Request) -> dict:
    user = get_current_user_from_request(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise.",
        )
    return user


def require_roles(allowed_roles: tuple[str, ...]):
    def dependency(request: Request) -> dict:
        user = require_api_user(request)
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Droits insuffisants pour cette action.",
            )
        return user

    return dependency
