from flask import Blueprint, jsonify, request
from sqlalchemy import text

from database import engine
from services.security import log_activity, roles_required

block_bp = Blueprint("block_bp", __name__, url_prefix="/api")


@block_bp.route("/blocks", methods=["GET"])
def get_blocks():
    try:
        district_id = request.args.get("district_id", type=int)
        q_str = (request.args.get("q") or "").strip()

        sql = """
            SELECT b.block_id, b.district_id, d.district_name_en, d.district_name_or,
                   b.block_name_en, b.block_name_or, b.lgd_block_code,
                   (SELECT COUNT(*) FROM gram_panchayats gp WHERE gp.block_id = b.block_id) AS gp_count
            FROM blocks b
            INNER JOIN districts d ON b.district_id = d.district_id
            WHERE 1=1
        """
        params = {}
        if district_id:
            sql += " AND b.district_id = :did"
            params["did"] = district_id
        if q_str:
            sql += " AND (b.block_name_en LIKE :q OR b.block_name_or LIKE :q OR b.lgd_block_code LIKE :q)"
            params["q"] = f"%{q_str}%"
        sql += " ORDER BY d.district_name_en, b.block_name_en"

        with engine.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()

        return jsonify({
            "status": "success",
            "count": len(rows),
            "data": [dict(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch blocks."}), 500


# Preserved existing endpoint
@block_bp.route("/blocks/district/<int:district_id>", methods=["GET"])
def get_blocks_by_district(district_id: int):
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT b.block_id, b.district_id, b.block_name_en, b.block_name_or, b.lgd_block_code,
                           COUNT(v.village_id) AS village_count
                    FROM blocks b
                    LEFT JOIN gram_panchayats gp ON gp.block_id = b.block_id
                    LEFT JOIN villages v ON v.gp_id = gp.gp_id
                    WHERE b.district_id = :district_id
                    GROUP BY b.block_id
                    HAVING COUNT(v.village_id) > 0
                    ORDER BY b.block_name_en
                """),
                {"district_id": district_id},
            ).mappings().all()
        return jsonify({
            "status": "success",
            "district_id": district_id,
            "count": len(rows),
            "data": [dict(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch blocks."}), 500


@block_bp.route("/blocks", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer")
def create_block():
    body = request.get_json(silent=True) or {}
    district_id = body.get("district_id")
    name_en = str(body.get("block_name_en") or "").strip()
    name_or = str(body.get("block_name_or") or "").strip() or None
    lgd = str(body.get("lgd_block_code") or "").strip() or None

    if not district_id or len(name_en) < 2:
        return jsonify({"status": "error", "message": "district_id and block_name_en are required."}), 400

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    INSERT INTO blocks (district_id, block_name_en, block_name_or, lgd_block_code)
                    VALUES (:did, :en, :or_n, :lgd)
                """),
                {"did": int(district_id), "en": name_en[:100], "or_n": name_or[:100] if name_or else None, "lgd": lgd[:20] if lgd else None},
            )
            new_id = res.lastrowid
        log_activity("CREATE_BLOCK", "ADMINISTRATIVE", "block", new_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Block created.", "block_id": new_id}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Duplicate block in district or invalid district_id."}), 400


@block_bp.route("/blocks/<int:block_id>", methods=["PUT"])
@roles_required("Administrator", "Agricultural Officer")
def update_block(block_id: int):
    body = request.get_json(silent=True) or {}
    district_id = body.get("district_id")
    name_en = str(body.get("block_name_en") or "").strip()
    name_or = str(body.get("block_name_or") or "").strip() or None
    lgd = str(body.get("lgd_block_code") or "").strip() or None

    if not district_id or len(name_en) < 2:
        return jsonify({"status": "error", "message": "district_id and block_name_en are required."}), 400

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    UPDATE blocks
                    SET district_id = :did, block_name_en = :en, block_name_or = :or_n, lgd_block_code = :lgd
                    WHERE block_id = :bid
                """),
                {"did": int(district_id), "en": name_en[:100], "or_n": name_or[:100] if name_or else None, "lgd": lgd[:20] if lgd else None, "bid": block_id},
            )
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "Block not found."}), 404
        log_activity("UPDATE_BLOCK", "ADMINISTRATIVE", "block", block_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Block updated."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update block."}), 400


@block_bp.route("/blocks/<int:block_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_block(block_id: int):
    try:
        with engine.begin() as conn:
            cnt = conn.execute(text("SELECT COUNT(*) FROM gram_panchayats WHERE block_id = :bid"), {"bid": block_id}).scalar()
            if cnt and int(cnt) > 0:
                return jsonify({"status": "error", "message": "Cannot delete block with existing Gram Panchayats."}), 409
            res = conn.execute(text("DELETE FROM blocks WHERE block_id = :bid"), {"bid": block_id})
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "Block not found."}), 404
        log_activity("DELETE_BLOCK", "ADMINISTRATIVE", "block", block_id)
        return jsonify({"status": "success", "message": "Block deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete block."}), 409
