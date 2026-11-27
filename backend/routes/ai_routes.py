import json
from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from database import engine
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
    with engine.connect() as conn:
        crops = [r[0] for r in conn.execute(text("SELECT crop_name_en FROM crops ORDER BY crop_name_en")).all()]
    return jsonify({
        "status": "success",
        "supported_crops": crops,
        "supported_seasons": ["Kharif", "Rabi", "Autumn", "Winter", "Summer", "Whole Year"],
        "evaluation_report": report,
    })


@ai_bp.route("/predict/yield/history", methods=["GET"])
def yield_history():
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT yp.prediction_id, yp.crop_name, yp.crop_season, yp.cultivated_area_ha,
                       yp.rainfall_mm, yp.temperature_c, yp.predicted_yield_t_ha, yp.predicted_total_tonnes,
                       yp.uncertainty_low_t_ha, yp.uncertainty_high_t_ha, yp.model_version, yp.created_at,
                       d.district_name_en, d.district_name_or, v.village_name_en
                FROM yield_predictions yp
                LEFT JOIN districts d ON yp.district_id = d.district_id
                LEFT JOIN villages v ON yp.village_id = v.village_id
                ORDER BY yp.created_at DESC
            """)
        ).mappings().all()

    out = []
    for r in rows:
        item = dict(r)
        for k, v in list(item.items()):
            if hasattr(v, "isoformat"):
                item[k] = v.isoformat()
            elif hasattr(v, "__float__") and k != "prediction_id":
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
        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT r.recommendation_id, r.crop_name, r.growth_stage, r.soil_moisture_pct,
                           r.rainfall_mm, r.temperature_c, r.soil_type, r.irrigation_available,
                           r.recommended_action_code, r.recommended_action_en, r.recommended_action_or,
                           r.reason_en, r.reason_or, r.model_name, r.model_version, r.is_simulation_based,
                           r.created_at, v.village_name_en
                    FROM rl_recommendations r
                    LEFT JOIN villages v ON r.village_id = v.village_id
                    ORDER BY r.created_at DESC
                """)
            ).mappings().all()

        hist = []
        for r in rows:
            item = dict(r)
            for k, v in list(item.items()):
                if hasattr(v, "isoformat"):
                    item[k] = v.isoformat()
                elif hasattr(v, "__float__") and k not in ("recommendation_id", "irrigation_available", "is_simulation_based"):
                    item[k] = float(v)
            item["irrigation_available"] = bool(item["irrigation_available"])
            item["is_simulation_based"] = bool(item["is_simulation_based"])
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
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT disease_pred_id, crop_selected, predicted_crop, predicted_disease,
                       canonical_label, confidence, model_used, model_version,
                       image_filename, advisory_en, advisory_or, created_at
                FROM disease_predictions
                ORDER BY created_at DESC
            """)
        ).mappings().all()

    out = []
    for r in rows:
        item = dict(r)
        item["confidence"] = float(item["confidence"])
        if hasattr(item.get("created_at"), "isoformat"):
            item["created_at"] = item["created_at"].isoformat()
        out.append(item)
    return jsonify({"status": "success", "count": len(out), "data": out})


@ai_bp.route("/models/registry", methods=["GET"])
def models_registry():
    return jsonify({
        "status": "success",
        "data": get_model_registry_dashboard(),
    })
