import hashlib
import json
import threading
import time
import urllib.request
from typing import Any

from sqlalchemy import text

from config import Config
from database import engine
from services.weather_service import fetch_village_weather_bundle

_CACHE_LOCK = threading.Lock()
_GEMINI_CACHE: dict[str, tuple[float, dict]] = {}
_CACHE_TTL_SECONDS = 1200.0  # 20 minutes to protect free-tier quota & make repeat views instant

CANDIDATE_GEMINI_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-flash-lite-latest",
    "gemini-3.8-flash",
)


def _get_candidate_models() -> list[str]:
    return list(dict.fromkeys([m for m in [Config.GEMINI_MODEL, *CANDIDATE_GEMINI_MODELS] if m]))


def get_gemini_status() -> dict:
    return {
        "enabled": bool(Config.GEMINI_API_KEY),
        "configured_model": Config.GEMINI_MODEL,
        "fallback_models": _get_candidate_models(),
        "domains_supported": [
            "universal_hub",
            "village_profile",
            "weather_advisory",
            "yield_plan",
            "risk_mitigation",
            "plant_disease_vision",
            "sathi_chatbot",
        ],
    }


def gemini_generate_json(
    prompt: str,
    *,
    temperature: float = 0.25,
    max_output_tokens: int = 1100,
    timeout: int = 16,
    cache_key: str | None = None,
) -> tuple[dict | None, str | None]:
    """
    Centralized backend-only Google Gemini structured JSON call with:
      - Automatic failover across active Flash / Flash-Lite models
      - Multi-part thought filtering
      - Thread-safe 20-minute TTL caching
    Returns (parsed_json_dict, model_used) or (None, None) on fallback.
    """
    if not Config.GEMINI_API_KEY:
        return None, None

    if cache_key:
        now = time.time()
        with _CACHE_LOCK:
            cached = _GEMINI_CACHE.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
                return cached[1]["data"], cached[1]["model"]

    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_output_tokens,
            "responseMimeType": "application/json",
        },
    }).encode("utf-8")

    for g_model in _get_candidate_models():
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{g_model}:generateContent?key={Config.GEMINI_API_KEY}"
            )
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            parts = raw.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            text_parts = [p.get("text", "") for p in parts if not p.get("thought") and p.get("text")]
            txt = "\n".join(text_parts).strip()
            txt = txt.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            parsed = json.loads(txt)
            if isinstance(parsed, dict):
                if cache_key:
                    with _CACHE_LOCK:
                        if len(_GEMINI_CACHE) > 250:
                            # Evict oldest half
                            oldest = sorted(_GEMINI_CACHE.items(), key=lambda kv: kv[1][0])[:125]
                            for k, _ in oldest:
                                _GEMINI_CACHE.pop(k, None)
                        _GEMINI_CACHE[cache_key] = (time.time(), {"data": parsed, "model": g_model})
                return parsed, g_model
        except Exception:
            continue

    return None, None


