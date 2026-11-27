import random
from datetime import datetime

from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from database import engine
from services.security import log_activity, roles_required

contact_bp = Blueprint("contact_bp", __name__)

_TABLE_READY = False

TOPIC_LABELS = {
    "crop": {"en": "Crop Health & Fertilizer Advisory", "or": "ଫସଲ ରୋଗ ଓ ସାର ପରାମର୍ଶ"},
    "weather": {"en": "Weather & Risk Alerts", "or": "ପାଣିପାଗ ଓ ବିପଦ ସତର୍କତା"},
    "village": {"en": "Village Data & GIS Boundaries", "or": "ଗ୍ରାମ ତଥ୍ୟ ଓ GIS ମାନଚିତ୍ର"},
    "officer": {"en": "Officer / Admin Portal Support", "or": "ଅଧିକାରୀ ପୋର୍ଟାଲ ସହାୟତା"},
    "feedback": {"en": "General Platform Feedback", "or": "ପ୍ଲାଟଫର୍ମ ମତାମତ"},
}


def ensure_inquiries_table():
    global _TABLE_READY
    if _TABLE_READY:
        return
    with engine.begin() as conn:
        conn.execute(
            text("""
                CREATE TABLE IF NOT EXISTS farmer_inquiries (
                    inquiry_id INT AUTO_INCREMENT PRIMARY KEY,
                    reference_code VARCHAR(32) NOT NULL UNIQUE,
                    full_name VARCHAR(150) NOT NULL,
                    contact_info VARCHAR(150) NULL,
                    district_id INT NULL,
                    district_name_en VARCHAR(120) NULL,
                    district_name_or VARCHAR(120) NULL,
                    topic VARCHAR(60) NOT NULL DEFAULT 'crop',
                    message TEXT NOT NULL,
                    language VARCHAR(10) NOT NULL DEFAULT 'or',
                    status ENUM('OPEN', 'IN_PROGRESS', 'RESOLVED') NOT NULL DEFAULT 'OPEN',
                    admin_notes TEXT NULL,
                    reviewed_by VARCHAR(100) NULL,
                    reviewed_at DATETIME NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_fi_status (status),
                    INDEX idx_fi_created (created_at),
                    INDEX idx_fi_district (district_id)
                ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
            """)
        )
    _TABLE_READY = True


def _serialize_inquiry(row):
    item = dict(row)
    for k in ("created_at", "reviewed_at"):
        if hasattr(item.get(k), "isoformat"):
            item[k] = item[k].isoformat()
    topic_meta = TOPIC_LABELS.get(item.get("topic") or "crop", TOPIC_LABELS["feedback"])
    item["topic_label_en"] = topic_meta["en"]
    item["topic_label_or"] = topic_meta["or"]
    return item


@contact_bp.route("/api/contact/inquiries", methods=["POST"])
def submit_farmer_inquiry():
    """Public farmer & citizen inquiry endpoint — zero login required."""
    ensure_inquiries_table()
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

    with engine.begin() as conn:
        if district_id:
            d_row = conn.execute(
                text("""
                    SELECT district_id, district_name_en, district_name_or
                    FROM districts
                    WHERE district_id = :did
                    LIMIT 1
                """),
                {"did": district_id},
            ).mappings().first()
            if d_row:
                district_name_en = d_row["district_name_en"]
                district_name_or = d_row["district_name_or"]
            else:
                district_id = None

        year = datetime.now().year
        ref_code = f"KSO-{year}-{random.randint(1000, 9999)}"
        for _ in range(6):
            exists = conn.execute(
                text("SELECT 1 FROM farmer_inquiries WHERE reference_code = :rc LIMIT 1"),
                {"rc": ref_code},
            ).first()
            if not exists:
                break
            ref_code = f"KSO-{year}-{random.randint(10000, 99999)}"

        res = conn.execute(
            text("""
                INSERT INTO farmer_inquiries (
                    reference_code, full_name, contact_info,
                    district_id, district_name_en, district_name_or,
                    topic, message, language, status
                )
                VALUES (
                    :rc, :fn, :ci,
                    :did, :den, :dor,
                    :tp, :msg, :lang, 'OPEN'
                )
            """),
            {
                "rc": ref_code,
                "fn": full_name[:150],
                "ci": contact_info[:150] if contact_info else None,
                "did": district_id,
                "den": district_name_en,
                "dor": district_name_or,
                "tp": topic[:60],
                "msg": message[:4000],
                "lang": language,
            },
        )
        inquiry_id = res.lastrowid

        saved = conn.execute(
            text("SELECT * FROM farmer_inquiries WHERE inquiry_id = :iid"),
            {"iid": inquiry_id},
        ).mappings().first()

    return jsonify({
        "status": "success",
        "message": "Your inquiry has been submitted to the Odisha Agriculture Admin Desk.",
        "data": _serialize_inquiry(saved),
    }), 201


