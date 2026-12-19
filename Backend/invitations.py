"""Private, single-use, role- and email-bound enrollment codes (local admin)."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from database import db


def digest(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def issue_invitation(email, role):
    if db.users.find_one({"email": email}, {"_id":1}):
        raise ValueError("An account already exists for this address. Sign in or use another email.")
    code = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc)
    # Reissuing revokes previous unused codes for this identity.
    db.auth_invites.delete_many({"email":email,"role":role})
    db.auth_invites.insert_one({
        "_id":digest(code),"email":email,"role":role,"expires_at":now+timedelta(hours=24),
    })
    return code


def consume_invitation(email, role, code):
    if not isinstance(code,str) or not (20 <= len(code.strip()) <= 100):
        raise HTTPException(403,"Enter the private enrollment code issued for this email and role.")
    result = db.auth_invites.find_one_and_delete({
        "_id":digest(code.strip()),"email":email,"role":role,
        "expires_at":{"$gt":datetime.now(timezone.utc)}
    })
    if result is None:
        raise HTTPException(403,"Enrollment code is invalid, expired, already used, or issued to another email/role.")
