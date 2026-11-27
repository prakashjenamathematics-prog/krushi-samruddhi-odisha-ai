import io
import json
import re
import sys
from pathlib import Path

from PIL import Image
import pytest
from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
WORKSPACE_DIR = PROJECT_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from database import engine  # noqa: E402


@pytest.fixture(scope="module")
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def get_auth_headers(client, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    token = resp.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


# ============================================================================
# 1. HEALTH & DATABASE INTEGRITY TESTS
# ============================================================================

def test_health_and_database_connection(client):
    r1 = client.get("/api/health")
    assert r1.status_code == 200
    assert r1.get_json()["status"] == "healthy"

    r2 = client.get("/api/database-test")
    assert r2.status_code == 200
    assert r2.get_json()["database"] == "krushi_samruddhi_odisha"


def test_mysql_administrative_and_gis_integrity():
    with engine.connect() as conn:
        counts = conn.execute(
            text("""
                SELECT
                    (SELECT COUNT(*) FROM districts) AS d_cnt,
                    (SELECT COUNT(*) FROM blocks) AS b_cnt,
                    (SELECT COUNT(*) FROM gram_panchayats) AS gp_cnt,
                    (SELECT COUNT(*) FROM villages) AS v_cnt,
                    (SELECT COUNT(*) FROM villages WHERE census_code IS NOT NULL) AS cen_cnt,
                    (SELECT COUNT(*) FROM villages WHERE latitude IS NOT NULL AND longitude IS NOT NULL) AS geo_cnt
            """)
        ).mappings().first()

    assert counts["d_cnt"] >= 30
    assert counts["b_cnt"] >= 314
    assert counts["gp_cnt"] >= 7280
    assert counts["v_cnt"] >= 49413
    assert counts["cen_cnt"] == 49250
    assert counts["geo_cnt"] == 48749


# ============================================================================
# 2. AUTHENTICATION, RBAC & SECURITY TESTS
# ============================================================================

def test_authentication_and_rbac_enforcement(client):
    # Invalid login rejected
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrongpassword"})
    assert bad.status_code == 401

    # Unauthenticated access to protected route rejected
    unauth = client.get("/api/auth/profile")
    assert unauth.status_code == 401

    # Farmer cannot access Admin console (403 Forbidden)
    farmer_hdr = get_auth_headers(client, "farmer", "Farmer@123")
    forbid = client.get("/api/admin/users", headers=farmer_hdr)
    assert forbid.status_code == 403

    # Self role-escalation strictly blocked (403 Forbidden)
    esc = client.put("/api/auth/profile", headers=farmer_hdr, json={"role_id": 1, "full_name": "Hacker"})
    assert esc.status_code == 403

    # Admin can access users, roles, system status, and audit logs
    admin_hdr = get_auth_headers(client, "admin", "Admin@123")
    u_resp = client.get("/api/admin/users", headers=admin_hdr)
    assert u_resp.status_code == 200
    assert u_resp.get_json()["count"] >= 4

    sys_resp = client.get("/api/admin/system-status", headers=admin_hdr)
    assert sys_resp.status_code == 200
    assert sys_resp.get_json()["data"]["database"]["connected"] is True

    logs_resp = client.get("/api/admin/audit-logs", headers=admin_hdr)
    assert logs_resp.status_code == 200
    assert logs_resp.get_json()["count"] >= 1


# ============================================================================
# 3. ADMINISTRATIVE HIERARCHY & REFERENTIAL INTEGRITY TESTS
# ============================================================================

def test_administrative_hierarchy_and_constraints(client):
    d_resp = client.get("/api/districts")
    assert d_resp.status_code == 200
    districts = d_resp.get_json()["data"]
    assert len(districts) >= 30

    first_did = districts[0]["district_id"]
    b_resp = client.get(f"/api/blocks/district/{first_did}")
    assert b_resp.status_code == 200
    blocks = b_resp.get_json()["data"]
    assert len(blocks) >= 1

    first_bid = blocks[0]["block_id"]
    gp_resp = client.get(f"/api/gps/block/{first_bid}")
    assert gp_resp.status_code == 200
    gps = gp_resp.get_json()["data"]
    assert len(gps) >= 1

    first_gid = gps[0]["gp_id"]
    v_resp = client.get(f"/api/villages/gp/{first_gid}")
    assert v_resp.status_code == 200
    villages = v_resp.get_json()["data"]
    assert len(villages) >= 1

    v_detail = client.get(f"/api/villages/{villages[0]['village_id']}")
    assert v_detail.status_code == 200
    assert v_detail.get_json()["data"]["village_id"] == villages[0]["village_id"]

    # Deleting a populated district must fail with 409 Conflict
    admin_hdr = get_auth_headers(client, "admin", "Admin@123")
    del_resp = client.delete(f"/api/districts/{first_did}", headers=admin_hdr)
    assert del_resp.status_code == 409


# ============================================================================
# 4. GIS BOUNDARY & EPSG:4326 SPATIAL TESTS
# ============================================================================

def test_gis_districts_and_village_boundary(client):
    d_geo = client.get("/api/gis/districts")
    assert d_geo.status_code == 200
    fc = d_geo.get_json()["data"]
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 30

    # Test real village boundary lookup by village_id (Angarbandha = 49424, LGD 404281)
    vb = client.get("/api/gis/villages/49424/boundary")
    assert vb.status_code == 200
    bdata = vb.get_json()["data"]
    assert bdata["crs"] == "EPSG:4326"
    assert bdata["geometry"]["type"] in ("Polygon", "MultiPolygon")

    # Verify non-existent LGD is NEVER fabricated (returns 404)
    fake = client.get("/api/gis/village/99999999")
    assert fake.status_code == 404


# ============================================================================
# 5. WEATHER & RISK ALERT ENGINE TESTS
# ============================================================================

def test_weather_and_risk_alerts(client):
    w_resp = client.get("/api/weather/49424")
    assert w_resp.status_code == 200
    w_json = w_resp.get_json()
    assert w_json["status"] in ("success", "unavailable")
    if w_json["status"] == "success":
        assert w_json["data_type"] in ("REAL_LIVE", "CACHED")
        assert "temperature" in w_json["current"]
        assert len(w_json["forecast"]) >= 3

    # Second call should hit MySQL weather cache cleanly
    w_cached = client.get("/api/weather/49424").get_json()
    if w_cached["status"] == "success":
        assert w_cached["cache_hit"] is True

    # Officer creates & resolves an alert
    officer_hdr = get_auth_headers(client, "officer", "Officer@123")
    c_alert = client.post(
        "/api/alerts",
        headers=officer_hdr,
        json={
            "village_id": 49424,
            "alert_category": "Water stress",
            "severity": "Medium",
            "title_en": "Test Canal Maintenance Advisory",
            "description_en": "Scheduled minor canal gate inspection; conserve plot bund moisture.",
        },
    )
    assert c_alert.status_code == 201
    aid = c_alert.get_json()["alert_id"]

    res_alert = client.post(f"/api/alerts/{aid}/resolve", headers=officer_hdr)
    assert res_alert.status_code == 200

    # Clean up temporary test advisory so production database contains only real advisories
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM risk_alerts WHERE alert_id = :aid OR title_en LIKE 'Test %'"), {"aid": aid})


# ============================================================================
# 6. AI MODELS: XGBOOST, RL & DUAL CNN DISEASE DETECTION TESTS
# ============================================================================

def test_xgboost_yield_and_rl_inference(client):
    # Valid XGBoost prediction
    y_ok = client.post(
        "/api/predict/yield",
        json={
            "district": "Khordha",
            "crop": "Rice",
            "season": "Kharif",
            "cultivated_area": 2.5,
        },
    )
    assert y_ok.status_code == 200
    y_data = y_ok.get_json()["data"]
    assert y_data["estimated_yield_t_ha"] > 0
    assert y_data["uncertainty_interval_80pct"]["p90_high_t_ha"] >= y_data["uncertainty_interval_80pct"]["p10_low_t_ha"]

    # Invalid negative area rejected
    y_bad = client.post("/api/predict/yield", json={"district": "Khordha", "crop": "Rice", "cultivated_area": -5})
    assert y_bad.status_code == 400

    # Valid RL recommendation
    rl_ok = client.post(
        "/api/recommendations/agriculture",
        json={
            "crop": "Rice",
            "growth_stage": 2,
            "soil_moisture": 38,
            "rainfall": 4,
            "temperature": 33.5,
            "soil_type": "Alluvial",
            "irrigation_available": True,
        },
    )
    assert rl_ok.status_code == 200
    rl_data = rl_ok.get_json()["data"]
    assert rl_data["validation_badge"] == "SIMULATION-BASED RL MODEL"
    assert rl_data["recommended_action_or"]

    # Out-of-range soil moisture rejected
    rl_bad = client.post("/api/recommendations/agriculture", json={"crop": "Rice", "soil_moisture": 180})
    assert rl_bad.status_code == 400


def test_plant_disease_dual_cnn_and_upload_security(client):
    # Reject non-image malicious file upload
    bad_file = client.post(
        "/api/predict/disease",
        data={"image": (io.BytesIO(b"not an image payload"), "exploit.exe")},
        content_type="multipart/form-data",
    )
    assert bad_file.status_code == 400

    # Test real leaf image inference (EfficientNet-B0 + MobileNetV3-Large + Grad-CAM)
    rice_test_dir = WORKSPACE_DIR / "DATASETS" / "07_TEST" / "Plant_Health" / "Rice"
    test_imgs = list(rice_test_dir.glob("*.jpg"))[:1]
    if test_imgs:
        raw_bytes = test_imgs[0].read_bytes()
    else:
        buf = io.BytesIO()
        Image.new("RGB", (224, 224), color=(55, 135, 65)).save(buf, format="JPEG")
        raw_bytes = buf.getvalue()

    good_resp = client.post(
        "/api/predict/disease",
        data={
            "image": (io.BytesIO(raw_bytes), "rice_leaf_test.jpg"),
            "crop": "Rice",
            "model": "both",
            "gradcam": "true",
        },
        content_type="multipart/form-data",
    )
    assert good_resp.status_code == 200
    d_json = good_resp.get_json()
    assert d_json["ai_generated_label"] == "AI-GENERATED PRELIMINARY SCREENING"
    comp = d_json["data"]["model_comparison"]
    assert "efficientnet_disease_v1" in comp
    assert "mobilenetv3_disease_v1" in comp
    assert comp["efficientnet_disease_v1"]["gradcam_overlay"].startswith("data:image/png;base64,")


# ============================================================================
# 7. SATHI ODIA-FIRST CONVERSATIONAL ASSISTANT TESTS
# ============================================================================

def test_sathi_chatbot_odia_and_english_tools(client):
    sid = "pytest-sathi-session"
    client.delete(f"/api/sathi/history?session_id={sid}")

    # Odia weather & irrigation question with village context
    r_or = client.post(
        "/api/sathi/chat",
        json={
            "session_id": sid,
            "message": "ଆଜି ମୋ ଗାଁରେ ପାଗ କେମିତି ଅଛି ଏବଂ କେବେ ପାଣି ଦେବି?",
            "language": "or",
            "context": {"village_id": 49424},
        },
    )
    assert r_or.status_code == 200
    d_or = r_or.get_json()["data"]
    assert d_or["language"] == "or"
    assert re.search(r"[\u0B00-\u0B7F]", d_or["reply"])
    assert "get_village_information" in d_or["tools_used"]

    # English yield & crop question
    r_en = client.post(
        "/api/sathi/chat",
        json={
            "session_id": sid,
            "message": "Which crop should I grow and what is the expected rice yield?",
            "language": "en",
            "context": {"village_id": 49424},
        },
    )
    assert r_en.status_code == 200
    assert r_en.get_json()["data"]["language"] == "en"

    # History & Feedback
    hist = client.get(f"/api/sathi/history?session_id={sid}").get_json()
    assert hist["count"] >= 4
    msg_id = r_or.get_json()["data"]["message_id"]
    fb = client.post("/api/sathi/feedback", json={"message_id": msg_id, "rating": 1})
    assert fb.status_code == 200


# ============================================================================
# 8. REPORTS, EXPORTS (CSV / EXCEL / PDF) & LOCALIZATION PARITY TESTS
# ============================================================================

def test_reports_and_multi_format_exports(client):
    ov = client.get("/api/dashboard/overview")
    assert ov.status_code == 200
    assert ov.get_json()["data"]["kpis"]["total_villages"] >= 49413

    rep = client.get("/api/reports/summary?crop=Rice")
    assert rep.status_code == 200

    csv_r = client.get("/api/reports/export?format=csv&report_type=administrative")
    assert csv_r.status_code == 200
    assert "District_EN" in csv_r.get_data(as_text=True)

    xlsx_r = client.get("/api/reports/export?format=xlsx&report_type=yield")
    assert xlsx_r.status_code == 200
    assert xlsx_r.data[:2] == b"PK"  # Valid ZIP/OOXML signature

    pdf_r = client.get("/api/reports/export?format=pdf&report_type=models")
    assert pdf_r.status_code == 200
    assert pdf_r.data[:4] == b"%PDF"  # Valid PDF binary header


def test_odia_and_english_i18n_translation_parity():
    en_file = PROJECT_DIR / "frontend" / "src" / "i18n" / "locales" / "en" / "translation.json"
    or_file = PROJECT_DIR / "frontend" / "src" / "i18n" / "locales" / "or" / "translation.json"
    en_json = json.loads(en_file.read_text(encoding="utf-8"))
    or_json = json.loads(or_file.read_text(encoding="utf-8"))

    def flatten(obj, prefix=""):
        out = {}
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                out.update(flatten(v, key))
            else:
                out[key] = str(v)
        return out

    en_flat = flatten(en_json)
    or_flat = flatten(or_json)
    assert set(en_flat.keys()) == set(or_flat.keys()), "Mismatch between EN and OR translation keys!"
    assert all(len(v.strip()) > 0 for v in or_flat.values())
