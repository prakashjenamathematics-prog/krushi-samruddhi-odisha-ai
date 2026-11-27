import datetime as dt
import json
import time
import urllib.request
from typing import Any

from sqlalchemy import text

from config import Config
from database import engine

# WMO Weather interpretation codes mapped to English & Odia
WMO_CONDITIONS = {
    0: ("Clear Sky", "ପରିଷ୍କାର ଆକାଶ"),
    1: ("Mainly Clear", "ମୁଖ୍ୟତଃ ପରିଷ୍କାର"),
    2: ("Partly Cloudy", "ଆଂଶିକ ମେଘୁଆ"),
    3: ("Overcast", "ସମ୍ପୂର୍ଣ୍ଣ ମେଘୁଆ"),
    45: ("Foggy", "କୁହୁଡ଼ି"),
    48: ("Depositing Fog", "ଘନ କୁହୁଡ଼ି"),
    51: ("Light Drizzle", "ହାଲୁକା ଝିପିଝିପି ବର୍ଷା"),
    53: ("Moderate Drizzle", "ମଧ୍ୟମ ଝିପିଝିପି ବର୍ଷା"),
    55: ("Dense Drizzle", "ଘନ ଝିପିଝିପି ବର୍ଷା"),
    61: ("Slight Rain", "ହାଲୁକା ବର୍ଷା"),
    63: ("Moderate Rain", "ମଧ୍ୟମ ବର୍ଷା"),
    65: ("Heavy Rain", "ପ୍ରବଳ ବର୍ଷା"),
    71: ("Slight Snow", "ହାଲୁକା ତୁଷାରପାତ"),
    80: ("Rain Showers", "ଅସରାଏ ବର୍ଷା"),
    81: ("Moderate Showers", "ମଧ୍ୟମ ବର୍ଷା"),
    82: ("Violent Rain Showers", "ଅତି ପ୍ରବଳ ବର୍ଷା"),
    95: ("Thunderstorm", "ଘଡ଼ଘଡ଼ି ସହ ବର୍ଷା"),
    96: ("Thunderstorm with Hail", "ଘଡ଼ଘଡ଼ି ଓ କୁଆପଥର ବର୍ଷା"),
    99: ("Severe Thunderstorm", "ତୀବ୍ର କାଳବୈଶାଖୀ / ଘଡ଼ଘଡ଼ି"),
}

COMPASS_SECTORS = [
    "N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW",
]

_GRID_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


def decode_wmo(code: Any) -> tuple[str, str]:
    try:
        c = int(code)
    except Exception:
        return ("Unknown", "ଅଜଣା")
    return WMO_CONDITIONS.get(c, ("Cloudy / Variable", "ମେଘୁଆ ପାଗ"))


