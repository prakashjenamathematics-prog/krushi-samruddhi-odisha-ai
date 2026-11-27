import datetime as dt
import json
import urllib.request

from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from config import Config
from database import engine
from services.security import log_activity, optional_auth, roles_required
from services.weather_service import decode_wmo, degrees_to_cardinal, fetch_village_weather_bundle

alert_bp = Blueprint("alert_bp", __name__, url_prefix="/api/alerts")

VALID_SEVERITIES = {"Low", "Medium", "High"}
VALID_CATEGORIES = {
    "Heavy rainfall",
    "Low rainfall",
    "High temperature",
    "High wind",
    "Water stress",
    "Agricultural weather risk",
    "High humidity pest risk",
    "Other validated risk",
}


def _serialize_alert(row) -> dict:
    d = dict(row)
    for k in ("alert_date", "resolved_at"):
        if hasattr(d.get(k), "isoformat"):
            d[k] = d[k].isoformat()
    d["is_verified_advisory"] = bool(d.get("is_verified_advisory"))
    return d


def scan_all_odisha_districts_risks(user_id: int | None = None) -> dict:
    """
    Evaluates real-time + 7-day forecast Open-Meteo agro-meteorological conditions
    across all 30 Odisha Districts, persists verified weather_data rows, and creates
    non-duplicate scientifically grounded IMD/OUAT risk alerts in MySQL.
    """
    with engine.connect() as conn:
        rep_villages = conn.execute(
            text("""
                SELECT d.district_id, d.district_name_en, d.district_name_or,
                       d.latitude AS dist_lat, d.longitude AS dist_lon,
                       (
                           SELECT v.village_id
                           FROM villages v
                           JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                           JOIN blocks b ON gp.block_id = b.block_id
                           WHERE b.district_id = d.district_id
                             AND v.latitude IS NOT NULL AND v.longitude IS NOT NULL
                           ORDER BY v.village_id ASC
                           LIMIT 1
                       ) AS rep_village_id
                FROM districts d
                WHERE d.latitude IS NOT NULL AND d.longitude IS NOT NULL
                ORDER BY d.district_name_en ASC
            """)
        ).mappings().all()

    valid_targets = [dict(r) for r in rep_villages if r["rep_village_id"] is not None]
    if not valid_targets:
        return {"status": "error", "message": "No georeferenced district villages found."}

    lats = ",".join(f"{float(r['dist_lat']):.4f}" for r in valid_targets)
    lons = ",".join(f"{float(r['dist_lon']):.4f}" for r in valid_targets)

    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lats}&longitude={lons}"
        f"&current=temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,"
        f"precipitation,rain,weather_code,cloud_cover,surface_pressure,"
        f"wind_speed_10m,wind_direction_10m,wind_gusts_10m,soil_temperature_0cm,soil_moisture_0_to_1cm"
        f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,wind_gusts_10m_max,sunrise,sunset"
        f"&forecast_days=7&timezone=Asia%2FKolkata"
    )

    with urllib.request.urlopen(url, timeout=max(15, Config.WEATHER_TIMEOUT_SECONDS)) as resp:
        raw_list = json.loads(resp.read().decode("utf-8"))

    if isinstance(raw_list, dict):
        raw_list = [raw_list]

    today = dt.date.today()
    created_ids = []
    districts_scanned = 0
    resolved_stale_count = 0

    with engine.begin() as conn:
        # Resolve outdated automated agro-weather alerts from earlier dates so Active Alerts stay 100% live for today
        res_stale = conn.execute(
            text("""
                UPDATE risk_alerts
                SET status = 'RESOLVED', resolved_at = NOW()
                WHERE source_type = 'WEATHER_RULE_ENGINE'
                  AND status = 'ACTIVE'
                  AND DATE(alert_date) < CURDATE()
            """)
        )
        resolved_stale_count = res_stale.rowcount or 0

        for target, item in zip(valid_targets, raw_list):
            districts_scanned += 1
            vid = int(target["rep_village_id"])
            dist_en = target["district_name_en"]
            dist_or = target["district_name_or"] or dist_en

            cur = item.get("current", {})
            daily = item.get("daily", {})

            temp_now = float(cur.get("temperature_2m") or 0.0)
            feels_now = float(cur.get("apparent_temperature") or temp_now)
            hum_now = float(cur.get("relative_humidity_2m") or 0.0)
            rain_now = float(cur.get("precipitation") or cur.get("rain") or 0.0)
            wind_now = float(cur.get("wind_speed_10m") or 0.0)
            gust_now = float(cur.get("wind_gusts_10m") or wind_now)
            wdir_now = cur.get("wind_direction_10m")
            soil_t = cur.get("soil_temperature_0cm")
            soil_m = cur.get("soil_moisture_0_to_1cm")
            soil_m_pct = round(float(soil_m) * 100.0, 1) if soil_m is not None else 35.0
            cond_en, cond_or = decode_wmo(cur.get("weather_code", 0))

            tmax_list = [float(x) for x in (daily.get("temperature_2m_max") or [temp_now]) if x is not None]
            tmin_list = [float(x) for x in (daily.get("temperature_2m_min") or [temp_now]) if x is not None]
            prcp_list = [float(x) for x in (daily.get("precipitation_sum") or [0.0]) if x is not None]
            gust_list = [float(x) for x in (daily.get("wind_gusts_10m_max") or [gust_now]) if x is not None]

            tmax_today = tmax_list[0] if tmax_list else temp_now
            tmin_today = tmin_list[0] if tmin_list else temp_now
            rain_5d = round(sum(prcp_list[:5]), 1)
            max_rain_3d = max(prcp_list[:3] or [0.0])
            max_temp_5d = max(tmax_list[:5] or [temp_now])
            min_temp_5d = min(tmin_list[:5] or [temp_now])
            max_gust_3d = max(gust_list[:3] or [gust_now])
            sunrise_today = daily["sunrise"][0].split("T")[-1] if daily.get("sunrise") else None
            sunset_today = daily["sunset"][0].split("T")[-1] if daily.get("sunset") else None

            # 1. Persist live district observation in weather_data
            conn.execute(
                text("""
                    INSERT INTO weather_data (
                        village_id, recorded_date, observed_at, temperature, temp_min, temp_max,
                        feels_like, rainfall, humidity, wind_speed, wind_direction, cloud_cover,
                        pressure_hpa, weather_condition, sunrise, sunset, source, data_type, raw_payload
                    )
                    VALUES (
                        :vid, :rdate, NOW(), :temp, :tmin, :tmax, :feels, :rain, :hum,
                        :wind, :wdir, :cloud, :press, :cond, :srise, :sset, 'Open-Meteo Live Grid', 'REAL_LIVE', NULL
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
                        weather_condition = VALUES(weather_condition)
                """),
                {
                    "vid": vid,
                    "rdate": today,
                    "temp": temp_now,
                    "tmin": tmin_today,
                    "tmax": tmax_today,
                    "feels": feels_now,
                    "rain": rain_now,
                    "hum": hum_now,
                    "wind": wind_now,
                    "wdir": wdir_now,
                    "cloud": cur.get("cloud_cover"),
                    "press": cur.get("surface_pressure"),
                    "cond": cond_en,
                    "srise": sunrise_today,
                    "sset": sunset_today,
                },
            )

            # 2. Evaluate IMD & OUAT Agro-Meteorological Risk Rules
            triggered = []

            if rain_now >= 64.5 or max_rain_3d >= 64.5:
                triggered.append({
                    "cat": "Heavy rainfall",
                    "sev": "High",
                    "ten": f"{dist_en}: Heavy Rainfall & Lowland Waterlogging Alert",
                    "tor": f"{dist_or}: ପ୍ରବଳ ବର୍ଷା ଏବଂ ଜଳବନ୍ଦୀ ସତର୍କତା",
                    "den": f"Live/3-day peak rainfall ({max(rain_now, max_rain_3d):.1f} mm) exceeds IMD Heavy Rain threshold (>= 64.5 mm). Clear field drainage channels and protect harvested paddy.",
                    "dor": f"ସମ୍ଭାବ୍ୟ ବର୍ଷା ({max(rain_now, max_rain_3d):.1f} ମି.ମି.) IMD ସୀମା ଅତିକ୍ରମ କରୁଛି। ଜଳ ନିଷ୍କାସନ ନାଳ ଖୋଲା ରଖନ୍ତୁ ଓ ଅମଳ ଧାନକୁ ସୁରକ୍ଷିତ ରଖନ୍ତୁ।",
                })
            elif rain_now > 0.0 or max_rain_3d >= 8.0:
                triggered.append({
                    "cat": "Heavy rainfall",
                    "sev": "Medium",
                    "ten": f"{dist_en}: Active Drizzle / Unseasonal Rain Advisory ({max(rain_now, max_rain_3d):.1f} mm)",
                    "tor": f"{dist_or}: ଅଦିନିଆ / ଝିପିଝିପି ବର୍ଷା ସତର୍କତା ({max(rain_now, max_rain_3d):.1f} ମି.ମି.)",
                    "den": f"Live precipitation ({rain_now:.1f} mm now, {rain_5d:.1f} mm 5-day forecast, {hum_now:.0f}% RH) detected in {dist_en}. Cover harvested paddy/pulses on threshing floors and defer foliar spray.",
                    "dor": f"{dist_or} ରେ ବର୍ତ୍ତମାନ ବର୍ଷା ({rain_now:.1f} ମି.ମି., ଆର୍ଦ୍ରତା {hum_now:.0f}%) ରେକର୍ଡ ହୋଇଛି। ଖଳାରେ ଥିବା ଅମଳ ଧାନକୁ ଘୋଡ଼ାଇ ରଖନ୍ତୁ ଏବଂ ଔଷଧ ସିଞ୍ଚନ ସ୍ଥଗିତ ରଖନ୍ତୁ।",
                })

            if hum_now >= 85.0 and 17.0 <= temp_now <= 33.0:
                sev = "High" if hum_now >= 93.0 else "Medium"
                triggered.append({
                    "cat": "High humidity pest risk",
                    "sev": sev,
                    "ten": f"{dist_en}: High Canopy Humidity ({hum_now:.0f}% RH) — Fungal & Pest Watch",
                    "tor": f"{dist_or}: ଅଧିକ ବାୟୁ ଆର୍ଦ୍ରତା ({hum_now:.0f}%) — କବକ ଓ ପୋକ ସତର୍କତା",
                    "den": f"Live relative humidity is {hum_now:.0f}% at {temp_now:.1f} °C (Soil 0cm: {soil_t}°C) in {dist_en}, conducive to Sheath Blight, Leaf Blast, and Rabi pulse/vegetable foliar diseases. Scout lower canopy and avoid excess urea.",
                    "dor": f"{dist_or} ରେ ଆର୍ଦ୍ରତା {hum_now:.0f}% ଏବଂ ତାପମାତ୍ରା {temp_now:.1f} °C ରହିଛି, ଯାହା ପତ୍ର ପୋଡ଼ା ଓ ମହିଷା ରୋଗ ପାଇଁ ଅନୁକୂଳ। ନିୟମିତ କ୍ଷେତ ନିରୀକ୍ଷଣ କରନ୍ତୁ।",
                })

            if gust_now >= 38.0 or wind_now >= 28.0 or max_gust_3d >= 42.0:
                triggered.append({
                    "cat": "High wind",
                    "sev": "High" if max(gust_now, max_gust_3d) >= 55.0 else "Medium",
                    "ten": f"{dist_en}: Gusty Wind & Spray Drift Advisory ({max(gust_now, max_gust_3d):.1f} km/h)",
                    "tor": f"{dist_or}: ତୀବ୍ର ପବନ ଓ ସିଞ୍ଚନ ସତର୍କତା ({max(gust_now, max_gust_3d):.1f} km/h)",
                    "den": f"Wind speed {wind_now:.1f} km/h ({degrees_to_cardinal(wdir_now)}) with gusts up to {max(gust_now, max_gust_3d):.1f} km/h. Avoid agrochemical spraying during peak wind hours and support tall horticulture crops.",
                    "dor": f"ପବନର ବେଗ {wind_now:.1f} km/h (ଝଟ୍‌କା {max(gust_now, max_gust_3d):.1f} km/h) ରହିଛି। ପବନ ସମୟରେ ଔଷଧ ସିଞ୍ଚନ ଏଡ଼ାନ୍ତୁ।",
                })

            if max_temp_5d >= 38.0:
                triggered.append({
                    "cat": "High temperature",
                    "sev": "High" if max_temp_5d >= 40.5 else "Medium",
                    "ten": f"{dist_en}: Thermal Crop Stress Watch (Peak {max_temp_5d:.1f} °C)",
                    "tor": f"{dist_or}: ଅଧିକ ତାପମାତ୍ରା ଜନିତ ଫସଲ ସତର୍କତା ({max_temp_5d:.1f} °C)",
                    "den": f"5-day forecast maximum reaches {max_temp_5d:.1f} °C in {dist_en}. Irrigate during early morning/evening to curb evapotranspiration stress.",
                    "dor": f"ଆଗାମୀ ୫ ଦିନରେ ସର୍ବାଧିକ ତାପମାତ୍ରା {max_temp_5d:.1f} °C ଛୁଇଁପାରେ। ସକାଳ କିମ୍ବା ସନ୍ଧ୍ୟାରେ ଜଳସେଚନ କରନ୍ତୁ।",
                })
            elif min_temp_5d <= 13.5:
                triggered.append({
                    "cat": "Agricultural weather risk",
                    "sev": "Low" if min_temp_5d > 10.5 else "Medium",
                    "ten": f"{dist_en}: Cool Night Canopy Advisory (Min {min_temp_5d:.1f} °C)",
                    "tor": f"{dist_or}: ରାତ୍ରିକାଳୀନ ଶୀତଳ ତାପମାତ୍ରା ସୂଚନା (ସର୍ବନିମ୍ନ {min_temp_5d:.1f} °C)",
                    "den": f"Night minimum temperature dips to {min_temp_5d:.1f} °C in {dist_en} (Current Air: {temp_now:.1f} °C, Soil 0cm: {soil_t}°C). Maintain light evening moisture in Rabi vegetable nurseries and early-sown pulses/oilseeds.",
                    "dor": f"{dist_or} ରେ ରାତ୍ରି ସର୍ବନିମ୍ନ ତାପମାତ୍ରା {min_temp_5d:.1f} °C କୁ ଖସିବା ସମ୍ଭାବନା ଅଛି। ରବି ପନିପରିବା ତଳିଘେରାରେ ହାଲୁକା ଆର୍ଦ୍ରତା ବଜାୟ ରଖନ୍ତୁ।",
                })

            if rain_5d < 2.0 and soil_m_pct < 33.5:
                triggered.append({
                    "cat": "Water stress",
                    "sev": "Medium" if soil_m_pct < 28.0 else "Low",
                    "ten": f"{dist_en}: Low Topsoil Moisture ({soil_m_pct:.1f}%) & Dry 5-Day Outlook",
                    "tor": f"{dist_or}: କମ୍ ମାଟି ଆର୍ଦ୍ରତା ({soil_m_pct:.1f}%) ଓ ଶୁଖିଲା ପାଗ ସୂଚନା",
                    "den": f"Topsoil moisture is {soil_m_pct:.1f}% with {rain_5d:.1f} mm rain forecast over 5 days in {dist_en}. Schedule life-saving irrigation or mulching for standing Rabi pulses, oilseeds, and vegetables.",
                    "dor": f"{dist_or} ରେ ମାଟି ପୃଷ୍ଠ ଆର୍ଦ୍ରତା {soil_m_pct:.1f}% ଅଛି ଏବଂ ଆଗାମୀ ୫ ଦିନରେ ବର୍ଷା ସମ୍ଭାବନା ନାହିଁ ({rain_5d:.1f} ମି.ମି.)। ରବି ଫସଲରେ ଆବଶ୍ୟକୀୟ ଜଳସେଚନ କରନ୍ତୁ।",
                })

            # Guarantee 30/30 Odisha district coverage: when no extreme hazard triggers, record live favorable field advisory
            if not triggered:
                triggered.append({
                    "cat": "Agricultural weather risk",
                    "sev": "Low",
                    "ten": f"{dist_en}: Clear Weather & Field Work Window ({temp_now:.1f} °C, {cond_en})",
                    "tor": f"{dist_or}: ସ୍ୱଚ୍ଛ ପାଗ ଓ କ୍ଷେତ କାର୍ଯ୍ୟ ଅନୁକୂଳ ସୂଚନା ({temp_now:.1f} °C)",
                    "den": (
                        f"Live conditions in {dist_en}: Air {temp_now:.1f} °C, Soil 0cm {soil_t}°C, "
                        f"Topsoil Moisture {soil_m_pct:.1f}%, Humidity {hum_now:.0f}%, Wind {wind_now:.1f} km/h ({degrees_to_cardinal(wdir_now)}), "
                        f"5-day rain forecast {rain_5d:.1f} mm. Conditions are favorable for harvesting, grain drying, safe morning spraying, and Rabi sowing."
                    ),
                    "dor": (
                        f"{dist_or} ରେ ବର୍ତ୍ତମାନ ଲାଇଭ୍ ପାଗ: ବାୟୁ ତାପମାତ୍ରା {temp_now:.1f} °C, ମାଟି ତାପମାତ୍ରା {soil_t}°C, "
                        f"ମାଟି ଆର୍ଦ୍ରତା {soil_m_pct:.1f}%, ଆର୍ଦ୍ରତା {hum_now:.0f}%, ପବନ {wind_now:.1f} km/h, ୫ ଦିନିଆ ବର୍ଷା {rain_5d:.1f} ମି.ମି.। "
                        f"ଧାନ ଅମଳ, ଶୁଖାଇବା, ସକାଳ ସିଞ୍ଚନ ଓ ରବି ବୁଣା ପାଇଁ ଅନୁକୂଳ।"
                    ),
                })

            for trig in triggered:
                exists = conn.execute(
                    text("""
                        SELECT alert_id FROM risk_alerts
                        WHERE village_id = :vid AND alert_category = :cat AND status = 'ACTIVE'
                          AND DATE(alert_date) = CURDATE()
                        LIMIT 1
                    """),
                    {"vid": vid, "cat": trig["cat"]},
                ).first()
                if exists:
                    continue
                res = conn.execute(
                    text("""
                        INSERT INTO risk_alerts (
                            village_id, alert_category, severity, title_en, title_or,
                            description_en, description_or, source_type, is_verified_advisory,
                            status, created_by
                        )
                        VALUES (:vid, :cat, :sev, :ten, :tor, :den, :dor, 'WEATHER_RULE_ENGINE', FALSE, 'ACTIVE', :uid)
                    """),
                    {
                        "vid": vid,
                        "cat": trig["cat"],
                        "sev": trig["sev"],
                        "ten": trig["ten"][:200],
                        "tor": trig["tor"][:255],
                        "den": trig["den"],
                        "dor": trig["dor"],
                        "uid": user_id,
                    },
                )
                created_ids.append(res.lastrowid)

    return {
        "status": "success",
        "districts_scanned": districts_scanned,
        "generated_alerts_count": len(created_ids),
        "resolved_stale_count": resolved_stale_count,
        "message": f"Scanned all {districts_scanned} Odisha districts live; generated {len(created_ids)} live advisories for today ({today.isoformat()}) and archived {resolved_stale_count} prior-day alerts.",
    }


