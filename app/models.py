from pydantic import BaseModel
from datetime import datetime, date as _date
from typing import Optional, List, Literal

BlockType = Literal["deep_work", "light_work", "errand", "exercise", "break", "buffer"]

class Task(BaseModel):
    id: str
    title: str
    duration_min: int
    priority: Literal[1,2,3] = 2
    deadline: Optional[datetime] = None
    effort: Literal["low", "med", "high"] = "med"
    location: Literal["home", "office", "outdoor", "any"] = "any"
    tags: List[str] = []


class BusySlot(BaseModel):
    start: datetime
    end: datetime
    label: str


class WeatherWindow(BaseModel):
    start: datetime
    end: datetime
    precip_prob: float
    temp_c: float
    wind_mps: float


class EnergyInputs(BaseModel):
    date: _date
    sleep_hours: Optional[float] = None
    self_report: Optional[Literal["low","med","high"]] = "med"
    chronotype: Optional[Literal["lark", "neutral", "owl"]] = "neutral"


class PlanBlock(BaseModel):
    id: Optional[int] = None
    start: datetime
    end: datetime
    kind: BlockType
    task_id: Optional[str] = None
    rationale: str


class DayPlan(BaseModel):
    plan_id: Optional[int] = None
    date: _date
    blocks: List[PlanBlock]
    notes: str
