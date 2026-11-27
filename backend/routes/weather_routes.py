from flask import Blueprint, jsonify, request
from sqlalchemy import text

from database import engine
from services.weather_service import (
    fetch_coordinate_live_telemetry,
    fetch_odisha_live_districts_grid,
    fetch_village_weather_bundle,
)

weather_bp = Blueprint("weather_bp", __name__, url_prefix="/api/weather")


def _resolve_village_from_args() -> int | None:
    vid = request.args.get("village_id", type=int)
    if vid:
        return vid
    did = request.args.get("district_id", type=int)
    with engine.connect() as conn:
        if did:
            row = conn.execute(
                text("""
                    SELECT v.village_id FROM villages v
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    WHERE b.district_id = :did AND v.latitude IS NOT NULL
                    ORDER BY v.village_id LIMIT 1
                """),
                {"did": did},
            ).mappings().first()
            if row:
                return int(row["village_id"])
        # Default to Khordha / Bhubaneswar region village if available, else first georeferenced village
        row = conn.execute(
            text("""
                SELECT v.village_id FROM villages v
                JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                JOIN blocks b ON gp.block_id = b.block_id
                JOIN districts d ON b.district_id = d.district_id
                WHERE d.district_name_en = 'Khordha' AND v.latitude IS NOT NULL
                ORDER BY v.village_id LIMIT 1
            """)
        ).mappings().first()
        if row:
            return int(row["village_id"])
        row = conn.execute(
            text("SELECT village_id FROM villages WHERE latitude IS NOT NULL ORDER BY village_id LIMIT 1")
        ).mappings().first()
        return int(row["village_id"]) if row else None


@weather_bp.route("", methods=["GET"])
@weather_bp.route("/current", methods=["GET"])
def get_weather_current():
    vid = _resolve_village_from_args()
    if not vid:
        return jsonify({"status": "error", "message": "No geo-referenced village found."}), 404
    force = request.args.get("refresh", "0") == "1"
    bundle = fetch_village_weather_bundle(vid, force_refresh=force)
    code = 200 if bundle.get("status") == "success" else (404 if bundle.get("status") == "not_found" else 200)
    return jsonify(bundle), code


@weather_bp.route("/live", methods=["GET"])
def get_weather_live_realtime():
    """
    Real-time environmental telemetry endpoint:
      - Supports ?lat=<float>&lon=<float> (browser GPS)
      - Or ?village_id=<int> / ?district_id=<int>
    """
    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    if lat is not None and lon is not None:
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return jsonify({"status": "error", "message": "Invalid latitude or longitude bounds."}), 400
        label_en = request.args.get("label", "Live GPS Location")
        bundle = fetch_coordinate_live_telemetry(lat, lon, label_en=label_en)
        return jsonify(bundle), 200

    vid = _resolve_village_from_args()
    if not vid:
        return jsonify({"status": "error", "message": "No geo-referenced village found."}), 404
    force = request.args.get("refresh", "1") == "1"
    bundle = fetch_village_weather_bundle(vid, force_refresh=force)
    return jsonify(bundle), 200


@weather_bp.route("/live-odisha-grid", methods=["GET"])
def get_live_odisha_grid():
    force = request.args.get("refresh", "0") == "1"
    grid = fetch_odisha_live_districts_grid(force_refresh=force)
    return jsonify(grid), 200


@weather_bp.route("/<int:village_id>", methods=["GET"])
@weather_bp.route("/village/<int:village_id>", methods=["GET"])
def get_weather_for_village(village_id: int):
    force = request.args.get("refresh", "0") == "1"
    bundle = fetch_village_weather_bundle(village_id, force_refresh=force)
    code = 404 if bundle.get("status") == "not_found" else 200
    return jsonify(bundle), code


@weather_bp.route("/forecast", methods=["GET"])
def get_weather_forecast():
    vid = _resolve_village_from_args()
    if not vid:
        return jsonify({"status": "error", "message": "village_id is required."}), 400
    bundle = fetch_village_weather_bundle(vid)
    if bundle.get("status") != "success":
        return jsonify(bundle), 200
    return jsonify({
        "status": "success",
        "data_type": "FORECAST",
        "source": bundle["source"],
        "village": bundle["village"],
        "forecast": bundle.get("forecast", []),
        "agricultural_insights": bundle.get("agricultural_insights", []),
    })


