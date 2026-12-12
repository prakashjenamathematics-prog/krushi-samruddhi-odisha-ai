import datetime as dt
import json
import threading
import time
import urllib.request

from flask import Blueprint, g, jsonify, make_response, request
from pymongo import ASCENDING, DESCENDING

from config import Config
from database import clean_doc, db, get_next_sequence, regex_contains, severity_to_rank
from services.security import log_activity, optional_auth, roles_required
from services.weather_service import decode_wmo, degrees_to_cardinal, fetch_village_weather_bundle

alert_bp = Blueprint("alert_bp", __name__, url_prefix="/api/alerts")

_ALERT_CACHE_LOCK = threading.Lock()
_LAST_DAILY_SCAN_DAY: str | None = None
_DAILY_SCAN_IN_PROGRESS = False
_ALERT_SUMMARY_CACHE: tuple[float, dict] | None = None


def _invalidate_alert_caches():
    global _ALERT_SUMMARY_CACHE
    with _ALERT_CACHE_LOCK:
        _ALERT_SUMMARY_CACHE = None


def _trigger_daily_scan_async_if_needed():
    """Run the 30-district daily risk check at most once per calendar day without blocking GET /api/alerts."""
    global _LAST_DAILY_SCAN_DAY, _DAILY_SCAN_IN_PROGRESS
    today_str = dt.date.today().isoformat()
    with _ALERT_CACHE_LOCK:
        if _LAST_DAILY_SCAN_DAY == today_str or _DAILY_SCAN_IN_PROGRESS:
            return
        _DAILY_SCAN_IN_PROGRESS = True

    def _worker():
        global _LAST_DAILY_SCAN_DAY, _DAILY_SCAN_IN_PROGRESS
        try:
            db["risk_alerts"].update_many(
                {"source_type": "WEATHER_RULE_ENGINE", "status": "ACTIVE", "alert_day": {"$lt": today_str}},
                {"$set": {"status": "RESOLVED", "resolved_at": dt.datetime.now()}},
            )
            dist_cov = len(
                db["risk_alerts"].distinct(
                    "district_id",
                    {"source_type": "WEATHER_RULE_ENGINE", "status": "ACTIVE", "alert_day": today_str},
                )
            )
            if dist_cov < 30:
                scan_all_odisha_districts_risks(user_id=None)
            with _ALERT_CACHE_LOCK:
                _LAST_DAILY_SCAN_DAY = today_str
                _invalidate_alert_caches_unlocked()
        except Exception:
            pass
        finally:
            with _ALERT_CACHE_LOCK:
                _DAILY_SCAN_IN_PROGRESS = False

    threading.Thread(target=_worker, daemon=True).start()


def _invalidate_alert_caches_unlocked():
    global _ALERT_SUMMARY_CACHE
    _ALERT_SUMMARY_CACHE = None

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


def _serialize_alert(doc: dict) -> dict:
    d = clean_doc(doc, iso_dates=True)
    d.pop("severity_rank", None)
    d.pop("alert_day", None)
    d["is_verified_advisory"] = bool(d.get("is_verified_advisory"))
    return d


def _village_ref(village_id: int) -> dict | None:
    return db["villages"].find_one(
        {"village_id": int(village_id)},
        {
            "_id": 0, "village_id": 1, "village_name_en": 1, "village_name_or": 1,
            "gp_id": 1, "gp_name_en": 1, "block_id": 1, "block_name_en": 1,
            "district_id": 1, "district_name_en": 1, "district_name_or": 1,
        },
    )