def _resolve_location_context(
    village_id: int | None = None,
    district_id: int | None = None,
    district_name: str | None = None,
) -> dict:
    """Load authoritative Odisha location hierarchy & top district crops from MySQL."""
    ctx: dict[str, Any] = {
        "state": "Odisha",
        "country": "India",
        "district_id": None,
        "district_name_en": district_name or "Odisha (Statewide)",
        "district_name_or": "ଓଡ଼ିଶା",
        "block_name_en": None,
        "gp_name_en": None,
        "village_id": None,
        "village_name_en": None,
        "village_name_or": None,
        "latitude": None,
        "longitude": None,
        "top_crops": [],
        "active_alerts": [],
    }

    with engine.connect() as conn:
        if village_id:
            vrow = conn.execute(
                text("""
                    SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code,
                           v.latitude, v.longitude,
                           gp.gp_name_en, b.block_name_en,
                           d.district_id, d.district_name_en, d.district_name_or
                    FROM villages v
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    JOIN districts d ON b.district_id = d.district_id
                    WHERE v.village_id = :vid
                    LIMIT 1
                """),
                {"vid": int(village_id)},
            ).mappings().first()
            if vrow:
                ctx.update({
                    "village_id": int(vrow["village_id"]),
                    "village_name_en": vrow["village_name_en"],
                    "village_name_or": vrow["village_name_or"],
                    "lgd_code": vrow["lgd_code"],
                    "latitude": float(vrow["latitude"]) if vrow["latitude"] is not None else None,
                    "longitude": float(vrow["longitude"]) if vrow["longitude"] is not None else None,
                    "gp_name_en": vrow["gp_name_en"],
                    "block_name_en": vrow["block_name_en"],
                    "district_id": int(vrow["district_id"]),
                    "district_name_en": vrow["district_name_en"],
                    "district_name_or": vrow["district_name_or"],
                })
        elif district_id or district_name:
            if district_id:
                drow = conn.execute(
                    text("SELECT district_id, district_name_en, district_name_or FROM districts WHERE district_id = :did LIMIT 1"),
                    {"did": int(district_id)},
                ).mappings().first()
            else:
                drow = conn.execute(
                    text("SELECT district_id, district_name_en, district_name_or FROM districts WHERE LOWER(district_name_en) = LOWER(:dn) LIMIT 1"),
                    {"dn": str(district_name).strip()},
                ).mappings().first()
            if drow:
                ctx["district_id"] = int(drow["district_id"])
                ctx["district_name_en"] = drow["district_name_en"]
                ctx["district_name_or"] = drow["district_name_or"]

        if ctx["district_id"]:
            crows = conn.execute(
                text("""
                    SELECT c.crop_name_en, ar.crop_season,
                           ROUND(AVG(ar.yield_tonnes_per_ha), 2) AS avg_yield
                    FROM agricultural_records ar
                    JOIN crops c ON ar.crop_id = c.crop_id
                    WHERE ar.district_id = :did
                    GROUP BY c.crop_name_en, ar.crop_season
                    ORDER BY SUM(ar.cultivated_area_ha) DESC
                    LIMIT 6
                """),
                {"did": ctx["district_id"]},
            ).mappings().all()
            ctx["top_crops"] = [
                f"{r['crop_name_en']} ({r['crop_season']}, avg {r['avg_yield']} t/ha)"
                for r in crows
            ]

            arows = conn.execute(
                text("""
                    SELECT ra.alert_category, ra.severity, ra.title_en, ra.description_en
                    FROM risk_alerts ra
                    JOIN villages v ON ra.village_id = v.village_id
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    WHERE b.district_id = :did AND ra.status = 'ACTIVE'
                    ORDER BY FIELD(ra.severity, 'High', 'Medium', 'Low'), ra.alert_date DESC
                    LIMIT 4
                """),
                {"did": ctx["district_id"]},
            ).mappings().all()
            ctx["active_alerts"] = [
                f"[{r['severity']}] {r['alert_category']}: {r['title_en']}"
                for r in arows
            ]

    parts = [p for p in [ctx["village_name_en"], ctx["gp_name_en"], ctx["block_name_en"], ctx["district_name_en"], "Odisha, India"] if p]
    ctx["location_label"] = ", ".join(parts)
    return ctx


