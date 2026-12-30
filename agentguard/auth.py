import os, secrets, time, jwt
from collections import deque
from threading import Lock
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


class LoginLimiter:
    """Bounded per-client attempt window for the single-process demo API."""

    def __init__(self, limit=10, window=60, max_clients=1024):
        self.limit = limit
        self.window = window
        self.max_clients = max_clients
        self.attempts = {}
        self.lock = Lock()

    def check(self, client, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            for address in list(self.attempts):
                attempts = self.attempts[address]
                while attempts and attempts[0] <= now - self.window:
                    attempts.popleft()
                if not attempts:
                    del self.attempts[address]
            if client not in self.attempts:
                if len(self.attempts) >= self.max_clients:
                    raise HTTPException(429, "Too many sign-in attempts. Try again later.",
                                        headers={"Retry-After": str(self.window)})
                self.attempts[client] = deque()
            attempts = self.attempts[client]
            if len(attempts) >= self.limit:
                raise HTTPException(429, "Too many sign-in attempts. Try again later.",
                                    headers={"Retry-After": str(self.window)})
            attempts.append(now)


login_limiter = LoginLimiter()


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
