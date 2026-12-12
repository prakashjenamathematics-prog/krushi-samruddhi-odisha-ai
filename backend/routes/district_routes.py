import datetime as dt
import time

from flask import Blueprint, jsonify, make_response, request
from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from database import clean_doc, db, get_next_sequence, regex_contains
from services.security import log_activity, roles_required

district_bp = Blueprint("district_bp", __name__, url_prefix="/api")

_DISTRICTS_CACHE: tuple[float, dict] | None = None


def _invalidate_districts_cache():
    global _DISTRICTS_CACHE
    _DISTRICTS_CACHE = None


@district_bp.route("/districts", methods=["GET"])
def get_districts():
    global _DISTRICTS_CACHE
    try:
        q_str = (request.args.get("q") or "").strip()
        now = time.time()
        if not q_str and _DISTRICTS_CACHE and (now - _DISTRICTS_CACHE[0]) < 300.0:
            resp = make_response(jsonify(_DISTRICTS_CACHE[1]))
            resp.headers["Cache-Control"] = "public, max-age=300"
            return resp

        filt = {}
        if q_str:
            rx = regex_contains(q_str)
            filt = {"$or": [{"district_name_en": rx}, {"district_name_or": rx}]}

        rows = list(db["districts"].find(filt, {"_id": 0}).sort("district_name_en", ASCENDING))

        # Single-pass block counts grouped by district_id
        block_counts = {
            int(c["_id"]): int(c["cnt"])
            for c in db["blocks"].aggregate([{"$group": {"_id": "$district_id", "cnt": {"$sum": 1}}}])
            if c["_id"] is not None
        }

        data = []
        for r in rows:
            item = clean_doc(r, iso_dates=True)
            if item.get("latitude") is not None:
                item["latitude"] = float(item["latitude"])
            if item.get("longitude") is not None:
                item["longitude"] = float(item["longitude"])
            item["block_count"] = block_counts.get(int(item["district_id"]), 0)
            data.append(item)

        payload = {
            "status": "success",
            "count": len(data),
            "data": data,
        }
        if not q_str:
            _DISTRICTS_CACHE = (now, payload)
        resp = make_response(jsonify(payload))
        resp.headers["Cache-Control"] = "public, max-age=300"
        return resp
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
        new_id = get_next_sequence("district_id")
        doc = {
            "district_id": new_id,
            "district_name_en": name_en[:100],
            "district_name_or": name_or[:100] if name_or else None,
            "lgd_district_code": lgd_code[:20] if lgd_code else None,
            "latitude": float(lat) if lat not in (None, "") else None,
            "longitude": float(lon) if lon not in (None, "") else None,
            "created_at": dt.datetime.now(),
        }
        db["districts"].insert_one(doc)
        _invalidate_districts_cache()
        log_activity("CREATE_DISTRICT", "ADMINISTRATIVE", "district", new_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "District created.", "district_id": new_id}), 201
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Duplicate district name or LGD code."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to create district."}), 400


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
        res = db["districts"].update_one(
            {"district_id": district_id},
            {
                "$set": {
                    "district_name_en": name_en[:100],
                    "district_name_or": name_or[:100] if name_or else None,
                    "lgd_district_code": lgd_code[:20] if lgd_code else None,
                    "latitude": float(lat) if lat not in (None, "") else None,
                    "longitude": float(lon) if lon not in (None, "") else None,
                }
            },
        )
        if res.matched_count == 0:
            return jsonify({"status": "error", "message": "District not found."}), 404

        # Propagate extended reference fields cleanly across hierarchy collections
        ref_patch = {
            "district_name_en": name_en[:100],
            "district_name_or": name_or[:100] if name_or else None,
        }
        db["blocks"].update_many({"district_id": district_id}, {"$set": ref_patch})
        db["gram_panchayats"].update_many({"district_id": district_id}, {"$set": ref_patch})
        db["villages"].update_many({"district_id": district_id}, {"$set": ref_patch})
        _invalidate_districts_cache()

        log_activity("UPDATE_DISTRICT", "ADMINISTRATIVE", "district", district_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "District updated."})
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Unable to update district (check duplicate names/codes)."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update district."}), 400


@district_bp.route("/districts/<int:district_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_district(district_id: int):
    try:
        cnt = db["blocks"].count_documents({"district_id": district_id}, limit=1)
        if cnt > 0:
            return jsonify({
                "status": "error",
                "message": "Cannot delete district because child blocks exist (referential integrity enforced).",
            }), 409
        res = db["districts"].delete_one({"district_id": district_id})
        if res.deleted_count == 0:
            return jsonify({"status": "error", "message": "District not found."}), 404
        _invalidate_districts_cache()
        log_activity("DELETE_DISTRICT", "ADMINISTRATIVE", "district", district_id)
        return jsonify({"status": "success", "message": "District deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete district due to referential constraints."}), 409
