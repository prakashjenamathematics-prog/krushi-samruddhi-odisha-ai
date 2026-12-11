import datetime as dt

from flask import Blueprint, g, jsonify, request
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from config import Config
from database import clean_doc, db, get_next_sequence, mongo_client
from project_paths import DATASETS_DIR
from services.ai_service import get_model_registry_dashboard
from services.security import hash_password, log_activity, roles_required

admin_bp = Blueprint("admin_bp", __name__, url_prefix="/api/admin")


@admin_bp.route("/users", methods=["GET"])
@roles_required("Administrator")
def list_users():
    rows = list(
        db["users"]
        .find({}, {"_id": 0, "password_hash": 0})
        .sort("user_id", ASCENDING)
    )
    out = []
    for r in rows:
        item = clean_doc(r, iso_dates=True)
        item["is_active"] = bool(item.get("is_active", True))
        out.append(item)
    return jsonify({"status": "success", "count": len(out), "data": out})


@admin_bp.route("/users", methods=["POST"])
@roles_required("Administrator")
def create_user():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username") or "").strip()
    email = str(body.get("email") or "").strip()
    password = str(body.get("password") or "")
    full_name = str(body.get("full_name") or "").strip()
    full_name_or = str(body.get("full_name_or") or "").strip() or None
    phone = str(body.get("phone") or "").strip() or None
    role_id = int(body.get("role_id") or 4)
    pref_lang = str(body.get("preferred_language") or "or").strip()
    district_id = body.get("district_id")

    if len(username) < 3 or "@" not in email or len(password) < 8 or len(full_name) < 2:
        return jsonify({
            "status": "error",
            "message": "Valid username (min 3), email, full_name, and password (min 8 chars) are required.",
        }), 400

    role_doc = db["roles"].find_one({"role_id": role_id}, {"_id": 0})
    if not role_doc:
        return jsonify({"status": "error", "message": "Invalid role_id."}), 400

    did_val = int(district_id) if district_id else None
    d_name_en = None
    if did_val:
        d_doc = db["districts"].find_one({"district_id": did_val}, {"district_name_en": 1})
        d_name_en = d_doc.get("district_name_en") if d_doc else None

    pw_hash = hash_password(password)
    now = dt.datetime.now()
    try:
        new_uid = get_next_sequence("user_id")
        db["users"].insert_one({
            "user_id": new_uid,
            "role_id": role_id,
            "role_name": role_doc.get("role_name"),
            "role_name_or": role_doc.get("role_name_or"),
            "username": username[:80],
            "email": email[:150],
            "password_hash": pw_hash,
            "full_name": full_name[:150],
            "full_name_or": full_name_or[:150] if full_name_or else None,
            "phone": phone[:25] if phone else None,
            "preferred_language": pref_lang if pref_lang in ("or", "en") else "or",
            "district_id": did_val,
            "district_name_en": d_name_en,
            "village_id": None,
            "notifications_enabled": True,
            "is_active": True,
            "last_login_at": None,
            "created_at": now,
            "updated_at": now,
        })
        log_activity("ADMIN_CREATE_USER", "ADMIN", "user", new_uid, {"username": username, "role_id": role_id})
        return jsonify({"status": "success", "message": "User created successfully.", "user_id": new_uid}), 201
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Username or email already exists."}), 409
    except Exception:
        return jsonify({"status": "error", "message": "Unable to create user."}), 400


