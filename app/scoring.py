import numpy as np
import pandas as pd 
from datetime import timedelta


def hourly_energy_series(day, energy_inputs, busy, start_hour=6, end_hour=22):
    idx = pd.date_range(f"{day} {start_hour:02d}:00", f"{day} {end_hour:02d}:00", freq="30min")
    hours = idx.hour + idx.minute/60
    peak = {"lark": 10, "neutral": 14, "owl": 17}[energy_inputs.chronotype or "neutral"]

    base = np.exp(-0.5*((hours-peak)/2.0)**2)
    mult = {"low": 0.7, "med": 1.0, "high": 1.15}[energy_inputs.self_report or "med"]
    base *= mult

    # Small dip after meetings
    for b in busy:
        after = (idx >= b.end) & (idx <= (b.end + timedelta(hours=1)))
        base[after] *= 0.85

    # Normalize
    s = (base - base.min()) / (base.max() - base.min() + 1e-9)
    return pd.Series(s, index=idx)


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
