import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { MapContainer, TileLayer, GeoJSON } from "react-leaflet";
import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
  BarChart,
} from "recharts";
import {
  MapPin,
  Layers,
  Home,
  CloudSun,
  AlertTriangle,
  Database,
  RefreshCw,
} from "lucide-react";
import "leaflet/dist/leaflet.css";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, KpiCard, LoadingState, StatusBadge } from "../components/UI";

export default function DashboardPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();
  const { user, selectDistrict } = useApp();
  const canViewInquiries = user && ["Administrator", "Agricultural Officer"].includes(user.role_name);

  const [overview, setOverview] = useState(null);
  const [districtsGeo, setDistrictsGeo] = useState(null);
  const [liveEnv, setLiveEnv] = useState(null);
  const [recentInquiries, setRecentInquiries] = useState([]);
  const [openInqCount, setOpenInqCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async () => {
    try {
      setLoading(true);
      setError("");
      const [ovResp, gisResp, envResp, inqResp] = await Promise.all([
        api.get("/dashboard/overview"),
        api.get("/gis/districts").catch(() => ({ data: null })),
        api.get("/weather/live?refresh=1").catch(() => ({ data: null })),
        canViewInquiries
          ? api.get("/admin/inquiries?limit=6").catch(() => ({ data: null }))
          : Promise.resolve({ data: null }),
      ]);
      if (ovResp.data?.status === "success") {
        setOverview(ovResp.data.data);
      }
      if (gisResp.data?.status === "success") {
        setDistrictsGeo(gisResp.data.data);
      }
      if (envResp.data?.status === "success") {
        setLiveEnv(envResp.data);
      }
      if (inqResp.data?.status === "success") {
        setRecentInquiries(inqResp.data.data || []);
        setOpenInqCount(inqResp.data.summary?.open_count || 0);
      }
    } catch {
      setError("Unable to load dashboard statistics from MongoDB Atlas.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  if (loading) return <LoadingState />;

  const kpis = overview?.kpis || {};
  const rainTrends = overview?.rainfall_trends || [];
  const topCrops = overview?.top_crops || [];
  const recentAlerts = overview?.recent_alerts || [];

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("dashboard.title")}</h2>
          <p>{t("dashboard.subtitle")}</p>
        </div>
        <button type="button" className="ks-btn ks-btn-secondary" onClick={loadDashboard}>
          <RefreshCw size={16} />
          <span>{t("app.refresh")}</span>
        </button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {/* Live Environmental Wind, Rain & Temperature Strip */}
      {liveEnv?.current && (
        <div
          className="ks-card"
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "14px",
            padding: "14px 18px",
            marginBottom: "16px",
            background: "#f8fafc",
            border: "1px solid #cbd5e1",
          }}
        >
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <StatusBadge status="REAL_LIVE" />
              <strong style={{ fontSize: "14px", color: "#0f172a" }}>
                {isOr && liveEnv.village?.village_name_or
                  ? liveEnv.village.village_name_or
                  : liveEnv.village?.village_name_en}{" "}
                ({liveEnv.village?.district_name_en})
              </strong>
            </div>
            <span style={{ fontSize: "12px", color: "#64748b" }}>
              {t("weather.sensorTime")}: {liveEnv.current.observed_time} • {liveEnv.current.server_ist_time}
            </span>
          </div>

          <div style={{ display: "flex", gap: "18px", flexWrap: "wrap", alignItems: "center", fontSize: "13px" }}>
            <span>🌡 <strong>{liveEnv.current.temperature} °C</strong> (Air)</span>
            <span>🌱 <strong>{liveEnv.current.soil_temp_0cm_c ?? "—"} °C</strong> (Soil 0cm)</span>
            <span>☀️ <strong>{liveEnv.current.feels_like} °C</strong> (Feels)</span>
            <span>💨 <strong>{liveEnv.current.wind_speed} km/h</strong> ({liveEnv.current.wind_cardinal}, Gust {liveEnv.current.wind_gusts ?? "—"} km/h)</span>
            <span>🌧 <strong>{liveEnv.current.rain_live_mm ?? liveEnv.current.rainfall ?? 0} mm</strong> ({liveEnv.current.humidity}% RH)</span>
            <button
              type="button"
              className="ks-btn ks-btn-primary ks-btn-sm"
              onClick={() => navigate("/weather")}
            >
              {t("nav.weather")}
            </button>
          </div>
        </div>
      )}

      {/* Live Database KPI Cards */}
      <div className="ks-kpi-grid">
        <KpiCard
          label={t("dashboard.totalDistricts")}
          value={(kpis.total_districts ?? 0).toLocaleString()}
          sub="Odisha State"
          icon={MapPin}
          tone="green"
        />
        <KpiCard
          label={t("dashboard.totalBlocks")}
          value={(kpis.total_blocks ?? 0).toLocaleString()}
          icon={Layers}
          tone="blue"
        />
        <KpiCard
          label={t("dashboard.totalGPs")}
          value={(kpis.total_gps ?? 0).toLocaleString()}
          icon={Database}
          tone="amber"
        />
        <KpiCard
          label={t("dashboard.totalVillages")}
          value={(kpis.total_villages ?? 0).toLocaleString()}
          sub={`${(kpis.georeferenced_villages ?? 0).toLocaleString()} GIS Mapped`}
          icon={Home}
          tone="green"
        />
        <KpiCard
          label={t("dashboard.weatherRecords")}
          value={(kpis.weather_records ?? 0).toLocaleString()}
          sub={`${(kpis.historical_crop_records ?? 0).toLocaleString()} Agro Records`}
          icon={CloudSun}
          tone="blue"
        />
        <KpiCard
          label={t("dashboard.activeAlerts")}
          value={(kpis.active_risk_alerts ?? 0).toLocaleString()}
          icon={AlertTriangle}
          tone="red"
        />
      </div>

      {/* Odisha District Coverage Map (Full Width — Technical AI Model Status removed) */}
      <div className="ks-card">
        <div className="ks-card-header">
          <div>
            <h3>{t("dashboard.mapPreviewTitle")}</h3>
            <span style={{ fontSize: "12px", color: "#64748b" }}>{t("dashboard.mapPreviewSub")}</span>
          </div>
          <button type="button" className="ks-btn ks-btn-secondary ks-btn-sm" onClick={() => navigate("/gis-map")}>
            {t("nav.gisMap")}
          </button>
        </div>
        <div className="ks-map-box compact">
          <MapContainer center={[20.35, 84.45]} zoom={6.5} className="ks-leaflet">
            <TileLayer
              attribution="&copy; OpenStreetMap"
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {districtsGeo && (
              <GeoJSON
                data={districtsGeo}
                style={() => ({
                  color: "#123f2d",
                  weight: 1.5,
                  fillColor: "#2d6a4f",
                  fillOpacity: 0.22,
                })}
                onEachFeature={(feature, layer) => {
                  const p = feature.properties || {};
                  layer.bindTooltip(
                    `<strong>${isOr ? p.district_name_or || p.district_name_en : p.district_name_en}</strong><br/>Villages: ${(p.village_count || 0).toLocaleString()} | Area: ${p.area_sq_km} km²`
                  );
                  layer.on("click", () => {
                    if (p.district_id) {
                      selectDistrict(p.district_id);
                      navigate("/village-explorer");
                    }
                  });
                }}
              />
            )}
          </MapContainer>
        </div>
      </div>

      {/* Rainfall Trends & Top Crops Charts */}
      <div className="ks-grid-2">
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("dashboard.rainfallChartTitle")}</h3>
          </div>
          {rainTrends.length === 0 ? (
            <EmptyState />
          ) : (
            <div style={{ height: 270 }}>
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={rainTrends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="year" fontSize={12} />
                  <YAxis yAxisId="left" fontSize={12} />
                  <YAxis yAxisId="right" orientation="right" fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Bar yAxisId="left" dataKey="kharif_rainfall_mm" name="Kharif Rain (mm)" fill="#123f2d" radius={[4, 4, 0, 0]} />
                  <Bar yAxisId="left" dataKey="rabi_rainfall_mm" name="Rabi Rain (mm)" fill="#c8922a" radius={[4, 4, 0, 0]} />
                  <Line yAxisId="right" type="monotone" dataKey="mean_temp_c" name="Mean Temp (°C)" stroke="#b91c1c" strokeWidth={2} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("dashboard.topCropsTitle")}</h3>
          </div>
          {topCrops.length === 0 ? (
            <EmptyState />
          ) : (
            <div style={{ height: 270 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={topCrops}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey={isOr ? "crop_name_or" : "crop_name_en"} fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Bar dataKey="avg_yield_t_ha" name="Avg Yield (t/ha)" fill="#1b573f" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Active Agricultural Risk Alerts (Recent System Activity removed) */}
      <div className="ks-card">
        <div className="ks-card-header">
          <h3>{t("dashboard.recentAlertsTitle")}</h3>
          <button type="button" className="ks-btn ks-btn-secondary ks-btn-sm" onClick={() => navigate("/risk-alerts")}>
            {t("nav.riskAlerts")}
          </button>
        </div>
        {recentAlerts.length === 0 ? (
          <EmptyState />
        ) : (
          <div className="ks-table-wrap">
            <table className="ks-table">
              <thead>
                <tr>
                  <th>{t("app.district")} / {t("app.village")}</th>
                  <th>{t("alerts.category")}</th>
                  <th>{t("alerts.severity")}</th>
                </tr>
              </thead>
              <tbody>
                {recentAlerts.map((a) => (
                  <tr key={a.alert_id}>
                    <td>{a.village_name_en} ({a.district_name_en})</td>
                    <td>{isOr && a.title_or ? a.title_or : a.title_en}</td>
                    <td><StatusBadge status={a.severity} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Live Farmer Support Inquiries Feed (Admin & Agricultural Officer) */}
      {canViewInquiries && (
        <div className="ks-card">
          <div className="ks-card-header">
            <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
              <h3>{isOr ? "ସାମ୍ପ୍ରତିକ କୃଷକ ସହାୟତା ଅନୁରୋଧ" : "Recent Farmer Support Inquiries"}</h3>
              <span className={`ks-badge ${openInqCount > 0 ? "badge-danger" : "badge-success"}`}>
                {openInqCount} {isOr ? "ନୂଆ" : "Open"}
              </span>
            </div>
            {user?.role_name === "Administrator" && (
              <button
                type="button"
                className="ks-btn ks-btn-primary ks-btn-sm"
                onClick={() => navigate("/administration?tab=inquiries")}
              >
                {isOr ? "ସମସ୍ତ ଅନୁରୋଧ ପରିଚାଳନା" : "Manage in Admin Console"}
              </button>
            )}
          </div>
          {recentInquiries.length === 0 ? (
            <EmptyState
              message={
                isOr
                  ? "ବର୍ତ୍ତମାନ କୌଣସି କୃଷକ ଅନୁରୋଧ ପହଞ୍ଚିନାହିଁ।"
                  : "No farmer inquiries submitted yet."
              }
            />
          ) : (
            <div className="ks-table-wrap">
              <table className="ks-table">
                <thead>
                  <tr>
                    <th>{isOr ? "ରେଫରେନ୍ସ" : "Reference"}</th>
                    <th>{isOr ? "କୃଷକ" : "Farmer"}</th>
                    <th>{t("app.district")}</th>
                    <th>{isOr ? "ବାର୍ତ୍ତା" : "Message"}</th>
                    <th>{t("app.status")}</th>
                  </tr>
                </thead>
                <tbody>
                  {recentInquiries.map((inq) => (
                    <tr key={inq.inquiry_id}>
                      <td><strong>{inq.reference_code}</strong></td>
                      <td>
                        <strong>{inq.full_name}</strong>
                        {inq.contact_info && (
                          <div style={{ fontSize: "11.5px", color: "#64776d" }}>{inq.contact_info}</div>
                        )}
                      </td>
                      <td>
                        {isOr && inq.district_name_or
                          ? inq.district_name_or
                          : inq.district_name_en || "Odisha"}
                      </td>
                      <td style={{ maxWidth: "340px" }}>{inq.message}</td>
                      <td><StatusBadge status={inq.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
