import json
from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING

from database import clean_doc, db
from project_paths import PROJECT_DIR
from services.ai_service import (
    get_model_registry_dashboard,
    get_rl_recommendation_service,
    predict_crop_yield_service,
    predict_plant_disease_service,
)
from services.security import log_activity, optional_auth, rate_limit, validate_uploaded_image

ai_bp = Blueprint("ai_bp", __name__, url_prefix="/api")


@ai_bp.route("/predict/yield", methods=["POST"])
@rate_limit(max_calls=45, period_seconds=60)
@optional_auth
def predict_yield():
    payload = request.get_json(silent=True) or {}
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None
    result, status_code = predict_crop_yield_service(payload, user_id=uid)
    if status_code == 200:
        log_activity("PREDICT_YIELD", "AI_YIELD", "crop", payload.get("crop"))
    return jsonify(result), status_code


@ai_bp.route("/predict/yield/metadata", methods=["GET"])
def yield_metadata():
    rep_path = PROJECT_DIR / "ml" / "yield_prediction" / "artifacts" / "yield_evaluation_report.json"
    report = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else None
    crops = [
        r["crop_name_en"]
        for r in db["crops"].find({}, {"_id": 0, "crop_name_en": 1}).sort("crop_name_en", ASCENDING)
    ]
    return jsonify({
        "status": "success",
        "supported_crops": crops,
        "supported_seasons": ["Kharif", "Rabi", "Autumn", "Winter", "Summer", "Whole Year"],
        "evaluation_report": report,
    })


@ai_bp.route("/predict/yield/history", methods=["GET"])
def yield_history():
    rows = list(
        db["yield_predictions"]
        .find({}, {"_id": 0})
        .sort("created_at", DESCENDING)
    )
    out = []
    for r in rows:
        item = clean_doc(r, iso_dates=True)
        for k, v in list(item.items()):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("prediction_id", "village_id", "district_id", "user_id"):
                item[k] = float(v)
        out.append(item)
    return jsonify({"status": "success", "count": len(out), "data": out})


@ai_bp.route("/recommendations/agriculture", methods=["POST", "GET"])
@rate_limit(max_calls=45, period_seconds=60)
@optional_auth
def agriculture_recommendations():
    if request.method == "GET":
        rep_path = PROJECT_DIR / "ml" / "recommendation_engine" / "artifacts" / "rl_evaluation_report.json"
        report = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else None
        rows = list(
            db["rl_recommendations"]
            .find({}, {"_id": 0})
            .sort("created_at", DESCENDING)
        )
        hist = []
        for r in rows:
            item = clean_doc(r, iso_dates=True)
            for k, v in list(item.items()):
                if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ("recommendation_id", "village_id", "user_id"):
                    item[k] = float(v)
            item["irrigation_available"] = bool(item.get("irrigation_available"))
            item["is_simulation_based"] = bool(item.get("is_simulation_based", True))
            hist.append(item)

        return jsonify({
            "status": "success",
            "evaluation_report": report,
            "history": hist,
        })

    payload = request.get_json(silent=True) or {}
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None
    result, status_code = get_rl_recommendation_service(payload, user_id=uid)
    if status_code == 200:
        log_activity("RL_RECOMMENDATION", "AI_RL", "crop", payload.get("crop"))
    return jsonify(result), status_code


@ai_bp.route("/predict/disease", methods=["POST"])
@rate_limit(max_calls=25, period_seconds=60)
@optional_auth
def predict_disease():
    file_obj = request.files.get("image")
    pil_img, err = validate_uploaded_image(file_obj)
    if err or pil_img is None:
        return jsonify({"status": "error", "message": err or "Invalid image."}), 400

    crop_selected = request.form.get("crop") or None
    model_choice = request.form.get("model") or "both"
    include_gradcam = request.form.get("gradcam", "true").lower() != "false"
    village_id = request.form.get("village_id", type=int)
    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None

    result, status_code = predict_plant_disease_service(
        pil_img=pil_img,
        crop_selected=crop_selected,
        model_choice=model_choice,
        include_gradcam=include_gradcam,
        image_filename=file_obj.filename or "leaf.jpg",
        village_id=village_id,
        user_id=uid,
    )
    if status_code == 200:
        log_activity("PREDICT_DISEASE", "AI_DISEASE", "image", file_obj.filename)
    return jsonify(result), status_code


@ai_bp.route("/predict/disease/metadata", methods=["GET"])
def disease_metadata():
    rep_path = PROJECT_DIR / "ml" / "plant_disease" / "artifacts" / "disease_models_evaluation_report.json"
    meta_path = PROJECT_DIR / "ml" / "plant_disease" / "artifacts" / "class_index_mapping_v1.json"
    report = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else None
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else None
    return jsonify({
        "status": "success",
        "supported_crops": sorted(meta["crops_to_classes"].keys()) if meta else [],
        "num_classes": meta["num_classes"] if meta else 50,
        "evaluation_report": report,
    })


@ai_bp.route("/predict/disease/history", methods=["GET"])
def disease_history():
    rows = list(
        db["disease_predictions"]
        .find({}, {"_id": 0})
        .sort("created_at", DESCENDING)
    )
    out = []
    for r in rows:
        item = clean_doc(r, iso_dates=True)
        item["confidence"] = float(item.get("confidence") or 0.0)
        out.append(item)
    return jsonify({"status": "success", "count": len(out), "data": out})


@ai_bp.route("/models/registry", methods=["GET"])
def models_registry():
    return jsonify({
        "status": "success",
        "data": get_model_registry_dashboard(),
    })
