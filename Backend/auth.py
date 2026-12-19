"""Registration, login, logout and reusable session/role checks."""
import hashlib
import hmac
import os
import re
import secrets
import time
from threading import BoundedSemaphore
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pymongo.errors import DuplicateKeyError
from pymongo import ReturnDocument

from database import db
from models import LoginData, RegisterData
from invitations import consume_invitation

router = APIRouter(prefix="/auth", tags=["Authentication"])
ORIGINS = ["http://127.0.0.1:8000", "http://localhost:8000"]
TRUSTED_ORIGINS = ORIGINS
COOKIE_NAME = "innovia_session"
# Limit concurrent memory-intensive scrypt operations per server process.
HASH_SLOTS = BoundedSemaphore(2)
SESSION_SECONDS = 8 * 60 * 60

FREE_DOMAINS = {
    "gmail.com", "yahoo.com", "hotmail.com", "outlook.com",
    "icloud.com", "proton.me", "protonmail.com", "rediffmail.com", "aol.com"
}
COMMON_PASSWORDS = {
    "password", "password123", "12345678", "qwerty123", "admin123",
    "letmein123", "creator123", "welcome123"
}

# Standard-library scrypt, with a random salt. No extra packages required.
def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    if not HASH_SLOTS.acquire(blocking=False):
        raise HTTPException(503, "Authentication is busy. Please retry in a moment.")
    try:
        digest = hashlib.scrypt(
            password.encode("utf-8"), salt=salt,
            n=2**17, r=8, p=1, maxmem=256 * 1024 * 1024, dklen=32,
        )
    finally:
        HASH_SLOTS.release()
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    # Malformed historical hashes are treated as invalid, not a server crash.
    if not isinstance(stored, str) or not re.fullmatch(r"scrypt\$[0-9a-f]{32}\$[0-9a-f]{64}", stored):
        password_hash(password, bytes(16))
        return False
    _, salt, _ = stored.split("$")
    return hmac.compare_digest(password_hash(password, bytes.fromhex(salt)), stored)


def check_origin(request: Request):
    origin = request.headers.get("origin")
    if origin is not None and origin not in TRUSTED_ORIGINS:
        raise HTTPException(403, "Untrusted request origin.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site request denied.")
    # Browsers send Origin for writes. Non-browser tools such as Postman may omit it.
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("sec-fetch-site") and origin not in TRUSTED_ORIGINS:
        raise HTTPException(403, "Untrusted browser request.")
    if request.method in ("POST", "PUT", "PATCH") and request.url.path != "/auth/logout":
        if request.headers.get("content-type", "").split(";",1)[0].strip().lower() != "application/json":
            raise HTTPException(415, "Send an application/json request.")


def throttle(request, action, email):
    """Atomic fixed-window counters; count all attempts, not just failed ones."""
    window = 600
    now = int(time.time())
    bucket = now // window
    ip = request.client.host if request.client else "unknown"
    limits = [("ip:"+ip, 40), ("email:"+email, 10)] if action == "login" else [("ip:"+ip, 24), ("email:"+email, 8)]
    for key, limit in limits:
        identifier = token_digest(f"{action}:{bucket}:{key}")
        query = {"_id": identifier}
        update = {"$inc": {"count": 1}, "$setOnInsert": {
            "expires_at": datetime.fromtimestamp((bucket+1)*window,timezone.utc)
        }}
        try:
            doc = db.auth_attempts.find_one_and_update(query,update,upsert=True,return_document=ReturnDocument.AFTER)
        except DuplicateKeyError:
            doc = db.auth_attempts.find_one_and_update(query,update,return_document=ReturnDocument.AFTER)
        if not doc or doc["count"] > limit:
            raise HTTPException(429, "Too many attempts. Please wait before trying again.",
                                headers={"Retry-After": str((bucket+1)*window-now)})


def http_host(value):
    try:
        url = urlsplit(value)
        if url.scheme in ("http", "https") and url.hostname and not url.username and not url.password:
            return url.hostname.lower().removeprefix("www.").rstrip(".")
    except ValueError:
        pass
    return ""