def _fallback_brief(domain: str, loc: dict, crop: str, topic: str) -> dict:
    """Reliable offline fallback when GEMINI_API_KEY is unset or unreachable."""
    place = loc["location_label"]
    crop_lbl = crop or "Paddy / Rice"
    return {
        "title_en": f"Odisha Agricultural Guidance — {loc['district_name_en']}",
        "title_or": f"ଓଡ଼ିଶା କୃଷି ପରାମର୍ଶ — {loc['district_name_or'] or loc['district_name_en']}",
        "summary_en": f"Grounded field recommendations for {crop_lbl} in {place} based on local Odisha cropping practices.",
        "summary_or": f"{place} ଅଞ୍ଚଳରେ {crop_lbl} ଚାଷ ପାଇଁ ସ୍ଥାନୀୟ ଓଡ଼ିଶା କୃଷି ପରାମର୍ଶ।",
        "key_points_en": [
            "Follow Soil Health Card NPK recommendations before applying urea or DAP.",
            "Monitor 7-day local rainfall and wind speed before spraying agrochemicals.",
            "Keep field bunds clean and ensure proper drainage during heavy rain.",
        ],
        "key_points_or": [
            "ୟୁରିଆ କିମ୍ବା ଡିଏପି ପ୍ରୟୋଗ ପୂର୍ବରୁ ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ ଅନୁସରଣ କରନ୍ତୁ।",
            "ଔଷଧ ସିଞ୍ଚନ ପୂର୍ବରୁ ୭ ଦିନିଆ ବର୍ଷା ଓ ପବନ ପୂର୍ବାନୁମାନ ଯାଞ୍ଚ କରନ୍ତୁ।",
            "ଅଧିକ ବର୍ଷା ସମୟରେ ଜମିରୁ ଜଳ ନିଷ୍କାସନ ବ୍ୟବସ୍ଥା ସୁରକ୍ଷିତ ରଖନ୍ତୁ।",
        ],
        "fertilizer_or_input_en": "Apply balanced NPK + well-decomposed Farmyard Manure (FYM) and Zinc Sulphate where deficient; avoid excess nitrogen top-dressing.",
        "fertilizer_or_input_or": "ସନ୍ତୁଳିତ N-P-K ସାର, ପଚା ଗୋବର ଖତ ଏବଂ ଆବଶ୍ୟକ ସ୍ଥଳେ ଜିଙ୍କ୍ ସଲଫେଟ୍ ପ୍ରୟୋଗ କରନ୍ତୁ; ଅତ୍ୟଧିକ ୟୁରିଆ ବ୍ୟବହାର କରନ୍ତୁ ନାହିଁ।",
        "schemes_and_support_en": "Eligible Odisha farmers can check CM-KISAN, PM-KISAN, PMFBY crop insurance, and KCC via Krushi Odisha / Ama Krushi Helpline (155333).",
        "schemes_and_support_or": "ଯୋଗ୍ୟ ଚାଷୀମାନେ CM-KISAN, PM-KISAN, PMFBY ଫସଲ ବୀମା ଏବଂ ଆମ କୃଷି ହେଲ୍ପଲାଇନ୍ (155333) ମାଧ୍ୟମରେ ସହାୟତା ପାଇପାରିବେ।",
        "caution_en": "Verify live market rates at your nearest RMC mandi / e-NAM and confirm agrochemical dosages with your Block Agriculture Officer.",
        "caution_or": "ସଦ୍ୟ ବଜାର ଦର ପାଇଁ ନିକଟସ୍ଥ ମଣ୍ଡି / e-NAM ଯାଞ୍ଚ କରନ୍ତୁ ଏବଂ କୀଟନାଶକ ମାତ୍ରା ପାଇଁ ବ୍ଲକ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
        "domain": domain,
        "topic": topic,
    }


