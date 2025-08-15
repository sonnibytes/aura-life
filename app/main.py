from fastapi import FastAPI
from datetime import date
from .models import DayPlan, Task, BusySlot, EnergyInputs
from .planners import plan_day
from .db import insert_feedback
from fastapi.responses import JSONResponse


app = FastAPI(title="AURA Life Rhythm API")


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
def make_plan(payload: dict):
    the_date = date.fromisoformat(payload["date"])
    tasks = [coerce_task(t) for t in payload.get("tasks", [])]
    busy = [BusySlot(**b) for b in payload.get("busy", [])]
    energy = EnergyInputs(**payload.get("energy", {"date": str(the_date)}))
    weather = payload.get("weather", [])
    return plan_day(the_date, tasks, busy, energy, weather)


@app.post("/feedback")
def add_feedback(payload: dict):
    # payload: {date, task_id, bloack_start, block_type, outcome: -1|0|1, notes?}
    insert_feedback(payload)
    return {"ok": True}


# DEBUG: Return JSON on unexpected errors instead of HTML
@app.exception_handler(Exception)
async def catch_all(request, exc):
    return JSONResponse(status_code=500, content={"error": str(exc)})