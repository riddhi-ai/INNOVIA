"""Creator-controlled memberships and team time logs."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from auth import check_origin, require_creator, require_user
from database import db, object_id, record
from models import TeamMemberData, TimeLogData

router = APIRouter(prefix="/auth/team", tags=["Team"],
                   dependencies=[Depends(check_origin)])


def member_workspace_ids(member_id):
    """Live grants: a removed member immediately loses workspace access."""
    return [doc["creator_id"] for doc in
            db.team_memberships.find({"member_id": member_id})]


def is_member(creator_id, member_id):
    return db.team_memberships.find_one({
        "creator_id": creator_id, "member_id": member_id
    }) is not None


def workspace_scope(user):
    if user["role"] == "creator":
        return {"owner_id": user["id"]}
    if user["role"] == "member":
        return {"owner_id": {"$in": member_workspace_ids(user["id"])}}
    raise HTTPException(403, "Only creators and team members have team access.")


@router.post("/members", status_code=201)
def add_member(data: TeamMemberData, user=Depends(require_creator)):
    member = db.users.find_one({"email": data.member_email, "role": "member"})
    if not member:
        raise HTTPException(404, "No registered Team Member with this email.")
    grant = {
        "creator_id": user["id"], "member_id": str(member["_id"]),
        "creator_name": user["name"], "member_name": member["name"],
        "member_email": member["email"], "created_at": datetime.now(timezone.utc),
    }
    try:
        result = db.team_memberships.insert_one(grant)
    except DuplicateKeyError:
        raise HTTPException(409, "Team member already added.")
    return {"message": "Team member added", "id": str(result.inserted_id)}


@router.get("/members")
def list_members(user=Depends(require_user)):
    if user["role"] == "creator":
        query = {"creator_id": user["id"]}
    elif user["role"] == "member":
        query = {"member_id": user["id"]}
    else:
        raise HTTPException(403, "Team access denied.")
    return [record(doc) for doc in db.team_memberships.find(query)]


@router.delete("/members/{membership_id}")
def remove_member(membership_id: str, user=Depends(require_creator)):
    result = db.team_memberships.delete_one({
        "_id": object_id(membership_id), "creator_id": user["id"]
    })
    if not result.deleted_count:
        raise HTTPException(404, "Membership not found.")
    # Historical tasks and time logs are kept; removed members lose access.
    return {"message": "Team member removed"}


def time_scope(user):
    scope = workspace_scope(user)
    if user["role"] == "member":
        scope["member_id"] = user["id"]
    return scope


def time_values(data, user):
    campaign = db.collaborations.find_one({
        "_id": object_id(data.collaboration_id), **workspace_scope(user)
    })
    if not campaign:
        raise HTTPException(404, "Collaboration not found in an accessible workspace.")
    values = data.model_dump(mode="json")
    values["collaboration_id"] = str(campaign["_id"])
    values.update({
        "owner_id": campaign["owner_id"], "member_id": user["id"],
        "member": user["name"], "collab": campaign["brand"],
    })
    return values


@router.post("/time-logs", status_code=201)
def create_time_log(data: TimeLogData, user=Depends(require_user)):
    values = time_values(data, user)
    result = db.time_logs.insert_one(values)
    return {"message": "Time logged successfully", "id": str(result.inserted_id)}


@router.get("/time-logs")
def list_time_logs(user=Depends(require_user)):
    return [record(doc) for doc in db.time_logs.find(time_scope(user)).sort("_id", -1)]


@router.get("/time-logs/{log_id}")
def get_time_log(log_id: str, user=Depends(require_user)):
    doc = db.time_logs.find_one({"_id": object_id(log_id), **time_scope(user)})
    if not doc:
        raise HTTPException(404, "Time log not found.")
    return record(doc)


@router.put("/time-logs/{log_id}")
def update_time_log(log_id: str, data: TimeLogData, user=Depends(require_user)):
    # The person who created a log can edit it while access remains valid.
    scope = {**time_scope(user), "member_id": user["id"]}
    previous = db.time_logs.find_one({"_id": object_id(log_id), **scope})
    if not previous:
        raise HTTPException(404, "Editable time log not found.")
    values = time_values(data, user)
    if previous["owner_id"] != values["owner_id"]:
        raise HTTPException(422, "Cannot move a time log to a different workspace.")
    result = db.time_logs.update_one({"_id": object_id(log_id), **scope}, {"$set": values})
    if not result.matched_count:
        raise HTTPException(404, "Time log not found.")
    return {"message": "Time log updated"}


@router.delete("/time-logs/{log_id}")
def delete_time_log(log_id: str, user=Depends(require_user)):
    # Creator can remove their workspace's logs; a member can remove their own.
    result = db.time_logs.delete_one({"_id": object_id(log_id), **time_scope(user)})
    if not result.deleted_count:
        raise HTTPException(404, "Time log not found.")
    return {"message": "Time log deleted"}
