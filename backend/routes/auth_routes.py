import datetime as dt

from flask import Blueprint, g, jsonify, request
from pymongo.errors import DuplicateKeyError

from database import clean_doc, db
from services.security import (
    auth_required,
    create_access_token,
    hash_password,
    log_activity,
    rate_limit,
    verify_password,
)

auth_bp = Blueprint("auth_bp", __name__, url_prefix="/api/auth")


@auth_bp.route("/login", methods=["POST"])
@rate_limit(max_calls=20, period_seconds=60)
def login():
    data = request.get_json(silent=True) or {}
    identifier = str(data.get("username") or data.get("email") or "").strip()
    password = str(data.get("password") or "")

    if not identifier or not password:
        return jsonify({
            "status": "error",
            "message": "Username/email and password are required.",
        }), 400

    try:
        row = db["users"].find_one(
            {"$or": [{"username": identifier}, {"email": identifier}]},
            {"_id": 0},
        )
        if not row or not verify_password(password, row.get("password_hash", "")):
            log_activity("LOGIN_FAILED", "AUTH", "user", identifier, {"reason": "invalid_credentials"})
            return jsonify({
                "status": "error",
                "message": "Invalid username/email or password.",
            }), 401

        if not row.get("is_active"):
            log_activity("LOGIN_BLOCKED_INACTIVE", "AUTH", "user", row["user_id"])
            return jsonify({
                "status": "error",
                "message": "Account is deactivated. Contact the system administrator.",
            }), 403

        if not row.get("role_name") and row.get("role_id") is not None:
            r_doc = db["roles"].find_one({"role_id": int(row["role_id"])}, {"_id": 0})
            if r_doc:
                row["role_name"] = r_doc.get("role_name")
                row["role_name_or"] = r_doc.get("role_name_or")

        user_dict = clean_doc(row, iso_dates=True)
        user_dict.pop("password_hash", None)

        db["users"].update_one(
            {"user_id": int(user_dict["user_id"])},
            {"$set": {"last_login_at": dt.datetime.now()}},
        )

        token = create_access_token(user_dict)
        log_activity("LOGIN_SUCCESS", "AUTH", "user", user_dict["user_id"], user=user_dict)

        return jsonify({
            "status": "success",
            "message": "Login successful.",
            "token": token,
            "user": user_dict,
        })
    except Exception:
        return jsonify({
            "status": "error",
            "message": "Authentication service encountered an unexpected error.",
        }), 500


@auth_bp.route("/logout", methods=["POST"])
@auth_required
def logout():
    log_activity("LOGOUT", "AUTH", "user", g.current_user["user_id"], user=g.current_user)
    return jsonify({
        "status": "success",
        "message": "Logged out successfully.",
    })


@auth_bp.route("/profile", methods=["GET"])
@auth_required
def get_profile():
    user = clean_doc(g.current_user, iso_dates=True)
    return jsonify({
        "status": "success",
        "data": user,
    })


@auth_bp.route("/profile", methods=["PUT"])
@auth_required
def update_profile():
    data = request.get_json(silent=True) or {}
    uid = int(g.current_user["user_id"])

    # SECURITY RULE: Users must NOT be able to change their own role
    if "role_id" in data or "role" in data or "role_name" in data:
        log_activity("BLOCKED_ROLE_ESCALATION_ATTEMPT", "AUTH", "user", uid)
        return jsonify({
            "status": "error",
            "message": "Users are not permitted to modify their own role.",
        }), 403

    full_name = str(data.get("full_name") or g.current_user["full_name"]).strip()
    full_name_or = str(data.get("full_name_or") or g.current_user.get("full_name_or") or "").strip() or None
    email = str(data.get("email") or g.current_user["email"]).strip()
    phone = str(data.get("phone") or g.current_user.get("phone") or "").strip() or None
    pref_lang = str(data.get("preferred_language") or g.current_user["preferred_language"]).strip()
    if pref_lang not in ("or", "en"):
        pref_lang = "or"
    notif = bool(data.get("notifications_enabled", g.current_user["notifications_enabled"]))
    district_id = data.get("district_id", g.current_user.get("district_id"))
    village_id = data.get("village_id", g.current_user.get("village_id"))

    if len(full_name) < 2 or "@" not in email:
        return jsonify({"status": "error", "message": "Valid full name and email are required."}), 400

    did_val = int(district_id) if district_id else None
    vid_val = int(village_id) if village_id else None
    d_name_en = None
    if did_val:
        d_doc = db["districts"].find_one({"district_id": did_val}, {"district_name_en": 1})
        d_name_en = d_doc.get("district_name_en") if d_doc else None

    try:
        db["users"].update_one(
            {"user_id": uid},
            {
                "$set": {
                    "full_name": full_name[:150],
                    "full_name_or": full_name_or[:150] if full_name_or else None,
                    "email": email[:150],
                    "phone": phone[:25] if phone else None,
                    "preferred_language": pref_lang,
                    "notifications_enabled": notif,
                    "district_id": did_val,
                    "district_name_en": d_name_en,
                    "village_id": vid_val,
                    "updated_at": dt.datetime.now(),
                }
            },
        )
        log_activity("PROFILE_UPDATED", "PROFILE", "user", uid)
        return jsonify({"status": "success", "message": "Profile updated successfully."})
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Unable to update profile (email may already be in use)."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update profile."}), 400


@auth_bp.route("/change-password", methods=["POST"])
@auth_required
def change_password():
    data = request.get_json(silent=True) or {}
    current_pw = str(data.get("current_password") or "")
    new_pw = str(data.get("new_password") or "")

    if len(new_pw) < 8:
        return jsonify({
            "status": "error",
            "message": "New password must be at least 8 characters long.",
        }), 400

    uid = int(g.current_user["user_id"])
    row = db["users"].find_one({"user_id": uid}, {"password_hash": 1})
    if not row or not verify_password(current_pw, row.get("password_hash", "")):
        return jsonify({"status": "error", "message": "Current password is incorrect."}), 401

    db["users"].update_one(
        {"user_id": uid},
        {"$set": {"password_hash": hash_password(new_pw), "updated_at": dt.datetime.now()}},
    )
    log_activity("PASSWORD_CHANGED", "PROFILE", "user", uid)
    return jsonify({"status": "success", "message": "Password changed successfully."})


@auth_bp.route("/forgot-password", methods=["POST"])
@rate_limit(max_calls=10, period_seconds=60)
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email") or "").strip()
    if not email or "@" not in email:
        return jsonify({"status": "error", "message": "Please enter a valid registered email address."}), 400

    log_activity("PASSWORD_RESET_REQUESTED", "AUTH", "email", email)
    return jsonify({
        "status": "success",
        "message": "Password reset request logged. In institutional mode, an Administrator can reset your password in the Administration panel.",
    })
