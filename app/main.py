from fastapi import FastAPI
from datetime import date, datetime
from .models import DayPlan, Task, BusySlot, EnergyInputs
from .planners import plan_day


app = FastAPI(title="AURA Life Rhythm API")

@app.post("/plan", response_model=DayPlan)
def make_plan(payload: dict):
    the_date = date.fromisoformat(payload["date"])
    tasks = [Task(**t) for t in payload.get("tasks", [])]
    busy = [BusySlot(**b) for b in payload.get("busy", [])]
    energy = EnergyInputs(**payload.get("energy", {"date": str(the_date)}))
    weather = payload.get("weather", [])
    return plan_day(the_date, tasks, busy, energy, weather)