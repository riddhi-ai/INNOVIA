"""Campaign CRUD, collaborator assignment, briefs and payouts."""
from fastapi import APIRouter, Depends, HTTPException

from auth import check_origin, require_creator, require_user
from database import db, object_id, record
from models import BriefData, CollaborationData, PayoutData
from team import member_workspace_ids

router = APIRouter(prefix="/auth/collaborations", tags=["Collaborations"],
                   dependencies=[Depends(check_origin)])


def campaign_scope(user):
    if user["role"] == "creator":
        return {"owner_id": user["id"]}
    if user["role"] == "member":
        return {"owner_id": {"$in": member_workspace_ids(user["id"])}}
    if user["role"] == "collaborator":
        return {"collaborator_id": user["id"]}
    raise HTTPException(403, "Campaign access denied.")


def public_campaign(doc, user):
    data = record(doc)
    if user["role"] == "member":
        # Financial data is excluded on the server, not merely hidden in the GUI.
        for field in ("fee", "received", "collaborator_email"):
            data.pop(field, None)
    return data


def campaign_values(data):
    values = data.model_dump(mode="json")
    collaborator_id = None
    if data.collaborator_email:
        account = db.users.find_one({
            "email": data.collaborator_email, "role": "collaborator"
        })
        if not account:
            raise HTTPException(404, "No registered Collaborator with this email.")
        collaborator_id = str(account["_id"])
    values["collaborator_id"] = collaborator_id
    return values


@router.post("", status_code=201)
def create_campaign(data: CollaborationData, user=Depends(require_creator)):
    values = campaign_values(data)
    values["owner_id"] = user["id"]
    result = db.collaborations.insert_one(values)
    return {"message": "Collaboration created", "id": str(result.inserted_id)}


@router.get("")
def list_campaigns(user=Depends(require_user)):
    return [public_campaign(doc, user) for doc in
            db.collaborations.find(campaign_scope(user)).sort("_id", -1)]


@router.get("/{campaign_id}")
def get_campaign(campaign_id: str, user=Depends(require_user)):
    doc = db.collaborations.find_one({
        "_id": object_id(campaign_id), **campaign_scope(user)
    })
    if not doc:
        raise HTTPException(404, "Collaboration not found.")
    return public_campaign(doc, user)


@router.put("/{campaign_id}")
def update_campaign(campaign_id: str, data: CollaborationData,
                    user=Depends(require_creator)):
    query = {"_id": object_id(campaign_id), "owner_id": user["id"]}
    if not db.collaborations.find_one(query):
        raise HTTPException(404, "Collaboration not found.")
    result = db.collaborations.update_one(query, {"$set": campaign_values(data)})
    if not result.matched_count:
        raise HTTPException(404, "Collaboration not found.")
    return {"message": "Collaboration updated"}


@router.patch("/{campaign_id}/brief")
def update_brief(campaign_id: str, data: BriefData, user=Depends(require_user)):
    if user["role"] not in ("creator", "collaborator"):
        raise HTTPException(403, "Only the campaign creator or assigned collaborator can edit the brief.")
    result = db.collaborations.update_one(
        {"_id": object_id(campaign_id), **campaign_scope(user)},
        {"$set": data.model_dump(mode="json")},
    )
    if not result.matched_count:
        raise HTTPException(404, "Collaboration not found.")
    return {"message": "Campaign brief updated"}


@router.patch("/{campaign_id}/payout")
def record_payout(campaign_id: str, data: PayoutData, user=Depends(require_creator)):
    query = {"_id": object_id(campaign_id), "owner_id": user["id"]}
    campaign = db.collaborations.find_one(query)
    if not campaign:
        raise HTTPException(404, "Collaboration not found.")
    if data.received > campaign["fee"]:
        raise HTTPException(422, "Received amount cannot exceed agreed fee.")
    result = db.collaborations.update_one(
        {**query, "fee": {"$gte": data.received}},
        {"$set": {"received": data.received}},
    )
    if not result.matched_count:
        raise HTTPException(409, "Campaign changed. Refresh and try again.")
    return {"message": "Payout recorded"}


@router.delete("/{campaign_id}")
def delete_campaign(campaign_id: str, user=Depends(require_creator)):
    query = {"_id": object_id(campaign_id), "owner_id": user["id"]}
    if not db.collaborations.find_one(query):
        raise HTTPException(404, "Collaboration not found.")
    references = {"collaboration_id": str(query["_id"]), "owner_id": user["id"]}
    if db.tasks.find_one(references) or db.time_logs.find_one(references):
        raise HTTPException(409, "Remove linked tasks and time logs before deleting this campaign.")
    result = db.collaborations.delete_one(query)
    if not result.deleted_count:
        raise HTTPException(404, "Collaboration not found.")
    return {"message": "Collaboration deleted"}
