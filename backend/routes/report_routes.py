import csv
import io
from flask import Blueprint, Response, jsonify, request, send_file
import openpyxl
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import text

from database import engine
from services.ai_service import get_model_registry_dashboard
from services.security import log_activity, optional_auth
from services.weather_service import fetch_odisha_live_districts_grid

report_bp = Blueprint("report_bp", __name__, url_prefix="/api")


@report_bp.route("/dashboard/overview", methods=["GET"])
def dashboard_overview():
    try:
        with engine.connect() as conn:
            kpis = conn.execute(
                text("""
                    SELECT
                        (SELECT COUNT(*) FROM districts) AS total_districts,
                        (SELECT COUNT(*) FROM blocks) AS total_blocks,
                        (SELECT COUNT(*) FROM gram_panchayats) AS total_gps,
                        (SELECT COUNT(*) FROM villages) AS total_villages,
                        (SELECT COUNT(*) FROM villages WHERE latitude IS NOT NULL AND longitude IS NOT NULL) AS georeferenced_villages,
                        (SELECT COUNT(*) FROM villages WHERE census_code IS NOT NULL) AS census_verified_villages,
                        (SELECT COUNT(*) FROM weather_data) AS weather_records,
                        (SELECT COUNT(*) FROM risk_alerts WHERE status = 'ACTIVE') AS active_risk_alerts,
                        (SELECT COUNT(*) FROM agricultural_records) AS historical_crop_records,
                        (SELECT COUNT(*) FROM yield_predictions) + (SELECT COUNT(*) FROM rl_recommendations) + (SELECT COUNT(*) FROM disease_predictions) AS total_ai_predictions
                """)
            ).mappings().first()

            # All 19 historical years (1997-2015) without artificial truncation
            rainfall_trends = conn.execute(
                text("""
                    SELECT crop_year AS year,
                           ROUND(AVG(CASE WHEN crop_season = 'Kharif' THEN seasonal_rainfall_mm END), 1) AS kharif_rainfall_mm,
                           ROUND(AVG(CASE WHEN crop_season = 'Rabi' THEN seasonal_rainfall_mm END), 1) AS rabi_rainfall_mm,
                           ROUND(AVG(seasonal_mean_temp_c), 2) AS mean_temp_c
                    FROM agricultural_records
                    WHERE seasonal_rainfall_mm IS NOT NULL
                    GROUP BY crop_year
                    ORDER BY crop_year ASC
                """)
            ).mappings().all()

            top_crops = conn.execute(
                text("""
                    SELECT c.crop_name_en, c.crop_name_or,
                           ROUND(AVG(ar.yield_tonnes_per_ha), 2) AS avg_yield_t_ha,
                           ROUND(SUM(ar.cultivated_area_ha) / 1000.0, 1) AS total_area_kha
                    FROM agricultural_records ar
                    JOIN crops c ON ar.crop_id = c.crop_id
                    WHERE ar.crop_year >= 2010
                    GROUP BY c.crop_id
                    ORDER BY total_area_kha DESC
                    LIMIT 12
                """)
            ).mappings().all()

            recent_alerts = conn.execute(
                text("""
                    SELECT ra.alert_id, ra.alert_category, ra.severity, ra.title_en, ra.title_or,
                           ra.status, ra.alert_date, v.village_name_en, d.district_name_en
                    FROM risk_alerts ra
                    JOIN villages v ON ra.village_id = v.village_id
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    JOIN districts d ON b.district_id = d.district_id
                    WHERE ra.status = 'ACTIVE'
                    ORDER BY FIELD(ra.severity, 'High', 'Medium', 'Low'), ra.alert_date DESC
                    LIMIT 15
                """)
            ).mappings().all()

            recent_logs = conn.execute(
                text("""
                    SELECT log_id, username_snapshot, action_type, module_name, entity_type, created_at
                    FROM user_activity_logs
                    ORDER BY log_id DESC LIMIT 15
                """)
            ).mappings().all()

        models = get_model_registry_dashboard()

        return jsonify({
            "status": "success",
            "data": {
                "kpis": {k: int(v or 0) for k, v in dict(kpis).items()},
                "rainfall_trends": [
                    {
                        "year": int(r["year"]),
                        "kharif_rainfall_mm": float(r["kharif_rainfall_mm"] or 0),
                        "rabi_rainfall_mm": float(r["rabi_rainfall_mm"] or 0),
                        "mean_temp_c": float(r["mean_temp_c"] or 0),
                    }
                    for r in rainfall_trends
                ],
                "top_crops": [
                    {
                        "crop_name_en": r["crop_name_en"],
                        "crop_name_or": r["crop_name_or"],
                        "avg_yield_t_ha": float(r["avg_yield_t_ha"] or 0),
                        "total_area_kha": float(r["total_area_kha"] or 0),
                    }
                    for r in top_crops
                ],
                "recent_alerts": [
                    {
                        **dict(a),
                        "alert_date": a["alert_date"].isoformat() if hasattr(a["alert_date"], "isoformat") else a["alert_date"],
                    }
                    for a in recent_alerts
                ],
                "recent_activity": [
                    {
                        **dict(lg),
                        "created_at": lg["created_at"].isoformat() if hasattr(lg["created_at"], "isoformat") else lg["created_at"],
                    }
                    for lg in recent_logs
                ],
                "ai_models": models,
            },
        })
    except Exception:
        return jsonify({"status": "error", "message": "Failed to load dashboard overview."}), 500


