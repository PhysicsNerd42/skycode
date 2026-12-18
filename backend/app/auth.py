"""Sign-in for the admin and for learners who have a PIN.

The admin's username comes from SKYCODE_ADMIN_USER. The password is chosen on first launch with a
one-time setup code printed in the server log, and only its scrypt hash is stored. Sessions are random
tokens kept in an HttpOnly cookie; the database holds their SHA-256 hashes.
"""

import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import ADMIN_USER
from .db import connect, get_setting, set_setting

router = APIRouter()
COOKIE = "skycode_session"
SESSION_DAYS = 30
MIN_PASSWORD = 10
PIN_PATTERN = r"^\d{4,12}$"
MAX_FAILURES = 5
LOCKOUT_SECONDS = 60
SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024}
LEARNER_PREFIX = "/api/p/"
PLAIN_ID = re.compile(r"[0-9]{1,18}")

setup_code = secrets.token_hex(4)
_failures: dict[str, tuple[int, float]] = {}


class SetupIn(BaseModel):
    code: str = Field(max_length=64)
    password: str = Field(min_length=MIN_PASSWORD, max_length=200)


class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=200)


class PinIn(BaseModel):
    pin: str = Field(default="", max_length=12)


class PasswordIn(BaseModel):
    current: str = Field(max_length=200)
    password: str = Field(min_length=MIN_PASSWORD, max_length=200)


def hash_secret(secret: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${hashlib.scrypt(secret.encode(), salt=salt, **SCRYPT).hex()}"


def verify_secret(secret: str, stored: str | None) -> bool:
    if not stored:
        return False
    _, salt, digest = stored.split("$")
    actual = hashlib.scrypt(secret.encode(), salt=bytes.fromhex(salt), **SCRYPT)
    return hmac.compare_digest(actual, bytes.fromhex(digest))


def _check_lockout(key: str):
    count, since = _failures.get(key, (0, 0.0))
    if count >= MAX_FAILURES:
        if time.monotonic() - since < LOCKOUT_SECONDS:
            raise HTTPException(429, "Too many tries. Wait a minute and try again.")
        _failures.pop(key, None)


def _record(key: str, ok: bool):
    if ok:
        _failures.pop(key, None)
    else:
        _failures[key] = (_failures.get(key, (0, 0.0))[0] + 1, time.monotonic())


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(request: Request, response: Response, profile_id: int | None):
    """Sign in as the admin (profile_id None) or as a learner."""
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at < datetime('now')")
        conn.execute("INSERT INTO sessions(token_hash, profile_id, expires_at) VALUES (?,?,?)",
                     (_token_hash(token), profile_id, expires.strftime("%Y-%m-%d %H:%M:%S")))
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https")


def current_session(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    with connect() as conn:
        row = conn.execute("SELECT profile_id FROM sessions WHERE token_hash=? AND expires_at > datetime('now')",
                           (_token_hash(token),)).fetchone()
    return dict(row) if row else None


def is_admin(request: Request) -> bool:
    session = current_session(request)
    return bool(session and session["profile_id"] is None)


def denial(request: Request) -> str | None:
    """Why this request isn't allowed, or None if it is."""
    path = request.scope["path"]
    if path.startswith("/api/admin"):
        return None if is_admin(request) else "admin"
    if not path.startswith(LEARNER_PREFIX):
        return None
    segment = path.removeprefix(LEARNER_PREFIX).split("/")[0]
    # Route parameters also accept spellings such as "+1", which must not slip past the PIN check.
    if not PLAIN_ID.fullmatch(segment):
        return "pin"
    pid = int(segment)
    with connect() as conn:
        profile = conn.execute("SELECT pin_hash, is_preview FROM profiles WHERE id=?", (pid,)).fetchone()
    if not profile or not (profile["pin_hash"] or profile["is_preview"]):
        return None
    session = current_session(request)
    if session and session["profile_id"] in (None, pid):
        return None
    return "admin" if profile["is_preview"] else "pin"


async def guard(request: Request, call_next):
    reason = denial(request)
    if reason:
        return JSONResponse({"detail": "Please sign in.", "need": reason}, status_code=401)
    return await call_next(request)


def admin_hash() -> str | None:
    with connect() as conn:
        return get_setting(conn, "admin_password")


def announce_setup():
    if not admin_hash():
        print(f"\nSkyCode admin setup\n  Open /admin and enter this one-time code: {setup_code}\n", flush=True)


@router.get("/api/auth/status")
def status(request: Request):
    session = current_session(request)
    return {"setup_needed": admin_hash() is None, "admin": bool(session and session["profile_id"] is None),
            "profile_id": session["profile_id"] if session else None, "min_password": MIN_PASSWORD}


@router.post("/api/auth/setup")
def setup(body: SetupIn, request: Request, response: Response):
    _check_lockout("setup")
    if admin_hash():
        raise HTTPException(409, "The admin account is already set up.")
    ok = hmac.compare_digest(body.code.strip().encode(), setup_code.encode())
    _record("setup", ok)
    if not ok:
        raise HTTPException(403, "That isn't the setup code. Look for it in the server log.")
    with connect() as conn:
        set_setting(conn, "admin_password", hash_secret(body.password))
    start_session(request, response, None)
    return {"ok": True}


@router.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    _check_lockout("admin")
    password_ok = verify_secret(body.password, admin_hash())
    name_ok = hmac.compare_digest(body.username.strip().lower().encode(), ADMIN_USER.lower().encode())
    _record("admin", password_ok and name_ok)
    if not (password_ok and name_ok):
        raise HTTPException(403, "Wrong username or password.")
    start_session(request, response, None)
    return {"ok": True}


@router.post("/api/auth/profile/{pid}")
def open_profile(pid: int, body: PinIn, request: Request, response: Response):
    with connect() as conn:
        row = conn.execute("SELECT pin_hash FROM profiles WHERE id=? AND is_preview=0", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "profile not found")
    if row["pin_hash"] and not is_admin(request):
        key = f"profile:{pid}"
        _check_lockout(key)
        ok = verify_secret(body.pin, row["pin_hash"])
        _record(key, ok)
        if not ok:
            raise HTTPException(403, "That PIN isn't right.")
        start_session(request, response, pid)
    return {"ok": True}


@router.post("/api/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE)
    if token:
        with connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))
    response.delete_cookie(COOKIE)
    return {"ok": True}


@router.post("/api/admin/password")
def change_password(body: PasswordIn, request: Request, response: Response):
    _check_lockout("admin")
    ok = verify_secret(body.current, admin_hash())
    _record("admin", ok)
    if not ok:
        raise HTTPException(403, "The current password isn't right.")
    with connect() as conn:
        set_setting(conn, "admin_password", hash_secret(body.password))
        conn.execute("DELETE FROM sessions WHERE profile_id IS NULL")
    start_session(request, response, None)
    return {"ok": True}


def reset_admin():
    """Clear the admin password, so the next start prints a new setup code."""
    with connect() as conn:
        conn.execute("DELETE FROM settings WHERE name='admin_password'")
        conn.execute("DELETE FROM sessions WHERE profile_id IS NULL")
