import requests
from datetime import datetime, timedelta
from ..models import WeatherWindow


def get_weather_windows(lat: float, lon: float, date_str: str):
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={lat}&longitude={lon}&hourly=temperature_2m,precipitation_probability,wind_speed_10m"
           f"&start_date={date_str}&end_date={date_str}")
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    j = r.json()
    times = [datetime.fromisoformat(t) for t in j["hourly"]["time"]]
    temps = j["hourly"]["temperature_2m"]
    precip = j["hourly"]["precipitation_probability"]
    wind = j["hourly"]["wind_speed_10m"]

    windows = []
    for t, temp, p, w in zip(times, temps, precip, wind):
        windows.append(WeatherWindow(start=t, end=t+timedelta(hours=1), precip_prob=p/100.0, temp_c=temp, wind_mps=w/3.6))
    
    return windows
