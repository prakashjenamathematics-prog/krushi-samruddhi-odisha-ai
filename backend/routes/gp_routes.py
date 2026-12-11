import datetime as dt

from flask import Blueprint, jsonify, request
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from database import clean_doc, db, get_next_sequence, regex_contains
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

        filt: dict = {}
        if district_id:
            filt["district_id"] = district_id
        if block_id:
            filt["block_id"] = block_id
        if q_str:
            rx = regex_contains(q_str)
            filt["$or"] = [{"gp_name_en": rx}, {"gp_name_or": rx}, {"lgd_gp_code": rx}]

        total = db["gram_panchayats"].count_documents(filt)
        rows = list(
            db["gram_panchayats"]
            .find(filt, {"_id": 0})
            .sort([("district_name_en", ASCENDING), ("block_name_en", ASCENDING), ("gp_name_en", ASCENDING)])
            .skip(offset)
            .limit(per_page)
        )

        gp_ids = [int(r["gp_id"]) for r in rows]
        v_counts = {}
        if gp_ids:
            v_counts = {
                int(c["_id"]): int(c["cnt"])
                for c in db["villages"].aggregate([
                    {"$match": {"gp_id": {"$in": gp_ids}}},
                    {"$group": {"_id": "$gp_id", "cnt": {"$sum": 1}}},
                ])
                if c["_id"] is not None
            }

        data = []
        for r in rows:
            item = clean_doc(r, iso_dates=True)
            item["village_count"] = v_counts.get(int(item["gp_id"]), 0)
            data.append(item)

        return jsonify({
            "status": "success",
            "total": int(total),
            "page": page,
            "per_page": per_page,
            "count": len(data),
            "data": data,
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch Gram Panchayats."}), 500


@gp_bp.route("/gps/block/<int:block_id>", methods=["GET"])
def get_gps_by_block(block_id: int):
    try:
        v_counts = {
            int(c["_id"]): int(c["cnt"])
            for c in db["villages"].aggregate([
                {"$match": {"block_id": block_id}},
                {"$group": {"_id": "$gp_id", "cnt": {"$sum": 1}}},
            ])
            if c["_id"] is not None
        }

        rows = list(
            db["gram_panchayats"]
            .find({"block_id": block_id}, {"_id": 0})
            .sort("gp_name_en", ASCENDING)
        )
        data = []
        for r in rows:
            vc = v_counts.get(int(r["gp_id"]), 0)
            if vc > 0:
                item = clean_doc(r, iso_dates=True)
                item["village_count"] = vc
                data.append(item)

        return jsonify({
            "status": "success",
            "block_id": block_id,
            "count": len(data),
            "data": data,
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

    bid = int(block_id)
    b_doc = db["blocks"].find_one({"block_id": bid}, {"_id": 0})
    if not b_doc:
        return jsonify({"status": "error", "message": "Invalid block_id."}), 400

    try:
        new_id = get_next_sequence("gp_id")
        db["gram_panchayats"].insert_one({
            "gp_id": new_id,
            "block_id": bid,
            "block_name_en": b_doc.get("block_name_en"),
            "block_name_or": b_doc.get("block_name_or"),
            "district_id": b_doc.get("district_id"),
            "district_name_en": b_doc.get("district_name_en"),
            "district_name_or": b_doc.get("district_name_or"),
            "gp_name_en": name_en[:150],
            "gp_name_or": name_or[:150] if name_or else None,
            "lgd_gp_code": lgd[:20] if lgd else None,
            "created_at": dt.datetime.now(),
        })
        log_activity("CREATE_GP", "ADMINISTRATIVE", "gram_panchayat", new_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Gram Panchayat created.", "gp_id": new_id}), 201
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Duplicate Gram Panchayat in block."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to create Gram Panchayat."}), 400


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

    bid = int(block_id)
    b_doc = db["blocks"].find_one({"block_id": bid}, {"_id": 0})
    if not b_doc:
        return jsonify({"status": "error", "message": "Invalid block_id."}), 400

    try:
        res = db["gram_panchayats"].update_one(
            {"gp_id": gp_id},
            {
                "$set": {
                    "block_id": bid,
                    "block_name_en": b_doc.get("block_name_en"),
                    "block_name_or": b_doc.get("block_name_or"),
                    "district_id": b_doc.get("district_id"),
                    "district_name_en": b_doc.get("district_name_en"),
                    "district_name_or": b_doc.get("district_name_or"),
                    "gp_name_en": name_en[:150],
                    "gp_name_or": name_or[:150] if name_or else None,
                    "lgd_gp_code": lgd[:20] if lgd else None,
                }
            },
        )
        if res.matched_count == 0:
            return jsonify({"status": "error", "message": "Gram Panchayat not found."}), 404

        db["villages"].update_many(
            {"gp_id": gp_id},
            {
                "$set": {
                    "gp_name_en": name_en[:150],
                    "gp_name_or": name_or[:150] if name_or else None,
                    "block_id": bid,
                    "block_name_en": b_doc.get("block_name_en"),
                    "block_name_or": b_doc.get("block_name_or"),
                    "district_id": b_doc.get("district_id"),
                    "district_name_en": b_doc.get("district_name_en"),
                    "district_name_or": b_doc.get("district_name_or"),
                }
            },
        )

        log_activity("UPDATE_GP", "ADMINISTRATIVE", "gram_panchayat", gp_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Gram Panchayat updated."})
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Duplicate Gram Panchayat in block."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update Gram Panchayat."}), 400


@gp_bp.route("/gram-panchayats/<int:gp_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_gp(gp_id: int):
    try:
        cnt = db["villages"].count_documents({"gp_id": gp_id}, limit=1)
        if cnt > 0:
            return jsonify({"status": "error", "message": "Cannot delete Gram Panchayat with existing villages."}), 409
        res = db["gram_panchayats"].delete_one({"gp_id": gp_id})
        if res.deleted_count == 0:
            return jsonify({"status": "error", "message": "Gram Panchayat not found."}), 404
        log_activity("DELETE_GP", "ADMINISTRATIVE", "gram_panchayat", gp_id)
        return jsonify({"status": "success", "message": "Gram Panchayat deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete Gram Panchayat."}), 409
