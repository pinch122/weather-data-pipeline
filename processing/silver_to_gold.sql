INSERT INTO gold_weather_daily (
    city,
    date,
    avg_temperature_c,
    max_temperature_c,
    min_temperature_c,
    avg_humidity,
    max_wind_speed,
    record_count
)
SELECT
    city,
    DATE(event_time) AS date,
    AVG(temperature_celsius),
    MAX(temperature_celsius),
    MIN(temperature_celsius),
    AVG(humidity),
    MAX(wind_speed),
    COUNT(*)
FROM silver_weather
WHERE event_time >
    COALESCE(
        (SELECT MAX(date) FROM gold_weather_daily),
        '1970-01-01'
    )
GROUP BY city, DATE(event_time)
ON CONFLICT (city, date)
DO UPDATE SET
    avg_temperature_c = EXCLUDED.avg_temperature_c,
    max_temperature_c = EXCLUDED.max_temperature_c,
    min_temperature_c = EXCLUDED.min_temperature_c,
    avg_humidity = EXCLUDED.avg_humidity,
    max_wind_speed = EXCLUDED.max_wind_speed,
    record_count = EXCLUDED.record_count;