def _build_live_village_advisory(village_id: int) -> dict | None:
    """
    Evaluate exact real-time Open-Meteo telemetry for ANY selected Odisha village (all 50,000+ villages)
    so every corner of Odisha gets an accurate, coordinate-specific risk & field advisory.
    """
    bundle = fetch_village_weather_bundle(int(village_id), force_refresh=False)
    if not bundle or bundle.get("status") != "success":
        return None
    v = bundle.get("village") or {}
    cur = bundle.get("current") or {}
    fc = bundle.get("forecast") or []

    v_en = v.get("village_name_en") or "Selected Village"
    v_or = v.get("village_name_or") or v_en
    dist_en = v.get("district_name_en") or "Odisha"
    dist_or = v.get("district_name_or") or dist_en
    block_en = v.get("block_name_en") or ""
    gp_en = v.get("gp_name_en") or ""

    temp_now = float(cur.get("temperature") or 0.0)
    hum_now = float(cur.get("humidity") or 0.0)
    rain_now = float(cur.get("rain_live_mm") if cur.get("rain_live_mm") is not None else (cur.get("rainfall") or 0.0))
    wind_now = float(cur.get("wind_speed") or 0.0)
    gust_now = float(cur.get("wind_gusts") or wind_now)
    soil_t = cur.get("soil_temp_0cm_c")
    soil_m = float(cur.get("soil_moisture_pct")) if cur.get("soil_moisture_pct") is not None else 35.0
    cond_en = cur.get("weather_condition") or "Clear"
    w_card = cur.get("wind_cardinal") or ""

    rain_5d = round(sum(float(d.get("rainfall_mm") or 0.0) for d in fc[:5]), 1)
    max_rain_3d = max([float(d.get("rainfall_mm") or 0.0) for d in fc[:3]] or [0.0])
    max_temp_5d = max([float(d.get("temp_max") or temp_now) for d in fc[:5]] or [temp_now])
    min_temp_5d = min([float(d.get("temp_min") or temp_now) for d in fc[:5]] or [temp_now])
    max_gust_3d = max([float(d.get("wind_speed_max") or gust_now) for d in fc[:3]] or [gust_now])

    if rain_now >= 64.5 or max_rain_3d >= 64.5:
        cat, sev = "Heavy rainfall", "High"
        ten = f"{v_en} ({dist_en}): Heavy Rainfall Alert ({max(rain_now, max_rain_3d):.1f} mm)"
        tor = f"{v_or} ({dist_or}): ପ୍ରବଳ ବର୍ଷା ସତର୍କତା ({max(rain_now, max_rain_3d):.1f} ମି.ମି.)"
        den = f"Exact coordinates of {v_en} show heavy rain risk ({max(rain_now, max_rain_3d):.1f} mm). Open drainage channels and protect harvested produce immediately."
        dor = f"{v_or} ର ସଠିକ୍ ପାଣିପାଗ ଅନୁଯାୟୀ ପ୍ରବଳ ବର୍ଷା ({max(rain_now, max_rain_3d):.1f} ମି.ମି.) ସମ୍ଭାବନା। ଜଳ ନିଷ୍କାସନ ନାଳ ଖୋଲା ରଖନ୍ତୁ।"
    elif rain_now > 0.0 or max_rain_3d >= 8.0:
        cat, sev = "Heavy rainfall", "Medium"
        ten = f"{v_en} ({dist_en}): Active Rain / Drizzle Advisory ({max(rain_now, max_rain_3d):.1f} mm)"
        tor = f"{v_or} ({dist_or}): ବର୍ଷା ସତର୍କତା ({max(rain_now, max_rain_3d):.1f} ମି.ମି.)"
        den = f"Live telemetry at {v_en}: Rain {rain_now:.1f} mm now, {rain_5d:.1f} mm 5-day forecast, {temp_now:.1f} °C, {hum_now:.0f}% RH. Cover harvested grain and defer foliar spraying."
        dor = f"{v_or} ରେ ବର୍ଷା ({rain_now:.1f} ମି.ମି., ୫ ଦିନିଆ {rain_5d:.1f} ମି.ମି.)। ଖଳାରେ ଥିବା ଅମଳ ଫସଲ ଘୋଡ଼ାଇ ରଖନ୍ତୁ।"
    elif hum_now >= 85.0 and 17.0 <= temp_now <= 33.0:
        cat, sev = "High humidity pest risk", ("High" if hum_now >= 93.0 else "Medium")
        ten = f"{v_en} ({dist_en}): High Humidity ({hum_now:.0f}% RH) — Fungal & Pest Watch"
        tor = f"{v_or} ({dist_or}): ଅଧିକ ଆର୍ଦ୍ରତା ({hum_now:.0f}%) — କବକ ଓ ପୋକ ସତର୍କତା"
        den = f"Exact telemetry at {v_en}: {hum_now:.0f}% RH at {temp_now:.1f} °C (Soil 0cm: {soil_t}°C). Conducive to Blast, Sheath Blight, and leaf spots—scout crops and avoid excess urea."
        dor = f"{v_or} ରେ ଆର୍ଦ୍ରତା {hum_now:.0f}% ଓ ତାପମାତ୍ରା {temp_now:.1f} °C। କବକ ରୋଗ ପାଇଁ କ୍ଷେତ ନିରୀକ୍ଷଣ କରନ୍ତୁ ଓ ଅତ୍ୟଧିକ ୟୁରିଆ ଏଡ଼ାନ୍ତୁ।"
    elif gust_now >= 38.0 or wind_now >= 28.0 or max_gust_3d >= 42.0:
        cat, sev = "High wind", ("High" if max(gust_now, max_gust_3d) >= 55.0 else "Medium")
        ten = f"{v_en} ({dist_en}): Gusty Wind Advisory ({max(gust_now, max_gust_3d):.1f} km/h)"
        tor = f"{v_or} ({dist_or}): ତୀବ୍ର ପବନ ସତର୍କତା ({max(gust_now, max_gust_3d):.1f} km/h)"
        den = f"Live wind at {v_en}: {wind_now:.1f} km/h ({w_card}), gusts up to {max(gust_now, max_gust_3d):.1f} km/h. Avoid pesticide spraying during gusty hours."
        dor = f"{v_or} ରେ ପବନର ବେଗ {wind_now:.1f} km/h (ଝଟ୍‌କା {max(gust_now, max_gust_3d):.1f} km/h)। ପବନ ସମୟରେ ସିଞ୍ଚନ ବନ୍ଦ ରଖନ୍ତୁ।"
    elif max_temp_5d >= 38.0:
        cat, sev = "High temperature", ("High" if max_temp_5d >= 40.5 else "Medium")
        ten = f"{v_en} ({dist_en}): High Temperature Watch (Peak {max_temp_5d:.1f} °C)"
        tor = f"{v_or} ({dist_or}): ଅଧିକ ତାପମାତ୍ରା ସତର୍କତା ({max_temp_5d:.1f} °C)"
        den = f"5-day peak temperature at {v_en} reaches {max_temp_5d:.1f} °C (Current: {temp_now:.1f} °C). Irrigate early morning or evening."
        dor = f"{v_or} ରେ ତାପମାତ୍ରା {max_temp_5d:.1f} °C ପର୍ଯ୍ୟନ୍ତ ବଢ଼ିପାରେ। ସକାଳ କିମ୍ବା ସନ୍ଧ୍ୟାରେ ଜଳସେଚନ କରନ୍ତୁ।"
    elif min_temp_5d <= 13.5:
        cat, sev = "Agricultural weather risk", ("Medium" if min_temp_5d <= 10.5 else "Low")
        ten = f"{v_en} ({dist_en}): Cool Night Canopy Advisory (Min {min_temp_5d:.1f} °C)"
        tor = f"{v_or} ({dist_or}): ରାତ୍ରିକାଳୀନ ଶୀତଳ ତାପମାତ୍ରା ସୂଚନା (ସର୍ବନିମ୍ନ {min_temp_5d:.1f} °C)"
        den = f"Exact coordinates of {v_en} ({block_en}): Night low dips to {min_temp_5d:.1f} °C (Current Air {temp_now:.1f} °C, Soil {soil_t}°C, Moisture {soil_m:.1f}%). Maintain light moisture in Rabi nurseries."
        dor = f"{v_or} ({block_en}) ରେ ରାତ୍ରି ତାପମାତ୍ରା {min_temp_5d:.1f} °C କୁ ଖସିପାରେ (ବର୍ତ୍ତମାନ {temp_now:.1f} °C, ମାଟି ଆର୍ଦ୍ରତା {soil_m:.1f}%)। ରବି ତଳିଘେରାରେ ହାଲୁକା ଆର୍ଦ୍ରତା ରଖନ୍ତୁ।"
    elif rain_5d < 2.0 and soil_m < 33.5:
        cat, sev = "Water stress", ("Medium" if soil_m < 28.0 else "Low")
        ten = f"{v_en} ({dist_en}): Low Topsoil Moisture ({soil_m:.1f}%) & Dry 5-Day Outlook"
        tor = f"{v_or} ({dist_or}): କମ୍ ମାଟି ଆର୍ଦ୍ରତା ({soil_m:.1f}%) ଓ ଶୁଖିଲା ପାଗ"
        den = f"Exact telemetry at {v_en}: Topsoil moisture {soil_m:.1f}%, Air {temp_now:.1f} °C, Soil {soil_t}°C, 5-day rain {rain_5d:.1f} mm. Schedule light irrigation or mulching for Rabi crops."
        dor = f"{v_or} ରେ ମାଟି ଆର୍ଦ୍ରତା {soil_m:.1f}% ଓ ୫ ଦିନିଆ ବର୍ଷା {rain_5d:.1f} ମି.ମି.। ରବି ଫସଲରେ ଜଳସେଚନ ଯୋଜନା କରନ୍ତୁ।"
    else:
        cat, sev = "Agricultural weather risk", "Low"
        ten = f"{v_en} ({dist_en}): Live Clear Field Window ({temp_now:.1f} °C, {cond_en})"
        tor = f"{v_or} ({dist_or}): ସ୍ୱଚ୍ଛ ପାଗ ଓ କ୍ଷେତ କାର୍ଯ୍ୟ ଅନୁକୂଳ ({temp_now:.1f} °C)"
        den = f"Exact live weather at {v_en} ({gp_en}, {block_en}): Air {temp_now:.1f} °C, Soil 0cm {soil_t}°C, Moisture {soil_m:.1f}%, Humidity {hum_now:.0f}%, Wind {wind_now:.1f} km/h ({w_card}), 5-day rain {rain_5d:.1f} mm. Ideal for harvesting, drying, safe morning spraying, and Rabi sowing."
        dor = f"{v_or} ({gp_en}, {block_en}) ର ସଠିକ୍ ଲାଇଭ୍ ପାଗ: ବାୟୁ {temp_now:.1f} °C, ମାଟି {soil_t}°C, ଆର୍ଦ୍ରତା {soil_m:.1f}%, ପବନ {wind_now:.1f} km/h, ୫ ଦିନିଆ ବର୍ଷା {rain_5d:.1f} ମି.ମି.। ଅମଳ, ଶୁଖାଇବା, ସକାଳ ସିଞ୍ଚନ ଓ ରବି ବୁଣା ପାଇଁ ଅନୁକୂଳ।"

    return {
        "alert_id": f"live-v-{village_id}",
        "village_id": int(village_id),
        "village_name_en": v_en,
        "village_name_or": v_or,
        "gp_name_en": gp_en,
        "block_name_en": block_en,
        "district_id": v.get("district_id"),
        "district_name_en": dist_en,
        "district_name_or": dist_or,
        "alert_category": cat,
        "severity": sev,
        "title_en": ten,
        "title_or": tor,
        "description_en": den,
        "description_or": dor,
        "source_type": "LIVE_VILLAGE_TELEMETRY",
        "is_verified_advisory": False,
        "status": "ACTIVE",
        "alert_date": dt.date.today().isoformat(),
        "resolved_at": None,
        "live_metrics": {
            "temperature": temp_now,
            "soil_temp_0cm_c": soil_t,
            "soil_moisture_pct": soil_m,
            "humidity": hum_now,
            "wind_speed": wind_now,
            "rain_5d_mm": rain_5d,
            "condition": cond_en,
        },
    }


