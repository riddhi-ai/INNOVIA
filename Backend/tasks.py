"""Task CRUD and completion by assigned team members."""
from fastapi import APIRouter, Depends, HTTPException

from auth import check_origin, require_creator, require_user
from database import db, object_id, record
from models import TaskData, TaskStatusData
from team import is_member, member_workspace_ids

router = APIRouter(prefix="/auth/tasks", tags=["Tasks"],
                   dependencies=[Depends(check_origin)])


def task_scope(user):
    if user["role"] == "creator":
        return {"owner_id": user["id"]}
    if user["role"] == "member":
        return {"owner_id": {"$in": member_workspace_ids(user["id"])},
                "assignee_id": user["id"]}
    raise HTTPException(403, "Task access denied.")


def task_values(data, user):
    campaign = db.collaborations.find_one({
        "_id": object_id(data.collaboration_id), "owner_id": user["id"]
    })
    if not campaign:
        raise HTTPException(404, "Collaboration not found in your workspace.")
    assignee_id, assignee_name = user["id"], user["name"]
    if data.assignee_email and data.assignee_email != user["email"]:
        member = db.users.find_one({"email": data.assignee_email, "role": "member"})
        if not member or not is_member(user["id"], str(member["_id"])):
            raise HTTPException(422, "Assignee must be an active member of your workspace.")
        assignee_id, assignee_name = str(member["_id"]), member["name"]
    values = data.model_dump(mode="json")
    values["collaboration_id"] = str(campaign["_id"])
    values.update({
        "assignee_id": assignee_id, "owner": assignee_name,
        "collab": campaign["brand"]
    })
    return values


@router.post("", status_code=201)
def create_task(data: TaskData, user=Depends(require_creator)):
    values = task_values(data, user)
    values["owner_id"] = user["id"]
    result = db.tasks.insert_one(values)
    return {"message": "Task created", "id": str(result.inserted_id)}


@router.get("")
def list_tasks(user=Depends(require_user)):
    return [record(doc) for doc in db.tasks.find(task_scope(user)).sort("_id", -1)]


@router.get("/{task_id}")
def get_task(task_id: str, user=Depends(require_user)):
    doc = db.tasks.find_one({"_id": object_id(task_id), **task_scope(user)})
    if not doc:
        raise HTTPException(404, "Task not found.")
    return record(doc)


@router.put("/{task_id}")
def update_task(task_id: str, data: TaskData, user=Depends(require_creator)):
    query = {"_id": object_id(task_id), "owner_id": user["id"]}
    if not db.tasks.find_one(query):
        raise HTTPException(404, "Task not found.")
    result = db.tasks.update_one(query, {"$set": task_values(data, user)})
    if not result.matched_count:
        raise HTTPException(404, "Task not found.")
    return {"message": "Task updated"}


@router.patch("/{task_id}/status")
def change_task_status(task_id: str, data: TaskStatusData, user=Depends(require_user)):
    result = db.tasks.update_one(
        {"_id": object_id(task_id), **task_scope(user)},
        {"$set": {"done": data.done}},
    )
    if not result.matched_count:
        raise HTTPException(404, "Task not found.")
    return {"message": "Task status updated"}


@router.delete("/{task_id}")
def delete_task(task_id: str, user=Depends(require_creator)):
    result = db.tasks.delete_one({"_id": object_id(task_id), "owner_id": user["id"]})
    if not result.deleted_count:
        raise HTTPException(404, "Task not found.")
    return {"message": "Task deleted"}
