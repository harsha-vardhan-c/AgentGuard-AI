import os, secrets, time, jwt
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer

credentials = {
    "E001": "employee",
    "E002": "employee",
    "E003": "employee",
    "E004": "employee",
    "manager": "manager",
    "audit": "auditor",
    "admin": "admin",
}
key = secrets.token_urlsafe(48)
bearer = HTTPBearer()


def login(name, password):
    expected = os.getenv("PASSWORD_" + name, "") if name in credentials else ""
    if not expected or not secrets.compare_digest(expected.encode(), password.encode()):
        raise HTTPException(401, "Invalid sign-in.")
    return {
        "token": jwt.encode(
            {"sub": name, "exp": int(time.time()) + 3600}, key, algorithm="HS256"
        ),
        "role": credentials[name],
        "name": name,
    }


def identity(token=Depends(bearer)):
    try:
        return jwt.decode(
            token.credentials,
            key,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in again.")


def roles(*allowed):
    def guard(user=Depends(identity)):
        if credentials.get(user) not in allowed:
            raise HTTPException(403, "Role lacks permission.")
        return user

    return Depends(guard)
