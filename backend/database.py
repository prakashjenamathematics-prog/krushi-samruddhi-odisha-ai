"""
MongoDB Atlas Database Layer for Krushi Samruddhi Odisha AI.

Connection Pool Rationale (Long-Running Flask/Gunicorn OLTP Container on Atlas M0):
- Single process-wide MongoClient initialized once and reused across all requests.
- maxPoolSize=20: Sized for 1 Gunicorn worker x 4 request threads + 4-thread SATHI/GIS
  executors (~16 peak concurrent ops + 25% burst headroom), keeping total replica-set
  connections well below Atlas M0's 500-connection ceiling (<= 66 max).
- minPoolSize=2: Keeps 2 warm TLS sockets ready for crisp first-request latency with
  minimal (~2 MB) server memory overhead.
- maxIdleTimeMS=300000 (5 min): Reclaims idle connections cleanly between traffic bursts.
- connectTimeoutMS=10000 / socketTimeoutMS=30000 / serverSelectionTimeoutMS=10000:
  Balances SRV/TLS handshake reliability across cloud networks with fast failure recovery.
- tlsCAFile=certifi.where(): Consistent root CA verification on Windows and Linux Docker.
"""

import datetime as dt
import re
from typing import Any

import certifi
from pymongo import ASCENDING, DESCENDING, GEOSPHERE, MongoClient, ReturnDocument

from config import Config


def _build_mongo_client() -> MongoClient:
    uri = Config.MONGODB_URI
    if not uri:
        raise RuntimeError(
            "MONGODB_URI environment variable is not set. Configure MongoDB Atlas URI in backend/.env."
        )
    kwargs: dict[str, Any] = {
        "maxPoolSize": 20,              # ~16 peak concurrent ops + 25% headroom (Atlas M0 safe)
        "minPoolSize": 2,               # Pre-warmed sockets for low-latency OLTP responses
        "maxIdleTimeMS": 300_000,       # 5 min idle timeout for persistent Flask/Gunicorn server
        "connectTimeoutMS": 10_000,     # 10s TCP+TLS handshake tolerance
        "socketTimeoutMS": 30_000,      # 30s bound to prevent hung OLTP operations
        "serverSelectionTimeoutMS": 10_000,  # Quick primary discovery & failover visibility
        "retryWrites": True,
        "w": "majority",
    }
    if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
        kwargs["tlsCAFile"] = certifi.where()
    return MongoClient(uri, **kwargs)


mongo_client: MongoClient = _build_mongo_client()
db = mongo_client[Config.MONGODB_DB_NAME]


def get_db():
    return db


