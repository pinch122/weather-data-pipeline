import requests
import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from config.config import API_KEY as CONFIG_API_KEY, CITY as CONFIG_CITY
except ModuleNotFoundError:
    CONFIG_API_KEY = None
    CONFIG_CITY = None

API_KEY = os.getenv("OPENWEATHER_API_KEY") or os.getenv("API_KEY") or CONFIG_API_KEY
CITY = os.getenv("CITY") or CONFIG_CITY or "Bangalore"

BASE_URL = "https://api.openweathermap.org/data/2.5/weather"
FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"

def fetch_weather(city: str | None = None):
    if not API_KEY:
        raise ValueError("OpenWeather API key not found. Set OPENWEATHER_API_KEY or API_KEY.")

    target_city = city or CITY

    params = {
        "q": target_city,
        "appid" : API_KEY
    }

    response = requests.get(BASE_URL,params=params)
    response.raise_for_status()
    return response.json()


def fetch_forecast(city: str | None = None):
    if not API_KEY:
        raise ValueError("OpenWeather API key not found. Set OPENWEATHER_API_KEY or API_KEY.")

    target_city = city or CITY

    params = {
        "q": target_city,
        "appid": API_KEY,
    }

    response = requests.get(FORECAST_URL, params=params)
    response.raise_for_status()
    return response.json()