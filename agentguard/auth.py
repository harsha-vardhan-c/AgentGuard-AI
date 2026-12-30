import os, secrets, time, jwt
from collections import deque
from threading import Lock
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer
from . import config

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
# Additional process-local quotas for public-demo write operations.
demo_action_minute = LoginLimiter(limit=12, window=60)
demo_action_hour = LoginLimiter(limit=60, window=3600)
DEMO_ROLE_ACCOUNTS = {"employee": "E001", "manager": "manager", "auditor": "audit"}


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


def demo_login(role):
    """Issue a short-lived JWT for a fictional role. Public admin login is excluded."""
    if not config.PUBLIC_DEMO_ENABLED:
        raise HTTPException(404, "Public demo is disabled.")
    user = DEMO_ROLE_ACCOUNTS.get(role)
    if user is None:
        raise HTTPException(422, "Unknown demo role.")
    return {
        "token": jwt.encode(
            {"sub": user, "demo": True, "jti": secrets.token_urlsafe(16),
             "exp": int(time.time()) + 1200}, key, algorithm="HS256"
        ),
        "name": user,
        "role": credentials[user],
        "demo": True,
    }


def check_demo_action(request):
    """Process-local rate limits for public demo writes, not a distributed WAF."""
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        return
    try:
        claims = jwt.decode(
            authorization[7:], key, algorithms=["HS256"],
            options={"require": ["exp", "sub"]}
        )
    except jwt.InvalidTokenError:
        return  # The normal identity dependency rejects invalid tokens.
    if claims.get("demo") is True:
        if not config.PUBLIC_DEMO_ENABLED:
            raise HTTPException(401, "Demo access is disabled.")
        client = request.client.host if request.client else "unknown"
        demo_action_minute.check(client)
        demo_action_hour.check(client)


def identity(token=Depends(bearer)):
    try:
        claims = jwt.decode(
            token.credentials,
            key,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        if claims.get("demo") is True and not config.PUBLIC_DEMO_ENABLED:
            raise HTTPException(401, "Demo access is disabled.")
        return claims["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in again.")


def roles(*allowed):
    def guard(user=Depends(identity)):
        if credentials.get(user) not in allowed:
            raise HTTPException(403, "Role lacks permission.")
        return user

    return Depends(guard)