def degrees_to_cardinal(deg: Any) -> str:
    try:
        d = float(deg) % 360.0
        idx = int((d + 11.25) // 22.5) % 16
        return COMPASS_SECTORS[idx]
    except Exception:
        return "—"


def generate_agricultural_weather_insights(current: dict, forecast_days: list[dict]) -> list[dict]:
    """
    Scientifically justified agro-meteorological thresholds (IMD & OUAT Odisha guidelines):
      - Heavy Rainfall Risk: 24h rainfall >= 64.5 mm (IMD Heavy Rain criterion)
      - High Wind / Lodging Risk: Wind gusts >= 40 km/h or sustained wind >= 30 km/h
      - Heat Stress Risk: Max temperature >= 38.0 °C (spikelet sterility / evapotranspiration surge)
      - High Humidity Fungal/Blast Risk: Relative humidity >= 85% with temp 20-32 °C
      - Dry Spell / Potential Water Stress: Next 5-day cumulative rain < 5 mm and max temp >= 32 °C
    """
    insights = []
    rain_today = float(current.get("rainfall") or 0.0)
    temp_now = float(current.get("temperature") or 0.0)
    humidity = float(current.get("humidity") or 0.0)
    wind_speed = float(current.get("wind_speed") or 0.0)
    wind_gusts = float(current.get("wind_gusts") or 0.0)
    rain_5d = sum(float(d.get("rainfall_mm") or 0.0) for d in forecast_days[:5])
    max_temp_5d = max([float(d.get("temp_max") or temp_now) for d in forecast_days[:5]] or [temp_now])

    if rain_today >= 64.5 or any(float(d.get("rainfall_mm") or 0.0) >= 64.5 for d in forecast_days[:3]):
        insights.append({
            "category": "Heavy rainfall",
            "severity": "High",
            "threshold_basis": "IMD Heavy Rainfall criterion (>= 64.5 mm / 24h)",
            "title_en": "Heavy Rainfall & Waterlogging Risk",
            "title_or": "ପ୍ରବଳ ବର୍ଷା ଏବଂ ଜଳବନ୍ଦୀ ଆଶଙ୍କା",
            "advisory_en": "Keep bund drainage channels open in low-lying paddy and vegetable plots; postpone top-dress fertilizer or foliar spray until rain subsides.",
            "advisory_or": "ତଳିଆ ଧାନ ଓ ପନିପରିବା ଜମିରୁ ଜଳ ନିଷ୍କାସନ ନାଳ ଖୋଲା ରଖନ୍ତୁ; ବର୍ଷା କମିବା ପର୍ଯ୍ୟନ୍ତ ସାର କିମ୍ବା ଔଷଧ ସିଞ୍ଚନ ସ୍ଥଗିତ ରଖନ୍ତୁ।",
        })

    if wind_gusts >= 40.0 or wind_speed >= 30.0:
        insights.append({
            "category": "High wind",
            "severity": "High" if wind_gusts >= 55.0 else "Medium",
            "threshold_basis": "OUAT Crop Lodging & Spray Drift threshold (Wind >= 30 km/h or Gusts >= 40 km/h)",
            "title_en": "Strong Wind / Crop Lodging & Spray Drift Alert",
            "title_or": "ତୀବ୍ର ପବନ — ଫସଲ ଶୋଇପଡ଼ିବା ଓ ସିଞ୍ଚନ ସତର୍କତା",
            "advisory_en": "Avoid foliar pesticide/urea spraying during gusty winds to prevent drift; stake tall vegetable and banana crops.",
            "advisory_or": "ତୀବ୍ର ପବନ ସମୟରେ ଔଷଧ ସିଞ୍ଚନ କରନ୍ତୁ ନାହିଁ ଏବଂ ଉଚ୍ଚ ପନିପରିବା କିମ୍ବା କଦଳୀ ଗଛକୁ ସାହାରା ଦିଅନ୍ତୁ।",
        })

    if max_temp_5d >= 38.0:
        insights.append({
            "category": "High temperature",
            "severity": "High" if max_temp_5d >= 40.0 else "Medium",
            "threshold_basis": "OUAT Crop Heat Stress threshold (Tmax >= 38.0 °C)",
            "title_en": "Crop Heat Stress Advisory",
            "title_or": "ଅଧିକ ତାପମାତ୍ରା ଜନିତ ଫସଲ ଚାପ ସୂଚନା",
            "advisory_en": "Schedule irrigation during early morning or evening hours to minimize evaporative loss and protect flowering crops from thermal stress.",
            "advisory_or": "ବାଷ୍ପୀଭବନ କମାଇବା ପାଇଁ ସକାଳ କିମ୍ବା ସନ୍ଧ୍ୟା ସମୟରେ ଜଳସେଚନ କରନ୍ତୁ।",
        })

    if humidity >= 85.0 and 20.0 <= temp_now <= 32.0:
        insights.append({
            "category": "Agricultural weather risk",
            "severity": "Medium",
            "threshold_basis": "High Relative Humidity (>= 85%) & Warm Canopy (20-32 °C) conducive to Rice Blast / Sheath Blight",
            "title_en": "High Humidity — Monitor for Fungal Leaf Diseases",
            "title_or": "ଅଧିକ ଆର୍ଦ୍ରତା — ପତ୍ର ରୋଗ ପ୍ରତି ସତର୍କ ରୁହନ୍ତୁ",
            "advisory_en": "Humid canopy conditions favor blast and blight pathogens. Inspect lower leaves regularly and avoid excessive nitrogen top-dressing.",
            "advisory_or": "ଅଧିକ ଆର୍ଦ୍ରତା ଯୋଗୁଁ ଧାନର ମହିଷା (Blast) ଓ ପତ୍ର ପୋଡ଼ା ରୋଗ ହୋଇପାରେ; ନିୟମିତ କ୍ଷେତ ନିରୀକ୍ଷଣ କରନ୍ତୁ ଏବଂ ଅତ୍ୟଧିକ ୟୁରିଆ ପ୍ରୟୋଗ ଏଡ଼ାନ୍ତୁ।",
        })

    if rain_5d < 5.0 and max_temp_5d >= 32.0:
        insights.append({
            "category": "Water stress",
            "severity": "Medium",
            "threshold_basis": "5-day forecast rainfall < 5.0 mm with Tmax >= 32.0 °C",
            "title_en": "Dry Spell Ahead — Plan Supplementary Irrigation",
            "title_or": "ଆଗାମୀ ଶୁଖିଲା ପାଗ — ଅତିରିକ୍ତ ଜଳସେଚନ ଯୋଜନା କରନ୍ତୁ",
            "advisory_en": "Minimal rainfall (< 5 mm) is forecast over the next 5 days. Conserve field moisture and apply light lifesaving irrigation if soil cracks appear.",
            "advisory_or": "ଆଗାମୀ ୫ ଦିନରେ ବର୍ଷା ସମ୍ଭାବନା କମ୍ ଅଛି; ମାଟିର ଆର୍ଦ୍ରତା ସଂରକ୍ଷଣ କରନ୍ତୁ ଏବଂ ଆବଶ୍ୟକ ହେଲେ ହାଲୁକା ଜଳସେଚନ ଦିଅନ୍ତୁ।",
        })

    if not insights:
        insights.append({
            "category": "Favorable conditions",
            "severity": "Low",
            "threshold_basis": "Parameters within normal Odisha agro-meteorological range",
            "title_en": "Normal Agro-Weather Conditions",
            "title_or": "ସ୍ୱାଭାବିକ କୃଷି ପାଣିପାଗ ସ୍ଥିତି",
            "advisory_en": "Current temperature, wind, humidity, and precipitation are within normal bounds for seasonal field operations.",
            "advisory_or": "ବର୍ତ୍ତମାନର ତାପମାତ୍ରା, ପବନ, ଆର୍ଦ୍ରତା ଓ ବର୍ଷା ଚାଷ କାର୍ଯ୍ୟ ପାଇଁ ଅନୁକୂଳ ଅଛି।",
        })

    return insights


def get_village_geo(village_id: int) -> dict | None:
    with engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code, v.census_code,
                       v.latitude, v.longitude,
                       gp.gp_id, gp.gp_name_en, gp.gp_name_or,
                       b.block_id, b.block_name_en, b.block_name_or,
                       d.district_id, d.district_name_en, d.district_name_or,
                       d.latitude AS district_lat, d.longitude AS district_lon
                FROM villages v
                INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                INNER JOIN blocks b ON gp.block_id = b.block_id
                INNER JOIN districts d ON b.district_id = d.district_id
                WHERE v.village_id = :vid
            """),
            {"vid": int(village_id)},
        ).mappings().first()
    return dict(row) if row else None


def _build_current_telemetry(cur_raw: dict, t_min_today: Any, t_max_today: Any, sunrise_today: str | None, sunset_today: str | None) -> dict:
    cond_en, cond_or = decode_wmo(cur_raw.get("weather_code", 0))
    wind_kmh = cur_raw.get("wind_speed_10m")
    wind_ms = round(float(wind_kmh) / 3.6, 2) if wind_kmh is not None else None
    wind_dir = cur_raw.get("wind_direction_10m")
    soil_m = cur_raw.get("soil_moisture_0_to_1cm")
    soil_m_pct = round(float(soil_m) * 100.0, 1) if soil_m is not None else None

    return {
        "temperature": cur_raw.get("temperature_2m"),
        "environmental_air_temp_c": cur_raw.get("temperature_2m"),
        "temp_min": t_min_today,
        "temp_max": t_max_today,
        "feels_like": cur_raw.get("apparent_temperature"),
        "dew_point_c": cur_raw.get("dew_point_2m"),
        "soil_temp_0cm_c": cur_raw.get("soil_temperature_0cm"),
        "soil_moisture_m3m3": soil_m,
        "soil_moisture_pct": soil_m_pct,
        "humidity": cur_raw.get("relative_humidity_2m"),
        "rainfall": cur_raw.get("precipitation", 0.0),
        "rain_live_mm": cur_raw.get("rain", cur_raw.get("precipitation", 0.0)),
        "showers_live_mm": cur_raw.get("showers", 0.0),
        "wind_speed": wind_kmh,
        "wind_speed_ms": wind_ms,
        "wind_gusts": cur_raw.get("wind_gusts_10m"),
        "wind_direction": wind_dir,
        "wind_cardinal": degrees_to_cardinal(wind_dir),
        "cloud_cover": cur_raw.get("cloud_cover"),
        "pressure_hpa": cur_raw.get("surface_pressure"),
        "uv_index": cur_raw.get("uv_index"),
        "solar_radiation_wm2": cur_raw.get("shortwave_radiation"),
        "vpd_kpa": cur_raw.get("vapour_pressure_deficit"),
        "interval_seconds": cur_raw.get("interval", 900),
        "weather_code": cur_raw.get("weather_code"),
        "weather_condition": cond_en,
        "weather_condition_or": cond_or,
        "sunrise": sunrise_today,
        "sunset": sunset_today,
        "observed_time": cur_raw.get("time"),
        "server_ist_time": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S IST"),
        "source": "Open-Meteo Live Telemetry (WMO / IFS 15-min)",
        "data_type": "REAL_LIVE",
    }


def _open_meteo_url(lat: float, lon: float, include_daily: bool = True) -> str:
    base = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lat:.5f}&longitude={lon:.5f}"
        f"&current=temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,"
        f"precipitation,rain,showers,weather_code,cloud_cover,surface_pressure,"
        f"wind_speed_10m,wind_direction_10m,wind_gusts_10m,soil_temperature_0cm,"
        f"soil_moisture_0_to_1cm,uv_index,shortwave_radiation,vapour_pressure_deficit"
    )
    if include_daily:
        base += (
            "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
            "precipitation_probability_max,wind_speed_10m_max,wind_gusts_10m_max,sunrise,sunset"
            "&past_days=7&forecast_days=7"
        )
    return base + "&timezone=Asia%2FKolkata"


def fetch_coordinate_live_telemetry(lat: float, lon: float, label_en: str = "GPS Location", label_or: str = "GPS ସ୍ଥାନ") -> dict:
    """Direct real-time environmental telemetry for arbitrary WGS84 coordinates (e.g., browser GPS)."""
    url = _open_meteo_url(lat, lon, include_daily=True)
    today = dt.date.today()
    today_str = today.isoformat()
    try:
        with urllib.request.urlopen(url, timeout=Config.WEATHER_TIMEOUT_SECONDS) as resp:
            raw = json.loads(resp.read().decode("utf-8"))

        cur_raw = raw.get("current", {})
        daily = raw.get("daily", {})
        dates = daily.get("time", [])
        today_idx = dates.index(today_str) if today_str in dates else (len(dates) // 2 if dates else 0)

        t_max_today = daily["temperature_2m_max"][today_idx] if dates else cur_raw.get("temperature_2m")
        t_min_today = daily["temperature_2m_min"][today_idx] if dates else cur_raw.get("temperature_2m")
        sunrise_today = daily["sunrise"][today_idx].split("T")[-1] if daily.get("sunrise") else None
        sunset_today = daily["sunset"][today_idx].split("T")[-1] if daily.get("sunset") else None

        current_obj = _build_current_telemetry(cur_raw, t_min_today, t_max_today, sunrise_today, sunset_today)
        historical_days, forecast_days = [], []
        probs = daily.get("precipitation_probability_max") or [None] * len(dates)
        gusts = daily.get("wind_gusts_10m_max") or [None] * len(dates)

        for idx_d, d_str in enumerate(dates):
            c_en, c_or = decode_wmo(daily["weather_code"][idx_d])
            entry = {
                "date": d_str,
                "temp_max": daily["temperature_2m_max"][idx_d],
                "temp_min": daily["temperature_2m_min"][idx_d],
                "temp_mean": round((float(daily["temperature_2m_max"][idx_d] or 0) + float(daily["temperature_2m_min"][idx_d] or 0)) / 2.0, 2),
                "rainfall_mm": daily["precipitation_sum"][idx_d],
                "rain_prob_pct": probs[idx_d] if idx_d < len(probs) else None,
                "wind_speed_max": daily["wind_speed_10m_max"][idx_d],
                "wind_gusts_max": gusts[idx_d] if idx_d < len(gusts) else None,
                "sunrise": daily["sunrise"][idx_d].split("T")[-1] if daily.get("sunrise") else None,
                "sunset": daily["sunset"][idx_d].split("T")[-1] if daily.get("sunset") else None,
                "condition_en": c_en,
                "condition_or": c_or,
                "data_type": "HISTORICAL" if d_str < today_str else "FORECAST",
            }
            if d_str < today_str:
                historical_days.append(entry)
            else:
                forecast_days.append(entry)

        return {
            "status": "success",
            "data_type": "REAL_LIVE",
            "source": "Open-Meteo Live Telemetry (15-min Assimilation)",
            "cache_hit": False,
            "last_updated": dt.datetime.now().isoformat(),
            "village": {
                "village_id": None,
                "village_name_en": label_en,
                "village_name_or": label_or,
                "district_name_en": "GPS Coordinates",
                "district_name_or": "GPS ସ୍ଥାନାଙ୍କ",
                "latitude": round(lat, 5),
                "longitude": round(lon, 5),
            },
            "current": current_obj,
            "forecast": forecast_days,
            "historical_recent": historical_days,
            "agricultural_insights": generate_agricultural_weather_insights(current_obj, forecast_days),
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "data_type": "UNAVAILABLE",
            "message": f"Live telemetry provider unreachable: {exc}",
        }


def fetch_village_weather_bundle(village_id: int, force_refresh: bool = False) -> dict:
    v_info = get_village_geo(village_id)
    if not v_info:
        return {"status": "not_found", "message": "Village not found."}

    if v_info["latitude"] is None or v_info["longitude"] is None:
        return {
            "status": "coordinates_missing",
            "data_type": "UNAVAILABLE",
            "village": v_info,
            "message": "Verified geographic coordinates are unavailable for this village. Weather was NOT fabricated from another location.",
            "message_or": "ଏହି ଗ୍ରାମ ପାଇଁ ଯାଞ୍ଚ ହୋଇଥିବା ଭୌଗୋଳିକ ସ୍ଥାନାଙ୍କ (Coordinates) ଉପଲବ୍ଧ ନାହିଁ।",
        }

    lat = float(v_info["latitude"])
    lon = float(v_info["longitude"])
    today = dt.date.today()

    # 1. Check fresh cache in MySQL within 10-minute live telemetry window (unless force_refresh=True)
    live_ttl_minutes = min(10, int(getattr(Config, "WEATHER_CACHE_TTL_MINUTES", 10)))
    if not force_refresh:
        with engine.connect() as conn:
            cached = conn.execute(
                text("""
                    SELECT * FROM weather_data
                    WHERE village_id = :vid AND recorded_date = :rdate AND data_type = 'REAL_LIVE'
                    ORDER BY observed_at DESC LIMIT 1
                """),
                {"vid": village_id, "rdate": today},
            ).mappings().first()

        if cached and cached["raw_payload"]:
            obs_time = cached["observed_at"]
            age_minutes = (dt.datetime.now() - obs_time).total_seconds() / 60.0
            payload = json.loads(cached["raw_payload"]) if isinstance(cached["raw_payload"], str) else cached["raw_payload"]
            # Ensure older cached rows lacking soil_temp_0cm_c / wind_gusts trigger a fresh live fetch
            has_extended = "soil_temp_0cm_c" in (payload.get("current") or {}) and "wind_gusts" in (payload.get("current") or {})
            if age_minutes <= live_ttl_minutes and has_extended:
                payload["cache_hit"] = True
                payload["last_updated"] = obs_time.isoformat()
                return payload

    # 2. Live Open-Meteo Forecast + Current + Past 7 Days Request
    url = _open_meteo_url(lat, lon, include_daily=True)

    try:
        with urllib.request.urlopen(url, timeout=Config.WEATHER_TIMEOUT_SECONDS) as resp:
            raw = json.loads(resp.read().decode("utf-8"))

        cur_raw = raw.get("current", {})
        daily = raw.get("daily", {})

        dates = daily.get("time", [])
        today_str = today.isoformat()
        today_idx = dates.index(today_str) if today_str in dates else (len(dates) // 2 if dates else 0)

        t_max_today = daily["temperature_2m_max"][today_idx] if dates else cur_raw.get("temperature_2m")
        t_min_today = daily["temperature_2m_min"][today_idx] if dates else cur_raw.get("temperature_2m")
        sunrise_today = daily["sunrise"][today_idx].split("T")[-1] if daily.get("sunrise") else None
        sunset_today = daily["sunset"][today_idx].split("T")[-1] if daily.get("sunset") else None

        current_obj = _build_current_telemetry(cur_raw, t_min_today, t_max_today, sunrise_today, sunset_today)

        historical_days = []
        forecast_days = []
        probs = daily.get("precipitation_probability_max") or [None] * len(dates)
        gusts = daily.get("wind_gusts_10m_max") or [None] * len(dates)

        for idx_d, d_str in enumerate(dates):
            c_en, c_or = decode_wmo(daily["weather_code"][idx_d])
            entry = {
                "date": d_str,
                "temp_max": daily["temperature_2m_max"][idx_d],
                "temp_min": daily["temperature_2m_min"][idx_d],
                "temp_mean": round((float(daily["temperature_2m_max"][idx_d] or 0) + float(daily["temperature_2m_min"][idx_d] or 0)) / 2.0, 2),
                "rainfall_mm": daily["precipitation_sum"][idx_d],
                "rain_prob_pct": probs[idx_d] if idx_d < len(probs) else None,
                "wind_speed_max": daily["wind_speed_10m_max"][idx_d],
                "wind_gusts_max": gusts[idx_d] if idx_d < len(gusts) else None,
                "sunrise": daily["sunrise"][idx_d].split("T")[-1] if daily.get("sunrise") else None,
                "sunset": daily["sunset"][idx_d].split("T")[-1] if daily.get("sunset") else None,
                "condition_en": c_en,
                "condition_or": c_or,
                "data_type": "HISTORICAL" if d_str < today_str else "FORECAST",
            }
            if d_str < today_str:
                historical_days.append(entry)
            else:
                forecast_days.append(entry)

        insights = generate_agricultural_weather_insights(current_obj, forecast_days)

        result_bundle = {
            "status": "success",
            "data_type": "REAL_LIVE",
            "source": "Open-Meteo Live Telemetry (15-min Assimilation)",
            "cache_hit": False,
            "last_updated": dt.datetime.now().isoformat(),
            "village": {
                "village_id": v_info["village_id"],
                "village_name_en": v_info["village_name_en"],
                "village_name_or": v_info["village_name_or"],
                "gp_name_en": v_info["gp_name_en"],
                "block_name_en": v_info["block_name_en"],
                "district_id": v_info["district_id"],
                "district_name_en": v_info["district_name_en"],
                "district_name_or": v_info["district_name_or"],
                "latitude": lat,
                "longitude": lon,
            },
            "current": current_obj,
            "forecast": forecast_days,
            "historical_recent": historical_days,
            "agricultural_insights": insights,
        }

        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO weather_data (
                        village_id, recorded_date, observed_at, temperature, temp_min, temp_max,
                        feels_like, rainfall, humidity, wind_speed, wind_direction, cloud_cover,
                        pressure_hpa, weather_condition, sunrise, sunset, source, data_type, raw_payload
                    )
                    VALUES (
                        :vid, :rdate, NOW(), :temp, :tmin, :tmax, :feels, :rain, :hum,
                        :wind, :wdir, :cloud, :press, :cond, :srise, :sset, :src, 'REAL_LIVE', :payload
                    )
                    ON DUPLICATE KEY UPDATE
                        observed_at = NOW(),
                        temperature = VALUES(temperature),
                        temp_min = VALUES(temp_min),
                        temp_max = VALUES(temp_max),
                        feels_like = VALUES(feels_like),
                        rainfall = VALUES(rainfall),
                        humidity = VALUES(humidity),
                        wind_speed = VALUES(wind_speed),
                        wind_direction = VALUES(wind_direction),
                        cloud_cover = VALUES(cloud_cover),
                        pressure_hpa = VALUES(pressure_hpa),
                        weather_condition = VALUES(weather_condition),
                        raw_payload = VALUES(raw_payload)
                """),
                {
                    "vid": village_id,
                    "rdate": today,
                    "temp": current_obj["temperature"],
                    "tmin": current_obj["temp_min"],
                    "tmax": current_obj["temp_max"],
                    "feels": current_obj["feels_like"],
                    "rain": current_obj["rainfall"],
                    "hum": current_obj["humidity"],
                    "wind": current_obj["wind_speed"],
                    "wdir": current_obj["wind_direction"],
                    "cloud": current_obj["cloud_cover"],
                    "press": current_obj["pressure_hpa"],
                    "cond": current_obj["weather_condition"],
                    "srise": current_obj["sunrise"],
                    "sset": current_obj["sunset"],
                    "src": "Open-Meteo",
                    "payload": json.dumps(result_bundle, ensure_ascii=False),
                },
            )
        return result_bundle

    except Exception:
        with engine.connect() as conn:
            fallback_row = conn.execute(
                text("""
                    SELECT * FROM weather_data
                    WHERE village_id = :vid AND raw_payload IS NOT NULL
                    ORDER BY observed_at DESC LIMIT 1
                """),
                {"vid": village_id},
            ).mappings().first()

        if fallback_row:
            payload = json.loads(fallback_row["raw_payload"]) if isinstance(fallback_row["raw_payload"], str) else fallback_row["raw_payload"]
            payload["data_type"] = "CACHED"
            payload["cache_hit"] = True
            payload["fallback_mode"] = True
            payload["last_updated"] = fallback_row["observed_at"].isoformat()
            payload["fallback_notice"] = "External weather API is temporarily unreachable; showing verified cached observation."
            return payload

        return {
            "status": "unavailable",
            "data_type": "UNAVAILABLE",
            "village": {
                "village_id": v_info["village_id"],
                "village_name_en": v_info["village_name_en"],
                "latitude": lat,
                "longitude": lon,
            },
            "message": "Live weather provider is currently unreachable and no cached observation exists for this village.",
            "message_or": "ବର୍ତ୍ତମାନ ବାହ୍ୟ ପାଣିପାଗ ସେବା ଉପଲବ୍ଧ ନାହିଁ ଏବଂ ଏହି ଗ୍ରାମ ପାଇଁ ପୂର୍ବ ସଂରକ୍ଷିତ ତଥ୍ୟ ନାହିଁ।",
        }


