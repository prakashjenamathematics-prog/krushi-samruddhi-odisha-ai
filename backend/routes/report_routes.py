import csv
import io
from flask import Blueprint, Response, jsonify, request, send_file
import openpyxl
from pymongo import ASCENDING, DESCENDING
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database import clean_doc, db
from services.ai_service import get_model_registry_dashboard
from services.security import log_activity, optional_auth
from services.weather_service import fetch_odisha_live_districts_grid

report_bp = Blueprint("report_bp", __name__, url_prefix="/api")


def _district_coverage_summary(district_id: int | None = None) -> list[dict]:
    d_filt = {"district_id": district_id} if district_id else {}
    districts = list(
        db["districts"]
        .find(d_filt, {"_id": 0, "district_id": 1, "district_name_en": 1, "district_name_or": 1})
        .sort("district_name_en", ASCENDING)
    )
    blk_counts = {
        int(c["_id"]): int(c["cnt"])
        for c in db["blocks"].aggregate([{"$match": d_filt}, {"$group": {"_id": "$district_id", "cnt": {"$sum": 1}}}])
        if c["_id"] is not None
    }
    gp_counts = {
        int(c["_id"]): int(c["cnt"])
        for c in db["gram_panchayats"].aggregate([{"$match": d_filt}, {"$group": {"_id": "$district_id", "cnt": {"$sum": 1}}}])
        if c["_id"] is not None
    }
    v_stats = {
        int(c["_id"]): c
        for c in db["villages"].aggregate([
            {"$match": d_filt},
            {
                "$group": {
                    "_id": "$district_id",
                    "villages": {"$sum": 1},
                    "census_villages": {"$sum": {"$cond": [{"$ne": ["$census_code", None]}, 1, 0]}},
                    "lgd_villages": {"$sum": {"$cond": [{"$ne": ["$lgd_code", None]}, 1, 0]}},
                    "gis_villages": {
                        "$sum": {
                            "$cond": [
                                {"$and": [{"$ne": ["$latitude", None]}, {"$ne": ["$longitude", None]}]},
                                1,
                                0,
                            ]
                        }
                    },
                }
            },
        ])
        if c["_id"] is not None
    }
    out = []
    for d in districts:
        did = int(d["district_id"])
        vs = v_stats.get(did, {})
        out.append({
            "district_id": did,
            "district_name_en": d["district_name_en"],
            "district_name_or": d.get("district_name_or"),
            "blocks": blk_counts.get(did, 0),
            "gps": gp_counts.get(did, 0),
            "villages": int(vs.get("villages") or 0),
            "census_villages": int(vs.get("census_villages") or 0),
            "lgd_villages": int(vs.get("lgd_villages") or 0),
            "gis_villages": int(vs.get("gis_villages") or 0),
        })
    return out


