import numpy as np
import pandas as pd 
from datetime import timedelta, date as _date
from sqlalchemy.orm import Session
from .orm import Feedback


# Adding tiny learning loop - helper that reads feedback via sqlalchemy
def _hour_buckets_from_feedback(db: Session, the_date: _date | None = None):
    # Fetch all feedback; can scope to recent N days if needed
    q = db.query(Feedback.block_start, Feedback.outcome)
    rows = q.all()
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["block_start", "outcome"])
    df = df.dropna(subset=["block_start"])
    if df.empty:
        return None
    df["ts"] = pd.to_datetime(df["block_start"])
    df["hour"] = df["ts"].dt.hour + df["ts"].dt.minute/60.0
    df["bucket"] = (df["hour"] * 2).round() / 2.0  # 30min buckets
    mod = df.groupby("bucket")["outcome"].mean().clip(-0.3, 0.3)  # cap
    return mod


def hourly_energy_series(day, energy_inputs, busy, start_hour=6, end_hour=22, db: Session | None = None):
    # 30min grid for the day
    idx = pd.date_range(f"{day} {start_hour:02d}:00", f"{day} {end_hour:02d}:00", freq="30min")

    # ----- Ensure plan NumPy array for math (to avoid mutable index issues) -----
    hours = idx.hour.values.astype(float) + idx.minute.values.astype(float) / 60.0

    peak = {"lark": 10, "neutral": 14, "owl": 17}.get(
        getattr(energy_inputs, "chronotype", None) or "neutral", 14
    )

    base = np.exp(-0.5 * ((hours - peak) / 2.0) ** 2).astype(float)

    mult = {"low": 0.7, "med": 1.0, "high": 1.15}.get(
        getattr(energy_inputs, "self_report", None) or "med", 1.0
    )

    base *= mult

    # Work w Series so we mutate values via .loc, not index
    s = pd.Series(base, index=idx, dtype=float)

    # Small dip after meetings: reduce next 60min after each busy end
    if busy:
        # Accept BusySlot objects or dicts with "end"
        for b in busy:
            b_end = getattr(b, "end", None)
            if b_end is None and isinstance(b, dict):
                b_end = b.get("end", None)
            if not b_end:
                continue
            b_end = pd.to_datetime(b_end)
            mask = (s.index >= b_end) & (s.index <= (b_end + timedelta(hours=1)))
            if mask.any():
                s.loc[mask] = s.loc[mask] * 0.85 # Mutate values safely

        # Normalize 0..1 (guard tiny span)
        span = float(s.max() - s.min())
        if span < 1e-9:
            s = s * 0.0
        else:
            s = (s - s.min() / (span + 1e-9))
        
        # Apply learned per-hour modifiers from feedback if any
        if db is not None:
            mods = _hour_buckets_from_feedback(db)
            if mods is not None and len(mods):
                buckets = (s.index.hour + s.index.minute/60.0)
                deltas = pd.Series(0.0, index=s.index)
                for bkt, m in mods.items():
                    mask = (abs(buckets - bkt) < 1e-6)
                    deltas.loc[mask] = float(m) * 0.2  # small influence
                s = (s * (1.0 + deltas)).clip(0, 1)
        
        return s


def slot_score_for_task(task, slot_start, slot_end, energy_series, weather_windows):
    # Avg energy inside the slot
    s = energy_series[(energy_series.index >= slot_start) & (energy_series.index < slot_end)]
    energy = s.mean() if len(s) else 0.0

    # Errand/exercise weather bonus if outdoor-friendly
    weather_bonus = 0.0
    if task.location in ("outdoor", "any"):
        for w in weather_windows or []:
            if w.start <= slot_start < w.end and w.precip_prob < 0.3 and 8 <= w.temp_c <= 28:
                weather_bonus = 0.1
                break
    
    # Priority weight (1=high)
    priority_weight = {1: 1.2, 2: 1.0, 3: 0.9}[task.priority]
    task_energy_pref = {"high": 1.0, "med": 0.9, "low": 0.8}[task.effort]

    return (energy * task_energy_pref + weather_bonus) * priority_weight