@admin_bp.route("/users/<int:user_id>", methods=["PUT"])
@roles_required("Administrator")
def edit_user(user_id: int):
    body = request.get_json(silent=True) or {}
    full_name = str(body.get("full_name") or "").strip()
    full_name_or = str(body.get("full_name_or") or "").strip() or None
    email = str(body.get("email") or "").strip()
    phone = str(body.get("phone") or "").strip() or None
    role_id = int(body.get("role_id") or 4)
    district_id = body.get("district_id")
    new_password = str(body.get("password") or "").strip()

    if len(full_name) < 2 or "@" not in email:
        return jsonify({"status": "error", "message": "Valid full_name and email are required."}), 400
    if new_password and len(new_password) < 8:
        return jsonify({"status": "error", "message": "Password must be at least 8 characters."}), 400

    role_doc = db["roles"].find_one({"role_id": role_id}, {"_id": 0})
    if not role_doc:
        return jsonify({"status": "error", "message": "Invalid role_id."}), 400

    did_val = int(district_id) if district_id else None
    d_name_en = None
    if did_val:
        d_doc = db["districts"].find_one({"district_id": did_val}, {"district_name_en": 1})
        d_name_en = d_doc.get("district_name_en") if d_doc else None

    patch = {
        "full_name": full_name[:150],
        "full_name_or": full_name_or[:150] if full_name_or else None,
        "email": email[:150],
        "phone": phone[:25] if phone else None,
        "role_id": role_id,
        "role_name": role_doc.get("role_name"),
        "role_name_or": role_doc.get("role_name_or"),
        "district_id": did_val,
        "district_name_en": d_name_en,
        "updated_at": dt.datetime.now(),
    }
    if new_password:
        patch["password_hash"] = hash_password(new_password)

    try:
        res = db["users"].update_one({"user_id": user_id}, {"$set": patch})
        if res.matched_count == 0:
            return jsonify({"status": "error", "message": "User not found."}), 404
        log_activity("ADMIN_UPDATE_USER", "ADMIN", "user", user_id, {"role_id": role_id})
        return jsonify({"status": "success", "message": "User updated successfully."})
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Email already in use."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update user."}), 400


@admin_bp.route("/users/<int:user_id>/status", methods=["PATCH"])
@roles_required("Administrator")
def toggle_user_status(user_id: int):
    if user_id == g.current_user["user_id"]:
        return jsonify({"status": "error", "message": "Administrators cannot deactivate their own active account."}), 400

    body = request.get_json(silent=True) or {}
    is_active = bool(body.get("is_active", True))
    res = db["users"].update_one(
        {"user_id": user_id},
        {"$set": {"is_active": is_active, "updated_at": dt.datetime.now()}},
    )
    if res.matched_count == 0:
        return jsonify({"status": "error", "message": "User not found."}), 404
    log_activity("ADMIN_USER_STATUS", "ADMIN", "user", user_id, {"is_active": is_active})
    return jsonify({"status": "success", "message": "Account status updated."})


@admin_bp.route("/roles", methods=["GET"])
@roles_required("Administrator")
def list_roles():
    user_counts = {
        int(c["_id"]): int(c["cnt"])
        for c in db["users"].aggregate([{"$group": {"_id": "$role_id", "cnt": {"$sum": 1}}}])
        if c["_id"] is not None
    }
    rows = list(db["roles"].find({}, {"_id": 0}).sort("role_id", ASCENDING))
    out = []
    for r in rows:
        d = clean_doc(r, iso_dates=True)
        d["user_count"] = user_counts.get(int(d["role_id"]), 0)
        out.append(d)
    return jsonify({"status": "success", "data": out})


@admin_bp.route("/audit-logs", methods=["GET"])
@roles_required("Administrator")
def list_audit_logs():
    limit = min(10000, max(10, request.args.get("limit", default=250, type=int)))
    module_filter = (request.args.get("module") or "").strip()

    filt = {"module_name": module_filter} if module_filter else {}
    rows = list(
        db["user_activity_logs"]
        .find(filt, {"_id": 0})
        .sort("log_id", DESCENDING)
        .limit(limit)
    )
    out = [clean_doc(r, iso_dates=True) for r in rows]
    return jsonify({"status": "success", "count": len(out), "data": out})


@admin_bp.route("/system-status", methods=["GET"])
@roles_required("Administrator", "Researcher")
def system_status():
    gis_shp = DATASETS_DIR / "GIS" / "ODISHA" / "ODISHA.shp"
    ver = "8.0"
    try:
        info = mongo_client.server_info()
        ver = str(info.get("version") or "8.0")
    except Exception:
        pass

    return jsonify({
        "status": "success",
        "data": {
            "database": {
                "engine": "MongoDB Atlas",
                "version": ver,
                "schema": db.name,
                "charset": "UTF-8 BSON (Odia Unicode)",
                "connected": True,
            },
            "weather_provider": {
                "provider": "Open-Meteo Meteorological API + NASA POWER Historical Agroclimatology",
                "cache_ttl_minutes": Config.WEATHER_CACHE_TTL_MINUTES,
                "fallback_enabled": True,
            },
            "gis": {
                "shapefile_present": gis_shp.exists(),
                "source": "Survey of India ABDB Odisha (53,025 polygons)",
                "target_crs": "EPSG:4326 (WGS84)",
            },
            "models": get_model_registry_dashboard(),
        },
    })