def validate_registration(data):
    if data.password != data.password_confirm:
        raise HTTPException(422, "Passwords do not match.")
    if len(data.password) < 15:
        raise HTTPException(422, "Password must contain at least 15 characters.")
    lower = data.password.lower()
    local_part = data.email.split("@")[0]
    if lower in COMMON_PASSWORDS or (len(local_part) >= 3 and local_part in lower):
        raise HTTPException(422, "Choose a less predictable password.")
    if data.role == "creator":
        if not re.fullmatch(r"@[A-Za-z0-9._]{3,30}", data.role_proof) and not http_host(data.role_proof):
            raise HTTPException(422, "Enter a creator handle or valid http(s) channel URL.")
    elif data.role == "member":
        pass  # Role proof is the member's private enrollment code.
    else:
        domain = data.email.split("@")[1]
        host = http_host(data.role_proof)
        if domain in FREE_DOMAINS or "." not in host or domain != host:
            raise HTTPException(422, "Brand website and official email domain must match.")


def public_user(user):
    return {"id": str(user["_id"]), "name": user["name"],
            "email": user["email"], "role": user["role"], "niche": user["niche"]}


def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def end_session(request):
    token = request.cookies.get(COOKIE_NAME)
    if token and re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        db.auth_sessions.delete_one({"_id": token_digest(token)})


def start_session(user, request, response):
    end_session(request)
    token = secrets.token_urlsafe(32)
    db.auth_sessions.insert_one({
        "_id": token_digest(token),
        "user_id": user["_id"],
        "expires_at": datetime.now(timezone.utc) + timedelta(seconds=SESSION_SECONDS),
    })
    # Local HTTP only. Use Secure cookies and HTTPS before any deployment.
    response.set_cookie(
        COOKIE_NAME, token, max_age=SESSION_SECONDS, httponly=True,
        secure=False, samesite="strict", path="/auth",
    )
    response.headers["Cache-Control"] = "no-store"


@router.post("/register", status_code=201, dependencies=[Depends(check_origin)])
def register(data: RegisterData, request: Request, response: Response):
    throttle(request,"register",data.email)
    validate_registration(data)
    if db.users.find_one({"email": data.email}, {"_id": 1}):
        raise HTTPException(409, "This email is already registered. Please sign in.")
    enrollment = data.role_proof if data.role == "member" else data.enrollment_code
    # Hash before reserving the invite; failed validation or busy hashing does not burn it.
    hashed = password_hash(data.password)
    consume_invitation(data.email, data.role, enrollment)
    user = {
        "name": data.name, "email": data.email, "role": data.role,
        "niche": data.niche, "password_hash": hashed,
        "created_at": datetime.now(timezone.utc),
    }
    # An invite code is a secret, not profile data.
    if data.role != "member":
        user["role_proof"] = data.role_proof
    try:
        user["_id"] = db.users.insert_one(user).inserted_id
    except DuplicateKeyError:
        raise HTTPException(409, "This email is already registered. Please sign in.")
    start_session(user, request, response)
    return {"message": "Account created successfully", "user": public_user(user)}


# A fixed dummy digest prevents a missing account from skipping the expensive hash.
DUMMY_HASH = "scrypt$" + "00" * 16 + "$" + "00" * 32


@router.post("/login", dependencies=[Depends(check_origin)])
def login(data: LoginData, request: Request, response: Response):
    throttle(request,"login",data.email)
    user = db.users.find_one({"email": data.email})
    password_ok = verify_password(data.password, user.get("password_hash") if user else DUMMY_HASH)
    if not user or not password_ok or user["role"] != data.role:
        raise HTTPException(401, "Invalid email, password or selected role.")
    start_session(user, request, response)
    return {"message": "Login successful", "user": public_user(user)}


def require_user(request: Request, response: Response):
    token = request.cookies.get(COOKIE_NAME)
    session = db.auth_sessions.find_one({
        "_id": token_digest(token),
        "expires_at": {"$gt": datetime.now(timezone.utc)},
    }) if token and re.fullmatch(r"[A-Za-z0-9_-]{43}", token) else None
    user = db.users.find_one({"_id": session["user_id"]}) if session else None
    if not user:
        raise HTTPException(401, "Please sign in.")
    response.headers["Cache-Control"] = "no-store"
    return public_user(user)


def require_creator(user=Depends(require_user)):
    if user["role"] != "creator":
        raise HTTPException(403, "Only creators can perform this operation.")
    return user


@router.get("/me")
def current_user(user=Depends(require_user)):
    return {"user": user}


@router.post("/logout", dependencies=[Depends(check_origin)])
def logout(request: Request, response: Response):
    end_session(request)
    response.delete_cookie(COOKIE_NAME, path="/auth", httponly=True, samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return {"message": "Signed out successfully"}
