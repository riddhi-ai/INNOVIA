"""Private, opt-in niche discovery and mutually accepted connections."""
from datetime import datetime, timezone
from hashlib import sha256
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from pymongo.errors import DuplicateKeyError
from database import db, object_id
from auth import require_user, check_origin
from models import InputModel

router = APIRouter(prefix="/auth/matches", tags=["Niche matching"], dependencies=[Depends(check_origin)])

class Visibility(InputModel):
    visible: bool = Field(strict=True)

class Target(InputModel):
    target_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")

class Decision(InputModel):
    status: Literal["accepted", "declined"]

def participant(user=Depends(require_user)):
    if user["role"] not in ("creator","collaborator"):
        raise HTTPException(403,"Niche discovery is for creators and collaborators.")
    return user

def get_account(id):
    return db.users.find_one({"_id":object_id(id)})

def pair_id(first, second):
    return sha256(":".join(sorted([first,second])).encode()).hexdigest()

def profile(account):
    return {"id":str(account["_id"]),"name":account["name"],"role":account["role"],"niche":account["niche"]}

@router.get("")
def discover(user=Depends(participant)):
    own = get_account(user["id"])
    visible = bool(own.get("discoverable",False))
    opposite = "collaborator" if user["role"]=="creator" else "creator"
    requests=[]
    for row in db.match_requests.find({"$or":[{"sender_id":user["id"]},{"recipient_id":user["id"]}]}):
        other_id = row["recipient_id"] if row["sender_id"]==user["id"] else row["sender_id"]
        other = get_account(other_id)
        if not other:
            continue
        item = {"id":row["_id"],"status":row["status"],
                "direction":"outgoing" if row["sender_id"]==user["id"] else "incoming",
                "profile":profile(other)}
        if row["status"]=="accepted":
            item["profile"]["email"]=other["email"]
        requests.append(item)
    matches=[]
    if visible:
        query = {"role":opposite,"niche":user["niche"],"discoverable":True}
        for account in db.users.find(query).limit(100):
            item=profile(account)
            existing=next((x for x in requests if x["profile"]["id"]==item["id"]),None)
            if not existing:
                matches.append(item)
    return {"visible":visible,"matches":matches,"requests":requests}

@router.patch("/visibility")
def visibility(data:Visibility,user=Depends(participant)):
    db.users.update_one({"_id":object_id(user["id"])},{"$set":{"discoverable":data.visible}})
    return {"message":"Discovery preference saved"}

@router.post("/requests",status_code=201)
def request_match(data:Target,user=Depends(participant)):
    own=get_account(user["id"])
    other=get_account(data.target_id)
    if not own.get("discoverable") or not other or not other.get("discoverable") or other["role"] not in ("creator","collaborator") or other["role"]==user["role"] or other["niche"]!=user["niche"]:
        raise HTTPException(404,"No matching discoverable profile.")
    key=pair_id(user["id"],str(other["_id"]))
    try:
        db.match_requests.insert_one({"_id":key,"sender_id":user["id"],"recipient_id":str(other["_id"]),
            "status":"pending","created_at":datetime.now(timezone.utc)})
    except DuplicateKeyError:
        raise HTTPException(409,"A request already exists.")
    return {"message":"Connection request sent","id":key}

@router.patch("/requests/{request_id}")
def decide(request_id:str,data:Decision,user=Depends(participant)):
    result=db.match_requests.update_one({"_id":request_id,"recipient_id":user["id"],"status":"pending"},
        {"$set":{"status":data.status}})
    if not result.matched_count:
        raise HTTPException(404,"Pending incoming request not found.")
    return {"message":"Connection "+data.status}

@router.delete("/requests/{request_id}")
def withdraw(request_id:str,user=Depends(participant)):
    # Sender may cancel pending requests or disconnect accepted ones. Recipient
    # can remove a decline or revoke a connection. No campaign access is granted.
    result=db.match_requests.delete_one({"_id":request_id,"$or":[
        {"sender_id":user["id"],"status":{"$in":["pending","accepted"]}},
        {"recipient_id":user["id"]}
    ]})
    if not result.deleted_count:
        raise HTTPException(404,"Removable connection not found.")
    return {"message":"Connection removed"}
