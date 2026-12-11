import random
from datetime import datetime

from flask import Blueprint, g, jsonify, request
from pymongo import DESCENDING

from database import clean_doc, db, get_next_sequence, regex_contains
from services.security import log_activity, roles_required

contact_bp = Blueprint("contact_bp", __name__)

TOPIC_LABELS = {
    "crop": {"en": "Crop Health & Fertilizer Advisory", "or": "ଫସଲ ରୋଗ ଓ ସାର ପରାମର୍ଶ"},
    "weather": {"en": "Weather & Risk Alerts", "or": "ପାଣିପାଗ ଓ ବିପଦ ସତର୍କତା"},
    "village": {"en": "Village Data & GIS Boundaries", "or": "ଗ୍ରାମ ତଥ୍ୟ ଓ GIS ମାନଚିତ୍ର"},
    "officer": {"en": "Officer / Admin Portal Support", "or": "ଅଧିକାରୀ ପୋର୍ଟାଲ ସହାୟତା"},
    "feedback": {"en": "General Platform Feedback", "or": "ପ୍ଲାଟଫର୍ମ ମତାମତ"},
}


def _serialize_inquiry(row: dict) -> dict:
    item = clean_doc(row, iso_dates=True)
    topic_meta = TOPIC_LABELS.get(item.get("topic") or "crop", TOPIC_LABELS["feedback"])
    item["topic_label_en"] = topic_meta["en"]
    item["topic_label_or"] = topic_meta["or"]
    return item


@contact_bp.route("/api/contact/inquiries", methods=["POST"])
def submit_farmer_inquiry():
    body = request.get_json(silent=True) or {}

    full_name = str(body.get("full_name") or "").strip()
    contact_info = str(body.get("contact_info") or "").strip() or None
    topic = str(body.get("topic") or "crop").strip().lower()
    message = str(body.get("message") or "").strip()
    language = str(body.get("language") or "or").strip().lower()
    raw_district = body.get("district_id")

    if len(full_name) < 2:
        return jsonify({
            "status": "error",
            "message": "Please enter your full name (at least 2 characters).",
        }), 400
    if len(message) < 3:
        return jsonify({
            "status": "error",
            "message": "Please enter your message or agricultural question.",
        }), 400

    if topic not in TOPIC_LABELS:
        topic = "feedback"
    if language not in ("or", "en"):
        language = "or"

    district_id = None
    district_name_en = None
    district_name_or = None
    if raw_district not in (None, "", 0, "0"):
        try:
            district_id = int(raw_district)
        except (TypeError, ValueError):
            district_id = None

    if district_id:
        d_row = db["districts"].find_one(
            {"district_id": district_id},
            {"_id": 0, "district_id": 1, "district_name_en": 1, "district_name_or": 1},
        )
        if d_row:
            district_name_en = d_row["district_name_en"]
            district_name_or = d_row["district_name_or"]
        else:
            district_id = None

    year = datetime.now().year
    ref_code = f"KSO-{year}-{random.randint(1000, 9999)}"
    for _ in range(6):
        if not db["farmer_inquiries"].find_one({"reference_code": ref_code}, {"inquiry_id": 1}):
            break
        ref_code = f"KSO-{year}-{random.randint(10000, 99999)}"

    inquiry_id = get_next_sequence("inquiry_id")
    doc = {
        "inquiry_id": inquiry_id,
        "reference_code": ref_code,
        "full_name": full_name[:150],
        "contact_info": contact_info[:150] if contact_info else None,
        "district_id": district_id,
        "district_name_en": district_name_en,
        "district_name_or": district_name_or,
        "topic": topic[:60],
        "message": message[:4000],
        "language": language,
        "status": "OPEN",
        "admin_notes": None,
        "reviewed_by": None,
        "reviewed_at": None,
        "created_at": datetime.now(),
    }
    db["farmer_inquiries"].insert_one(doc)

    return jsonify({
        "status": "success",
        "message": "Your inquiry has been submitted to the Odisha Agriculture Admin Desk.",
        "data": _serialize_inquiry(doc),
    }), 201