@report_bp.route("/dashboard/overview", methods=["GET"])
def dashboard_overview():
    try:
        kpis = {
            "total_districts": db["districts"].estimated_document_count(),
            "total_blocks": db["blocks"].estimated_document_count(),
            "total_gps": db["gram_panchayats"].estimated_document_count(),
            "total_villages": db["villages"].estimated_document_count(),
            "georeferenced_villages": db["villages"].count_documents({"latitude": {"$ne": None}, "longitude": {"$ne": None}}),
            "census_verified_villages": db["villages"].count_documents({"census_code": {"$ne": None}}),
            "weather_records": db["weather_data"].estimated_document_count(),
            "active_risk_alerts": db["risk_alerts"].count_documents({"status": "ACTIVE"}),
            "historical_crop_records": db["agricultural_records"].estimated_document_count(),
            "total_ai_predictions": (
                db["yield_predictions"].estimated_document_count()
                + db["rl_recommendations"].estimated_document_count()
                + db["disease_predictions"].estimated_document_count()
            ),
        }

        rainfall_trends = list(
            db["agricultural_records"].aggregate([
                {"$match": {"seasonal_rainfall_mm": {"$ne": None}}},
                {
                    "$group": {
                        "_id": "$crop_year",
                        "kharif_rainfall_mm": {
                            "$avg": {"$cond": [{"$eq": ["$crop_season", "Kharif"]}, "$seasonal_rainfall_mm", None]}
                        },
                        "rabi_rainfall_mm": {
                            "$avg": {"$cond": [{"$eq": ["$crop_season", "Rabi"]}, "$seasonal_rainfall_mm", None]}
                        },
                        "mean_temp_c": {"$avg": "$seasonal_mean_temp_c"},
                    }
                },
                {"$sort": {"_id": 1}},
            ])
        )

        top_crops = list(
            db["agricultural_records"].aggregate([
                {"$match": {"crop_year": {"$gte": 2010}}},
                {
                    "$group": {
                        "_id": "$crop_id",
                        "crop_name_en": {"$first": "$crop_name_en"},
                        "crop_name_or": {"$first": "$crop_name_or"},
                        "avg_yield_t_ha": {"$avg": "$yield_tonnes_per_ha"},
                        "total_area_ha": {"$sum": "$cultivated_area_ha"},
                    }
                },
                {"$sort": {"total_area_ha": -1}},
                {"$limit": 12},
            ])
        )

        recent_alerts = list(
            db["risk_alerts"]
            .find(
                {"status": "ACTIVE"},
                {
                    "_id": 0, "alert_id": 1, "alert_category": 1, "severity": 1,
                    "title_en": 1, "title_or": 1, "status": 1, "alert_date": 1,
                    "village_name_en": 1, "district_name_en": 1,
                },
            )
            .sort([("severity_rank", ASCENDING), ("alert_date", DESCENDING)])
            .limit(15)
        )

        recent_logs = list(
            db["user_activity_logs"]
            .find(
                {},
                {"_id": 0, "log_id": 1, "username_snapshot": 1, "action_type": 1, "module_name": 1, "entity_type": 1, "created_at": 1},
            )
            .sort("log_id", DESCENDING)
            .limit(15)
        )

        models = get_model_registry_dashboard()

        return jsonify({
            "status": "success",
            "data": {
                "kpis": {k: int(v or 0) for k, v in kpis.items()},
                "rainfall_trends": [
                    {
                        "year": int(r["_id"]),
                        "kharif_rainfall_mm": round(float(r["kharif_rainfall_mm"] or 0), 1),
                        "rabi_rainfall_mm": round(float(r["rabi_rainfall_mm"] or 0), 1),
                        "mean_temp_c": round(float(r["mean_temp_c"] or 0), 2),
                    }
                    for r in rainfall_trends
                ],
                "top_crops": [
                    {
                        "crop_name_en": r["crop_name_en"],
                        "crop_name_or": r["crop_name_or"],
                        "avg_yield_t_ha": round(float(r["avg_yield_t_ha"] or 0), 2),
                        "total_area_kha": round(float(r["total_area_ha"] or 0) / 1000.0, 1),
                    }
                    for r in top_crops
                ],
                "recent_alerts": [clean_doc(a, iso_dates=True) for a in recent_alerts],
                "recent_activity": [clean_doc(lg, iso_dates=True) for lg in recent_logs],
                "ai_models": models,
            },
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to load dashboard overview."}), 500


@report_bp.route("/reports/summary", methods=["GET"])
def reports_summary():
    district_id = request.args.get("district_id", type=int)
    crop_filter = (request.args.get("crop") or "Rice").strip()

    district_summary = _district_coverage_summary(None)
    all_crops = [
        r["crop_name_en"]
        for r in db["crops"].find({}, {"_id": 0, "crop_name_en": 1}).sort("crop_name_en", ASCENDING)
    ]

    match_crop: dict = {"crop_name_en": crop_filter}
    if district_id:
        match_crop["district_id"] = district_id

    crop_trends = list(
        db["agricultural_records"].aggregate([
            {"$match": match_crop},
            {
                "$group": {
                    "_id": "$crop_year",
                    "avg_yield_t_ha": {"$avg": "$yield_tonnes_per_ha"},
                    "total_production_t": {"$sum": "$production_tonnes"},
                    "avg_rainfall_mm": {"$avg": "$seasonal_rainfall_mm"},
                }
            },
            {"$sort": {"_id": 1}},
        ])
    )

    alert_breakdown = list(
        db["risk_alerts"].aggregate([
            {"$match": {"status": "ACTIVE"}},
            {
                "$group": {
                    "_id": {"category": "$alert_category", "severity": "$severity"},
                    "count": {"$sum": 1},
                }
            },
            {"$sort": {"count": -1}},
        ])
    )

    pred_counts = {
        "yield_predictions": int(db["yield_predictions"].estimated_document_count()),
        "rl_recommendations": int(db["rl_recommendations"].estimated_document_count()),
        "disease_predictions": int(db["disease_predictions"].estimated_document_count()),
    }

    return jsonify({
        "status": "success",
        "data": {
            "supported_crops": all_crops,
            "administrative_district_summary": district_summary,
            "crop_yield_trends": [
                {
                    "year": int(r["_id"]),
                    "avg_yield_t_ha": round(float(r["avg_yield_t_ha"] or 0), 3),
                    "total_production_t": round(float(r["total_production_t"] or 0), 1),
                    "avg_rainfall_mm": round(float(r["avg_rainfall_mm"] or 0), 1),
                }
                for r in crop_trends
            ],
            "risk_alert_breakdown": [
                {"category": r["_id"]["category"], "severity": r["_id"]["severity"], "count": int(r["count"])}
                for r in alert_breakdown
            ],
            "prediction_counts": pred_counts,
            "model_performance": get_model_registry_dashboard(),
        },
    })


@report_bp.route("/reports/export", methods=["GET"])
@optional_auth
def export_report():
    fmt = (request.args.get("format") or "csv").strip().lower()
    report_type = (request.args.get("report_type") or "administrative").strip().lower()
    district_id = request.args.get("district_id", type=int)

    d_filt = {"district_id": district_id} if district_id else {}

    if report_type == "yield":
        cursor = (
            db["agricultural_records"]
            .find(d_filt, {"_id": 0})
            .sort([("crop_year", DESCENDING), ("district_name_en", ASCENDING), ("crop_name_en", ASCENDING)])
        )
        rows = [
            {
                "District": r.get("district_name_en"),
                "Crop": r.get("crop_name_en"),
                "Year": r.get("crop_year"),
                "Season": r.get("crop_season"),
                "Area_Ha": r.get("cultivated_area_ha"),
                "Production_Tonnes": r.get("production_tonnes"),
                "Yield_T_Ha": r.get("yield_tonnes_per_ha"),
                "Rainfall_MM": r.get("seasonal_rainfall_mm"),
                "Mean_Temp_C": r.get("seasonal_mean_temp_c"),
            }
            for r in cursor
        ]
        title = "Odisha Complete Historical Crop Yield & Weather Report"
    elif report_type == "alerts":
        cursor = (
            db["risk_alerts"]
            .find(d_filt, {"_id": 0})
            .sort([("status", ASCENDING), ("alert_date", DESCENDING)])
        )
        rows = [
            {
                "ID": r.get("alert_id"),
                "District": r.get("district_name_en"),
                "Village": r.get("village_name_en"),
                "Category": r.get("alert_category"),
                "Severity": r.get("severity"),
                "Status": r.get("status"),
                "Title": r.get("title_en"),
                "Advisory": r.get("description_en"),
                "Alert_Date": r["alert_date"].isoformat() if hasattr(r.get("alert_date"), "isoformat") else r.get("alert_date"),
            }
            for r in cursor
        ]
        title = "Odisha Agricultural Risk Alerts Report"
    elif report_type == "villages":
        cursor = (
            db["villages"]
            .find(d_filt, {"_id": 0, "location": 0})
            .sort([
                ("district_name_en", ASCENDING),
                ("block_name_en", ASCENDING),
                ("gp_name_en", ASCENDING),
                ("village_name_en", ASCENDING),
            ])
        )
        rows = [
            {
                "District_EN": r.get("district_name_en"),
                "District_OR": r.get("district_name_or"),
                "Block_EN": r.get("block_name_en"),
                "Gram_Panchayat_EN": r.get("gp_name_en"),
                "Village_EN": r.get("village_name_en"),
                "Village_OR": r.get("village_name_or"),
                "LGD_Code": r.get("lgd_code"),
                "Census_2011_Code": r.get("census_code"),
                "Latitude_WGS84": r.get("latitude"),
                "Longitude_WGS84": r.get("longitude"),
            }
            for r in cursor
        ]
        title = "Odisha Complete Village Master Directory (LGD, Census & WGS84)"
    elif report_type == "live_weather":
        grid = fetch_odisha_live_districts_grid(force_refresh=False)
        stations = grid.get("stations", [])
        if district_id:
            stations = [s for s in stations if int(s["district_id"]) == int(district_id)]
        rows = [
            {
                "District": s["district_name_en"],
                "Observed_IST": s["observed_time"],
                "Air_Temp_C": s["air_temp_c"],
                "Soil_Surface_0cm_C": s["soil_temp_0cm_c"],
                "Feels_Like_C": s["feels_like_c"],
                "Dew_Point_C": s["dew_point_c"],
                "Wind_Speed_kmh": s["wind_speed_kmh"],
                "Wind_Gusts_kmh": s["wind_gusts_kmh"],
                "Wind_Direction": f"{s['wind_direction_deg']}° ({s['wind_cardinal']})",
                "Rain_mm": s["rain_mm"],
                "Humidity_pct": s["humidity_pct"],
                "Soil_Moisture_pct": s["soil_moisture_pct"],
                "Pressure_hPa": s["pressure_hpa"],
                "Condition": s["condition_en"],
            }
            for s in stations
        ]
        title = "Odisha Real-Time 30-District Environmental Telemetry Report"
    elif report_type == "models":
        models = get_model_registry_dashboard()
        rows = [
            {
                "Model_Key": m["model_key"],
                "Model_Name": m["model_name"],
                "Type": m["model_type"],
                "Algorithm": m["algorithm"],
                "Version": m["version"],
                "Status": m["status"],
                "Trained_Samples": m["trained_samples"] or 0,
                "Size_MB": m["model_size_mb"] or 0,
            }
            for m in models
        ]
        title = "AI Model Registry & Evaluation Summary"
    else:
        summary = _district_coverage_summary(district_id)
        rows = [
            {
                "District_ID": r["district_id"],
                "District_EN": r["district_name_en"],
                "Blocks": r["blocks"],
                "Gram_Panchayats": r["gps"],
                "Total_Villages": r["villages"],
                "LGD_Verified": r["lgd_villages"],
                "Census_Verified": r["census_villages"],
                "GIS_Georeferenced": r["gis_villages"],
            }
            for r in summary
        ]
        title = "Odisha 30-District Administrative, Census & GIS Coverage Report"

    records = [dict(r) for r in rows]
    headers = list(records[0].keys()) if records else ["Notice"]
    if not records:
        records = [{"Notice": "No records matched the selected filters."}]

    log_activity("EXPORT_REPORT", "REPORTS", report_type, fmt, {"rows": len(records)})

    if fmt == "csv":
        sio = io.StringIO()
        writer = csv.DictWriter(sio, fieldnames=headers)
        writer.writeheader()
        writer.writerows(records)
        csv_bytes = ("\ufeff" + sio.getvalue()).encode("utf-8")
        return Response(
            csv_bytes,
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=krushi_odisha_{report_type}.csv"},
        )

    if fmt in ("xlsx", "excel"):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = report_type[:30].title()
        ws.append([title])
        ws.append([f"Total Exported Records: {len(records):,}"])
        ws.append(headers)
        for rec in records:
            ws.append([str(rec.get(h, "")) if rec.get(h) is not None else "" for h in headers])
        bio = io.BytesIO()
        wb.save(bio)
        bio.seek(0)
        return send_file(
            bio,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=f"krushi_odisha_{report_type}.xlsx",
        )

    if fmt == "pdf":
        bio = io.BytesIO()
        doc = SimpleDocTemplate(bio, pagesize=landscape(A4), leftMargin=20, rightMargin=20, topMargin=22, bottomMargin=22)
        styles = getSampleStyleSheet()
        pdf_cap = 2000
        shown_records = records[:pdf_cap]
        subtitle = f"Total Records in Query: {len(records):,}"
        if len(records) > pdf_cap:
            subtitle += f" (Showing first {pdf_cap:,} rows in PDF layout; export CSV or Excel for all {len(records):,} rows)"

        story = [
            Paragraph(f"<b>Krushi Samruddhi Odisha AI — {title}</b>", styles["Title"]),
            Paragraph(subtitle, styles["Normal"]),
            Spacer(1, 10),
        ]
        table_data = [headers]
        for rec in shown_records:
            table_data.append([str(rec.get(h, ""))[:42] for h in headers])
        tbl = Table(table_data, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#123f2d")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(tbl)
        doc.build(story)
        bio.seek(0)
        return send_file(
            bio,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"krushi_odisha_{report_type}.pdf",
        )

    return jsonify({"status": "error", "message": "Unsupported export format. Use csv, xlsx, or pdf."}), 400
