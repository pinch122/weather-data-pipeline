from datetime import datetime
import os

import pandas as pd
import requests
import streamlit as st

from database.db_connection import get_connection
from ingestion.weather_api_client import fetch_forecast
from run_pipeline import run_pipeline


st.set_page_config(page_title="Weather Live Dashboard", page_icon="🌦️", layout="wide")


def query_dataframe(query: str, params: tuple) -> pd.DataFrame:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
    return pd.DataFrame(rows, columns=columns)


def execute_statement(query: str, params: tuple = ()) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
        conn.commit()


def ensure_tracked_cities_table() -> None:
    execute_statement(
        """
        CREATE TABLE IF NOT EXISTS app_tracked_cities (
            city TEXT PRIMARY KEY,
            created_at TIMESTAMP DEFAULT NOW()
        )
        """
    )


def load_persisted_cities() -> list[str]:
    df = query_dataframe(
        """
        SELECT city
        FROM app_tracked_cities
        ORDER BY created_at ASC
        """,
        (),
    )
    if df.empty:
        return []
    return [str(city) for city in df["city"].tolist()]


def persist_city(city: str) -> None:
    execute_statement(
        """
        INSERT INTO app_tracked_cities (city)
        VALUES (%s)
        ON CONFLICT (city) DO NOTHING
        """,
        (city,),
    )


def remove_persisted_city(city: str) -> None:
    execute_statement(
        "DELETE FROM app_tracked_cities WHERE city = %s",
        (city,),
    )


def read_latest_silver(limit: int = 30) -> pd.DataFrame:
    query = """
        SELECT
            city,
            temperature_celsius,
            humidity,
            pressure,
            weather_description,
            wind_speed,
            event_time,
            ingestion_time
        FROM silver_weather
        ORDER BY ingestion_time DESC
        LIMIT %s
    """
    return query_dataframe(query, (limit,))


def read_latest_per_city(cities: list[str]) -> pd.DataFrame:
    if not cities:
        return pd.DataFrame()

    query = """
        SELECT DISTINCT ON (city)
            city,
            temperature_celsius,
            humidity,
            pressure,
            weather_description,
            wind_speed,
            event_time,
            ingestion_time
        FROM silver_weather
        WHERE city = ANY(%s)
        ORDER BY city, ingestion_time DESC
    """
    return query_dataframe(query, (cities,))


def read_gold_daily(limit: int = 30) -> pd.DataFrame:
    query = """
        SELECT
            city,
            date,
            avg_temperature_c,
            max_temperature_c,
            min_temperature_c,
            avg_humidity,
            max_wind_speed,
            record_count
        FROM gold_weather_daily
        ORDER BY date DESC
        LIMIT %s
    """
    return query_dataframe(query, (limit,))


def pick_weather_emoji(description: str) -> str:
    text = description.lower()
    if "thunder" in text:
        return "⛈️"
    if "rain" in text or "drizzle" in text:
        return "🌧️"
    if "snow" in text:
        return "❄️"
    if "mist" in text or "fog" in text or "haze" in text:
        return "🌫️"
    if "cloud" in text:
        return "☁️"
    return "☀️"


def parse_city_input(raw_value: str) -> list[str]:
    unique_cities: list[str] = []
    seen: set[str] = set()
    for city in raw_value.split(","):
        clean_city = city.strip()
        if not clean_city:
            continue
        key = clean_city.lower()
        if key in seen:
            continue
        seen.add(key)
        unique_cities.append(clean_city)
    return unique_cities


