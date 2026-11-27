import datetime as dt
import io
import json
import time
from collections import defaultdict, deque
from functools import wraps

import bcrypt
import jwt
from flask import g, jsonify, request
from PIL import Image
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from database import engine

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
_RATE_BUCKETS: dict[str, deque] = defaultdict(deque)


def hash_password(raw_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(raw_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(raw_password: str, stored_hash: str) -> bool:
    if not raw_password or not stored_hash:
        return False
    if stored_hash.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(raw_password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            return False
    return check_password_hash(stored_hash, raw_password)


def create_access_token(user_row: dict) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    payload = {
        "sub": str(user_row["user_id"]),
        "user_id": int(user_row["user_id"]),
        "username": user_row["username"],
        "role": user_row["role_name"],
        "iat": now,
        "exp": now + dt.timedelta(hours=Config.JWT_EXPIRES_HOURS),
    }
    return jwt.encode(payload, Config.JWT_SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, Config.JWT_SECRET_KEY, algorithms=["HS256"])
    except Exception:
        return None


def _extract_bearer_user() -> dict | None:
    auth_header = request.headers.get("Authorization", "").strip()
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[7:].strip()
    claims = decode_access_token(token)
    if not claims or "user_id" not in claims:
        return None

    with engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT u.user_id, u.username, u.email, u.full_name, u.full_name_or,
                       u.phone, u.preferred_language, u.district_id, u.village_id,
                       u.notifications_enabled, u.is_active, u.last_login_at, u.created_at,
                       r.role_id, r.role_name, r.role_name_or
                FROM users u
                INNER JOIN roles r ON u.role_id = r.role_id
                WHERE u.user_id = :uid
            """),
            {"uid": int(claims["user_id"])},
        ).mappings().first()

    if not row or not row["is_active"]:
        return None
    return dict(row)


def optional_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        g.current_user = _extract_bearer_user()
        return fn(*args, **kwargs)

    return wrapper


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _extract_bearer_user()
        if not user:
            return jsonify({
                "status": "error",
                "message": "Authentication required. Please log in.",
            }), 401
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def roles_required(*allowed_roles: str):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = _extract_bearer_user()
            if not user:
                return jsonify({
                    "status": "error",
                    "message": "Authentication required. Please log in.",
                }), 401
            if user["role_name"] not in allowed_roles:
                return jsonify({
                    "status": "error",
                    "message": f"Access denied. Required role: {', '.join(allowed_roles)}.",
                }), 403
            g.current_user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def rate_limit(max_calls: int = 30, period_seconds: int = 60):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            ip = request.headers.get("X-Forwarded-For", request.remote_addr or "local").split(",")[0].strip()
            bucket_key = f"{fn.__name__}:{ip}"
            now = time.time()
            dq = _RATE_BUCKETS[bucket_key]
            while dq and now - dq[0] > period_seconds:
                dq.popleft()
            if len(dq) >= max_calls:
                return jsonify({
                    "status": "error",
                    "message": "Too many requests. Please wait a moment and try again.",
                }), 429
            dq.append(now)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def log_activity(
    action_type: str,
    module_name: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    details: dict | None = None,
    user: dict | None = None,
):
    try:
        actor = user or getattr(g, "current_user", None)
        uid = actor["user_id"] if actor else None
        uname = actor["username"] if actor else "anonymous"
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "127.0.0.1").split(",")[0].strip()
        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO user_activity_logs (
                        user_id, username_snapshot, action_type, module_name,
                        entity_type, entity_id, ip_address, details_json
                    )
                    VALUES (:uid, :uname, :act, :mod, :etype, :eid, :ip, :det)
                """),
                {
                    "uid": uid,
                    "uname": uname,
                    "act": action_type[:80],
                    "mod": module_name[:80],
                    "etype": entity_type[:80] if entity_type else None,
                    "eid": str(entity_id)[:80] if entity_id is not None else None,
                    "ip": ip[:64],
                    "det": json.dumps(details, ensure_ascii=False) if details else None,
                },
            )
    except Exception:
        # Never crash primary business flow if audit log write encounters transient lock
        pass


def validate_uploaded_image(file_storage) -> tuple[Image.Image | None, str | None]:
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return None, "No image file provided."

    filename = str(file_storage.filename).strip()
    dot_idx = filename.rfind(".")
    ext = filename[dot_idx:].lower() if dot_idx != -1 else ""
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None, "Unsupported file format. Allowed formats: JPG, JPEG, PNG, WEBP."

    raw_bytes = file_storage.read()
    if not raw_bytes:
        return None, "Uploaded image file is empty."
    if len(raw_bytes) > Config.MAX_CONTENT_LENGTH:
        return None, f"Image exceeds maximum allowed size of {Config.MAX_UPLOAD_MB} MB."

    try:
        with Image.open(io.BytesIO(raw_bytes)) as verify_img:
            verify_img.verify()
        pil_img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        w, h = pil_img.size
        if w < 32 or h < 32:
            return None, "Image resolution is too small (minimum 32x32 pixels required)."
        if w > 8000 or h > 8000:
            return None, "Image dimensions exceed safe processing limit (8000x8000)."
        return pil_img, None
    except Exception:
        return None, "Corrupted or invalid image file."
