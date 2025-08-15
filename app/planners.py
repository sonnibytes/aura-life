from datetime import datetime, timedelta, time
from .models import DayPlan, PlanBlock, Task, BusySlot, EnergyInputs
from .scoring import hourly_energy_series, slot_score_for_task


def carve_free_slots(day_start: datetime, day_end: datetime, busy: list[BusySlot]):
    """Return sorted non-overlapping free intervals within [day_start, day_end]."""
    blocks = sorted(busy, key=lambda b: b.start)
    cursor = day_start
    free = []

    for b in blocks:
        if b.start > cursor:
            free.append((cursor, min(b.start, day_end)))
        cursor = max(cursor, b.end)
    if cursor < day_end:
        free.append((cursor, day_end))
    return [(s, e) for s, e in free if (e - s).total_seconds() >= 5*60]


def split_slot(slot, minutes):
    s, e = slot
    use = min((e - s).seconds // 60, minutes)
    return (s, s + timedelta(minutes=use)), (s + timedelta(minutes=use), e)


def plan_day(date, tasks, busy, energy_inputs, weather, workday=(9,17), min_block=30, db=None):
    start = datetime.combine(date, time(hour=workday[0]))
    end = datetime.combine(date, time(hour=workday[1]))
    free = carve_free_slots(start, end, busy)

    energy = hourly_energy_series(date, energy_inputs, busy, db=db)
    # Sort tasks: high priority + earliest deadline first
    tasks_sorted = sorted(tasks, key=lambda t: (t.priority, t.deadline or datetime.max))

    plan_blocks: list[PlanBlock] = []

    for t in tasks_sorted:
        duration = t.duration_min
        best_idx, best_score = None, -1e9

        # Pick the best free slot
        for i, slot in enumerate(free):
            s, e = slot
            if (e - s).total_seconds() < min_block*60:
                continue
            # Evaluate a condidate clock at the start of the slot
            cand_end = s + timedelta(minutes=max(min_block, min(duration, (e - s).seconds//60)))
            score = slot_score_for_task(t, s, cand_end, energy, weather)
            if score > best_score:
                best_idx, best_score = i, score
        
        if best_idx is None:
            # no fit; leave for later refinement
            continue

        # Place the block at the start of the chosen slot
        s, e = free[best_idx]
        use_minutes = min(duration, (e - s).seconds//60)
        block_end = s + timedelta(minutes=use_minutes)
        rationale = f"Energy fit + priority {t.priority}; {use_minutes} min"
        plan_blocks.append(PlanBlock(start=s, end=block_end, kind="deep_work" if t.effort=="high" else "light_work", task_id=t.id, rationale=rationale))

        # Update free slot (consume from front)
        before, after = (s, block_end), (block_end, e)
        free.pop(best_idx)
        if (after[1] - after[0]).seconds >= min_block*60:
            free.insert(best_idx, after)
    
    # Add short breaks into remaining gaps
    for s, e in list(free):
        gap = (e - s).seconds // 60
        if gap >= 15:
            plan_blocks.append(PlanBlock(start=s, end=min(e, s+timedelta(minutes=15)), kind="break", rationale="Micro-break"))
    plan_blocks.sort(key=lambda b: b.start)
    return DayPlan(date=date, blocks=plan_blocks, notes="AURA Greedy v0.1")
