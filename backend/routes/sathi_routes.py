import json
from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from database import engine
from services.sathi_service import process_sathi_chat
from services.security import optional_auth, rate_limit

sathi_bp = Blueprint("sathi_bp", __name__, url_prefix="/api/sathi")


@sathi_bp.route("/chat", methods=["POST"])
@rate_limit(max_calls=40, period_seconds=60)
@optional_auth
def sathi_chat():
    body = request.get_json(silent=True) or {}
    session_id = str(body.get("session_id") or "default-sathi-session").strip()
    message = str(body.get("message") or "").strip()
    context = body.get("context") if isinstance(body.get("context"), dict) else {}
    lang = body.get("language")

    if not message:
        return jsonify({"status": "error", "message": "Message is required."}), 400
    if len(message) > 2000:
        return jsonify({"status": "error", "message": "Message exceeds maximum length of 2000 characters."}), 400

    uid = g.current_user["user_id"] if getattr(g, "current_user", None) else None
    result = process_sathi_chat(
        session_id=session_id,
        message=message,
        context=context,
        explicit_lang=lang,
        user_id=uid,
    )
    return jsonify(result), (200 if result.get("status") == "success" else 400)


@sathi_bp.route("/history", methods=["GET"])
@optional_auth
def sathi_history():
    session_id = (request.args.get("session_id") or "default-sathi-session").strip()
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT message_id, session_id, language, sender, message_text,
                       tools_used_json, feedback_rating, created_at
                FROM sathi_conversations
                WHERE session_id = :sid
                ORDER BY message_id ASC
                LIMIT 100
            """),
            {"sid": session_id[:80]},
        ).mappings().all()

    out = []
    for r in rows:
        item = dict(r)
        if hasattr(item.get("created_at"), "isoformat"):
            item["created_at"] = item["created_at"].isoformat()
        if isinstance(item.get("tools_used_json"), str):
            try:
                item["tools_used_json"] = json.loads(item["tools_used_json"])
            except Exception:
                pass
        out.append(item)
    return jsonify({"status": "success", "session_id": session_id, "count": len(out), "data": out})


@sathi_bp.route("/history", methods=["DELETE"])
@optional_auth
def clear_sathi_history():
    session_id = (request.args.get("session_id") or (request.get_json(silent=True) or {}).get("session_id") or "").strip()
    if not session_id:
        return jsonify({"status": "error", "message": "session_id is required."}), 400
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM sathi_conversations WHERE session_id = :sid"),
            {"sid": session_id[:80]},
        )
    return jsonify({"status": "success", "message": "Conversation history cleared."})


@sathi_bp.route("/feedback", methods=["POST"])
@optional_auth
def sathi_feedback():
    body = request.get_json(silent=True) or {}
    message_id = body.get("message_id")
    rating = body.get("rating")
    if not message_id or rating not in (-1, 1, 0, 2, 3, 4, 5):
        return jsonify({"status": "error", "message": "Valid message_id and rating are required."}), 400

    with engine.begin() as conn:
        res = conn.execute(
            text("UPDATE sathi_conversations SET feedback_rating = :rat WHERE message_id = :mid"),
            {"rat": int(rating), "mid": int(message_id)},
        )
        if res.rowcount == 0:
            return jsonify({"status": "error", "message": "Message not found."}), 404
    return jsonify({"status": "success", "message": "Thank you for your feedback."})
