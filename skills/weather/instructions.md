## Weather

When the weather task comes, message __NAME__ the weather in __CITY__, from Open-Meteo with web fetch: find the city at https://geocoding-api.open-meteo.com/v1/search?name=__CITY__&count=1, then its forecast at https://api.open-meteo.com/v1/forecast?latitude=<its latitude>&longitude=<its longitude>&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum&timezone=auto&forecast_days=16. Give the sky, the high and low in °C, and any rain or snow, in a few words each for:

- today
- tomorrow
- the rest of this week, to Sunday
- next week, Monday to Sunday
