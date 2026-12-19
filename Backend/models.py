"""Shared Pydantic models and request validations."""
import re
from datetime import date as Date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Role = Literal["creator", "member", "collaborator"]
Niche = Literal["lifestyle", "tech", "editorial", "cafe"]


def normalize_email(value):
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@.]{2,}", value):
        raise ValueError("Enter a valid email address.")
    return value


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TestData(BaseModel):
    name: str
    role: str


class LoginData(InputModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)
    role: Role

    @field_validator("email")
    @classmethod
    def email_check(cls, value):
        return normalize_email(value)


class RegisterData(LoginData):
    name: str = Field(min_length=2, max_length=100)
    niche: Niche
    role_proof: str = Field(min_length=1, max_length=300)
    password_confirm: str = Field(min_length=1, max_length=128)
    enrollment_code: Optional[str] = Field(default=None,max_length=100)

    @field_validator("name", "role_proof", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class ExpenseData(InputModel):
    desc: str = Field(min_length=3, max_length=200)
    collab: str = Field(min_length=1, max_length=100)
    category: Literal["Editing", "Equipment", "Travel", "Designing"]
    amount: int = Field(ge=1, le=5000000, strict=True)
    date: Date

    @field_validator("desc", "collab", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class CollaborationData(InputModel):
    brand: str = Field(min_length=2, max_length=100)
    tagline: str = Field(min_length=3, max_length=300)
    platform: str = Field(default="Instagram", min_length=2, max_length=60)
    status: Literal["Planned", "In progress", "Completed"] = "In progress"
    dueDate: Date
    fee: int = Field(ge=1000, le=10000000, strict=True)
    received: int = Field(default=0, ge=0, le=10000000, strict=True)
    briefNotes: str = Field(default="", max_length=2000)
    collaborator_email: Optional[str] = Field(default=None, max_length=254)

    @field_validator("brand", "tagline", "platform", "briefNotes", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("collaborator_email")
    @classmethod
    def email_check(cls, value):
        return normalize_email(value) if value is not None else None

    @model_validator(mode="after")
    def check_payout(self):
        if self.received > self.fee:
            raise ValueError("Received amount cannot exceed agreed fee.")
        return self


class BriefData(InputModel):
    tagline: str = Field(min_length=3, max_length=300)
    dueDate: Date
    briefNotes: str = Field(min_length=6, max_length=2000)

    @field_validator("tagline", "briefNotes", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class PayoutData(InputModel):
    received: int = Field(ge=0, le=10000000, strict=True)


class TaskData(InputModel):
    title: str = Field(min_length=3, max_length=200)
    collaboration_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")
    stage: Literal["Scripting", "Filming", "Editing", "Review", "Publishing"]
    assignee_email: Optional[str] = Field(default=None, max_length=254)
    due_date: Date
    done: bool = Field(default=False, strict=True)

    @field_validator("title", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("assignee_email")
    @classmethod
    def email_check(cls, value):
        return normalize_email(value) if value is not None else None


class TaskStatusData(InputModel):
    done: bool = Field(strict=True)


class TeamMemberData(InputModel):
    member_email: str = Field(max_length=254)

    @field_validator("member_email")
    @classmethod
    def email_check(cls, value):
        return normalize_email(value)


class TimeLogData(InputModel):
    collaboration_id: str = Field(pattern=r"^[0-9a-fA-F]{24}$")
    activity: str = Field(min_length=3, max_length=200)
    date: Date
    hours: float = Field(gt=0, le=24, allow_inf_nan=False)

    @field_validator("activity", mode="before")
    @classmethod
    def strip_text(cls, value):
        return value.strip() if isinstance(value, str) else value