def get_next_sequence(counter_name: str) -> int:
    """Atomically increment and return the next integer primary key for a collection."""
    doc = db["counters"].find_one_and_update(
        {"_id": counter_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def regex_contains(query_str: str) -> dict:
    """Case-insensitive substring regex filter safely escaped against regex injection."""
    return {"$regex": re.escape(query_str), "$options": "i"}


def clean_doc(doc: dict | None, iso_dates: bool = True) -> dict | None:
    """Strip internal MongoDB _id and optionally serialize datetime/date objects to ISO strings."""
    if doc is None:
        return None
    out = {k: v for k, v in doc.items() if k != "_id"}
    if iso_dates:
        for k, v in list(out.items()):
            if isinstance(v, (dt.datetime, dt.date)):
                out[k] = v.isoformat()
    return out


def clean_docs(docs, iso_dates: bool = True) -> list[dict]:
    return [clean_doc(d, iso_dates=iso_dates) for d in docs if d is not None]


SEVERITY_RANK_MAP = {"High": 1, "Medium": 2, "Low": 3}


def severity_to_rank(sev: str) -> int:
    return SEVERITY_RANK_MAP.get(str(sev or "").strip().capitalize(), 3)


def ensure_indexes() -> None:
    """Create all unique, compound, and 2dsphere geospatial indexes idempotently."""
    # 1. Roles & Users
    db["roles"].create_index([("role_id", ASCENDING)], unique=True, name="uq_role_id")
    db["roles"].create_index([("role_name", ASCENDING)], unique=True, name="uq_role_name")

    db["users"].create_index([("user_id", ASCENDING)], unique=True, name="uq_user_id")
    db["users"].create_index([("username", ASCENDING)], unique=True, name="uq_username")
    db["users"].create_index([("email", ASCENDING)], unique=True, name="uq_email")
    db["users"].create_index([("role_id", ASCENDING)], name="idx_users_role")

    # 2. Administrative Hierarchy (with Extended References & 2dsphere GIS)
    db["districts"].create_index([("district_id", ASCENDING)], unique=True, name="uq_district_id")
    db["districts"].create_index([("district_name_en", ASCENDING)], unique=True, name="uq_district_name_en")
    db["districts"].create_index(
        [("lgd_district_code", ASCENDING)],
        unique=True,
        partialFilterExpression={"lgd_district_code": {"$type": "string"}},
        name="uq_lgd_district_code",
    )

    db["blocks"].create_index([("block_id", ASCENDING)], unique=True, name="uq_block_id")
    db["blocks"].create_index([("district_id", ASCENDING), ("block_name_en", ASCENDING)], unique=True, name="uq_district_block")

    db["gram_panchayats"].create_index([("gp_id", ASCENDING)], unique=True, name="uq_gp_id")
    db["gram_panchayats"].create_index([("block_id", ASCENDING), ("gp_name_en", ASCENDING)], unique=True, name="uq_block_gp")
    db["gram_panchayats"].create_index([("district_id", ASCENDING), ("gp_name_en", ASCENDING)], name="idx_gp_district_name")

    db["villages"].create_index([("village_id", ASCENDING)], unique=True, name="uq_village_id")
    db["villages"].create_index([("gp_id", ASCENDING), ("village_name_en", ASCENDING)], name="idx_villages_gp_name")
    db["villages"].create_index([("block_id", ASCENDING), ("village_name_en", ASCENDING)], name="idx_villages_block_name")
    db["villages"].create_index([("district_id", ASCENDING), ("village_name_en", ASCENDING)], name="idx_villages_district_name")
    db["villages"].create_index([("village_name_en", ASCENDING)], name="idx_villages_name_en")
    db["villages"].create_index([("village_name_or", ASCENDING)], name="idx_villages_name_or")
    db["villages"].create_index(
        [("lgd_code", ASCENDING)],
        unique=True,
        partialFilterExpression={"lgd_code": {"$type": "string"}},
        name="uq_village_lgd",
    )
    db["villages"].create_index([("census_code", ASCENDING)], name="idx_villages_census")
    db["villages"].create_index([("location", GEOSPHERE)], name="idx_villages_location_2dsphere")

    # 3. Weather & Risk Alerts
    db["weather_data"].create_index([("weather_id", ASCENDING)], unique=True, name="uq_weather_id")
    db["weather_data"].create_index(
        [("village_id", ASCENDING), ("recorded_date", ASCENDING), ("data_type", ASCENDING)],
        unique=True,
        name="uq_village_weather_date_type",
    )
    db["weather_data"].create_index([("observed_at", DESCENDING)], name="idx_weather_observed")

    db["risk_alerts"].create_index([("alert_id", ASCENDING)], unique=True, name="uq_alert_id")
    db["risk_alerts"].create_index([("status", ASCENDING), ("severity_rank", ASCENDING), ("alert_date", DESCENDING)], name="idx_alerts_status_sev_date")
    db["risk_alerts"].create_index([("district_id", ASCENDING), ("status", ASCENDING), ("alert_day", ASCENDING)], name="idx_alerts_dist_status_day")
    db["risk_alerts"].create_index([("village_id", ASCENDING), ("alert_category", ASCENDING), ("status", ASCENDING), ("alert_day", ASCENDING)], name="idx_alerts_dedup")

    # 4. Crops & Agricultural History
    db["crops"].create_index([("crop_id", ASCENDING)], unique=True, name="uq_crop_id")
    db["crops"].create_index([("crop_name_en", ASCENDING)], unique=True, name="uq_crop_name_en")

    db["agricultural_records"].create_index([("record_id", ASCENDING)], unique=True, name="uq_record_id")
    db["agricultural_records"].create_index([("district_id", ASCENDING), ("crop_year", DESCENDING)], name="idx_agri_dist_year")
    db["agricultural_records"].create_index([("crop_name_en", ASCENDING), ("district_id", ASCENDING), ("crop_year", ASCENDING)], name="idx_agri_crop_dist_year")

    # 5. AI Registry, Predictions, SATHI, Logs & Farmer Inquiries
    db["model_registry"].create_index([("model_id", ASCENDING)], unique=True, name="uq_model_id")
    db["model_registry"].create_index([("model_key", ASCENDING)], unique=True, name="uq_model_key")
    db["model_evaluations"].create_index([("eval_id", ASCENDING)], unique=True, name="uq_eval_id")
    db["model_evaluations"].create_index([("model_id", ASCENDING)], name="idx_eval_model")

    db["yield_predictions"].create_index([("prediction_id", ASCENDING)], unique=True, name="uq_yield_pred_id")
    db["yield_predictions"].create_index([("created_at", DESCENDING)], name="idx_yield_created")

    db["rl_recommendations"].create_index([("recommendation_id", ASCENDING)], unique=True, name="uq_rl_rec_id")
    db["rl_recommendations"].create_index([("created_at", DESCENDING)], name="idx_rl_created")

    db["disease_predictions"].create_index([("disease_pred_id", ASCENDING)], unique=True, name="uq_disease_pred_id")
    db["disease_predictions"].create_index([("created_at", DESCENDING)], name="idx_disease_created")

    db["sathi_conversations"].create_index([("message_id", ASCENDING)], unique=True, name="uq_sathi_msg_id")
    db["sathi_conversations"].create_index([("session_id", ASCENDING), ("message_id", ASCENDING)], name="idx_sathi_session_msg")

    db["user_activity_logs"].create_index([("log_id", ASCENDING)], unique=True, name="uq_log_id")
    db["user_activity_logs"].create_index([("module_name", ASCENDING), ("log_id", DESCENDING)], name="idx_logs_mod_id")

    db["farmer_inquiries"].create_index([("inquiry_id", ASCENDING)], unique=True, name="uq_inquiry_id")
    db["farmer_inquiries"].create_index([("reference_code", ASCENDING)], unique=True, name="uq_inquiry_ref")
    db["farmer_inquiries"].create_index([("status", ASCENDING), ("inquiry_id", DESCENDING)], name="idx_inquiry_status_id")