def scan_all_odisha_districts_risks(user_id: int | None = None) -> dict:
    districts = list(
        db["districts"]
        .find(
            {"latitude": {"$ne": None}, "longitude": {"$ne": None}},
            {"_id": 0, "district_id": 1, "district_name_en": 1, "district_name_or": 1, "latitude": 1, "longitude": 1},
        )
        .sort("district_name_en", ASCENDING)
    )

    valid_targets = []
    for d in districts:
        rep_v = db["villages"].find_one(
            {"district_id": int(d["district_id"]), "latitude": {"$ne": None}, "longitude": {"$ne": None}},
            {
                "_id": 0, "village_id": 1, "village_name_en": 1, "village_name_or": 1,
                "gp_id": 1, "gp_name_en": 1, "block_id": 1, "block_name_en": 1,
            },
            sort=[("village_id", ASCENDING)],
        )
        if rep_v:
            valid_targets.append({
                "district_id": int(d["district_id"]),
                "district_name_en": d["district_name_en"],
                "district_name_or": d["district_name_or"],
                "dist_lat": float(d["latitude"]),
                "dist_lon": float(d["longitude"]),
                "rep_village_id": int(rep_v["village_id"]),
                "rep_village": rep_v,
            })

    if not valid_targets:
        return {"status": "error", "message": "No georeferenced district villages found."}

    lats = ",".join(f"{r['dist_lat']:.4f}" for r in valid_targets)
    lons = ",".join(f"{r['dist_lon']:.4f}" for r in valid_targets)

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

    today_str = dt.date.today().isoformat()
    now_dt = dt.datetime.now()
    created_ids = []
    districts_scanned = 0

    res_stale = db["risk_alerts"].update_many(
        {
            "source_type": "WEATHER_RULE_ENGINE",
            "status": "ACTIVE",
            "alert_day": {"$lt": today_str},
        },
        {"$set": {"status": "RESOLVED", "resolved_at": now_dt}},
    )
    resolved_stale_count = int(res_stale.modified_count)

    for target, item in zip(valid_targets, raw_list):
        districts_scanned += 1
        vid = int(target["rep_village_id"])
        rv = target["rep_village"]
        dist_id = int(target["district_id"])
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
        cond_en, _ = decode_wmo(cur.get("weather_code", 0))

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
        w_filt = {"village_id": vid, "recorded_date": today_str, "data_type": "REAL_LIVE"}
        w_fields = {
            "observed_at": now_dt,
            "village_name_en": rv.get("village_name_en"),
            "village_name_or": rv.get("village_name_or"),
            "district_id": dist_id,
            "district_name_en": dist_en,
            "district_name_or": dist_or,
            "temperature": temp_now,
            "temp_min": tmin_today,
            "temp_max": tmax_today,
            "feels_like": feels_now,
            "rainfall": rain_now,
            "humidity": hum_now,
            "wind_speed": wind_now,
            "wind_direction": wdir_now,
            "cloud_cover": cur.get("cloud_cover"),
            "pressure_hpa": cur.get("surface_pressure"),
            "weather_condition": cond_en,
            "sunrise": sunrise_today,
            "sunset": sunset_today,
            "source": "Open-Meteo Live Grid",
        }
        if db["weather_data"].find_one(w_filt, {"weather_id": 1}):
            db["weather_data"].update_one(w_filt, {"$set": w_fields})
        else:
            w_fields["weather_id"] = get_next_sequence("weather_id")
            w_fields["raw_payload"] = None
            w_fields.update(w_filt)
            db["weather_data"].insert_one(w_fields)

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
            exists = db["risk_alerts"].find_one(
                {"village_id": vid, "alert_category": trig["cat"], "status": "ACTIVE", "alert_day": today_str},
                {"alert_id": 1},
            )
            if exists:
                continue
            aid = get_next_sequence("alert_id")
            db["risk_alerts"].insert_one({
                "alert_id": aid,
                "village_id": vid,
                "village_name_en": rv.get("village_name_en"),
                "village_name_or": rv.get("village_name_or"),
                "gp_id": rv.get("gp_id"),
                "gp_name_en": rv.get("gp_name_en"),
                "block_id": rv.get("block_id"),
                "block_name_en": rv.get("block_name_en"),
                "district_id": dist_id,
                "district_name_en": dist_en,
                "district_name_or": dist_or,
                "alert_category": trig["cat"],
                "severity": trig["sev"],
                "severity_rank": severity_to_rank(trig["sev"]),
                "title_en": trig["ten"][:200],
                "title_or": trig["tor"][:255],
                "description_en": trig["den"],
                "description_or": trig["dor"],
                "source_type": "WEATHER_RULE_ENGINE",
                "is_verified_advisory": False,
                "status": "ACTIVE",
                "alert_date": now_dt,
                "alert_day": today_str,
                "resolved_at": None,
                "created_by": user_id,
            })
            created_ids.append(aid)

    return {
        "status": "success",
        "districts_scanned": districts_scanned,
        "generated_alerts_count": len(created_ids),
        "resolved_stale_count": resolved_stale_count,
        "message": f"Scanned all {districts_scanned} Odisha districts live; generated {len(created_ids)} live advisories for today ({today_str}) and archived {resolved_stale_count} prior-day alerts.",
    }