@report_bp.route("/reports/summary", methods=["GET"])
def reports_summary():
    district_id = request.args.get("district_id", type=int)
    crop_filter = (request.args.get("crop") or "Rice").strip()

    params = {"crop": crop_filter}
    dist_clause = ""
    if district_id:
        dist_clause = " AND ar.district_id = :did "
        params["did"] = district_id

    with engine.connect() as conn:
        # Complete 30-district coverage including Census & LGD counts
        district_summary = conn.execute(
            text("""
                SELECT d.district_id, d.district_name_en, d.district_name_or,
                       COUNT(DISTINCT b.block_id) AS blocks,
                       COUNT(DISTINCT gp.gp_id) AS gps,
                       COUNT(DISTINCT v.village_id) AS villages,
                       SUM(v.census_code IS NOT NULL) AS census_villages,
                       SUM(v.lgd_code IS NOT NULL) AS lgd_villages,
                       SUM(v.latitude IS NOT NULL AND v.longitude IS NOT NULL) AS gis_villages
                FROM districts d
                LEFT JOIN blocks b ON b.district_id = d.district_id
                LEFT JOIN gram_panchayats gp ON gp.block_id = b.block_id
                LEFT JOIN villages v ON v.gp_id = gp.gp_id
                GROUP BY d.district_id
                ORDER BY d.district_name_en ASC
            """)
        ).mappings().all()

        all_crops = [r[0] for r in conn.execute(text("SELECT crop_name_en FROM crops ORDER BY crop_name_en ASC")).all()]

        crop_trends = conn.execute(
            text(f"""
                SELECT ar.crop_year,
                       ROUND(AVG(ar.yield_tonnes_per_ha), 3) AS avg_yield_t_ha,
                       ROUND(SUM(ar.production_tonnes), 1) AS total_production_t,
                       ROUND(AVG(ar.seasonal_rainfall_mm), 1) AS avg_rainfall_mm
                FROM agricultural_records ar
                JOIN crops c ON ar.crop_id = c.crop_id
                WHERE c.crop_name_en = :crop {dist_clause}
                GROUP BY ar.crop_year
                ORDER BY ar.crop_year ASC
            """),
            params,
        ).mappings().all()

        alert_breakdown = conn.execute(
            text("""
                SELECT alert_category, severity, status, COUNT(*) AS count
                FROM risk_alerts
                WHERE status = 'ACTIVE'
                GROUP BY alert_category, severity, status
                ORDER BY count DESC
            """)
        ).mappings().all()

        pred_counts = conn.execute(
            text("""
                SELECT
                    (SELECT COUNT(*) FROM yield_predictions) AS yield_predictions,
                    (SELECT COUNT(*) FROM rl_recommendations) AS rl_recommendations,
                    (SELECT COUNT(*) FROM disease_predictions) AS disease_predictions
            """)
        ).mappings().first()

    return jsonify({
        "status": "success",
        "data": {
            "supported_crops": all_crops,
            "administrative_district_summary": [
                {
                    "district_id": r["district_id"],
                    "district_name_en": r["district_name_en"],
                    "district_name_or": r["district_name_or"],
                    "blocks": int(r["blocks"] or 0),
                    "gps": int(r["gps"] or 0),
                    "villages": int(r["villages"] or 0),
                    "census_villages": int(r["census_villages"] or 0),
                    "lgd_villages": int(r["lgd_villages"] or 0),
                    "gis_villages": int(r["gis_villages"] or 0),
                }
                for r in district_summary
            ],
            "crop_yield_trends": [
                {
                    "year": int(r["crop_year"]),
                    "avg_yield_t_ha": float(r["avg_yield_t_ha"] or 0),
                    "total_production_t": float(r["total_production_t"] or 0),
                    "avg_rainfall_mm": float(r["avg_rainfall_mm"] or 0),
                }
                for r in crop_trends
            ],
            "risk_alert_breakdown": [
                {"category": r["alert_category"], "severity": r["severity"], "count": int(r["count"])}
                for r in alert_breakdown
            ],
            "prediction_counts": {k: int(v or 0) for k, v in dict(pred_counts).items()},
            "model_performance": get_model_registry_dashboard(),
        },
    })


