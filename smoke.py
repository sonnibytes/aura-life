# Quick API Sanity Test (bypasses streamlit)

import requests, datetime as dt

payload = {
  "date": str(dt.date.today()),
  "tasks": [
    {"id":"t1","title":"Implement feature X","duration_min":120,"priority":1,"deadline":None,"effort":"high","location":"home","tags":["code","deep"]},
    {"id":"t2","title":"Email replies","duration_min":30,"priority":2,"deadline":None,"effort":"low","location":"any","tags":["admin","inbox"]},
    {"id":"t3","title":"Write blog outline","duration_min":60,"priority":2,"deadline":None,"effort":"med","location":"home","tags":["content"]},
    {"id":"t4","title":"Grocery run","duration_min":45,"priority":3,"deadline":None,"effort":"med","location":"outdoor","tags":["errand"]}
  ],
  "busy": [{"start": f"{dt.date.today()} 11:00:00", "end": f"{dt.date.today()} 12:00:00", "label": "Standup"}],
  "energy": {"date": str(dt.date.today()), "chronotype":"neutral","self_report":"med"}
}
r = requests.post("http://localhost:8000/plan", json=payload, timeout=30)
print("status:", r.status_code, r.headers.get("content-type"))
print(r.text[:600])