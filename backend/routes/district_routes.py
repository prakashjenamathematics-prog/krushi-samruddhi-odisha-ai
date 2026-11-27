from flask import Blueprint, jsonify, request
from sqlalchemy import text

from database import engine
from services.security import log_activity, roles_required

district_bp = Blueprint("district_bp", __name__, url_prefix="/api")


@district_bp.route("/districts", methods=["GET"])
def get_districts():
    try:
        q_str = (request.args.get("q") or "").strip()
        sql = """
            SELECT
                d.district_id,
                d.district_name_en,
                d.district_name_or,
                d.lgd_district_code,
                d.latitude,
                d.longitude,
                d.created_at,
                (SELECT COUNT(*) FROM blocks b WHERE b.district_id = d.district_id) AS block_count
            FROM districts d
        """
        params = {}
        if q_str:
            sql += " WHERE d.district_name_en LIKE :q OR d.district_name_or LIKE :q "
            params["q"] = f"%{q_str}%"
        sql += " ORDER BY d.district_name_en"

        with engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()

        data = []
        for r in rows:
            item = dict(r)
            if item.get("latitude") is not None:
                item["latitude"] = float(item["latitude"])
            if item.get("longitude") is not None:
                item["longitude"] = float(item["longitude"])
            if hasattr(item.get("created_at"), "isoformat"):
                item["created_at"] = item["created_at"].isoformat()
            data.append(item)

        return jsonify({
            "status": "success",
            "count": len(data),
            "data": data,
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch districts."}), 500


@district_bp.route("/districts", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer")
def create_district():
    body = request.get_json(silent=True) or {}
    name_en = str(body.get("district_name_en") or "").strip()
    name_or = str(body.get("district_name_or") or "").strip() or None
    lgd_code = str(body.get("lgd_district_code") or "").strip() or None
    lat = body.get("latitude")
    lon = body.get("longitude")

    if len(name_en) < 2:
        return jsonify({"status": "error", "message": "English district name is required."}), 400

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    INSERT INTO districts (district_name_en, district_name_or, lgd_district_code, latitude, longitude)
                    VALUES (:en, :or_n, :lgd, :lat, :lon)
                """),
                {
                    "en": name_en[:100],
                    "or_n": name_or[:100] if name_or else None,
                    "lgd": lgd_code[:20] if lgd_code else None,
                    "lat": float(lat) if lat not in (None, "") else None,
                    "lon": float(lon) if lon not in (None, "") else None,
                },
            )
            new_id = res.lastrowid
        log_activity("CREATE_DISTRICT", "ADMINISTRATIVE", "district", new_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "District created.", "district_id": new_id}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Duplicate district name or LGD code."}), 400


@district_bp.route("/districts/<int:district_id>", methods=["PUT"])
@roles_required("Administrator", "Agricultural Officer")
def update_district(district_id: int):
    body = request.get_json(silent=True) or {}
    name_en = str(body.get("district_name_en") or "").strip()
    name_or = str(body.get("district_name_or") or "").strip() or None
    lgd_code = str(body.get("lgd_district_code") or "").strip() or None
    lat = body.get("latitude")
    lon = body.get("longitude")

    if len(name_en) < 2:
        return jsonify({"status": "error", "message": "English district name is required."}), 400

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    UPDATE districts
                    SET district_name_en = :en, district_name_or = :or_n,
                        lgd_district_code = :lgd, latitude = :lat, longitude = :lon
                    WHERE district_id = :did
                """),
                {
                    "en": name_en[:100],
                    "or_n": name_or[:100] if name_or else None,
                    "lgd": lgd_code[:20] if lgd_code else None,
                    "lat": float(lat) if lat not in (None, "") else None,
                    "lon": float(lon) if lon not in (None, "") else None,
                    "did": district_id,
                },
            )
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "District not found."}), 404
        log_activity("UPDATE_DISTRICT", "ADMINISTRATIVE", "district", district_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "District updated."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update district (check duplicate names/codes)."}), 400


@district_bp.route("/districts/<int:district_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_district(district_id: int):
    try:
        with engine.begin() as conn:
            cnt = conn.execute(
                text("SELECT COUNT(*) AS c FROM blocks WHERE district_id = :did"),
                {"did": district_id},
            ).scalar()
            if cnt and int(cnt) > 0:
                return jsonify({
                    "status": "error",
                    "message": "Cannot delete district because child blocks exist (referential integrity enforced).",
                }), 409
            res = conn.execute(text("DELETE FROM districts WHERE district_id = :did"), {"did": district_id})
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "District not found."}), 404
        log_activity("DELETE_DISTRICT", "ADMINISTRATIVE", "district", district_id)
        return jsonify({"status": "success", "message": "District deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete district due to foreign-key constraints."}), 409
