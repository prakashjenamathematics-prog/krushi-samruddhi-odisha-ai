from flask import Blueprint, jsonify, request
from sqlalchemy import text

from database import engine
from services.security import log_activity, roles_required

village_bp = Blueprint("village_bp", __name__, url_prefix="/api")


def _serialize_village(row_mapping) -> dict:
    d = dict(row_mapping)
    for k in ("latitude", "longitude", "area_sq_km"):
        if d.get(k) is not None:
            d[k] = float(d[k])
    if hasattr(d.get("created_at"), "isoformat"):
        d["created_at"] = d["created_at"].isoformat()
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

        where = " WHERE 1=1 "
        params = {}
        if district_id:
            where += " AND d.district_id = :did"
            params["did"] = district_id
        if block_id:
            where += " AND b.block_id = :bid"
            params["bid"] = block_id
        if gp_id:
            where += " AND v.gp_id = :gid"
            params["gid"] = gp_id
        if q_str:
            where += """ AND (
                v.village_name_en LIKE :q
                OR v.village_name_or LIKE :q
                OR v.lgd_code LIKE :q
                OR v.census_code LIKE :q
            )"""
            params["q"] = f"%{q_str}%"

        with engine.connect() as conn:
            total = conn.execute(
                text(f"""
                    SELECT COUNT(*)
                    FROM villages v
                    INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    INNER JOIN districts d ON b.district_id = d.district_id
                    {where}
                """),
                params,
            ).scalar()

            rows = conn.execute(
                text(f"""
                    SELECT v.village_id, v.gp_id, gp.gp_name_en, gp.gp_name_or,
                           b.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or,
                           v.village_name_en, v.village_name_or,
                           v.lgd_code, v.census_code, v.gis_category,
                           v.latitude, v.longitude, v.created_at
                    FROM villages v
                    INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    INNER JOIN districts d ON b.district_id = d.district_id
                    {where}
                    ORDER BY v.village_name_en
                    LIMIT :lim OFFSET :off
                """),
                {**params, "lim": per_page, "off": offset},
            ).mappings().all()

        return jsonify({
            "status": "success",
            "total": int(total or 0),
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
        with engine.connect() as conn:
            row = conn.execute(
                text("""
                    SELECT v.village_id, v.gp_id, gp.gp_name_en, gp.gp_name_or,
                           b.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or,
                           v.village_name_en, v.village_name_or,
                           v.lgd_code, v.census_code, v.gis_category,
                           v.latitude, v.longitude, v.area_sq_km, v.population, v.created_at
                    FROM villages v
                    INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    INNER JOIN districts d ON b.district_id = d.district_id
                    WHERE v.village_id = :vid
                """),
                {"vid": village_id},
            ).mappings().first()

            if not row:
                return jsonify({"status": "not_found", "message": "Village not found."}), 404

            v_data = _serialize_village(row)

            # Attach latest cached weather if present
            w_row = conn.execute(
                text("""
                    SELECT recorded_date, observed_at, temperature, temp_min, temp_max,
                           rainfall, humidity, wind_speed, weather_condition, source, data_type
                    FROM weather_data
                    WHERE village_id = :vid
                    ORDER BY observed_at DESC LIMIT 1
                """),
                {"vid": village_id},
            ).mappings().first()

            alerts = conn.execute(
                text("""
                    SELECT alert_id, alert_category, severity, title_en, title_or,
                           description_en, description_or, status, alert_date
                    FROM risk_alerts
                    WHERE village_id = :vid AND status = 'ACTIVE'
                    ORDER BY alert_date DESC
                """),
                {"vid": village_id},
            ).mappings().all()

            crop_records = conn.execute(
                text("""
                    SELECT c.crop_name_en, c.crop_name_or, ar.crop_year, ar.crop_season,
                           ar.cultivated_area_ha, ar.production_tonnes, ar.yield_tonnes_per_ha
                    FROM agricultural_records ar
                    INNER JOIN crops c ON ar.crop_id = c.crop_id
                    WHERE ar.district_id = :did
                    ORDER BY ar.crop_year DESC, ar.cultivated_area_ha DESC
                    LIMIT 40
                """),
                {"did": v_data["district_id"]},
            ).mappings().all()

        w_out = None
        if w_row:
            w_out = dict(w_row)
            for k, val in list(w_out.items()):
                if hasattr(val, "isoformat"):
                    w_out[k] = val.isoformat()
                elif hasattr(val, "__float__"):
                    w_out[k] = float(val)

        alerts_out = []
        for a in alerts:
            ad = dict(a)
            if hasattr(ad.get("alert_date"), "isoformat"):
                ad["alert_date"] = ad["alert_date"].isoformat()
            alerts_out.append(ad)

        crops_out = []
        for cr in crop_records:
            cd = dict(cr)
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


# Preserved existing cascade endpoints
@village_bp.route("/villages/gp/<int:gp_id>", methods=["GET"])
def get_villages_by_gp(gp_id: int):
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT village_id, gp_id, village_name_en, village_name_or,
                           lgd_code, census_code, latitude, longitude, created_at
                    FROM villages
                    WHERE gp_id = :gp_id
                    ORDER BY village_name_en
                """),
                {"gp_id": gp_id},
            ).mappings().all()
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
        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT v.village_id, v.gp_id, v.village_name_en, v.village_name_or,
                           v.lgd_code, v.census_code, v.latitude, v.longitude, v.created_at
                    FROM villages v
                    INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    WHERE gp.block_id = :block_id
                    ORDER BY v.village_name_en
                """),
                {"block_id": block_id},
            ).mappings().all()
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
        with engine.connect() as conn:
            rows = conn.execute(
                text("""
                    SELECT v.village_id, v.gp_id, v.village_name_en, v.village_name_or,
                           v.lgd_code, v.census_code, v.latitude, v.longitude, v.created_at
                    FROM villages v
                    INNER JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    INNER JOIN blocks b ON gp.block_id = b.block_id
                    WHERE b.district_id = :district_id
                    ORDER BY v.village_name_en
                """),
                {"district_id": district_id},
            ).mappings().all()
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

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    INSERT INTO villages (
                        gp_id, village_name_en, village_name_or, lgd_code, census_code, latitude, longitude
                    )
                    VALUES (:gid, :en, :or_n, :lgd, :cen, :lat, :lon)
                """),
                {
                    "gid": int(gp_id),
                    "en": name_en[:150],
                    "or_n": name_or[:150] if name_or else None,
                    "lgd": lgd[:50] if lgd else None,
                    "cen": census[:20] if census else None,
                    "lat": float(lat) if lat not in (None, "") else None,
                    "lon": float(lon) if lon not in (None, "") else None,
                },
            )
            new_id = res.lastrowid
        log_activity("CREATE_VILLAGE", "ADMINISTRATIVE", "village", new_id, {"name_en": name_en, "lgd_code": lgd})
        return jsonify({"status": "success", "message": "Village created.", "village_id": new_id}), 201
    except Exception:
        return jsonify({"status": "error", "message": "Duplicate LGD code or invalid Gram Panchayat ID."}), 400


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

    try:
        with engine.begin() as conn:
            res = conn.execute(
                text("""
                    UPDATE villages
                    SET gp_id = :gid, village_name_en = :en, village_name_or = :or_n,
                        lgd_code = :lgd, census_code = :cen, latitude = :lat, longitude = :lon,
                        area_sq_km = COALESCE(:area, area_sq_km),
                        population = COALESCE(:pop, population),
                        gis_category = COALESCE(:cat, gis_category)
                    WHERE village_id = :vid
                """),
                {
                    "gid": int(gp_id),
                    "en": name_en[:150],
                    "or_n": name_or[:150] if name_or else None,
                    "lgd": lgd[:50] if lgd else None,
                    "cen": census[:20] if census else None,
                    "lat": float(lat) if lat not in (None, "") else None,
                    "lon": float(lon) if lon not in (None, "") else None,
                    "area": float(area_sq_km) if area_sq_km not in (None, "") else None,
                    "pop": int(population) if population not in (None, "") else None,
                    "cat": gis_category[:40] if gis_category else None,
                    "vid": village_id,
                },
            )
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "Village not found."}), 404
        log_activity("UPDATE_VILLAGE", "ADMINISTRATIVE", "village", village_id, {"name_en": name_en})
        return jsonify({"status": "success", "message": "Village updated."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to update village (check unique LGD constraint)."}), 400


@village_bp.route("/villages/<int:village_id>", methods=["DELETE"])
@roles_required("Administrator")
def delete_village(village_id: int):
    try:
        with engine.begin() as conn:
            res = conn.execute(text("DELETE FROM villages WHERE village_id = :vid"), {"vid": village_id})
            if res.rowcount == 0:
                return jsonify({"status": "error", "message": "Village not found."}), 404
        log_activity("DELETE_VILLAGE", "ADMINISTRATIVE", "village", village_id)
        return jsonify({"status": "success", "message": "Village deleted."})
    except Exception:
        return jsonify({"status": "error", "message": "Unable to delete village."}), 409
