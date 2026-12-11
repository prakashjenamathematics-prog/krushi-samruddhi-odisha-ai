import datetime as dt

from flask import Blueprint, jsonify, request
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from database import clean_doc, db, get_next_sequence, regex_contains
from services.security import log_activity, roles_required

village_bp = Blueprint("village_bp", __name__, url_prefix="/api")


def _serialize_village(doc: dict) -> dict:
    d = clean_doc(doc, iso_dates=True)
    d.pop("location", None)
    for k in ("latitude", "longitude", "area_sq_km"):
        if d.get(k) is not None:
            d[k] = float(d[k])
    return d


@village_bp.route("/villages", methods=["GET"])
def search_villages():
    try:
        district_id = request.args.get("district_id", type=int)
        block_id = request.args.get("block_id", type=int)
        gp_id = request.args.get("gp_id", type=int)
        q_str = (request.args.get("q") or "").strip()
        page = max(1, request.args.get("page", default=1, type=int))
        per_page = min(5000, max(10, request.args.get("per_page", default=50, type=int)))
        offset = (page - 1) * per_page

        filt: dict = {}
        if district_id:
            filt["district_id"] = district_id
        if block_id:
            filt["block_id"] = block_id
        if gp_id:
            filt["gp_id"] = gp_id
        if q_str:
            rx = regex_contains(q_str)
            filt["$or"] = [
                {"village_name_en": rx},
                {"village_name_or": rx},
                {"lgd_code": rx},
                {"census_code": rx},
            ]

        total = db["villages"].count_documents(filt)
        rows = list(
            db["villages"]
            .find(filt, {"_id": 0, "location": 0})
            .sort("village_name_en", ASCENDING)
            .skip(offset)
            .limit(per_page)
        )

        return jsonify({
            "status": "success",
            "total": int(total),
            "page": page,
            "per_page": per_page,
            "count": len(rows),
            "data": [_serialize_village(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch villages."}), 500


@village_bp.route("/villages/<int:village_id>", methods=["GET"])
def get_village_details(village_id: int):
    try:
        row = db["villages"].find_one({"village_id": village_id}, {"_id": 0, "location": 0})
        if not row:
            return jsonify({"status": "not_found", "message": "Village not found."}), 404

        v_data = _serialize_village(row)

        w_row = db["weather_data"].find_one(
            {"village_id": village_id},
            {
                "_id": 0, "recorded_date": 1, "observed_at": 1, "temperature": 1,
                "temp_min": 1, "temp_max": 1, "rainfall": 1, "humidity": 1,
                "wind_speed": 1, "weather_condition": 1, "source": 1, "data_type": 1,
            },
            sort=[("observed_at", DESCENDING)],
        )

        alerts = list(
            db["risk_alerts"]
            .find(
                {"village_id": village_id, "status": "ACTIVE"},
                {
                    "_id": 0, "alert_id": 1, "alert_category": 1, "severity": 1,
                    "title_en": 1, "title_or": 1, "description_en": 1,
                    "description_or": 1, "status": 1, "alert_date": 1,
                },
            )
            .sort("alert_date", DESCENDING)
        )

        crop_records = list(
            db["agricultural_records"]
            .find(
                {"district_id": v_data["district_id"]},
                {
                    "_id": 0, "crop_name_en": 1, "crop_name_or": 1, "crop_year": 1,
                    "crop_season": 1, "cultivated_area_ha": 1,
                    "production_tonnes": 1, "yield_tonnes_per_ha": 1,
                },
            )
            .sort([("crop_year", DESCENDING), ("cultivated_area_ha", DESCENDING)])
            .limit(40)
        )

        w_out = None
        if w_row:
            w_out = clean_doc(w_row, iso_dates=True)
            for k, val in list(w_out.items()):
                if isinstance(val, (int, float)) and not isinstance(val, bool):
                    w_out[k] = float(val)

        alerts_out = [clean_doc(a, iso_dates=True) for a in alerts]
        crops_out = []
        for cr in crop_records:
            cd = clean_doc(cr, iso_dates=True)
            for k in ("cultivated_area_ha", "production_tonnes", "yield_tonnes_per_ha"):
                if cd.get(k) is not None:
                    cd[k] = float(cd[k])
            crops_out.append(cd)

        v_data["latest_weather"] = w_out
        v_data["active_alerts"] = alerts_out
        v_data["district_agricultural_records"] = crops_out

        return jsonify({"status": "success", "data": v_data})
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch village details."}), 500


@village_bp.route("/villages/gp/<int:gp_id>", methods=["GET"])
def get_villages_by_gp(gp_id: int):
    try:
        rows = list(
            db["villages"]
            .find(
                {"gp_id": gp_id},
                {
                    "_id": 0, "village_id": 1, "gp_id": 1, "village_name_en": 1,
                    "village_name_or": 1, "lgd_code": 1, "census_code": 1,
                    "latitude": 1, "longitude": 1, "created_at": 1,
                },
            )
            .sort("village_name_en", ASCENDING)
        )
        return jsonify({
            "status": "success",
            "gp_id": gp_id,
            "count": len(rows),
            "data": [_serialize_village(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch villages."}), 500


@village_bp.route("/villages/block/<int:block_id>", methods=["GET"])
def get_villages_by_block(block_id: int):
    try:
        rows = list(
            db["villages"]
            .find(
                {"block_id": block_id},
                {
                    "_id": 0, "village_id": 1, "gp_id": 1, "village_name_en": 1,
                    "village_name_or": 1, "lgd_code": 1, "census_code": 1,
                    "latitude": 1, "longitude": 1, "created_at": 1,
                },
            )
            .sort("village_name_en", ASCENDING)
        )
        return jsonify({
            "status": "success",
            "block_id": block_id,
            "count": len(rows),
            "data": [_serialize_village(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch villages."}), 500


@village_bp.route("/villages/district/<int:district_id>", methods=["GET"])
def get_villages_by_district(district_id: int):
    try:
        rows = list(
            db["villages"]
            .find(
                {"district_id": district_id},
                {
                    "_id": 0, "village_id": 1, "gp_id": 1, "village_name_en": 1,
                    "village_name_or": 1, "lgd_code": 1, "census_code": 1,
                    "latitude": 1, "longitude": 1, "created_at": 1,
                },
            )
            .sort("village_name_en", ASCENDING)
        )
        return jsonify({
            "status": "success",
            "district_id": district_id,
            "count": len(rows),
            "data": [_serialize_village(r) for r in rows],
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to fetch villages."}), 500


@village_bp.route("/villages", methods=["POST"])
@roles_required("Administrator", "Agricultural Officer")
def create_village():
    body = request.get_json(silent=True) or {}
    gp_id = body.get("gp_id")
    name_en = str(body.get("village_name_en") or "").strip()
    name_or = str(body.get("village_name_or") or "").strip() or None
    lgd = str(body.get("lgd_code") or "").strip() or None
    census = str(body.get("census_code") or "").strip() or None
    lat = body.get("latitude")
    lon = body.get("longitude")

    if not gp_id or len(name_en) < 2:
        return jsonify({"status": "error", "message": "gp_id and village_name_en are required."}), 400
    if lgd and not lgd.isdigit():
        return jsonify({"status": "error", "message": "LGD code must contain digits only."}), 400
    if census and not census.isdigit():
        return jsonify({"status": "error", "message": "Census code must contain digits only."}), 400

    gid = int(gp_id)
    gp_doc = db["gram_panchayats"].find_one({"gp_id": gid}, {"_id": 0})
    if not gp_doc:
        return jsonify({"status": "error", "message": "Invalid Gram Panchayat ID."}), 400

    lat_f = float(lat) if lat not in (None, "") else None
    lon_f = float(lon) if lon not in (None, "") else None

    try:
        new_id = get_next_sequence("village_id")
        doc = {
            "village_id": new_id,
            "gp_id": gid,
            "gp_name_en": gp_doc.get("gp_name_en"),
            "gp_name_or": gp_doc.get("gp_name_or"),
            "block_id": gp_doc.get("block_id"),
            "block_name_en": gp_doc.get("block_name_en"),
            "block_name_or": gp_doc.get("block_name_or"),
            "district_id": gp_doc.get("district_id"),
            "district_name_en": gp_doc.get("district_name_en"),
            "district_name_or": gp_doc.get("district_name_or"),
            "village_name_en": name_en[:150],
            "village_name_or": name_or[:150] if name_or else None,
            "lgd_code": lgd[:50] if lgd else None,
            "census_code": census[:20] if census else None,
            "gis_category": None,
            "latitude": lat_f,
            "longitude": lon_f,
            "area_sq_km": None,
            "population": None,
            "created_at": dt.datetime.now(),
        }
        if lat_f is not None and lon_f is not None:
            doc["location"] = {"type": "Point", "coordinates": [lon_f, lat_f]}
        db["villages"].insert_one(doc)
        log_activity("CREATE_VILLAGE", "ADMINISTRATIVE", "village", new_id, {"name_en": name_en, "lgd_code": lgd})
        return jsonify({"status": "success", "message": "Village created.", "village_id": new_id}), 201
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Duplicate LGD code."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to create village."}), 400


@village_bp.route("/villages/<int:village_id>", methods=["PUT"])
@roles_required("Administrator", "Agricultural Officer")
def update_village(village_id: int):
    body = request.get_json(silent=True) or {}
    gp_id = body.get("gp_id")
    name_en = str(body.get("village_name_en") or "").strip()
    name_or = str(body.get("village_name_or") or "").strip() or None
    lgd = str(body.get("lgd_code") or "").strip() or None
    census = str(body.get("census_code") or "").strip() or None
    lat = body.get("latitude")
    lon = body.get("longitude")
    area_sq_km = body.get("area_sq_km")
    population = body.get("population")
    gis_category = str(body.get("gis_category") or "").strip() or None

    if not gp_id or len(name_en) < 2:
        return jsonify({"status": "error", "message": "gp_id and village_name_en are required."}), 400
    if lgd and not lgd.isdigit():
        return jsonify({"status": "error", "message": "LGD code must contain digits only."}), 400
    if census and not census.isdigit():
        return jsonify({"status": "error", "message": "Census code must contain digits only."}), 400

    gid = int(gp_id)
    gp_doc = db["gram_panchayats"].find_one({"gp_id": gid}, {"_id": 0})
    if not gp_doc:
        return jsonify({"status": "error", "message": "Invalid Gram Panchayat ID."}), 400

    lat_f = float(lat) if lat not in (None, "") else None
    lon_f = float(lon) if lon not in (None, "") else None

    set_doc = {
        "gp_id": gid,
        "gp_name_en": gp_doc.get("gp_name_en"),
        "gp_name_or": gp_doc.get("gp_name_or"),
        "block_id": gp_doc.get("block_id"),
        "block_name_en": gp_doc.get("block_name_en"),
        "block_name_or": gp_doc.get("block_name_or"),
        "district_id": gp_doc.get("district_id"),
        "district_name_en": gp_doc.get("district_name_en"),
        "district_name_or": gp_doc.get("district_name_or"),
        "village_name_en": name_en[:150],
        "village_name_or": name_or[:150] if name_or else None,
        "lgd_code": lgd[:50] if lgd else None,
        "census_code": census[:20] if census else None,
        "latitude": lat_f,
        "longitude": lon_f,
    }
    if area_sq_km not in (None, ""):
        set_doc["area_sq_km"] = float(area_sq_km)
    if population not in (None, ""):
        set_doc["population"] = int(population)
    if gis_category:
        set_doc["gis_category"] = gis_category[:40]

    update_ops: dict = {"$set": set_doc}
    if lat_f is not None and lon_f is not None:
        set_doc["location"] = {"type": "Point", "coordinates": [lon_f, lat_f]}
    else:
        update_ops["$unset"] = {"location": ""}

    try:
        res = db["villages"].update_one({"village_id": village_id}, update_ops)
        if res.matched_count == 0:
            return jsonify({"status": "error", "message": "Village not found."}), 404
        log_activity("UPDATE_VILLAGE", "ADMINISTRATIVE", "village", village_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Village updated."})
    except DuplicateKeyError:
        return jsonify({"status": "error", "message": "Unable to update village (check unique LGD constraint)."}), 400
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update village."}), 400


@village_bp.route("/villages/<int:village_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_village(village_id: int):
    try:
        res = db["villages"].delete_one({"village_id": village_id})
        if res.deleted_count == 0:
            return jsonify({"status": "error", "message": "Village not found."}), 404
        log_activity("DELETE_VILLAGE", "ADMINISTRATIVE", "village", village_id)
        return jsonify({"status": "success", "message": "Village deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete village."}), 409
