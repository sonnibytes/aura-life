from fastapi import FastAPI, Depends
from datetime import date
from sqlmodel import select
from sqlalchemy.exc import SQLAlchemyError

from .models import DayPlan, Task, BusySlot, EnergyInputs, PlanBlock as PydBlock
from .planners import plan_day
from .db import create_db_and_tables, get_session
from .orm import Plan, PlanBlock, Feedback
from sqlmodel import Session


app = FastAPI(title="AURA Life Rhythm API")


# Create tables on startup
@app.on_event("startup")
def on_startup():
    create_db_and_tables()


def coerce_task(t: dict) -> Task:
    # Blank/falsey deadline -> None
    if not t.get("deadline"):
        t["deadline"] = None
    # Ensure tags is a list
    tags = t.get("tags", [])
    if isinstance(tags, str):
        tags = [x.strip() for x in tags.split(",") if x.strip()]
    t["tags"] = tags
    return Task(**t)


@app.post("/plan", response_model=DayPlan)
def make_plan(payload: dict, db: Session = Depends(get_session)):
    the_date = date.fromisoformat(payload["date"])
    tasks = [coerce_task(t) for t in payload.get("tasks", [])]
    busy = [BusySlot(**b) for b in payload.get("busy", [])]
    energy = EnergyInputs(**payload.get("energy", {"date": str(the_date)}))
    weather = payload.get("weather", [])

    # Compute plan (pass db so energy can learn from feedback)
    dp = plan_day(the_date, tasks, busy, energy, weather, db=db)

    # Persist w SQLModel
    orm_plan = Plan(date=the_date, notes=dp.notes)
    db.add(orm_plan)
    # Get plan ID
    db.flush()

    for b in dp.blocks:
        db.add(PlanBlock(
            plan_id=orm_plan.id,
            start=b.start,
            end=b.end,
            kind=b.kind,
            task_id=b.task_id,
            rationale=b.rationale
        ))
    db.commit()
    db.refresh(orm_plan)

    # Build response w IDs
    out_blocks: list[PydBlock] = []
    # Relationship is populated after refresh
    for ob in orm_plan.blocks:
        out_blocks.append(PydBlock(
            id=ob.id,
            start=ob.start,
            end=ob.end,
            kind=ob.kind,  # type: ignore
            task_id=ob.task_id,
            rationale=ob.rationale or ""
        ))

    return DayPlan(plan_id=orm_plan.id, date=the_date, blocks=out_blocks, notes=dp.notes)


@app.post("/feedback")
def add_feedback(payload: dict, db: Session = Depends(get_session)):
    """
    payload: {
        "date": "YYYY-MM-DD",
        "plan_id": 1,
        "block_id": 10,
        "task_id": "t1",
        "block_type": "deep_work",
        "block_start": "2025-08-15T10:00:00",
        "outcome": 1,  # -1|0|1
        "notes": "felt great"
    }
    """
    # Minimal validation/coer
    fb = Feedback(
        date=date.fromisoformat(payload["date"]),
        plan_id=payload.get("plan_id"),
        block_id=payload.get("block_id"),
        task_id=payload.get("task_id"),
        block_type=payload.get("block_type"),
        block_start=(None if not payload.get("block_start") else
                     __import__("pandas").to_datetime(payload["block_start"]).to_pydatetime()),
        outcome=int(payload.get("outcome", 0)),
        notes=payload.get("notes", "")
    )
    db.add(fb)
    db.commit()
    return {"ok": True}


# # DEBUG: Return JSON on unexpected errors instead of HTML
# @app.exception_handler(Exception)
# async def catch_all(request, exc):
#     return JSONResponse(status_code=500, content={"error": str(exc)})