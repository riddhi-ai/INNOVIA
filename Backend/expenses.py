"""Creator-only expense CRUD and ownership checks."""
from fastapi import APIRouter, Depends, HTTPException

from auth import check_origin, require_creator
from database import db, object_id, record
from models import ExpenseData

router = APIRouter(prefix="/auth/expenses", tags=["Expenses"],
                   dependencies=[Depends(check_origin)])


def public_expense(document):
    expense = record(document)
    expense.pop("owner_id", None)
    return expense


@router.post("", status_code=201)
def create_expense(data: ExpenseData, user=Depends(require_creator)):
    expense = data.model_dump(mode="json")
    expense["owner_id"] = user["id"]
    result = db.expenses.insert_one(expense)
    return {"message": "Expense added successfully", "id": str(result.inserted_id)}


@router.get("")
def get_expenses(user=Depends(require_creator)):
    docs = db.expenses.find({"owner_id": user["id"]}).sort("_id", -1)
    return [public_expense(doc) for doc in docs]


@router.get("/{expense_id}")
def get_expense(expense_id: str, user=Depends(require_creator)):
    doc = db.expenses.find_one({"_id": object_id(expense_id), "owner_id": user["id"]})
    if not doc:
        raise HTTPException(404, "Expense not found.")
    return public_expense(doc)


@router.put("/{expense_id}")
def update_expense(expense_id: str, data: ExpenseData, user=Depends(require_creator)):
    result = db.expenses.update_one(
        {"_id": object_id(expense_id), "owner_id": user["id"]},
        {"$set": data.model_dump(mode="json")},
    )
    if not result.matched_count:
        raise HTTPException(404, "Expense not found.")
    return {"message": "Expense updated successfully"}


@router.delete("/{expense_id}")
def delete_expense(expense_id: str, user=Depends(require_creator)):
    result = db.expenses.delete_one({"_id": object_id(expense_id), "owner_id": user["id"]})
    if not result.deleted_count:
        raise HTTPException(404, "Expense not found.")
    return {"message": "Expense deleted successfully"}
