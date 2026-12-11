import datetime as dt

from flask import Blueprint, jsonify, request
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from database import clean_doc, db, get_next_sequence, regex_contains
from services.security import log_activity, roles_required

block_bp = Blueprint("block_bp", __name__, url_prefix="/api")


@block_bp.route("/blocks", methods=["GET"])
def get_blocks():
    try:
        district_id = request.args.get("district_id", type=int)
        q_str = (request.args.get("q") or "").strip()

        filt: dict = {}
        if district_id:
            filt["district_id"] = district_id
        if q_str:
            rx = regex_contains(q_str)
            filt["$or"] = [{"block_name_en": rx}, {"block_name_or": rx}, {"lgd_block_code": rx}]

        rows = list(
            db["blocks"]
            .find(filt, {"_id": 0})
            .sort([("district_name_en", ASCENDING), ("block_name_en", ASCENDING)])
        )

        gp_match = {"district_id": district_id} if district_id else {}
        gp_counts = {
            int(c["_id"]): int(c["cnt"])
            for c in db["gram_panchayats"].aggregate([
                {"$match": gp_match},
                {"$group": {"_id": "$block_id", "cnt": {"$sum": 1}}},
            ])
            if c["_id"] is not None
        }

        data = []
        for r in rows:
            item = clean_doc(r, iso_dates=True)
            item["gp_count"] = gp_counts.get(int(item["block_id"]), 0)
            data.append(item)

        return jsonify({
            "status": "success",
            "count": len(data),
            "data": data,
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch blocks."}), 500


@block_bp.route("/blocks/district/<int:district_id>", methods=["GET"])
def get_blocks_by_district(district_id: int):
    try:
        v_counts = {
            int(c["_id"]): int(c["cnt"])
            for c in db["villages"].aggregate([
                {"$match": {"district_id": district_id}},
                {"$group": {"_id": "$block_id", "cnt": {"$sum": 1}}},
            ])
            if c["_id"] is not None
        }

        rows = list(
            db["blocks"]
            .find({"district_id": district_id}, {"_id": 0})
            .sort("block_name_en", ASCENDING)
        )
        data = []
        for r in rows:
            vc = v_counts.get(int(r["block_id"]), 0)
            if vc > 0:
                item = clean_doc(r, iso_dates=True)
                item["village_count"] = vc
                data.append(item)

        return jsonify({
            "status": "success",
            "district_id": district_id,
            "count": len(data),
            "data": data,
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

    did = int(district_id)
    d_doc = db["districts"].find_one({"district_id": did}, {"_id": 0})
    if not d_doc:
        return jsonify({"status": "error", "message": "Invalid district_id."}), 400

    try:
        new_id = get_next_sequence("block_id")
        db["blocks"].insert_one({
            "block_id": new_id,
            "district_id": did,
            "district_name_en": d_doc.get("district_name_en"),
            "district_name_or": d_doc.get("district_name_or"),
            "block_name_en": name_en[:100],
            "block_name_or": name_or[:100] if name_or else None,
            "lgd_block_code": lgd[:20] if lgd else None,
            "created_at": dt.datetime.now(),
        })
        log_activity("CREATE_BLOCK", "ADMINISTRATIVE", "block", new_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Block created.", "block_id": new_id}), 201
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Duplicate block in district."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to create block."}), 400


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

    did = int(district_id)
    d_doc = db["districts"].find_one({"district_id": did}, {"_id": 0})
    if not d_doc:
        return jsonify({"status": "error", "message": "Invalid district_id."}), 400

    try:
        res = db["blocks"].update_one(
            {"block_id": block_id},
            {
                "$set": {
                    "district_id": did,
                    "district_name_en": d_doc.get("district_name_en"),
                    "district_name_or": d_doc.get("district_name_or"),
                    "block_name_en": name_en[:100],
                    "block_name_or": name_or[:100] if name_or else None,
                    "lgd_block_code": lgd[:20] if lgd else None,
                }
            },
        )
        if res.matched_count == 0:
            return jsonify({"status": "error", "message": "Block not found."}), 404

        ref_patch = {
            "district_id": did,
            "district_name_en": d_doc.get("district_name_en"),
            "district_name_or": d_doc.get("district_name_or"),
            "block_name_en": name_en[:100],
            "block_name_or": name_or[:100] if name_or else None,
        }
        db["gram_panchayats"].update_many({"block_id": block_id}, {"$set": ref_patch})
        db["villages"].update_many({"block_id": block_id}, {"$set": ref_patch})

        log_activity("UPDATE_BLOCK", "ADMINISTRATIVE", "block", block_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Block updated."})
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Duplicate block name in district."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update block."}), 400


@block_bp.route("/blocks/<int:block_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_block(block_id: int):
    try:
        cnt = db["gram_panchayats"].count_documents({"block_id": block_id}, limit=1)
        if cnt > 0:
            return jsonify({"status": "error", "message": "Cannot delete block with existing Gram Panchayats."}), 409
        res = db["blocks"].delete_one({"block_id": block_id})
        if res.deleted_count == 0:
            return jsonify({"status": "error", "message": "Block not found."}), 404
        log_activity("DELETE_BLOCK", "ADMINISTRATIVE", "block", block_id)
        return jsonify({"status": "success", "message": "Block deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete block."}), 409