@report_bp.route("/reports/export", methods=["GET"])
@optional_auth
def export_report():
    fmt = (request.args.get("format") or "csv").strip().lower()
    report_type = (request.args.get("report_type") or "administrative").strip().lower()
    district_id = request.args.get("district_id", type=int)

    with engine.connect() as conn:
        if report_type == "yield":
            # Full unrestricted export across all 13,517 Odisha historical crop records
            sql = """
                SELECT d.district_name_en AS District, c.crop_name_en AS Crop,
                       ar.crop_year AS Year, ar.crop_season AS Season,
                       ar.cultivated_area_ha AS Area_Ha, ar.production_tonnes AS Production_Tonnes,
                       ar.yield_tonnes_per_ha AS Yield_T_Ha, ar.seasonal_rainfall_mm AS Rainfall_MM,
                       ar.seasonal_mean_temp_c AS Mean_Temp_C
                FROM agricultural_records ar
                JOIN districts d ON ar.district_id = d.district_id
                JOIN crops c ON ar.crop_id = c.crop_id
                WHERE (:did IS NULL OR ar.district_id = :did)
                ORDER BY ar.crop_year DESC, d.district_name_en, c.crop_name_en
            """
            rows = conn.execute(text(sql), {"did": district_id}).mappings().all()
            title = "Odisha Complete Historical Crop Yield & Weather Report"
        elif report_type == "alerts":
            sql = """
                SELECT ra.alert_id AS ID, d.district_name_en AS District, v.village_name_en AS Village,
                       ra.alert_category AS Category, ra.severity AS Severity, ra.status AS Status,
                       ra.title_en AS Title, ra.description_en AS Advisory, ra.alert_date AS Alert_Date
                FROM risk_alerts ra
                JOIN villages v ON ra.village_id = v.village_id
                JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                JOIN blocks b ON gp.block_id = b.block_id
                JOIN districts d ON b.district_id = d.district_id
                WHERE (:did IS NULL OR d.district_id = :did)
                ORDER BY (ra.status = 'ACTIVE') DESC, ra.alert_date DESC
            """
            rows = conn.execute(text(sql), {"did": district_id}).mappings().all()
            title = "Odisha Agricultural Risk Alerts Report"
        elif report_type == "villages":
            sql = """
                SELECT d.district_name_en AS District_EN, d.district_name_or AS District_OR,
                       b.block_name_en AS Block_EN, gp.gp_name_en AS Gram_Panchayat_EN,
                       v.village_name_en AS Village_EN, v.village_name_or AS Village_OR,
                       v.lgd_code AS LGD_Code, v.census_code AS Census_2011_Code,
                       v.latitude AS Latitude_WGS84, v.longitude AS Longitude_WGS84
                FROM villages v
                JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                JOIN blocks b ON gp.block_id = b.block_id
                JOIN districts d ON b.district_id = d.district_id
                WHERE (:did IS NULL OR d.district_id = :did)
                ORDER BY d.district_name_en, b.block_name_en, gp.gp_name_en, v.village_name_en
            """
            rows = conn.execute(text(sql), {"did": district_id}).mappings().all()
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
            sql = """
                SELECT d.district_id AS District_ID, d.district_name_en AS District_EN,
                       COUNT(DISTINCT b.block_id) AS Blocks,
                       COUNT(DISTINCT gp.gp_id) AS Gram_Panchayats,
                       COUNT(DISTINCT v.village_id) AS Total_Villages,
                       SUM(v.lgd_code IS NOT NULL) AS LGD_Verified,
                       SUM(v.census_code IS NOT NULL) AS Census_Verified,
                       SUM(v.latitude IS NOT NULL AND v.longitude IS NOT NULL) AS GIS_Georeferenced
                FROM districts d
                LEFT JOIN blocks b ON b.district_id = d.district_id
                LEFT JOIN gram_panchayats gp ON gp.block_id = b.block_id
                LEFT JOIN villages v ON v.gp_id = gp.gp_id
                WHERE (:did IS NULL OR d.district_id = :did)
                GROUP BY d.district_id
                ORDER BY d.district_name_en
            """
            rows = conn.execute(text(sql), {"did": district_id}).mappings().all()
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
