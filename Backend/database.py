"""Atlas connection and shared MongoDB helpers."""
import os
from pathlib import Path

from bson import ObjectId
from dotenv import load_dotenv
from fastapi import HTTPException
from pymongo import MongoClient

load_dotenv(Path(os.getenv("CREATOR_INNOVIA_ENV_FILE") or Path(__file__).with_name(".env")))

uri = os.getenv("MONGO_URI")
if not uri:
    raise RuntimeError("MONGO_URI is missing from backend/.env")

client = MongoClient(uri, serverSelectionTimeoutMS=10000)
db = client[os.getenv("DB_NAME") or "creatorinnovia_dev"]


def connect():
    client.admin.command("ping")
    print("MongoDB Connected Successfully!")


def create_indexes():
    db.users.create_index("email", unique=True)
    db.auth_sessions.create_index("expires_at", expireAfterSeconds=0)
    db.auth_attempts.create_index("expires_at", expireAfterSeconds=0)
    db.auth_invites.create_index("expires_at", expireAfterSeconds=0)
    db.auth_invites.create_index([("email",1),("role",1)])
    db.users.create_index([("discoverable",1),("role",1),("niche",1)])
    db.match_requests.create_index("sender_id")
    db.match_requests.create_index("recipient_id")
    db.expenses.create_index("owner_id")
    db.collaborations.create_index("owner_id")
    db.collaborations.create_index("collaborator_id")
    db.tasks.create_index([("owner_id", 1), ("assignee_id", 1)])
    db.team_memberships.create_index(
        [("creator_id", 1), ("member_id", 1)], unique=True
    )
    db.team_memberships.create_index("member_id")
    db.time_logs.create_index([("owner_id", 1), ("member_id", 1)])


def object_id(value):
    if not ObjectId.is_valid(value):
        raise HTTPException(400, "Invalid record ID.")
    return ObjectId(value)


def record(document):
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    return result


if __name__ == "__main__":
    connect()
