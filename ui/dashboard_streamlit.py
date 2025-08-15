import streamlit as st
import pandas as pd 
import requests
import datetime as dt
import altair as alt

st.set_page_config(page_title="AURA | Life Rhythm", layout="wide")

# HUD Header
st.markdown("""
<style>
.aura-card{background:linear-gradient(180deg,rgba(25,40,60,.6),rgba(10,13,18,.6)); 
border:1px solid #1f2a3a; border-radius:18px; padding:16px; box-shadow:0 0 24px rgba(99,230,190,.08);}
.aura-kicker{letter-spacing:.18em; color:#63E6BE; font-size:.75rem; text-transform:uppercase;}
.aura-title{font-size:1.8rem; margin:0}
</style>
<div class="aura-card">
  <div class="aura-kicker">A U R A</div>
  <h1 class="aura-title">Life Rhythm Optimizer</h1>
  <div>Align your day to your energy.</div>
</div>
""", unsafe_allow_html=True)


colL, colR = st.columns([2,1])
with colL:
    st.subheader("Inputs")
    day = st.date_input("Date", dt.date.today())
    chronotype = st.selectbox("Chronotype", ["lark", "neutral", "owl"], index=1)
    self_report = st.selectbox("Energy right now", ["low", "med", "high"], index=1)
    st.caption("Upload a CSV with columns: id, title, duration_min, priority, deadline (ISO), effort, location, tags")
    csv = st.file_uploader("Tasks CSV", type=["csv"])

with colR:
    st.subheader("Busy Slots (optional)")
    default_busy = pd.DataFrame([{
        "start": f"{dt.date.today()} 11:00:00",
        "end": f"{dt.date.today()} 12:00:00",
        "label": "Standup"
    }]).reset_index(drop=True)
    edit = st.checkbox("Edit default busy slot", value=False)
    if edit:
        busy_df = st.data_editor(default_busy, num_rows="dynamic")
    else:
        busy_df = default_busy
    busy_df = busy_df.reset_index(drop=True)

go = st.button("Generate Plan")

def _clean_tasks_df(raw_csv_file) -> list[dict]:
    df = pd.read_csv(raw_csv_file, keep_default_na=False, na_filter=False).reset_index(drop=True)

    # Ensure required cols exist
    cols = ["id","title","duration_min","priority","deadline","effort","location","tags"]
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    
    out = []
    for _, r in df.iterrows():
        # Deadline → None or ISO
        dl = (str(r["deadline"]).strip() if r["deadline"] != "" else "")
        try:
            deadline = pd.to_datetime(dl).isoformat() if dl else None
        except Exception:
            deadline = None
        
        # Tags → list[str]
        tags = r["tags"]
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        else:
            tags = []

        # Ints
        try:
            duration = int(float(r["duration_min"])) if str(r["duration_min"]).strip() else 0
        except Exception:
            duration = 0
        
        try:
            priority = int(float(r["priority"])) if str(r["priority"]).strip() else 2
        except Exception:
            priority = 2
        
        
        effort = str(r["effort"]).strip().lower() or "med"
        if effort not in {"low","med","high"}:effort = "med"
        location = str(r["location"]).strip().lower() or "any"
        if location not in {"home","office","outdoor","any"}: location = "any"

        out.append({
            "id": str(r["id"] if str(r["id"]).strip() else r["title"]),
            "title": str(r["title"]).strip(),
            "duration_min": duration,
            "priority": priority,
            "deadline": deadline,
            "effort": effort,
            "location": location,
            "tags": tags
        })
    
    return out


if go and csv:
    try:
        tasks = _clean_tasks_df(csv)

        busy = []
        for _, r in busy_df.iterrows():
            # Ensure string ISO datetimes
            s = pd.to_datetime(r["start"])
            e = pd.to_datetime(r["end"])
            busy.append({
                "start": s.isoformat(),
                "end": e.isoformat(),
                "label": r.get("label", "")
            })
        
        payload = {
            "date": str(day),
            "tasks": tasks,
            "busy": busy,
            "energy": {
                "date": str(day),
                "chronotype": chronotype,
                "self_report": self_report
            }
        }

        resp = requests.post("http://localhost:8000/plan", json=payload, timeout=30)

        # Helpful diagnostics
        st.caption(f"API status: {resp.status_code}")
        ct = resp.headers.get("content-type", "")
        if not ct.startswith("application/json"):
            # Show the first part of the response so we can see an error stack/HTML
            st.code(resp.text[:1500])
            st.stop()

        resp.raise_for_status()
        plan = resp.json()
        
        # Persist across reruns
        st.session_state["plan"] = plan

        # When rendering (both right after generate and on subsequent reruns)
        plan = st.session_state.get("plan")
        if plan:
            plan_id = plan.get("plan_id")
            df = pd.DataFrame([{
                "block_id": b.get("id"),
                "start": b["start"],
                "end": b["end"],
                "type": b["kind"],
                "task_id": b.get("task_id", ""),
                "why": b["rationale"]
            } for b in plan["blocks"]]).reset_index(drop=True)

            st.subheader("Today's Plan")
            st.dataframe(df, use_container_width=True)

            st.subheader("Feedback")
            for i, row in df.iterrows():
                c1, c2, c3 = st.columns([1,1,6])
                with c1:
                    up = st.button("👍", key=f"up{i}")
                with c2:
                    down = st.button("👎", key=f"down{i}")
                with c3:
                    note = st.text_input(f'Notes for block {row["block_id"] or ""}', key=f"note{i}", label_visibility="collapsed")
                if up or down:
                    outcome = 1 if up else -1
                    fb_payload = {
                        "date": str(day),
                        "plan_id": plan_id,
                        "block_id": int(row["block_id"]) if pd.notna(row["block_id"]) else None,
                        "task_id": row["task_id"] or None,
                        "block_type": row["type"],
                        "block_start": row["start"],
                        "outcome": outcome,
                        "notes": note
                    }
                    r = requests.post("http://localhost:8000/feedback", json=fb_payload, timeout=20)
                    st.toast("Feedback saved" if r.ok else f"Feedback error: {r.text}")

        # ---- Safe timeline w Altair ----
        if len(df):
            df_plot = df.copy().reset_index(drop=True)
            df_plot["start"] = pd.to_datetime(df_plot["start"])
            df_plot["end"] = pd.to_datetime(df_plot["end"])
            df_plot["mins"] = (df_plot["end"] - df_plot["start"]).dt.total_seconds()/60
            df_plot["label"] = df_plot["type"] + " • " + df_plot["task_id"].astype(str)

            chart = alt.Chart(df_plot).mark_bar().encode(
                x=alt.X("start:T", title="Time"),
                x2="end:T",
                y=alt.Y("label:N", sort=None, title="Block"),
                tooltip=["type", "task_id", "start", "end", "why"]
            )
            st.altair_chart(chart, use_container_width=True)
        else:
            st.info("No blocks generated for the current inputs.")
    except Exception as e:
        st.exception(e)