def _build_live_village_advisory(village_id: int) -> dict | None:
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
    global _ALERT_SUMMARY_CACHE
    try:
        _trigger_daily_scan_async_if_needed()

        status = (request.args.get("status") or "").strip().upper()
        severity = (request.args.get("severity") or "").strip()
        category = (request.args.get("category") or "").strip()
        district_id = request.args.get("district_id", type=int)
        block_id = request.args.get("block_id", type=int)
        gp_id = request.args.get("gp_id", type=int)
        village_id = request.args.get("village_id", type=int)
        limit_val = request.args.get("limit", type=int)
        summary_only = request.args.get("summary_only", "0") == "1"
        q_str = (request.args.get("q") or "").strip()

        now = time.time()
        with _ALERT_CACHE_LOCK:
            cached_summary = _ALERT_SUMMARY_CACHE if (_ALERT_SUMMARY_CACHE and (now - _ALERT_SUMMARY_CACHE[0]) < 60.0) else None

        if cached_summary:
            counts = cached_summary[1]
        else:
            summary_agg = list(
                db["risk_alerts"].aggregate([
                    {
                        "$group": {
                            "_id": None,
                            "active_count": {"$sum": {"$cond": [{"$eq": ["$status", "ACTIVE"]}, 1, 0]}},
                            "resolved_count": {"$sum": {"$cond": [{"$eq": ["$status", "RESOLVED"]}, 1, 0]}},
                            "high_active": {"$sum": {"$cond": [{"$and": [{"$eq": ["$status", "ACTIVE"]}, {"$eq": ["$severity", "High"]}]}, 1, 0]}},
                            "medium_active": {"$sum": {"$cond": [{"$and": [{"$eq": ["$status", "ACTIVE"]}, {"$eq": ["$severity", "Medium"]}]}, 1, 0]}},
                            "low_active": {"$sum": {"$cond": [{"$and": [{"$eq": ["$status", "ACTIVE"]}, {"$eq": ["$severity", "Low"]}]}, 1, 0]}},
                        }
                    }
                ])
            )
            raw_c = summary_agg[0] if summary_agg else {}
            counts = {
                "active_count": int(raw_c.get("active_count") or 0),
                "resolved_count": int(raw_c.get("resolved_count") or 0),
                "high_active": int(raw_c.get("high_active") or 0),
                "medium_active": int(raw_c.get("medium_active") or 0),
                "low_active": int(raw_c.get("low_active") or 0),
            }
            with _ALERT_CACHE_LOCK:
                _ALERT_SUMMARY_CACHE = (now, counts)

        if summary_only:
            resp = make_response(jsonify({
                "status": "success",
                "summary": counts,
                "count": 0,
                "data": [],
            }))
            resp.headers["Cache-Control"] = "public, max-age=60"
            return resp

        resolved_did = district_id
        if not resolved_did and (village_id or gp_id or block_id):
            if village_id:
                r = db["villages"].find_one({"village_id": village_id}, {"district_id": 1})
            elif gp_id:
                r = db["gram_panchayats"].find_one({"gp_id": gp_id}, {"district_id": 1})
            else:
                r = db["blocks"].find_one({"block_id": block_id}, {"district_id": 1})
            if r and r.get("district_id") is not None:
                resolved_did = int(r["district_id"])

        and_clauses: list[dict] = []
        if status in ("ACTIVE", "RESOLVED"):
            and_clauses.append({"status": status})
        if severity in VALID_SEVERITIES:
            and_clauses.append({"severity": severity})
        if category:
            and_clauses.append({"alert_category": category})

        if village_id and resolved_did:
            and_clauses.append({
                "$or": [
                    {"village_id": village_id},
                    {"district_id": resolved_did, "source_type": "WEATHER_RULE_ENGINE"},
                ]
            })
        elif village_id:
            and_clauses.append({"village_id": village_id})
        elif gp_id and resolved_did:
            and_clauses.append({
                "$or": [
                    {"gp_id": gp_id},
                    {"district_id": resolved_did, "source_type": "WEATHER_RULE_ENGINE"},
                ]
            })
        elif block_id and resolved_did:
            and_clauses.append({
                "$or": [
                    {"block_id": block_id},
                    {"district_id": resolved_did, "source_type": "WEATHER_RULE_ENGINE"},
                ]
            })
        elif district_id:
            and_clauses.append({"district_id": district_id})

        if q_str:
            rx = regex_contains(q_str)
            and_clauses.append({
                "$or": [
                    {"title_en": rx}, {"title_or": rx},
                    {"description_en": rx}, {"description_or": rx},
                    {"village_name_en": rx}, {"block_name_en": rx}, {"district_name_en": rx},
                ]
            })

        filt = {"$and": and_clauses} if and_clauses else {}
        cursor = (
            db["risk_alerts"]
            .find(filt, {"_id": 0})
            .sort([("status", ASCENDING), ("severity_rank", ASCENDING), ("alert_date", DESCENDING)])
        )
        if limit_val and limit_val > 0:
            cursor = cursor.limit(min(limit_val, 300))
        rows = list(cursor)

        serialized = [_serialize_alert(r) for r in rows]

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

        resp = make_response(jsonify({
            "status": "success",
            "summary": counts,
            "count": len(serialized),
            "live_village_assessment": live_village_assessment,
            "data": serialized,
        }))
        resp.headers["Cache-Control"] = "public, max-age=30"
        return resp
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch agricultural risk alerts."}), 500