@contact_bp.route("/api/admin/inquiries", methods=["GET"])
@roles_required("Administrator", "Agricultural Officer")
def list_admin_inquiries():
    """Protected endpoint returning farmer inquiries for Admin & Officer review."""
    ensure_inquiries_table()
    status_filter = (request.args.get("status") or "").strip().upper()
    district_id = request.args.get("district_id", type=int)
    search = (request.args.get("search") or "").strip()
    limit = min(500, max(10, request.args.get("limit", default=200, type=int)))

    where_clauses = []
    params = {"lim": limit}
    if status_filter in ("OPEN", "IN_PROGRESS", "RESOLVED"):
        where_clauses.append("status = :st")
        params["st"] = status_filter
    if district_id:
        where_clauses.append("district_id = :did")
        params["did"] = district_id
    if search:
        where_clauses.append(
            "(reference_code LIKE :q OR full_name LIKE :q OR contact_info LIKE :q "
            "OR district_name_en LIKE :q OR district_name_or LIKE :q OR message LIKE :q)"
        )
        params["q"] = f"%{search}%"

    where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    with engine.connect() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM farmer_inquiries {where_sql} ORDER BY inquiry_id DESC LIMIT :lim"),
            params,
        ).mappings().all()

        counts = conn.execute(
            text("""
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN status = 'OPEN' THEN 1 ELSE 0 END) AS open_count,
                    SUM(CASE WHEN status = 'IN_PROGRESS' THEN 1 ELSE 0 END) AS in_progress_count,
                    SUM(CASE WHEN status = 'RESOLVED' THEN 1 ELSE 0 END) AS resolved_count
                FROM farmer_inquiries
            """)
        ).mappings().first()

    items = [_serialize_inquiry(r) for r in rows]
    summary = {
        "total": int(counts["total"] or 0) if counts else 0,
        "open_count": int(counts["open_count"] or 0) if counts else 0,
        "in_progress_count": int(counts["in_progress_count"] or 0) if counts else 0,
        "resolved_count": int(counts["resolved_count"] or 0) if counts else 0,
    }
    return jsonify({"status": "success", "count": len(items), "summary": summary, "data": items})


@contact_bp.route("/api/admin/inquiries/<int:inquiry_id>", methods=["PATCH"])
@roles_required("Administrator", "Agricultural Officer")
def update_admin_inquiry(inquiry_id: int):
    """Update status and/or official resolution notes for a farmer inquiry."""
    ensure_inquiries_table()
    body = request.get_json(silent=True) or {}
    new_status = str(body.get("status") or "").strip().upper()
    admin_notes = body.get("admin_notes")

    if new_status and new_status not in ("OPEN", "IN_PROGRESS", "RESOLVED"):
        return jsonify({"status": "error", "message": "Invalid status value."}), 400

    reviewer = g.current_user.get("username") or "admin"
    with engine.begin() as conn:
        existing = conn.execute(
            text("SELECT * FROM farmer_inquiries WHERE inquiry_id = :iid"),
            {"iid": inquiry_id},
        ).mappings().first()
        if not existing:
            return jsonify({"status": "error", "message": "Inquiry not found."}), 404

        final_status = new_status or existing["status"]
        final_notes = (
            str(admin_notes).strip()[:4000]
            if admin_notes is not None
            else existing["admin_notes"]
        )

        conn.execute(
            text("""
                UPDATE farmer_inquiries
                SET status = :st,
                    admin_notes = :notes,
                    reviewed_by = :rev,
                    reviewed_at = CURRENT_TIMESTAMP
                WHERE inquiry_id = :iid
            """),
            {"st": final_status, "notes": final_notes, "rev": reviewer, "iid": inquiry_id},
        )
        updated = conn.execute(
            text("SELECT * FROM farmer_inquiries WHERE inquiry_id = :iid"),
            {"iid": inquiry_id},
        ).mappings().first()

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
    """Delete a farmer inquiry record (Administrator only)."""
    ensure_inquiries_table()
    with engine.begin() as conn:
        existing = conn.execute(
            text("SELECT reference_code FROM farmer_inquiries WHERE inquiry_id = :iid"),
            {"iid": inquiry_id},
        ).mappings().first()
        if not existing:
            return jsonify({"status": "error", "message": "Inquiry not found."}), 404
        conn.execute(
            text("DELETE FROM farmer_inquiries WHERE inquiry_id = :iid"),
            {"iid": inquiry_id},
        )

    log_activity(
        "ADMIN_DELETE_INQUIRY",
        "ADMIN",
        "farmer_inquiry",
        inquiry_id,
        {"reference_code": existing["reference_code"]},
    )
    return jsonify({"status": "success", "message": "Inquiry deleted."})
