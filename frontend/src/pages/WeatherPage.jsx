import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import {
  Thermometer,
  Droplets,
  CloudRain,
  Wind,
  Gauge,
  Sun,
  RefreshCw,
  Compass,
  Navigation,
  Clock,
  Activity,
} from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, KpiCard, LoadingState, LocationCascadeBar, StatusBadge } from "../components/UI";

export default function WeatherPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { selectedVillage, selectedDistrictId, selectDistrict } = useApp();

  const [bundle, setBundle] = useState(null);
  const [gridData, setGridData] = useState(null);
  const [stationFilter, setStationFilter] = useState("");
  const [gpsCoords, setGpsCoords] = useState(null);
  const [autoSync, setAutoSync] = useState(true);
  const [liveClock, setLiveClock] = useState(() =>
    new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false })
  );
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState("");

  // Live 1-second IST clock
  useEffect(() => {
    const timer = setInterval(() => {
      setLiveClock(
        new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour12: false })
      );
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const fetchWeather = useCallback(
    async (force = true, silent = false) => {
      try {
        if (silent) {
          setSyncing(true);
        } else {
          setLoading(true);
        }
        setError("");

        let liveUrl = `/weather/live?refresh=${force ? "1" : "0"}`;
        if (gpsCoords) {
          liveUrl = `/weather/live?lat=${gpsCoords.lat}&lon=${gpsCoords.lon}&label=${encodeURIComponent(gpsCoords.label)}`;
        } else if (selectedVillage?.village_id) {
          liveUrl = `/weather/live?village_id=${selectedVillage.village_id}&refresh=${force ? "1" : "0"}`;
        } else if (selectedDistrictId) {
          liveUrl = `/weather/live?district_id=${selectedDistrictId}&refresh=${force ? "1" : "0"}`;
        }

        const [wResp, gResp] = await Promise.all([
          api.get(liveUrl),
          api.get(`/weather/live-odisha-grid?refresh=${force ? "1" : "0"}`).catch(() => ({ data: null })),
        ]);

        setBundle(wResp.data);
        if (gResp.data?.status === "success") {
          setGridData(gResp.data);
        }
      } catch {
        setError("Failed to fetch live environmental telemetry.");
      } finally {
        setLoading(false);
        setSyncing(false);
      }
    },
    [selectedVillage?.village_id, selectedDistrictId, gpsCoords]
  );

  // Clear GPS override when user picks a village or district
  useEffect(() => {
    if (selectedVillage?.village_id || selectedDistrictId) {
      setGpsCoords(null);
    }
  }, [selectedVillage?.village_id, selectedDistrictId]);

  useEffect(() => {
    fetchWeather(true, false);
  }, [fetchWeather]);

  // Live 60-second background auto-polling when enabled
  useEffect(() => {
    if (!autoSync) return undefined;
    const poll = setInterval(() => {
      fetchWeather(true, true);
    }, 60000);
    return () => clearInterval(poll);
  }, [autoSync, fetchWeather]);

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError("Browser geolocation is not supported on this device.");
      return;
    }
    setSyncing(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setGpsCoords({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          label: isOr ? "ମୋ ଲାଇଭ୍ GPS ସ୍ଥାନ" : "My Live GPS Location",
        });
        setSyncing(false);
      },
      () => {
        setSyncing(false);
        setError("Location permission denied. Select any Odisha District or Village below.");
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const cur = bundle?.current || {};
  const v = bundle?.village || {};
  const combinedSeries = [
    ...(bundle?.historical_recent || []),
    ...(bundle?.forecast || []),
  ];

  const stations = (gridData?.stations || []).filter((s) => {
    if (!stationFilter.trim()) return true;
    const q = stationFilter.trim().toLowerCase();
    return (
      (s.district_name_en || "").toLowerCase().includes(q) ||
      (s.district_name_or || "").toLowerCase().includes(q)
    );
  });

  return (
    <div>
      <div className="ks-page-header" style={{ flexWrap: "wrap", gap: "12px" }}>
        <div>
          <h2>{t("weather.title")}</h2>
          <p>{t("weather.subtitle")}</p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "6px",
              padding: "7px 12px",
              background: "#ffffff",
              border: "1px solid #e2e8f0",
              borderRadius: "8px",
              fontSize: "12.5px",
              fontWeight: 600,
              color: "#0f172a",
            }}
          >
            <Clock size={14} color="#123f2d" />
            <span>{t("weather.liveClock")}: {liveClock}</span>
          </div>

          <button
            type="button"
            className={`ks-btn ${autoSync ? "ks-btn-primary" : "ks-btn-secondary"}`}
            onClick={() => setAutoSync((prev) => !prev)}
          >
            <Activity size={15} />
            <span>{t("weather.autoLive")}: {autoSync ? "ON" : "OFF"}</span>
          </button>

          <button type="button" className="ks-btn ks-btn-secondary" onClick={handleUseGps}>
            <Navigation size={15} />
            <span>{t("weather.useGps")}</span>
          </button>

          <button
            type="button"
            className="ks-btn ks-btn-secondary"
            onClick={() => fetchWeather(true, true)}
            disabled={syncing}
          >
            <RefreshCw size={15} className={syncing ? "spin" : ""} />
            <span>{syncing ? "..." : t("weather.liveSync")}</span>
          </button>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-card">
        <LocationCascadeBar showVillageSelect />
      </div>

      {loading ? (
        <LoadingState />
      ) : !bundle || bundle.status !== "success" ? (
        <div className="ks-card">
          <EmptyState message={(isOr && bundle?.message_or) || bundle?.message || t("app.noData")} />
        </div>
      ) : (
        <>
          <div
            className="ks-info-banner"
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: "8px",
            }}
          >
            <span>
              📍 <strong>{isOr && v.village_name_or ? v.village_name_or : v.village_name_en}</strong>{" "}
              ({isOr && v.district_name_or ? v.district_name_or : v.district_name_en}) • Lat {v.latitude}, Lon {v.longitude}
            </span>
            <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
              <StatusBadge status={bundle.data_type} />
              <span style={{ fontSize: "12px" }}>
                {t("weather.sensorTime")}: <strong>{cur.observed_time || "Live"}</strong>
              </span>
              <span style={{ fontSize: "12px" }}>
                {t("weather.sourceLabel")}: {bundle.source}
              </span>
            </div>
          </div>

          {/* 8 Real-Time Environmental, Wind & Rain Sensor Cards */}
          <div className="ks-kpi-grid">
            <KpiCard
              label={t("weather.currentTemp")}
              value={`${cur.temperature ?? "—"} °C`}
              sub={`Min ${cur.temp_min ?? "—"}°C • Max ${cur.temp_max ?? "—"}°C`}
              icon={Thermometer}
              tone="amber"
            />
            <KpiCard
              label={t("weather.soilTemp")}
              value={`${cur.soil_temp_0cm_c ?? "—"} °C`}
              sub={`Topsoil Moisture: ${cur.soil_moisture_pct ?? "—"}%`}
              icon={Thermometer}
              tone="green"
            />
            <KpiCard
              label={t("weather.feelsLike")}
              value={`${cur.feels_like ?? "—"} °C`}
              sub={`${t("weather.dewPoint")}: ${cur.dew_point_c ?? "—"} °C`}
              icon={Sun}
              tone="amber"
            />
            <KpiCard
              label={t("weather.wind")}
              value={`${cur.wind_speed ?? "—"} km/h`}
              sub={`${cur.wind_speed_ms ?? "—"} m/s • ${isOr ? cur.weather_condition_or : cur.weather_condition}`}
              icon={Wind}
              tone="green"
            />
            <KpiCard
              label={t("weather.windGusts")}
              value={`${cur.wind_gusts ?? cur.wind_speed ?? "—"} km/h`}
              sub={`Dir: ${cur.wind_direction ?? 0}° (${cur.wind_cardinal || "—"})`}
              icon={Compass}
              tone="blue"
            />
            <KpiCard
              label={t("weather.rainfall")}
              value={`${cur.rain_live_mm ?? cur.rainfall ?? 0} mm`}
              sub={`Total Precip: ${cur.rainfall ?? 0} mm • Showers: ${cur.showers_live_mm ?? 0} mm`}
              icon={CloudRain}
              tone="blue"
            />
            <KpiCard
              label={t("weather.humidity")}
              value={`${cur.humidity ?? "—"} %`}
              sub={`Cloud: ${cur.cloud_cover ?? 0}% • VPD: ${cur.vpd_kpa ?? "—"} kPa`}
              icon={Droplets}
              tone="blue"
            />
            <KpiCard
              label={t("weather.pressure")}
              value={`${cur.pressure_hpa ?? "—"} hPa`}
              sub={`☀️ ${cur.sunrise || "—"} / 🌙 ${cur.sunset || "—"}`}
              icon={Gauge}
              tone="amber"
            />
          </div>

          <div className="ks-grid-sidebar">
            <div className="ks-card">
              <div className="ks-card-header">
                <h3>{t("weather.historyChartTitle")}</h3>
              </div>
              <div style={{ height: 300 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={combinedSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" fontSize={11} />
                    <YAxis yAxisId="temp" fontSize={11} />
                    <YAxis yAxisId="rain" orientation="right" fontSize={11} />
                    <Tooltip />
                    <Legend />
                    <Bar yAxisId="rain" dataKey="rainfall_mm" name="Rainfall (mm)" fill="#2563eb" radius={[4, 4, 0, 0]} />
                    <Line yAxisId="temp" type="monotone" dataKey="temp_max" name="Max Temp (°C)" stroke="#b91c1c" strokeWidth={2} />
                    <Line yAxisId="temp" type="monotone" dataKey="temp_min" name="Min Temp (°C)" stroke="#15803d" strokeWidth={2} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="ks-card">
              <div className="ks-card-header">
                <h3>{t("weather.insightsTitle")}</h3>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                {(bundle.agricultural_insights || []).map((ins, i) => (
                  <div
                    key={i}
                    style={{
                      padding: "12px",
                      borderRadius: "8px",
                      border: "1px solid #e2e8f0",
                      background: "#f8fafc",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
                      <strong style={{ fontSize: "13.5px" }}>{isOr ? ins.title_or : ins.title_en}</strong>
                      <StatusBadge status={ins.severity} />
                    </div>
                    <p style={{ fontSize: "12.5px", color: "#334155" }}>
                      {isOr ? ins.advisory_or : ins.advisory_en}
                    </p>
                    <span style={{ display: "block", marginTop: "4px", fontSize: "11px", color: "#64748b" }}>
                      Threshold: {ins.threshold_basis}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Live All-30 Odisha Districts Environmental Station Feed */}
          {gridData?.stations && (
            <div className="ks-card">
              <div className="ks-card-header" style={{ flexWrap: "wrap", gap: "10px" }}>
                <div>
                  <h3>{t("weather.allDistrictsLive")}</h3>
                  {gridData.state_summary && (
                    <span style={{ fontSize: "12px", color: "#64748b" }}>
                      Odisha Mean Air Temp: <strong>{gridData.state_summary.mean_air_temp_c} °C</strong> • Mean Soil Temp:{" "}
                      <strong>{gridData.state_summary.mean_soil_temp_c} °C</strong> • Max Wind:{" "}
                      <strong>{gridData.state_summary.max_wind_kmh} km/h</strong> • Raining Districts:{" "}
                      <strong>{gridData.state_summary.raining_districts_count}/30</strong>
                    </span>
                  )}
                </div>
                <input
                  type="text"
                  className="ks-input"
                  style={{ maxWidth: "240px" }}
                  placeholder={t("app.search") + "..."}
                  value={stationFilter}
                  onChange={(e) => setStationFilter(e.target.value)}
                />
              </div>

              <div className="ks-table-wrap">
                <table className="ks-table">
                  <thead>
                    <tr>
                      <th>{t("app.district")}</th>
                      <th>{t("weather.currentTemp")}</th>
                      <th>{t("weather.soilTemp")}</th>
                      <th>{t("weather.feelsLike")}</th>
                      <th>{t("weather.wind")}</th>
                      <th>{t("weather.windGusts")}</th>
                      <th>{t("weather.rainfall")}</th>
                      <th>{t("weather.humidity")}</th>
                      <th>Condition</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stations.map((s) => (
                      <tr
                        key={s.district_id}
                        style={{ cursor: "pointer" }}
                        onClick={() => selectDistrict(s.district_id)}
                        title="Click to inspect this district"
                      >
                        <td>
                          <strong>{isOr && s.district_name_or ? s.district_name_or : s.district_name_en}</strong>
                        </td>
                        <td><strong>{s.air_temp_c ?? "—"} °C</strong></td>
                        <td>{s.soil_temp_0cm_c ?? "—"} °C</td>
                        <td>{s.feels_like_c ?? "—"} °C</td>
                        <td>{s.wind_speed_kmh ?? "—"} km/h</td>
                        <td>
                          {s.wind_gusts_kmh ?? "—"} km/h ({s.wind_cardinal})
                        </td>
                        <td>{s.rain_mm ?? 0} mm</td>
                        <td>{s.humidity_pct ?? "—"} %</td>
                        <td>{isOr ? s.condition_or : s.condition_en}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="ks-card">
            <div className="ks-card-header">
              <h3>{t("weather.tableTitle")}</h3>
            </div>
            <div className="ks-table-wrap">
              <table className="ks-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Type</th>
                    <th>Condition</th>
                    <th>Min / Max (°C)</th>
                    <th>Rainfall (mm)</th>
                    <th>Rain Prob (%)</th>
                    <th>Max Wind / Gust (km/h)</th>
                    <th>{t("weather.sunTimes")}</th>
                  </tr>
                </thead>
                <tbody>
                  {combinedSeries.map((d) => (
                    <tr key={d.date}>
                      <td><strong>{d.date}</strong></td>
                      <td><StatusBadge status={d.data_type} /></td>
                      <td>{isOr ? d.condition_or : d.condition_en}</td>
                      <td>{d.temp_min}° / {d.temp_max}°</td>
                      <td>{d.rainfall_mm}</td>
                      <td>{d.rain_prob_pct != null ? `${d.rain_prob_pct}%` : "—"}</td>
                      <td>
                        {d.wind_speed_max} {d.wind_gusts_max != null ? `/ ${d.wind_gusts_max}` : ""}
                      </td>
                      <td>{d.sunrise || "—"} / {d.sunset || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