@contact_bp.route("/api/admin/inquiries", methods=["GET"])
@roles_required("Administrator", "Agricultural Officer")
def list_admin_inquiries():
    status_filter = (request.args.get("status") or "").strip().upper()
    district_id = request.args.get("district_id", type=int)
    search = (request.args.get("search") or "").strip()
    limit = min(500, max(10, request.args.get("limit", default=200, type=int)))

    filt: dict = {}
    if status_filter in ("OPEN", "IN_PROGRESS", "RESOLVED"):
        filt["status"] = status_filter
    if district_id:
        filt["district_id"] = district_id
    if search:
        rx = regex_contains(search)
        filt["$or"] = [
            {"reference_code": rx}, {"full_name": rx}, {"contact_info": rx},
            {"district_name_en": rx}, {"district_name_or": rx}, {"message": rx},
        ]

    rows = list(
        db["farmer_inquiries"]
        .find(filt, {"_id": 0})
        .sort("inquiry_id", DESCENDING)
        .limit(limit)
    )

    agg = list(
        db["farmer_inquiries"].aggregate([
            {
                "$group": {
                    "_id": None,
                    "total": {"$sum": 1},
                    "open_count": {"$sum": {"$cond": [{"$eq": ["$status", "OPEN"]}, 1, 0]}},
                    "in_progress_count": {"$sum": {"$cond": [{"$eq": ["$status", "IN_PROGRESS"]}, 1, 0]}},
                    "resolved_count": {"$sum": {"$cond": [{"$eq": ["$status", "RESOLVED"]}, 1, 0]}},
                }
            }
        ])
    )
    counts = agg[0] if agg else {}

    items = [_serialize_inquiry(r) for r in rows]
    summary = {
        "total": int(counts.get("total") or 0),
        "open_count": int(counts.get("open_count") or 0),
        "in_progress_count": int(counts.get("in_progress_count") or 0),
        "resolved_count": int(counts.get("resolved_count") or 0),
    }
    return jsonify({"status": "success", "count": len(items), "summary": summary, "data": items})


@contact_bp.route("/api/admin/inquiries/<int:inquiry_id>", methods=["PATCH"])
@roles_required("Administrator", "Agricultural Officer")
def update_admin_inquiry(inquiry_id: int):
    body = request.get_json(silent=True) or {}
    new_status = str(body.get("status") or "").strip().upper()
    admin_notes = body.get("admin_notes")

    if new_status and new_status not in ("OPEN", "IN_PROGRESS", "RESOLVED"):
        return jsonify({"status": "error", "message": "Invalid status value."}), 400

    reviewer = g.current_user.get("username") or "admin"
    existing = db["farmer_inquiries"].find_one({"inquiry_id": inquiry_id}, {"_id": 0})
    if not existing:
        return jsonify({"status": "error", "message": "Inquiry not found."}), 404

    final_status = new_status or existing["status"]
    final_notes = (
        str(admin_notes).strip()[:4000]
        if admin_notes is not None
        else existing.get("admin_notes")
    )

    db["farmer_inquiries"].update_one(
        {"inquiry_id": inquiry_id},
        {
            "$set": {
                "status": final_status,
                "admin_notes": final_notes,
                "reviewed_by": reviewer,
                "reviewed_at": datetime.now(),
            }
        },
    )
    updated = db["farmer_inquiries"].find_one({"inquiry_id": inquiry_id}, {"_id": 0})

    log_activity(
        "ADMIN_UPDATE_INQUIRY",
        "ADMIN",
        "farmer_inquiry",
        inquiry_id,
        {"reference_code": existing["reference_code"], "status": final_status},
    )
    return jsonify({
        "status": "success",
        "message": "Inquiry updated successfully.",
        "data": _serialize_inquiry(updated),
    })


@contact_bp.route("/api/admin/inquiries/<int:inquiry_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_admin_inquiry(inquiry_id: int):
    existing = db["farmer_inquiries"].find_one({"inquiry_id": inquiry_id}, {"reference_code": 1})
    if not existing:
        return jsonify({"status": "error", "message": "Inquiry not found."}), 404

    db["farmer_inquiries"].delete_one({"inquiry_id": inquiry_id})
    log_activity(
        "ADMIN_DELETE_INQUIRY",
        "ADMIN",
        "farmer_inquiry",
        inquiry_id,
        {"reference_code": existing["reference_code"]},
    )
    return jsonify({"status": "success", "message": "Inquiry deleted."})