@alert_bp.route("/scan-odisha-live", methods=["POST"])
@optional_auth
def scan_odisha_live_endpoint():
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None
    try:
        res = scan_all_odisha_districts_risks(user_id=uid)
        _invalidate_alert_caches()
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

    v_ref = _village_ref(int(village_id))
    if not v_ref:
        return jsonify({"status": "error", "message": "Invalid village_id."}), 400

    role_name = g.current_user["role_name"]
    is_verified = role_name in ("Administrator", "Agricultural Officer")
    src_type = "OFFICER_ADVISORY" if is_verified else "RESEARCH_MODEL"
    now_dt = dt.datetime.now()

    try:
        new_id = get_next_sequence("alert_id")
        db["risk_alerts"].insert_one({
            "alert_id": new_id,
            "village_id": int(village_id),
            "village_name_en": v_ref.get("village_name_en"),
            "village_name_or": v_ref.get("village_name_or"),
            "gp_id": v_ref.get("gp_id"),
            "gp_name_en": v_ref.get("gp_name_en"),
            "block_id": v_ref.get("block_id"),
            "block_name_en": v_ref.get("block_name_en"),
            "district_id": v_ref.get("district_id"),
            "district_name_en": v_ref.get("district_name_en"),
            "district_name_or": v_ref.get("district_name_or"),
            "alert_category": category,
            "severity": severity,
            "severity_rank": severity_to_rank(severity),
            "title_en": title_en[:200],
            "title_or": title_or[:255] if title_or else None,
            "description_en": desc_en,
            "description_or": desc_or,
            "source_type": src_type,
            "is_verified_advisory": is_verified,
            "status": "ACTIVE",
            "alert_date": now_dt,
            "alert_day": now_dt.strftime("%Y-%m-%d"),
            "resolved_at": None,
            "created_by": g.current_user["user_id"],
        })
        _invalidate_alert_caches()
        log_activity("CREATE_RISK_ALERT", "RISK_ALERTS", "alert", new_id, {"severity": severity, "category": category})
        return jsonify({"status": "success", "message": "Risk alert created.", "alert_id": new_id}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Failed to create alert."}), 400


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

    existing = db["risk_alerts"].find_one({"alert_id": alert_id}, {"resolved_at": 1})
    if not existing:
        return jsonify({"status": "error", "message": "Alert not found."}), 404

    patch = {
        "alert_category": category,
        "severity": severity,
        "severity_rank": severity_to_rank(severity),
        "description_en": desc_en,
        "status": status,
        "resolved_at": (existing.get("resolved_at") or dt.datetime.now()) if status == "RESOLVED" else None,
    }
    if title_en:
        patch["title_en"] = title_en[:200]

    db["risk_alerts"].update_one({"alert_id": alert_id}, {"$set": patch})
    _invalidate_alert_caches()
    log_activity("UPDATE_RISK_ALERT", "RISK_ALERTS", "alert", alert_id, {"status": status})
    return jsonify({"status": "success", "message": "Risk alert updated."})


@alert_bp.route("/<int:alert_id>/resolve", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer")
def resolve_alert(alert_id: int):
    res = db["risk_alerts"].update_one(
        {"alert_id": alert_id},
        {"$set": {"status": "RESOLVED", "resolved_at": dt.datetime.now()}},
    )
    if res.matched_count == 0:
        return jsonify({"status": "error", "message": "Alert not found."}), 404
    _invalidate_alert_caches()
    log_activity("RESOLVE_RISK_ALERT", "RISK_ALERTS", "alert", alert_id)
    return jsonify({"status": "success", "message": "Risk alert marked as resolved."})


@alert_bp.route("/evaluate-village/<int:village_id>", methods=["POST"])
@optional_auth
def evaluate_village_weather_risks(village_id: int):
    bundle = fetch_village_weather_bundle(village_id, force_refresh=True)
    if bundle.get("status") != "success":
        return jsonify(bundle), 200

    v_ref = _village_ref(village_id) or {}
    today_str = dt.date.today().isoformat()
    now_dt = dt.datetime.now()
    created = []
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None

    for ins in bundle.get("agricultural_insights", []):
        if ins["category"] == "Favorable conditions":
            continue
        exists = db["risk_alerts"].find_one(
            {"village_id": village_id, "alert_category": ins["category"], "status": "ACTIVE", "alert_day": today_str},
            {"alert_id": 1},
        )
        if exists:
            continue
        aid = get_next_sequence("alert_id")
        db["risk_alerts"].insert_one({
            "alert_id": aid,
            "village_id": village_id,
            "village_name_en": v_ref.get("village_name_en"),
            "village_name_or": v_ref.get("village_name_or"),
            "gp_id": v_ref.get("gp_id"),
            "gp_name_en": v_ref.get("gp_name_en"),
            "block_id": v_ref.get("block_id"),
            "block_name_en": v_ref.get("block_name_en"),
            "district_id": v_ref.get("district_id"),
            "district_name_en": v_ref.get("district_name_en"),
            "district_name_or": v_ref.get("district_name_or"),
            "alert_category": ins["category"],
            "severity": ins["severity"],
            "severity_rank": severity_to_rank(ins["severity"]),
            "title_en": ins["title_en"],
            "title_or": ins["title_or"],
            "description_en": f"{ins['advisory_en']} [Basis: {ins['threshold_basis']}]",
            "description_or": ins["advisory_or"],
            "source_type": "WEATHER_RULE_ENGINE",
            "is_verified_advisory": False,
            "status": "ACTIVE",
            "alert_date": now_dt,
            "alert_day": today_str,
            "resolved_at": None,
            "created_by": uid,
        })
        created.append(aid)

    return jsonify({
        "status": "success",
        "generated_alerts_count": len(created),
        "insights": bundle.get("agricultural_insights", []),
    })