def generate_gemini_project_brief(
    *,
    domain: str,
    village_id: int | None = None,
    district_id: int | None = None,
    district_name: str | None = None,
    crop: str | None = None,
    season: str | None = None,
    topic: str | None = None,
    custom_query: str | None = None,
    extra_context: dict | None = None,
    force_refresh: bool = False,
) -> dict:
    """
    Universal Gemini Agricultural Intelligence generator for ALL modules in Krushi Samruddhi Odisha AI:
      - universal_hub: Any topic/query (crops, fertilizers, soil, schemes, pests, irrigation, mandi/MSP guide, allied farming)
      - village_profile: Complete village-level agro-profile, soil & seasonal crop guide
      - weather_advisory: 7-day agro-meteorological field action plan grounded on live Open-Meteo data
      - yield_plan: Crop yield optimization, NPK split fertilizer schedule & irrigation guidance
      - risk_mitigation: Actionable farmer protection checklist for active Odisha risk alerts
    """
    dom = (domain or "universal_hub").strip().lower()
    loc = _resolve_location_context(
        village_id=village_id,
        district_id=district_id,
        district_name=district_name,
    )
    active_crop = (crop or "").strip() or (
        loc["top_crops"][0].split("(")[0].strip() if loc["top_crops"] else "Rice (Paddy)"
    )
    active_season = (season or "").strip() or "Rabi / Post-Kharif"
    active_topic = (topic or "").strip() or dom
    extra = extra_context if isinstance(extra_context, dict) else {}

    # Ground live weather automatically when village_id is known and not already supplied
    weather_snapshot = extra.get("weather")
    if not weather_snapshot and loc["village_id"]:
        try:
            wb = fetch_village_weather_bundle(loc["village_id"], force_refresh=False)
            if wb and wb.get("status") == "success":
                cur = wb.get("current", {})
                weather_snapshot = {
                    "temperature_c": cur.get("temperature"),
                    "soil_temp_0cm_c": cur.get("soil_temp_0cm_c"),
                    "soil_moisture_pct": cur.get("soil_moisture_pct"),
                    "humidity_pct": cur.get("humidity"),
                    "wind_kmh": cur.get("wind_speed"),
                    "rain_mm": cur.get("rainfall"),
                    "condition": cur.get("weather_condition"),
                    "forecast_3d": [
                        {
                            "date": f.get("date"),
                            "max_c": f.get("temp_max"),
                            "min_c": f.get("temp_min"),
                            "rain_mm": f.get("rainfall_mm"),
                        }
                        for f in (wb.get("forecast") or [])[:3]
                    ],
                }
        except Exception:
            weather_snapshot = None

    grounded_lines = [
        f"Location: {loc['location_label']}",
        f"Crop Focus: {active_crop} | Season: {active_season}",
        f"Date (IST): {time.strftime('%Y-%m-%d')}",
    ]
    if loc["top_crops"]:
        grounded_lines.append("MySQL District Historical Top Crops: " + "; ".join(loc["top_crops"]))
    if loc["active_alerts"]:
        grounded_lines.append("Live Active MySQL Risk Alerts: " + " | ".join(loc["active_alerts"]))
    if weather_snapshot:
        grounded_lines.append("Live Open-Meteo Telemetry: " + json.dumps(weather_snapshot, ensure_ascii=False))
    if extra:
        safe_extra = {k: v for k, v in extra.items() if k != "weather"}
        if safe_extra:
            grounded_lines.append("Module Inputs / Outputs: " + json.dumps(safe_extra, ensure_ascii=False)[:900])

    domain_instructions = {
        "universal_hub": (
            f"Provide comprehensive, practical Odisha farming intelligence for topic='{active_topic}'"
            + (f" answering the farmer's specific request: '{custom_query}'." if custom_query else ".")
            + " Cover local crop practices, soil/fertilizer advice, Odisha govt schemes (CM-KISAN, PM-KISAN, PMFBY, KCC, MKUY), and field tips."
        ),
        "village_profile": (
            "Generate a complete village-specific Odisha agricultural profile for this exact village/block/district: "
            "best Kharif/Rabi/Summer crops, typical local soil characteristics & conditioning, irrigation/drainage strategy, "
            "balanced fertilizer guidance, and relevant Odisha government schemes & KVK/Block support."
        ),
        "weather_advisory": (
            "Generate a crisp, practical 7-day Agro-Meteorological Field Action Plan strictly grounded on the Live Open-Meteo Telemetry above: "
            "spraying safety window (based on wind & rain), irrigation timing (based on soil moisture & temp), "
            "harvesting/drying window, and pest/fungal weather vigilance."
        ),
        "yield_plan": (
            "Generate a tailored Yield-Boosting Cultivation & Fertilizer Schedule strictly grounded on the crop, district, season, "
            "and ML yield/irrigation output provided above: exact basal & top-dressing NPK/Zn/FYM guidance, critical irrigation stages, "
            "and practical steps to maximize grain/pod quality in Odisha conditions."
        ),
        "risk_mitigation": (
            "Generate an urgent, practical Farmer Crop-Protection & Risk Mitigation Checklist strictly grounded on the active alerts "
            "and local weather provided above: immediate 24-48 hour field actions, drainage/wind/heat/pest protection, "
            "post-event foliar recovery nutrition, and PMFBY / Ama Krushi (155333) reporting steps."
        ),
    }

    task_instruction = domain_instructions.get(dom, domain_instructions["universal_hub"])
    prompt = (
        "You are an authoritative Odisha Agricultural Scientist (OUAT / Krushi Odisha standards).\n"
        f"TASK: {task_instruction}\n\n"
        "GROUNDED LIVE PROJECT DATA:\n"
        + "\n".join(grounded_lines)
        + "\n\nSTRICT HONESTY RULES:\n"
        "1. Use ONLY the live weather, alert, and crop metrics supplied above — NEVER invent live mandi prices, live pH numbers, or fake sensor readings.\n"
        "2. If live mandi prices are asked, state clearly to verify today's live auction price on e-NAM or the nearest Odisha RMC mandi, and give general storage/grading/MSP guidance separately.\n"
        "3. Keep language practical, clear, and concise for rural Odisha farmers.\n"
        "4. NEVER mention ML algorithm names (XGBoost, DQN, RL, CNN, EfficientNet, MobileNet).\n"
        "5. Keep every value crisp and concise (1-2 short sentences per field) so JSON is complete and never truncated.\n\n"
        "Return ONLY valid JSON with these exact keys:\n"
        "{\n"
        '  "title_en": "Short 4-8 word heading in English",\n'
        '  "title_or": "Same heading in natural Odia script",\n'
        '  "summary_en": "2 clear, location-specific sentences in English",\n'
        '  "summary_or": "Same summary in natural Odia script",\n'
        '  "key_points_en": ["Actionable point 1", "Actionable point 2", "Actionable point 3", "Actionable point 4"],\n'
        '  "key_points_or": ["Odia point 1", "Odia point 2", "Odia point 3", "Odia point 4"],\n'
        '  "fertilizer_or_input_en": "Specific balanced fertilizer / soil / input guidance in 1-2 sentences",\n'
        '  "fertilizer_or_input_or": "Same fertilizer / input guidance in Odia script",\n'
        '  "schemes_and_support_en": "Relevant Odisha/Central schemes & helplines (CM-KISAN, PMFBY, KCC, Ama Krushi 155333) in 1-2 sentences",\n'
        '  "schemes_and_support_or": "Same schemes & helplines in Odia script",\n'
        '  "caution_en": "1 concise verification / safety note",\n'
        '  "caution_or": "Same note in Odia script"\n'
        "}"
    )

    key_material = json.dumps({
        "dom": dom,
        "vid": loc["village_id"],
        "did": loc["district_id"],
        "crop": active_crop.lower(),
        "season": active_season.lower(),
        "topic": active_topic.lower(),
        "q": (custom_query or "").strip().lower(),
        "extra": extra,
    }, sort_keys=True, ensure_ascii=False)
    cache_key = None if force_refresh else hashlib.sha256(key_material.encode("utf-8")).hexdigest()

    parsed, model_used = gemini_generate_json(
        prompt,
        temperature=0.25,
        max_output_tokens=2200,
        timeout=20,
        cache_key=cache_key,
    )

    if parsed and parsed.get("summary_en"):
        return {
            "status": "success",
            "powered_by": "Google Gemini",
            "gemini_verified": True,
            "model": model_used,
            "domain": dom,
            "location": loc["location_label"],
            "crop": active_crop,
            "data": parsed,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }

    fb = _fallback_brief(dom, loc, active_crop, active_topic)
    return {
        "status": "success",
        "powered_by": "Odisha Local Knowledge Fallback",
        "gemini_verified": False,
        "model": None,
        "domain": dom,
        "location": loc["location_label"],
        "crop": active_crop,
        "data": fb,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
