from flask import Blueprint, jsonify, request
from pymongo import ASCENDING, DESCENDING

from database import clean_doc, db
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
    if did:
        row = db["villages"].find_one(
            {"district_id": did, "latitude": {"$ne": None}},
            {"village_id": 1},
            sort=[("village_id", ASCENDING)],
        )
        if row:
            return int(row["village_id"])
    row = db["villages"].find_one(
        {"district_name_en": "Khordha", "latitude": {"$ne": None}},
        {"village_id": 1},
        sort=[("village_id", ASCENDING)],
    )
    if row:
        return int(row["village_id"])
    row = db["villages"].find_one(
        {"latitude": {"$ne": None}},
        {"village_id": 1},
        sort=[("village_id", ASCENDING)],
    )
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
    if did:
        pipeline = [
            {"$match": {"district_id": int(did), "seasonal_rainfall_mm": {"$ne": None}}},
            {
                "$group": {
                    "_id": {"crop_year": "$crop_year", "crop_season": "$crop_season"},
                    "seasonal_rainfall_mm": {"$avg": "$seasonal_rainfall_mm"},
                    "seasonal_mean_temp_c": {"$avg": "$seasonal_mean_temp_c"},
                    "source": {"$max": "$data_source"},
                }
            },
            {"$sort": {"_id.crop_year": -1, "_id.crop_season": 1}},
            {"$limit": 40},
        ]
        for r in db["agricultural_records"].aggregate(pipeline):
            seasonal_history.append({
                "crop_year": int(r["_id"]["crop_year"]),
                "crop_season": r["_id"]["crop_season"],
                "seasonal_rainfall_mm": round(float(r["seasonal_rainfall_mm"] or 0), 2),
                "seasonal_mean_temp_c": round(float(r["seasonal_mean_temp_c"] or 0), 2),
                "source": r["source"],
                "data_type": "HISTORICAL",
            })

    return jsonify({
        "status": "success",
        "data_type": "HISTORICAL",
        "recent_daily_observations": recent_days,
        "district_seasonal_climatology": seasonal_history,
    })


@weather_bp.route("/district/<int:district_id>", methods=["GET"])
def get_weather_for_district(district_id: int):
    force = request.args.get("refresh", "0") == "1"
    v = db["villages"].find_one(
        {"district_id": district_id, "latitude": {"$ne": None}},
        {"village_id": 1},
        sort=[("village_id", ASCENDING)],
    )
    if not v:
        return jsonify({"status": "not_found", "message": "District has no geo-referenced village."}), 404
    bundle = fetch_village_weather_bundle(int(v["village_id"]), force_refresh=force)
    return jsonify(bundle)


@weather_bp.route("/summary", methods=["GET"])
@weather_bp.route("/trends", methods=["GET"])
def get_weather_summary():
    obs_rows = list(
        db["weather_data"]
        .find(
            {},
            {
                "_id": 0, "weather_id": 1, "village_id": 1, "village_name_en": 1, "village_name_or": 1,
                "district_name_en": 1, "district_name_or": 1, "recorded_date": 1, "observed_at": 1,
                "temperature": 1, "temp_min": 1, "temp_max": 1, "rainfall": 1, "humidity": 1,
                "wind_speed": 1, "weather_condition": 1, "source": 1, "data_type": 1,
            },
        )
        .sort("observed_at", DESCENDING)
        .limit(25)
    )

    annual_pipeline = [
        {"$match": {"seasonal_rainfall_mm": {"$ne": None}}},
        {
            "$group": {
                "_id": "$crop_year",
                "kharif_rain_mm": {
                    "$avg": {"$cond": [{"$eq": ["$crop_season", "Kharif"]}, "$seasonal_rainfall_mm", None]}
                },
                "rabi_rain_mm": {
                    "$avg": {"$cond": [{"$eq": ["$crop_season", "Rabi"]}, "$seasonal_rainfall_mm", None]}
                },
                "mean_temp_c": {"$avg": "$seasonal_mean_temp_c"},
            }
        },
        {"$sort": {"_id": 1}},
    ]
    annual_trends = list(db["agricultural_records"].aggregate(annual_pipeline))

    obs_list = []
    for r in obs_rows:
        item = clean_doc(r, iso_dates=True)
        for k, v in list(item.items()):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("weather_id", "village_id"):
                item[k] = float(v)
        obs_list.append(item)

    trends_list = [
        {
            "year": int(t["_id"]),
            "kharif_rain_mm": round(float(t["kharif_rain_mm"] or 0), 1),
            "rabi_rain_mm": round(float(t["rabi_rain_mm"] or 0), 1),
            "mean_temp_c": round(float(t["mean_temp_c"] or 0), 2),
        }
        for t in annual_trends
    ]

    return jsonify({
        "status": "success",
        "recent_village_observations": obs_list,
        "odisha_historical_rainfall_trends": trends_list,
    })