def fetch_odisha_live_districts_grid(force_refresh: bool = False) -> dict:
    """
    Fetches real-time Wind, Rain, Air Temperature, and Soil Surface Temperature
    across all 30 Odisha Districts in a single batched Open-Meteo query.
    """
    now_ts = time.time()
    if not force_refresh and _GRID_CACHE["data"] is not None and (now_ts - _GRID_CACHE["ts"]) < 180.0:
        cached_resp = dict(_GRID_CACHE["data"])
        cached_resp["cache_hit"] = True
        return cached_resp

    with engine.connect() as conn:
        districts = conn.execute(
            text("""
                SELECT district_id, district_name_en, district_name_or, latitude, longitude
                FROM districts
                WHERE latitude IS NOT NULL AND longitude IS NOT NULL
                ORDER BY district_name_en ASC
            """)
        ).mappings().all()

    if not districts:
        return {"status": "error", "message": "No district coordinates found in MySQL."}

    lats = ",".join(f"{float(d['latitude']):.4f}" for d in districts)
    lons = ",".join(f"{float(d['longitude']):.4f}" for d in districts)

    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lats}&longitude={lons}"
        f"&current=temperature_2m,apparent_temperature,dew_point_2m,relative_humidity_2m,"
        f"precipitation,rain,wind_speed_10m,wind_direction_10m,wind_gusts_10m,"
        f"soil_temperature_0cm,soil_moisture_0_to_1cm,surface_pressure,weather_code"
        f"&timezone=Asia%2FKolkata"
    )

    try:
        with urllib.request.urlopen(url, timeout=Config.WEATHER_TIMEOUT_SECONDS) as resp:
            raw_list = json.loads(resp.read().decode("utf-8"))

        if isinstance(raw_list, dict):
            raw_list = [raw_list]

        stations = []
        for d_row, item in zip(districts, raw_list):
            cur = item.get("current", {})
            c_en, c_or = decode_wmo(cur.get("weather_code", 0))
            w_dir = cur.get("wind_direction_10m")
            soil_m = cur.get("soil_moisture_0_to_1cm")
            stations.append({
                "district_id": int(d_row["district_id"]),
                "district_name_en": d_row["district_name_en"],
                "district_name_or": d_row["district_name_or"],
                "latitude": float(d_row["latitude"]),
                "longitude": float(d_row["longitude"]),
                "observed_time": cur.get("time"),
                "air_temp_c": cur.get("temperature_2m"),
                "feels_like_c": cur.get("apparent_temperature"),
                "dew_point_c": cur.get("dew_point_2m"),
                "soil_temp_0cm_c": cur.get("soil_temperature_0cm"),
                "soil_moisture_pct": round(float(soil_m) * 100.0, 1) if soil_m is not None else None,
                "humidity_pct": cur.get("relative_humidity_2m"),
                "rain_mm": cur.get("rain", 0.0),
                "precipitation_mm": cur.get("precipitation", 0.0),
                "wind_speed_kmh": cur.get("wind_speed_10m"),
                "wind_gusts_kmh": cur.get("wind_gusts_10m"),
                "wind_direction_deg": w_dir,
                "wind_cardinal": degrees_to_cardinal(w_dir),
                "pressure_hpa": cur.get("surface_pressure"),
                "condition_en": c_en,
                "condition_or": c_or,
                "data_type": "REAL_LIVE",
            })

        temps = [s["air_temp_c"] for s in stations if s["air_temp_c"] is not None]
        soil_temps = [s["soil_temp_0cm_c"] for s in stations if s["soil_temp_0cm_c"] is not None]
        winds = [s["wind_speed_kmh"] for s in stations if s["wind_speed_kmh"] is not None]
        rains = [s["precipitation_mm"] for s in stations if s["precipitation_mm"] is not None]

        payload = {
            "status": "success",
            "data_type": "REAL_LIVE",
            "source": "Open-Meteo Real-Time Multi-Station Telemetry (All 30 Odisha Districts)",
            "cache_hit": False,
            "server_ist_time": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S IST"),
            "last_updated": dt.datetime.now().isoformat(),
            "state_summary": {
                "stations_reporting": len(stations),
                "mean_air_temp_c": round(sum(temps) / len(temps), 2) if temps else None,
                "min_air_temp_c": min(temps) if temps else None,
                "max_air_temp_c": max(temps) if temps else None,
                "mean_soil_temp_c": round(sum(soil_temps) / len(soil_temps), 2) if soil_temps else None,
                "max_wind_kmh": max(winds) if winds else None,
                "raining_districts_count": sum(1 for r in rains if r > 0.0),
                "max_rain_mm": max(rains) if rains else 0.0,
            },
            "stations": stations,
        }
        _GRID_CACHE["ts"] = now_ts
        _GRID_CACHE["data"] = payload
        return payload
    except Exception as exc:
        if _GRID_CACHE["data"] is not None:
            fallback = dict(_GRID_CACHE["data"])
            fallback["data_type"] = "CACHED"
            fallback["cache_hit"] = True
            return fallback
        return {
            "status": "unavailable",
            "data_type": "UNAVAILABLE",
            "message": f"Unable to fetch live 30-district Odisha telemetry: {exc}",
        }
