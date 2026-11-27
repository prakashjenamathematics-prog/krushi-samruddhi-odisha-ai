from flask import Blueprint, jsonify, request
from sqlalchemy import text

from database import engine
from services.security import log_activity, roles_required

gp_bp = Blueprint("gp_bp", __name__, url_prefix="/api")


@gp_bp.route("/gram-panchayats", methods=["GET"])
def get_gram_panchayats():
    try:
        district_id = request.args.get("district_id", type=int)
        block_id = request.args.get("block_id", type=int)
        q_str = (request.args.get("q") or "").strip()
        page = max(1, request.args.get("page", default=1, type=int))
        per_page = min(10000, max(10, request.args.get("per_page", default=50, type=int)))
        offset = (page - 1) * per_page

        where = " WHERE 1=1 "
        params = {}
        if district_id:
            where += " AND b.district_id = :did"
            params["did"] = district_id
        if block_id:
            where += " AND gp.block_id = :bid"
            params["bid"] = block_id
        if q_str:
            where += " AND (gp.gp_name_en LIKE :q OR gp.gp_name_or LIKE :q OR gp.lgd_gp_code LIKE :q)"
            params["q"] = f"%{q_str}%"

        with engine.connect() as conn:
            total = conn.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM gram_panchayats gp
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    {where}
                """),
                params,
            ).scalar()

            rows = conn.execute(
                text(f"""
                    SELECT gp.gp_id, gp.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or,
                           gp.gp_name_en, gp.gp_name_or, gp.lgd_gp_code,
                           (SELECT COUNT(*) FROM villages v WHERE v.gp_id = gp.gp_id) AS village_count
                    FROM gram_panchayats gp
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    INNER JOIN districts d ON b.district_id = d.district_id
                    {where}
                    ORDER BY d.district_name_en, b.block_name_en, gp.gp_name_en
                    LIMIT :lim OFFSET :off
                """),
                {**params, "lim": per_page, "off": offset},
            ).mappings().all()

        return jsonify({
            "status": "success",
            "total": int(total or 0),
            "page": page,
            "per_page": per_page,
            "count": len(rows),
            "data": [dict(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch Gram Panchayats."}), 500


# Preserved existing endpoint
@gp_bp.route("/gps/block/<int:block_id>", methods=["GET"])
def get_gps_by_block(block_id: int):
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT gp.gp_id, gp.block_id, gp.gp_name_en, gp.gp_name_or, gp.lgd_gp_code,
                           COUNT(v.village_id) AS village_count
                    FROM gram_panchayats gp
                    LEFT JOIN villages v ON v.gp_id = gp.gp_id
                    WHERE gp.block_id = :block_id
                    GROUP BY gp.gp_id
                    HAVING COUNT(v.village_id) > 0
                    ORDER BY gp.gp_name_en
                """),
                {"block_id": block_id},
            ).mappings().all()
        return jsonify({
            "status": "success",
            "block_id": block_id,
            "count": len(rows),
            "data": [dict(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch Gram Panchayats."}), 500


@gp_bp.route("/gram-panchayats", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer")
def create_gp():
    body = request.get_json(silent=True) or {}
    block_id = body.get("block_id")
    name_en = str(body.get("gp_name_en") or "").strip()
    name_or = str(body.get("gp_name_or") or "").strip() or None
    lgd = str(body.get("lgd_gp_code") or "").strip() or None

    if not block_id or len(name_en) < 2:
        return jsonify({"status": "error", "message": "block_id and gp_name_en are required."}), 400

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    INSERT INTO gram_panchayats (block_id, gp_name_en, gp_name_or, lgd_gp_code)
                    VALUES (:bid, :en, :or_n, :lgd)
                """),
                {"bid": int(block_id), "en": name_en[:150], "or_n": name_or[:150] if name_or else None, "lgd": lgd[:20] if lgd else None},
            )
            new_id = res.lastrowid
        log_activity("CREATE_GP", "ADMINISTRATIVE", "gram_panchayat", new_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Gram Panchayat created.", "gp_id": new_id}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Duplicate Gram Panchayat in block or invalid block_id."}), 400


@gp_bp.route("/gram-panchayats/<int:gp_id>", methods=["PUT"])
@roles_required("Administrator", "Agricultural Officer")
def update_gp(gp_id: int):
    body = request.get_json(silent=True) or {}
    block_id = body.get("block_id")
    name_en = str(body.get("gp_name_en") or "").strip()
    name_or = str(body.get("gp_name_or") or "").strip() or None
    lgd = str(body.get("lgd_gp_code") or "").strip() or None

    if not block_id or len(name_en) < 2:
        return jsonify({"status": "error", "message": "block_id and gp_name_en are required."}), 400

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    UPDATE gram_panchayats
                    SET block_id = :bid, gp_name_en = :en, gp_name_or = :or_n, lgd_gp_code = :lgd
                    WHERE gp_id = :gid
                """),
                {"bid": int(block_id), "en": name_en[:150], "or_n": name_or[:150] if name_or else None, "lgd": lgd[:20] if lgd else None, "gid": gp_id},
            )
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "Gram Panchayat not found."}), 404
        log_activity("UPDATE_GP", "ADMINISTRATIVE", "gram_panchayat", gp_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Gram Panchayat updated."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update Gram Panchayat."}), 400


@gp_bp.route("/gram-panchayats/<int:gp_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_gp(gp_id: int):
    try:
        with engine.begin() as conn:
            cnt = conn.execute(text("SELECT COUNT(*) FROM villages WHERE gp_id = :gid"), {"gid": gp_id}).scalar()
            if cnt and int(cnt) > 0:
                return jsonify({"status": "error", "message": "Cannot delete Gram Panchayat with existing villages."}), 409
            res = conn.execute(text("DELETE FROM gram_panchayats WHERE gp_id = :gid"), {"gid": gp_id})
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "Gram Panchayat not found."}), 404
        log_activity("DELETE_GP", "ADMINISTRATIVE", "gram_panchayat", gp_id)
        return jsonify({"status": "success", "message": "Gram Panchayat deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete Gram Panchayat."}), 409
