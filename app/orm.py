from __future__ import annotations
from typing import Optional, List
from datetime import datetime, timezone, date as _date
from sqlmodel import SQLModel, Field, Relationship


class Plan(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    date: _date = Field(index=True)
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    blocks: List["PlanBlock"] = Relationship(back_populates="plan")


class PlanBlock(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    plan_id: int = Field(foreign_key="plan.id", index=True)
    start: datetime = Field(index=True)
    end: datetime = Field(index=True)
    kind: str = Field(index=True)
    task_id: Optional[str] = Field(default=None, index=True)
    rationale: Optional[str] = None

    plan: Optional[Plan] = Relationship(back_populates="blocks")


class Feedback(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    date: _date = Field(index=True)
    plan_id: Optional[int] = Field(default=None, foreign_key="plan.id")
    block_id: Optional[int] = Field(default=None, foreign_key="planblock.id", index=True)
    task_id: Optional[str] = Field(default=None, index=True)
    block_type: Optional[str] = None
    block_start: Optional[datetime] = Field(default=None, index=True)
    outcome: int  # -1, 0, +1
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