@weather_bp.route("/historical", methods=["GET"])
def get_weather_historical():
    vid = request.args.get("village_id", type=int)
    did = request.args.get("district_id", type=int)

    recent_days = []
    if vid:
        bundle = fetch_village_weather_bundle(vid)
        if bundle.get("status") == "success":
            recent_days = bundle.get("historical_recent", [])
            did = did or bundle["village"]["district_id"]

    seasonal_history = []
    with engine.connect() as conn:
        if did:
            rows = conn.execute(
                text("""
                    SELECT crop_year, crop_season,
                           ROUND(AVG(seasonal_rainfall_mm), 2) AS seasonal_rainfall_mm,
                           ROUND(AVG(seasonal_mean_temp_c), 2) AS seasonal_mean_temp_c,
                           MAX(data_source) AS source
                    FROM agricultural_records
                    WHERE district_id = :did AND seasonal_rainfall_mm IS NOT NULL
                    GROUP BY crop_year, crop_season
                    ORDER BY crop_year DESC, crop_season
                    LIMIT 40
                """),
                {"did": did},
            ).mappings().all()
            seasonal_history = [
                {
                    "crop_year": int(r["crop_year"]),
                    "crop_season": r["crop_season"],
                    "seasonal_rainfall_mm": float(r["seasonal_rainfall_mm"] or 0),
                    "seasonal_mean_temp_c": float(r["seasonal_mean_temp_c"] or 0),
                    "source": r["source"],
                    "data_type": "HISTORICAL",
                }
                for r in rows
            ]

    return jsonify({
        "status": "success",
        "data_type": "HISTORICAL",
        "recent_daily_observations": recent_days,
        "district_seasonal_climatology": seasonal_history,
    })


@weather_bp.route("/district/<int:district_id>", methods=["GET"])
def get_weather_for_district(district_id: int):
    force = request.args.get("refresh", "0") == "1"
    with engine.connect() as conn:
        v = conn.execute(
            text("""
                SELECT v.village_id FROM villages v
                JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                JOIN blocks b ON gp.block_id = b.block_id
                WHERE b.district_id = :did AND v.latitude IS NOT NULL
                ORDER BY v.village_id LIMIT 1
            """),
            {"did": district_id},
        ).mappings().first()
    if not v:
        return jsonify({"status": "not_found", "message": "District has no geo-referenced village."}), 404
    bundle = fetch_village_weather_bundle(int(v["village_id"]), force_refresh=force)
    return jsonify(bundle)


@weather_bp.route("/summary", methods=["GET"])
@weather_bp.route("/trends", methods=["GET"])
def get_weather_summary():
    with engine.connect() as conn:
        obs_rows = conn.execute(
            text("""
                SELECT w.weather_id, w.village_id, v.village_name_en, v.village_name_or,
                       d.district_name_en, d.district_name_or,
                       w.recorded_date, w.observed_at, w.temperature, w.temp_min, w.temp_max,
                       w.rainfall, w.humidity, w.wind_speed, w.weather_condition, w.source, w.data_type
                FROM weather_data w
                JOIN villages v ON w.village_id = v.village_id
                JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                JOIN blocks b ON gp.block_id = b.block_id
                JOIN districts d ON b.district_id = d.district_id
                ORDER BY w.observed_at DESC
                LIMIT 25
            """)
        ).mappings().all()

        annual_trends = conn.execute(
            text("""
                SELECT crop_year,
                       ROUND(AVG(CASE WHEN crop_season = 'Kharif' THEN seasonal_rainfall_mm END), 1) AS kharif_rain_mm,
                       ROUND(AVG(CASE WHEN crop_season = 'Rabi' THEN seasonal_rainfall_mm END), 1) AS rabi_rain_mm,
                       ROUND(AVG(seasonal_mean_temp_c), 2) AS mean_temp_c
                FROM agricultural_records
                WHERE seasonal_rainfall_mm IS NOT NULL
                GROUP BY crop_year
                ORDER BY crop_year ASC
            """)
        ).mappings().all()

    obs_list = []
    for r in obs_rows:
        item = dict(r)
        for k, v in list(item.items()):
            if hasattr(v, "isoformat"):
                item[k] = v.isoformat()
            elif hasattr(v, "__float__") and k not in ("weather_id", "village_id"):
                item[k] = float(v)
        obs_list.append(item)

    trends_list = []
    for t in annual_trends:
        trends_list.append({
            "year": int(t["crop_year"]),
            "kharif_rain_mm": float(t["kharif_rain_mm"] or 0),
            "rabi_rain_mm": float(t["rabi_rain_mm"] or 0),
            "mean_temp_c": float(t["mean_temp_c"] or 0),
        })

    return jsonify({
        "status": "success",
        "recent_village_observations": obs_list,
        "odisha_historical_rainfall_trends": trends_list,
    })
