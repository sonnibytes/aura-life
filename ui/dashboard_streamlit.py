import streamlit as st
import pandas as pd 
import requests
import datetime as dt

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

if go and csv:
    # tasks = pd.read_csv(csv)
    # # Cast optional cols if missing
    # for col in ["priority", "duration_min", "effort", "location", "tags"]:
    #     if col not in tasks.columns: tasks[col] = tasks.get(col, None)
    # tasks = tasks.fillna("").to_dict(orient="records")

    # Better csv handling
    df = pd.read_csv(csv, keep_default_na=False)  # keep blanks as ""
    needed = ["id","title","duration_min","priority","deadline","effort","location","tags"]
    for c in needed:
        if c not in df.columns:
            df[c] = ""

    def clean_row(r):
        # deadline: blank → None; otherwise ISO string
        dl = (r.get("deadline") or "").strip()
        deadline = None
        if dl:
            try:
                deadline = pd.to_datetime(dl).isoformat()
            except Exception:
                # leave as None; planner doesn't require it
                deadline = None

        # tags: "a, b, c" -> ["a","b","c"]
        tags = r.get("tags","")
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        elif pd.isna(tags):
            tags = []

        # ints
        duration = int(float(r.get("duration_min") or 0))
        priority = int(float(r.get("priority") or 2))

        effort = (r.get("effort") or "med").strip().lower()
        location = (r.get("location") or "any").strip().lower()

        return {
            "id": str(r.get("id") or r.get("title")),
            "title": str(r.get("title") or "").strip(),
            "duration_min": duration,
            "priority": priority,
            "deadline": deadline,          # None or ISO string
            "effort": effort if effort in {"low","med","high"} else "med",
            "location": location if location in {"home","office","outdoor","any"} else "any",
            "tags": tags
        }

    tasks = [clean_row(rec) for rec in df.to_dict(orient="records")]

    busy = []
    for _, r in busy_df.iterrows():
        busy.append({
            "start": str(pd.to_datetime(r["start"])),
            "end": str(pd.to_datetime(r["end"])),
            "label": r["label"]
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
    # plan = requests.post("http://localhost:8000/plan", json=payload, timeout=30).json()

    resp = requests.post("http://localhost:8000/plan", json=payload, timeout=30)

    # Helpful diagnostics
    st.caption(f"API status: {resp.status_code}")
    ct = resp.headers.get("content-type", "")
    if not ct.startswith("application/json"):
        # Show the first part of the response so we can see an error stack/HTML
        st.code(resp.text[:1200])
        st.stop()

    resp.raise_for_status()
    plan = resp.json()

    st.subheader("Today's Plan")
    df = pd.DataFrame([{
        "start": b["start"],
        "end": b["end"],
        "type": b["kind"],
        "task_id": b.get("task_id", ""),
        "why": b["rationale"]
    } for b in plan["blocks"]])
    st.dataframe(df, use_container_width=True)

    # Minimal timeline visualization
    try:
        df_plot = df.copy()
        df_plot["start"] = pd.to_datetime(df_plot["start"])
        df_plot["end"] = pd.to_datetime(df_plot["end"])
        df_plot["mins"] = (df_plot["end"] - df_plot["start"]).dt.total_seconds()/60
        st.bar_chart(df_plot.set_index("start")["mins"])
    except Exception as e:
        st.caption(f"Timeline render note: {e}")
