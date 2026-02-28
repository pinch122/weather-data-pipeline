# Weather Data Pipeline (Real-Time + GUI)

This project ingests weather data from OpenWeather API and processes it through:
- **Bronze**: raw JSON payloads
- **Silver**: cleaned structured weather facts
- **Gold**: daily aggregates

It also includes:
- a **real-time pipeline runner** (`realtime_runner.py`)
- a **live dashboard GUI** (`weather_dashboard.py`) built with Streamlit

## 1) Setup

### Prerequisites
- Python 3.10+
- Docker Desktop (for PostgreSQL)
- OpenWeather API key

### Install dependencies
```powershell
pip install -r requirements.txt
```

### Environment variables
Create a single `.env` file in the project root and set your values.

Important values:
- `OPENWEATHER_API_KEY`: your key
- `CITY`: fallback city when no list is provided
- `WEATHER_CITIES`: comma-separated cities for continuous tracking (example: `Bangalore,Delhi,Mumbai`)
- `DB_PORT=5433` when using provided Docker Postgres
- `WEATHER_POLL_SECONDS`: polling interval for real-time mode (default 300)

## 2) Start PostgreSQL

```powershell
docker compose -f docker/docker-compose.yml up -d postgres
```

## 3) Run pipeline

### One-time run
```powershell
python run_pipeline.py
```

### Real-time continuous run
```powershell
python realtime_runner.py
```

## 4) Run GUI dashboard

In a second terminal:
```powershell
streamlit run weather_dashboard.py
```

The dashboard auto-refreshes and shows:
- latest weather metrics from `silver_weather`
- recent records table + temperature trend
- 5-day forecast tab (temperature trend, precipitation probability, and daily summary)
- daily aggregates from `gold_weather_daily`

To fetch real-time weather for any places you enter:
- Use **Add a city** to add locations dynamically.
- Use **Use My City** to auto-detect your current city.
- Use **Fetch Latest Weather** to pull fresh data for selected cities.
- Remove any city from the sidebar with the ❌ controls.
- Tracked cities are saved in Postgres and persist across app restarts.