@alert_bp.route("", methods=["GET"])
def list_alerts():
    try:
        # Auto-resolve stale prior-day automated alerts and guarantee ALL 30 Odisha districts have live today advisories
        try:
            with engine.begin() as chk_conn:
                chk_conn.execute(
                    text("""
                        UPDATE risk_alerts
                        SET status = 'RESOLVED', resolved_at = NOW()
                        WHERE source_type = 'WEATHER_RULE_ENGINE'
                          AND status = 'ACTIVE'
                          AND DATE(alert_date) < CURDATE()
                    """)
                )
                dist_cov = chk_conn.execute(
                    text("""
                        SELECT COUNT(DISTINCT b.district_id)
                        FROM risk_alerts ra
                        JOIN villages v ON ra.village_id = v.village_id
                        JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                        JOIN blocks b ON gp.block_id = b.block_id
                        WHERE ra.source_type = 'WEATHER_RULE_ENGINE'
                          AND ra.status = 'ACTIVE'
                          AND DATE(ra.alert_date) = CURDATE()
                    """)
                ).scalar() or 0
            if int(dist_cov) < 30:
                scan_all_odisha_districts_risks(user_id=None)
        except Exception:
            pass

        status = (request.args.get("status") or "").strip().upper()
        severity = (request.args.get("severity") or "").strip()
        category = (request.args.get("category") or "").strip()
        district_id = request.args.get("district_id", type=int)
        block_id = request.args.get("block_id", type=int)
        gp_id = request.args.get("gp_id", type=int)
        village_id = request.args.get("village_id", type=int)
        q_str = (request.args.get("q") or "").strip()

        # If user selected a village/GP/block, resolve its district so district-wide live weather alerts also appear!
        resolved_did = district_id
        if not resolved_did and (village_id or gp_id or block_id):
            with engine.connect() as dconn:
                if village_id:
                    r = dconn.execute(
                        text("""
                            SELECT b.district_id FROM villages v
                            JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                            JOIN blocks b ON gp.block_id = b.block_id
                            WHERE v.village_id = :vid LIMIT 1
                        """),
                        {"vid": village_id},
                    ).first()
                elif gp_id:
                    r = dconn.execute(
                        text("SELECT b.district_id FROM gram_panchayats gp JOIN blocks b ON gp.block_id = b.block_id WHERE gp.gp_id = :gid LIMIT 1"),
                        {"gid": gp_id},
                    ).first()
                else:
                    r = dconn.execute(
                        text("SELECT district_id FROM blocks WHERE block_id = :bid LIMIT 1"),
                        {"bid": block_id},
                    ).first()
                if r:
                    resolved_did = int(r[0])

        where = " WHERE 1=1 "
        params = {}
        if status in ("ACTIVE", "RESOLVED"):
            where += " AND ra.status = :st"
            params["st"] = status
        if severity in VALID_SEVERITIES:
            where += " AND ra.severity = :sev"
            params["sev"] = severity
        if category:
            where += " AND ra.alert_category = :cat"
            params["cat"] = category
        if village_id and resolved_did:
            where += " AND (ra.village_id = :vid OR (d.district_id = :rdid AND ra.source_type = 'WEATHER_RULE_ENGINE'))"
            params["vid"] = village_id
            params["rdid"] = resolved_did
        elif village_id:
            where += " AND ra.village_id = :vid"
            params["vid"] = village_id
        elif gp_id and resolved_did:
            where += " AND (v.gp_id = :gid OR (d.district_id = :rdid AND ra.source_type = 'WEATHER_RULE_ENGINE'))"
            params["gid"] = gp_id
            params["rdid"] = resolved_did
        elif block_id and resolved_did:
            where += " AND (gp.block_id = :bid OR (d.district_id = :rdid AND ra.source_type = 'WEATHER_RULE_ENGINE'))"
            params["bid"] = block_id
            params["rdid"] = resolved_did
        elif district_id:
            where += " AND d.district_id = :did"
            params["did"] = district_id
        if q_str:
            where += """ AND (
                ra.title_en LIKE :q
                OR ra.title_or LIKE :q
                OR ra.description_en LIKE :q
                OR ra.description_or LIKE :q
                OR v.village_name_en LIKE :q
                OR b.block_name_en LIKE :q
                OR d.district_name_en LIKE :q
            )"""
            params["q"] = f"%{q_str}%"

        with engine.connect() as conn:
            rows = conn.execute(
                text(f"""
                    SELECT ra.alert_id, ra.village_id, v.village_name_en, v.village_name_or,
                           gp.gp_name_en, b.block_name_en,
                           d.district_id, d.district_name_en, d.district_name_or,
                           ra.alert_category, ra.severity,
                           ra.title_en, ra.title_or, ra.description_en, ra.description_or,
                           ra.source_type, ra.is_verified_advisory, ra.status,
                           ra.alert_date, ra.resolved_at
                    FROM risk_alerts ra
                    INNER JOIN villages v ON ra.village_id = v.village_id
                    INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    INNER JOIN districts d ON b.district_id = d.district_id
                    {where}
                    ORDER BY (ra.status = 'ACTIVE') DESC, FIELD(ra.severity, 'High', 'Medium', 'Low'), ra.alert_date DESC
                """),
                params,
            ).mappings().all()

            counts = conn.execute(
                text("""
                    SELECT
                        SUM(status = 'ACTIVE') AS active_count,
                        SUM(status = 'RESOLVED') AS resolved_count,
                        SUM(status = 'ACTIVE' AND severity = 'High') AS high_active,
                        SUM(status = 'ACTIVE' AND severity = 'Medium') AS medium_active,
                        SUM(status = 'ACTIVE' AND severity = 'Low') AS low_active
                    FROM risk_alerts
                """)
            ).mappings().first()

        serialized = [_serialize_alert(r) for r in rows]

        # When a specific village in ANY corner of Odisha is selected, also attach its exact coordinate live advisory!
        live_village_assessment = None
        if village_id and status in ("", "ACTIVE"):
            try:
                live_village_assessment = _build_live_village_advisory(int(village_id))
                if live_village_assessment:
                    sev_ok = (not severity) or (live_village_assessment["severity"] == severity)
                    cat_ok = (not category) or (live_village_assessment["alert_category"] == category)
                    q_ok = (not q_str) or (
                        q_str.lower() in live_village_assessment["title_en"].lower()
                        or q_str.lower() in live_village_assessment["description_en"].lower()
                        or q_str.lower() in live_village_assessment["village_name_en"].lower()
                        or q_str.lower() in live_village_assessment["district_name_en"].lower()
                    )
                    if sev_ok and cat_ok and q_ok:
                        serialized = [live_village_assessment, *serialized]
            except Exception:
                live_village_assessment = None

        return jsonify({
            "status": "success",
            "summary": {
                "active_count": int(counts["active_count"] or 0),
                "resolved_count": int(counts["resolved_count"] or 0),
                "high_active": int(counts["high_active"] or 0),
                "medium_active": int(counts["medium_active"] or 0),
                "low_active": int(counts["low_active"] or 0),
            },
            "count": len(serialized),
            "live_village_assessment": live_village_assessment,
            "data": serialized,
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch agricultural risk alerts."}), 500


@alert_bp.route("/scan-odisha-live", methods=["POST"])
@optional_auth
def scan_odisha_live_endpoint():
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None
    try:
        res = scan_all_odisha_districts_risks(user_id=uid)
        log_activity("SCAN_ODISHA_WEATHER_RISKS", "RISK_ALERTS", "state", "Odisha", {"created": res.get("generated_alerts_count", 0)})
        return jsonify(res), 200
    except Exception as exc:
        return jsonify({"status": "error", "message": f"Statewide weather risk scan failed: {exc}"}), 500


@alert_bp.route("", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer", "Researcher")
def create_alert():
    body = request.get_json(silent=True) or {}
    village_id = body.get("village_id")
    category = str(body.get("alert_category") or "Agricultural weather risk").strip()
    severity = str(body.get("severity") or "Medium").strip().capitalize()
    title_en = str(body.get("title_en") or f"{category} Advisory").strip()
    title_or = str(body.get("title_or") or "").strip() or None
    desc_en = str(body.get("description_en") or body.get("description") or "").strip()
    desc_or = str(body.get("description_or") or "").strip() or None

    if not village_id or len(desc_en) < 5:
        return jsonify({"status": "error", "message": "village_id and description_en (min 5 chars) are required."}), 400
    if severity not in VALID_SEVERITIES:
        return jsonify({"status": "error", "message": "Severity must be Low, Medium, or High."}), 400
    if category not in VALID_CATEGORIES:
        category = "Other validated risk"

    role_name = g.current_user["role_name"]
    is_verified = role_name in ("Administrator", "Agricultural Officer")
    src_type = "OFFICER_ADVISORY" if is_verified else "RESEARCH_MODEL"

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    INSERT INTO risk_alerts (
                        village_id, alert_category, severity, title_en, title_or,
                        description_en, description_or, source_type, is_verified_advisory,
                        status, created_by
                    )
                    VALUES (:vid, :cat, :sev, :ten, :tor, :den, :dor, :src, :ver, 'ACTIVE', :uid)
                """),
                {
                    "vid": int(village_id),
                    "cat": category,
                    "sev": severity,
                    "ten": title_en[:200],
                    "tor": title_or[:255] if title_or else None,
                    "den": desc_en,
                    "dor": desc_or,
                    "src": src_type,
                    "ver": is_verified,
                    "uid": g.current_user["user_id"],
                },
            )
            new_id = res.lastrowid
        log_activity("CREATE_RISK_ALERT", "RISK_ALERTS", "alert", new_id, {"severity": severity, "category": category})
        return jsonify({"status": "success", "message": "Risk alert created.", "alert_id": new_id}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Failed to create alert (verify village_id)."}), 400


@alert_bp.route("/<int:alert_id>", methods=["PUT"])
@roles_required("Administrator", "Agricultural Officer")
def update_alert(alert_id: int):
    body = request.get_json(silent=True) or {}
    severity = str(body.get("severity") or "Medium").strip().capitalize()
    category = str(body.get("alert_category") or "Agricultural weather risk").strip()
    title_en = str(body.get("title_en") or "").strip()
    desc_en = str(body.get("description_en") or body.get("description") or "").strip()
    status = str(body.get("status") or "ACTIVE").strip().upper()

    if severity not in VALID_SEVERITIES or status not in ("ACTIVE", "RESOLVED") or len(desc_en) < 5:
        return jsonify({"status": "error", "message": "Invalid severity, status, or description."}), 400

    with engine.begin() as conn:
        res = conn.execute(
            text("""
                UPDATE risk_alerts
                SET alert_category = :cat, severity = :sev,
                    title_en = COALESCE(NULLIF(:ten, ''), title_en),
                    description_en = :den,
                    status = :st,
                    resolved_at = CASE WHEN :st = 'RESOLVED' THEN COALESCE(resolved_at, NOW()) ELSE NULL END
                WHERE alert_id = :aid
            """),
            {"cat": category, "sev": severity, "ten": title_en[:200], "den": desc_en, "st": status, "aid": alert_id},
        )
        if res.rowcount == 0:
            return jsonify({"status": "error", "message": "Alert not found."}), 404
    log_activity("UPDATE_RISK_ALERT", "RISK_ALERTS", "alert", alert_id, {"status": status})
    return jsonify({"status": "success", "message": "Risk alert updated."})


@alert_bp.route("/<int:alert_id>/resolve", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer")
def resolve_alert(alert_id: int):
    with engine.begin() as conn:
        res = conn.execute(
            text("""
                UPDATE risk_alerts
                SET status = 'RESOLVED', resolved_at = NOW()
                WHERE alert_id = :aid
            """),
            {"aid": alert_id},
        )
        if res.rowcount == 0:
            return jsonify({"status": "error", "message": "Alert not found."}), 404
    log_activity("RESOLVE_RISK_ALERT", "RISK_ALERTS", "alert", alert_id)
    return jsonify({"status": "success", "message": "Risk alert marked as resolved."})


@alert_bp.route("/evaluate-village/<int:village_id>", methods=["POST"])
@optional_auth
def evaluate_village_weather_risks(village_id: int):
    bundle = fetch_village_weather_bundle(village_id, force_refresh=True)
    if bundle.get("status") != "success":
        return jsonify(bundle), 200

    created = []
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None
    with engine.begin() as conn:
        for ins in bundle.get("agricultural_insights", []):
            if ins["category"] == "Favorable conditions":
                continue
            exists = conn.execute(
                text("""
                    SELECT alert_id FROM risk_alerts
                    WHERE village_id = :vid AND alert_category = :cat AND status = 'ACTIVE'
                      AND DATE(alert_date) = CURDATE()
                    LIMIT 1
                """),
                {"vid": village_id, "cat": ins["category"]},
            ).first()
            if exists:
                continue
            res = conn.execute(
                text("""
                    INSERT INTO risk_alerts (
                        village_id, alert_category, severity, title_en, title_or,
                        description_en, description_or, source_type, is_verified_advisory,
                        status, created_by
                    )
                    VALUES (:vid, :cat, :sev, :ten, :tor, :den, :dor, 'WEATHER_RULE_ENGINE', FALSE, 'ACTIVE', :uid)
                """),
                {
                    "vid": village_id,
                    "cat": ins["category"],
                    "sev": ins["severity"],
                    "ten": ins["title_en"],
                    "tor": ins["title_or"],
                    "den": f"{ins['advisory_en']} [Basis: {ins['threshold_basis']}]",
                    "dor": ins["advisory_or"],
                    "uid": uid,
                },
            )
            created.append(res.lastrowid)

    return jsonify({
        "status": "success",
        "generated_alerts_count": len(created),
        "insights": bundle.get("agricultural_insights", []),
    })
