CREATE TABLE IF NOT EXISTS bronze_weather (
    id SERIAL PRIMARY KEY,
    city TEXT,
    ingestion_time TIMESTAMP,
    raw_payload JSONB
);

CREATE TABLE IF NOT EXISTS silver_weather (
    id SERIAL PRIMARY KEY,
    city TEXT NOT NULL,
    temperature_celsius FLOAT,
    humidity INT,
    pressure INT,
    weather_description TEXT,
    wind_speed FLOAT,
    event_time TIMESTAMP,
    ingestion_time TIMESTAMP
);

CREATE TABLE IF NOT EXISTS gold_weather_daily (
    city TEXT,
    date DATE,
    avg_temperature_c FLOAT,
    max_temperature_c FLOAT,
    min_temperature_c FLOAT,
    avg_humidity FLOAT,
    max_wind_speed FLOAT,
    record_count INT,
    PRIMARY KEY (city, date)
);
