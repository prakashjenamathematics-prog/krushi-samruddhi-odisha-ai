import json
from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from config import Config
from database import engine
from project_paths import DATASETS_DIR
from services.ai_service import get_model_registry_dashboard
from services.security import hash_password, log_activity, roles_required

admin_bp = Blueprint("admin_bp", __name__, url_prefix="/api/admin")


@admin_bp.route("/users", methods=["GET"])
@roles_required("Administrator")
def list_users():
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT u.user_id, u.username, u.email, u.full_name, u.full_name_or,
                       u.phone, u.preferred_language, u.is_active, u.last_login_at, u.created_at,
                       u.district_id, d.district_name_en,
                       r.role_id, r.role_name, r.role_name_or
                FROM users u
                INNER JOIN roles r ON u.role_id = r.role_id
                LEFT JOIN districts d ON u.district_id = d.district_id
                ORDER BY u.user_id ASC
            """)
        ).mappings().all()

    out = []
    for r in rows:
        item = dict(r)
        item["is_active"] = bool(item["is_active"])
        for k in ("last_login_at", "created_at"):
            if hasattr(item.get(k), "isoformat"):
                item[k] = item[k].isoformat()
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

    pw_hash = hash_password(password)
    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    INSERT INTO users (
                        role_id, username, email, password_hash, full_name, full_name_or,
                        phone, preferred_language, district_id, is_active
                    )
                    VALUES (:rid, :un, :em, :phash, :fn, :fn_or, :ph, :lang, :did, TRUE)
                """),
                {
                    "rid": role_id,
                    "un": username[:80],
                    "em": email[:150],
                    "phash": pw_hash,
                    "fn": full_name[:150],
                    "fn_or": full_name_or[:150] if full_name_or else None,
                    "ph": phone[:25] if phone else None,
                    "lang": pref_lang if pref_lang in ("or", "en") else "or",
                    "did": int(district_id) if district_id else None,
                },
            )
            new_uid = res.lastrowid
        log_activity("ADMIN_CREATE_USER", "ADMIN", "user", new_uid, {"username": username, "role_id": role_id})
        return jsonify({"status": "success", "message": "User created successfully.", "user_id": new_uid}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Username or email already exists."}), 409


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

    try:
        with engine.begin() as conn:
            conn.execute(
                text("""
                    UPDATE users
                    SET full_name = :fn, full_name_or = :fn_or, email = :em,
                        phone = :ph, role_id = :rid, district_id = :did
                    WHERE user_id = :uid
                """),
                {
                    "fn": full_name[:150],
                    "fn_or": full_name_or[:150] if full_name_or else None,
                    "em": email[:150],
                    "ph": phone[:25] if phone else None,
                    "rid": role_id,
                    "did": int(district_id) if district_id else None,
                    "uid": user_id,
                },
            )
            if new_password:
                if len(new_password) < 8:
                    return jsonify({"status": "error", "message": "Password must be at least 8 characters."}), 400
                conn.execute(
                    text("UPDATE users SET password_hash = :ph WHERE user_id = :uid"),
                    {"ph": hash_password(new_password), "uid": user_id},
                )
        log_activity("ADMIN_UPDATE_USER", "ADMIN", "user", user_id, {"role_id": role_id})
        return jsonify({"status": "success", "message": "User updated successfully."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update user."}), 400


@admin_bp.route("/users/<int:user_id>/status", methods=["PATCH"])
@roles_required("Administrator")
def toggle_user_status(user_id: int):
    if user_id == g.current_user["user_id"]:
        return jsonify({"status": "error", "message": "Administrators cannot deactivate their own active account."}), 400

    body = request.get_json(silent=True) or {}
    is_active = bool(body.get("is_active", True))
    with engine.begin() as conn:
        res = conn.execute(
            text("UPDATE users SET is_active = :act WHERE user_id = :uid"),
            {"act": is_active, "uid": user_id},
        )
        if res.rowcount == 0:
            return jsonify({"status": "error", "message": "User not found."}), 404
    log_activity("ADMIN_USER_STATUS", "ADMIN", "user", user_id, {"is_active": is_active})
    return jsonify({"status": "success", "message": "Account status updated."})


@admin_bp.route("/roles", methods=["GET"])
@roles_required("Administrator")
def list_roles():
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT r.role_id, r.role_name, r.role_name_or, r.description, r.permissions_json,
                       (SELECT COUNT(*) FROM users u WHERE u.role_id = r.role_id) AS user_count
                FROM roles r ORDER BY r.role_id
            """)
        ).mappings().all()

    out = []
    for r in rows:
        d = dict(r)
        if isinstance(d.get("permissions_json"), str):
            try:
                d["permissions_json"] = json.loads(d["permissions_json"])
            except Exception:
                pass
        out.append(d)
    return jsonify({"status": "success", "data": out})


@admin_bp.route("/audit-logs", methods=["GET"])
@roles_required("Administrator")
def list_audit_logs():
    limit = min(10000, max(10, request.args.get("limit", default=250, type=int)))
    module_filter = (request.args.get("module") or "").strip()

    sql = """
        SELECT log_id, user_id, username_snapshot, action_type, module_name,
               entity_type, entity_id, ip_address, details_json, created_at
        FROM user_activity_logs
    """
    params = {"lim": limit}
    if module_filter:
        sql += " WHERE module_name = :mod "
        params["mod"] = module_filter
    sql += " ORDER BY log_id DESC LIMIT :lim"

    with engine.connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()

    out = []
    for r in rows:
        item = dict(r)
        if hasattr(item.get("created_at"), "isoformat"):
            item["created_at"] = item["created_at"].isoformat()
        if isinstance(item.get("details_json"), str):
            try:
                item["details_json"] = json.loads(item["details_json"])
            except Exception:
                pass
        out.append(item)
    return jsonify({"status": "success", "count": len(out), "data": out})


@admin_bp.route("/system-status", methods=["GET"])
@roles_required("Administrator", "Researcher")
def system_status():
    gis_shp = DATASETS_DIR / "GIS" / "ODISHA" / "ODISHA.shp"
    with engine.connect() as conn:
        db_ver = conn.execute(text("SELECT VERSION() AS ver, DATABASE() AS db")).mappings().first()

    return jsonify({
        "status": "success",
        "data": {
            "database": {
                "engine": "MySQL",
                "version": db_ver["ver"] if db_ver else "8.0",
                "schema": db_ver["db"] if db_ver else Config.MYSQL_DATABASE,
                "charset": "utf8mb4 (Odia Unicode)",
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