def detect_city_by_ip() -> str | None:
    try:
        response = requests.get(
            "http://ip-api.com/json/?fields=status,city",
            timeout=5,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("status") == "success" and payload.get("city"):
            return str(payload["city"]).strip()
    except Exception:
        return None
    return None


def build_forecast_dataframe(city: str) -> pd.DataFrame:
    payload = fetch_forecast(city)
    records = []

    for item in payload.get("list", []):
        records.append(
            {
                "datetime": pd.to_datetime(item["dt_txt"]),
                "temp_c": float(item["main"]["temp"]) - 273.15,
                "humidity": int(item["main"]["humidity"]),
                "description": str(item["weather"][0]["description"]).title(),
                "precip_prob": float(item.get("pop", 0.0)) * 100.0,
            }
        )

    return pd.DataFrame(records)


def summarize_daily_forecast(forecast_df: pd.DataFrame) -> pd.DataFrame:
    if forecast_df.empty:
        return pd.DataFrame()

    temp_summary = (
        forecast_df.assign(date=forecast_df["datetime"].dt.date)
        .groupby("date", as_index=False)
        .agg(
            min_temp_c=("temp_c", "min"),
            max_temp_c=("temp_c", "max"),
            avg_humidity=("humidity", "mean"),
        )
    )

    midday_rows = (
        forecast_df.assign(date=forecast_df["datetime"].dt.date)
        .assign(hour_diff=(forecast_df["datetime"].dt.hour - 12).abs())
        .sort_values(["date", "hour_diff"])
        .drop_duplicates(subset=["date"], keep="first")
        [["date", "description"]]
    )

    daily_df = temp_summary.merge(midday_rows, on="date", how="left")
    daily_df = daily_df.sort_values("date").head(5)
    return daily_df


def classify_temperature(temp_c: float) -> str:
    if temp_c >= 35:
        return "🔥 Hot"
    if temp_c >= 28:
        return "🌤️ Warm"
    if temp_c >= 20:
        return "🌥️ Mild"
    if temp_c >= 12:
        return "🧥 Cool"
    return "🥶 Cold"


def style_temp_band(value: str) -> str:
    if "Hot" in value:
        return "background-color: rgba(255, 99, 71, 0.22);"
    if "Warm" in value:
        return "background-color: rgba(255, 165, 0, 0.22);"
    if "Mild" in value:
        return "background-color: rgba(154, 205, 50, 0.22);"
    if "Cool" in value:
        return "background-color: rgba(100, 149, 237, 0.22);"
    if "Cold" in value:
        return "background-color: rgba(70, 130, 180, 0.28);"
    return ""


def initialize_tracked_cities() -> None:
    ensure_tracked_cities_table()

    persisted = load_persisted_cities()
    if persisted:
        st.session_state["tracked_cities_list"] = persisted
        return

    env_cities = os.getenv("WEATHER_CITIES", "")
    parsed_cities = parse_city_input(env_cities)
    if not parsed_cities:
        fallback_city = os.getenv("CITY", "Bangalore")
        parsed_cities = [fallback_city]

    for city in parsed_cities:
        persist_city(city)
    st.session_state["tracked_cities_list"] = parsed_cities


def render_dashboard() -> None:
    st.title("Weather Now")
    st.caption("Live local conditions and trends powered by your real-time weather pipeline")
    initialize_tracked_cities()

    st.sidebar.header("App Settings")
    refresh_seconds = st.sidebar.slider(
        "Refresh every (seconds)", min_value=5, max_value=120, value=15, step=5
    )
    st.sidebar.subheader("Tracked Locations")
    new_city = st.sidebar.text_input("Add a city", "").strip()
    col_add, col_detect = st.sidebar.columns(2)
    with col_add:
        if st.button("Add", use_container_width=True):
            if new_city:
                current = st.session_state["tracked_cities_list"]
                if new_city.lower() not in {city.lower() for city in current}:
                    persist_city(new_city)
                    current.append(new_city)
                    st.session_state["tracked_cities_list"] = current
                    st.rerun()
    with col_detect:
        if st.button("Use My City", use_container_width=True):
            detected_city = detect_city_by_ip()
            if not detected_city:
                st.sidebar.warning("Could not detect location right now.")
            else:
                current = st.session_state["tracked_cities_list"]
                if detected_city.lower() not in {city.lower() for city in current}:
                    persist_city(detected_city)
                    current.append(detected_city)
                    st.session_state["tracked_cities_list"] = current
                st.sidebar.success(f"Added {detected_city}")
                st.rerun()

    if st.session_state["tracked_cities_list"]:
        st.sidebar.caption("Remove a city")
        for city in st.session_state["tracked_cities_list"]:
            if st.sidebar.button(f"❌ {city}", key=f"remove_{city}", use_container_width=True):
                remove_persisted_city(city)
                st.session_state["tracked_cities_list"] = [
                    item for item in st.session_state["tracked_cities_list"] if item.lower() != city.lower()
                ]
                st.rerun()

    selected_cities = st.sidebar.multiselect(
        "Cities to fetch now",
        options=st.session_state["tracked_cities_list"],
        default=st.session_state["tracked_cities_list"],
    )

    if st.sidebar.button("Fetch Latest Weather", type="primary"):
        if not selected_cities:
            st.sidebar.warning("Select at least one city.")
        else:
            with st.spinner("Fetching latest weather..."):
                exit_code = run_pipeline(cities=selected_cities)
            if exit_code == 0:
                st.sidebar.success("Latest weather fetched successfully.")
                st.rerun()
            else:
                st.sidebar.error("Fetch failed. Check API key and city names.")

    city_filter = st.sidebar.selectbox(
        "Filter displayed city",
        options=["All"] + st.session_state["tracked_cities_list"],
        index=0,
    )
    silver_limit = st.sidebar.slider("Recent observations", min_value=20, max_value=300, value=120, step=20)
    gold_limit = st.sidebar.slider("Daily summary rows", min_value=10, max_value=180, value=90, step=10)

    left_info, right_info = st.columns([3, 2])
    with left_info:
        st.caption(f"Last refresh: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    with right_info:
        st.caption(f"Updates every {refresh_seconds}s")

    silver_df = read_latest_silver(limit=silver_limit)
    gold_df = read_gold_daily(limit=gold_limit)
    latest_by_city_df = read_latest_per_city(st.session_state["tracked_cities_list"])

    if city_filter != "All":
        silver_df = silver_df[silver_df["city"].str.lower() == city_filter.lower()]
        gold_df = gold_df[gold_df["city"].str.lower() == city_filter.lower()]

    overview_tab, trends_tab, forecast_tab, data_tab = st.tabs(["Now", "Trends", "Forecast", "History"])

    if silver_df.empty:
        st.warning("No live weather data yet. Run ingestion to populate recent observations.")
    else:
        latest = silver_df.iloc[0]
        weather_emoji = pick_weather_emoji(str(latest["weather_description"]))
        metric_1, metric_2, metric_3, metric_4, metric_5 = st.columns(5)
        metric_1.metric("Location", str(latest["city"]))
        metric_2.metric("Temperature", f"{latest['temperature_celsius']:.1f} °C")
        metric_3.metric("Humidity", f"{int(latest['humidity'])} %")
        metric_4.metric("Wind Speed", f"{latest['wind_speed']:.1f} m/s")
        metric_5.metric("Pressure", f"{int(latest['pressure'])} hPa")

        with overview_tab:
            top_left, top_right = st.columns([2, 1])
            with top_left:
                st.subheader("Current Conditions")
                st.markdown(
                    f"### {weather_emoji} {str(latest['weather_description']).title()}"
                )
                st.write(f"Observed at: {latest['event_time']}")
                st.write(f"Last updated: {latest['ingestion_time']}")
            with top_right:
                st.subheader("Data Snapshot")
                st.metric("Live observations", len(silver_df))
                st.metric("Daily summaries", len(gold_df))

            st.subheader("Tracked City Snapshots")
            if latest_by_city_df.empty:
                st.info("No recent observation found for tracked cities yet.")
            else:
                card_columns = st.columns(3)
                for index, row in latest_by_city_df.sort_values("city").reset_index(drop=True).iterrows():
                    emoji = pick_weather_emoji(str(row["weather_description"]))
                    col = card_columns[index % 3]
                    with col:
                        st.markdown(
                            "\n".join(
                                [
                                    f"### {emoji} {row['city']}",
                                    f"**{row['temperature_celsius']:.1f} °C**",
                                    f"{str(row['weather_description']).title()}",
                                    f"Humidity: {int(row['humidity'])}%",
                                    f"Wind: {row['wind_speed']:.1f} m/s",
                                ]
                            )
                        )

        chart_df = silver_df.copy()
        chart_df["ingestion_time"] = pd.to_datetime(chart_df["ingestion_time"])
        chart_df = chart_df.sort_values("ingestion_time")

        with trends_tab:
            trend_left, trend_right = st.columns(2)
            with trend_left:
                st.subheader("Temperature Over Time")
                st.line_chart(
                    chart_df,
                    x="ingestion_time",
                    y="temperature_celsius",
                    width="stretch",
                )
            with trend_right:
                st.subheader("Humidity Over Time")
                st.area_chart(
                    chart_df,
                    x="ingestion_time",
                    y="humidity",
                    width="stretch",
                )

        with forecast_tab:
            st.subheader("5-Day Forecast")
            forecast_city_options = st.session_state["tracked_cities_list"]
            default_forecast_city = str(latest["city"])
            default_index = 0
            if default_forecast_city in forecast_city_options:
                default_index = forecast_city_options.index(default_forecast_city)

            forecast_city = st.selectbox(
                "Forecast city",
                options=forecast_city_options,
                index=default_index,
                key="forecast_city",
            )

            try:
                forecast_df = build_forecast_dataframe(forecast_city)
                if forecast_df.empty:
                    st.info("Forecast data is currently unavailable.")
                else:
                    chart_left, chart_right = st.columns(2)
                    with chart_left:
                        st.caption("Temperature (next 5 days)")
                        st.line_chart(
                            forecast_df,
                            x="datetime",
                            y="temp_c",
                            width="stretch",
                        )
                    with chart_right:
                        st.caption("Precipitation Probability (%)")
                        st.area_chart(
                            forecast_df,
                            x="datetime",
                            y="precip_prob",
                            width="stretch",
                        )

                    rain_df = forecast_df[forecast_df["precip_prob"] >= 20.0].copy().head(10)
                    if not rain_df.empty:
                        st.caption("Likely rain windows")
                        rain_df = rain_df.rename(
                            columns={
                                "datetime": "Date/Time",
                                "precip_prob": "Rain Chance (%)",
                                "description": "Conditions",
                            }
                        )
                        rain_df["Rain Chance (%)"] = rain_df["Rain Chance (%)"].round(0)
                        st.dataframe(
                            rain_df[["Date/Time", "Rain Chance (%)", "Conditions"]],
                            width="stretch",
                            hide_index=True,
                        )

                    daily_forecast_df = summarize_daily_forecast(forecast_df)
                    if not daily_forecast_df.empty:
                        display_df = daily_forecast_df.copy()
                        display_df["condition_icon"] = display_df["description"].map(pick_weather_emoji)
                        display_df["temp_band"] = display_df["max_temp_c"].map(classify_temperature)
                        display_df = display_df.rename(
                            columns={
                                "date": "Date",
                                "condition_icon": "Icon",
                                "description": "Expected Conditions",
                                "min_temp_c": "Min Temp (°C)",
                                "max_temp_c": "Max Temp (°C)",
                                "avg_humidity": "Avg Humidity (%)",
                                "temp_band": "Feels Like",
                            }
                        )
                        display_df = display_df[
                            [
                                "Date",
                                "Icon",
                                "Expected Conditions",
                                "Min Temp (°C)",
                                "Max Temp (°C)",
                                "Avg Humidity (%)",
                                "Feels Like",
                            ]
                        ]
                        display_df["Min Temp (°C)"] = display_df["Min Temp (°C)"].round(1)
                        display_df["Max Temp (°C)"] = display_df["Max Temp (°C)"].round(1)
                        display_df["Avg Humidity (%)"] = display_df["Avg Humidity (%)"].round(0)

                        styled_forecast = display_df.style.map(style_temp_band, subset=["Feels Like"])

                        st.dataframe(
                            styled_forecast,
                            width="stretch",
                            hide_index=True,
                        )
            except Exception as exc:
                st.warning(f"Could not load forecast for {forecast_city}: {exc}")

        with data_tab:
            st.subheader("Recent Observations")
            st.dataframe(
                silver_df,
                width="stretch",
                hide_index=True,
            )

            st.subheader("Daily Forecast-Style Summary")
            if gold_df.empty:
                st.info("No daily summary data available yet.")
            else:
                st.dataframe(gold_df, width="stretch", hide_index=True)

    if silver_df.empty:
        st.subheader("Daily Forecast-Style Summary")
        if gold_df.empty:
            st.info("No daily summary data available yet.")
        else:
            st.dataframe(gold_df, width="stretch", hide_index=True)

    st.markdown(
        f"""
        <script>
        setTimeout(function() {{
            window.location.reload();
        }}, {refresh_seconds * 1000});
        </script>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_dashboard()