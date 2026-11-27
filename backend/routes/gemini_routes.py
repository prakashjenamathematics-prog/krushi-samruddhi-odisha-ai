from flask import Blueprint, jsonify, request

from services.gemini_service import generate_gemini_project_brief, get_gemini_status
from services.security import optional_auth, rate_limit

gemini_bp = Blueprint("gemini_bp", __name__, url_prefix="/api/gemini")


@gemini_bp.route("/status", methods=["GET"])
def gemini_status():
    return jsonify({"status": "success", "data": get_gemini_status()})


@gemini_bp.route("/brief", methods=["POST"])
@rate_limit(max_calls=45, period_seconds=60)
@optional_auth
def gemini_brief():
    body = request.get_json(silent=True) or {}
    domain = str(body.get("domain") or "universal_hub").strip()
    village_id = body.get("village_id")
    district_id = body.get("district_id")
    district_name = body.get("district_name")
    crop = body.get("crop")
    season = body.get("season")
    topic = body.get("topic")
    custom_query = body.get("query") or body.get("custom_query")
    extra_context = body.get("extra_context") if isinstance(body.get("extra_context"), dict) else None
    force_refresh = bool(body.get("force_refresh", False))

    if custom_query and len(str(custom_query)) > 600:
        return jsonify({"status": "error", "message": "Query exceeds 600 characters."}), 400

    res = generate_gemini_project_brief(
        domain=domain,
        village_id=int(village_id) if str(village_id or "").isdigit() else None,
        district_id=int(district_id) if str(district_id or "").isdigit() else None,
        district_name=str(district_name).strip() if district_name else None,
        crop=str(crop).strip() if crop else None,
        season=str(season).strip() if season else None,
        topic=str(topic).strip() if topic else None,
        custom_query=str(custom_query).strip() if custom_query else None,
        extra_context=extra_context,
        force_refresh=force_refresh,
    )
    return jsonify(res), 200
