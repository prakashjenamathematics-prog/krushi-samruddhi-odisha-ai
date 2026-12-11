import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { CloudSun, Map as MapIcon, TrendingUp } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, LoadingState, LocationCascadeBar, StatusBadge } from "../components/UI";

export default function VillageExplorerPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();
  const { villages, selectedVillage, setSelectedVillage } = useApp();

  const [search, setSearch] = useState("");
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [liveWeather, setLiveWeather] = useState(null);
  const [loadingWeather, setLoadingWeather] = useState(false);
  const [error, setError] = useState("");

  const filteredVillages = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return villages;
    return villages.filter(
      (v) =>
        (v.village_name_en || "").toLowerCase().includes(q) ||
        (v.village_name_or || "").toLowerCase().includes(q) ||
        String(v.lgd_code || "").includes(q) ||
        String(v.census_code || "").includes(q)
    );
  }, [villages, search]);

  useEffect(() => {
    if (!selectedVillage?.village_id) {
      setDetail(null);
      setLiveWeather(null);
      return;
    }
    async function loadDetail() {
      try {
        setLoadingDetail(true);
        setError("");
        setLiveWeather(null);
        const resp = await api.get(`/villages/${selectedVillage.village_id}`);
        if (resp.data?.status === "success") {
          setDetail(resp.data.data);
        }
      } catch {
        setError("Unable to load village profile from MongoDB Atlas.");
      } finally {
        setLoadingDetail(false);
      }
    }
    loadDetail();
  }, [selectedVillage?.village_id]);

  const fetchLiveVillageWeather = async () => {
    if (!selectedVillage?.village_id) return;
    try {
      setLoadingWeather(true);
      const resp = await api.get(`/weather/${selectedVillage.village_id}`);
      setLiveWeather(resp.data);
    } catch {
      setError("Weather service unavailable.");
    } finally {
      setLoadingWeather(false);
    }
  };

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("explorer.title")}</h2>
          <p>{t("explorer.subtitle")}</p>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-card">
        <LocationCascadeBar showVillageSelect={false} />
      </div>

      <div className="ks-grid-sidebar">
        {/* Left: Village Detail Panel */}
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("explorer.detailTitle")}</h3>
            {detail && (
              <div style={{ display: "flex", gap: "8px" }}>
                <button type="button" className="ks-btn ks-btn-secondary ks-btn-sm" onClick={() => navigate("/gis-map")}>
                  <MapIcon size={14} />
                  <span>{t("explorer.openOnGis")}</span>
                </button>
                <button type="button" className="ks-btn ks-btn-primary ks-btn-sm" onClick={() => navigate("/yield-prediction")}>
                  <TrendingUp size={14} />
                  <span>{t("explorer.predictYieldHere")}</span>
                </button>
              </div>
            )}
          </div>

          {loadingDetail ? (
            <LoadingState />
          ) : !detail ? (
            <EmptyState message={isOr ? "ସୂଚନା ଦେଖିବାକୁ ଡାହାଣ ତାଲିକାରୁ ଏକ ଗ୍ରାମ ବାଛନ୍ତୁ।" : "Select District → Block → Gram Panchayat → Village to view complete profile."} />
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
              <div>
                <h4 style={{ fontSize: "19px", color: "#123f2d" }}>
                  {isOr && detail.village_name_or
                    ? `${detail.village_name_or} (${detail.village_name_en})`
                    : `${detail.village_name_en}${detail.village_name_or && detail.village_name_or !== detail.village_name_en ? ` — ${detail.village_name_or}` : ""}`}
                </h4>
                <p style={{ fontSize: "13px", color: "#64748b", marginTop: "2px" }}>
                  {isOr ? "ଓଡ଼ିଶା" : "Odisha"} →{" "}
                  {isOr && detail.district_name_or ? detail.district_name_or : detail.district_name_en} →{" "}
                  {isOr && detail.block_name_or ? detail.block_name_or : detail.block_name_en} →{" "}
                  {isOr && detail.gp_name_or ? detail.gp_name_or : detail.gp_name_en}
                </p>
              </div>

              <div>
                <h4 style={{ fontSize: "13px", marginBottom: "8px", color: "#475569" }}>{t("explorer.geoSection")}</h4>
                <div className="ks-kv-list">
                  <div className="ks-kv-item">
                    <span>{t("app.lgdCode")}</span>
                    <strong>{detail.lgd_code || "N/A"}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>{t("app.censusCode")}</span>
                    <strong>{detail.census_code || "Unmapped"}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>{isOr ? "ଅକ୍ଷାଂଶ (Latitude)" : "Latitude (WGS84)"}</span>
                    <strong>{detail.latitude ?? "N/A"}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>{isOr ? "ଦ୍ରାଘିମା (Longitude)" : "Longitude (WGS84)"}</span>
                    <strong>{detail.longitude ?? "N/A"}</strong>
                  </div>
                  {detail.area_sq_km != null && (
                    <div className="ks-kv-item">
                      <span>{isOr ? "କ୍ଷେତ୍ରଫଳ (ବର୍ଗ କି.ମି.)" : "Area (sq. km)"}</span>
                      <strong>{Number(detail.area_sq_km).toFixed(2)} km²</strong>
                    </div>
                  )}
                  {detail.population != null && (
                    <div className="ks-kv-item">
                      <span>{isOr ? "ଜନସଂଖ୍ୟା (୨୦୧୧)" : "Population (Census 2011)"}</span>
                      <strong>{Number(detail.population).toLocaleString()}</strong>
                    </div>
                  )}
                  {detail.gis_category && (
                    <div className="ks-kv-item">
                      <span>{isOr ? "ବର୍ଗ (Category)" : "Category"}</span>
                      <strong>{detail.gis_category}</strong>
                    </div>
                  )}
                </div>
              </div>

              {/* Weather Section */}
              <div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "8px" }}>
                  <h4 style={{ fontSize: "13px", color: "#475569" }}>{t("explorer.weatherSnapshot")}</h4>
                  <button
                    type="button"
                    className="ks-btn ks-btn-secondary ks-btn-sm"
                    onClick={fetchLiveVillageWeather}
                    disabled={loadingWeather}
                  >
                    <CloudSun size={14} />
                    <span>{loadingWeather ? "..." : t("explorer.fetchLiveWeather")}</span>
                  </button>
                </div>

                {liveWeather?.status === "success" ? (
                  <div className="ks-kv-list">
                    <div className="ks-kv-item">
                      <span>{t("weather.currentTemp")}</span>
                      <strong>{liveWeather.current.temperature} °C ({liveWeather.current.weather_condition})</strong>
                    </div>
                    <div className="ks-kv-item">
                      <span>{t("weather.humidity")} / {t("weather.rainfall")}</span>
                      <strong>{liveWeather.current.humidity}% • {liveWeather.current.rainfall} mm</strong>
                    </div>
                    <div className="ks-kv-item">
                      <span>{t("weather.sourceLabel")}</span>
                      <strong><StatusBadge status={liveWeather.data_type} /></strong>
                    </div>
                  </div>
                ) : detail.latest_weather ? (
                  <div className="ks-kv-list">
                    <div className="ks-kv-item">
                      <span>Cached Temperature</span>
                      <strong>{detail.latest_weather.temperature} °C</strong>
                    </div>
                    <div className="ks-kv-item">
                      <span>Humidity / Rain</span>
                      <strong>{detail.latest_weather.humidity}% • {detail.latest_weather.rainfall} mm</strong>
                    </div>
                  </div>
                ) : (
                  <p style={{ fontSize: "12.5px", color: "#64748b" }}>
                    Click "{t("explorer.fetchLiveWeather")}" to retrieve live Open-Meteo conditions for these village coordinates.
                  </p>
                )}
              </div>

              {/* District Historical Crop Records */}
              <div>
                <h4 style={{ fontSize: "13px", marginBottom: "8px", color: "#475569" }}>{t("explorer.districtCrops")}</h4>
                {detail.district_agricultural_records?.length ? (
                  <div className="ks-table-wrap">
                    <table className="ks-table">
                      <thead>
                        <tr>
                          <th>Crop</th>
                          <th>Year / Season</th>
                          <th>Area (ha)</th>
                          <th>Yield (t/ha)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {detail.district_agricultural_records.map((cr, idx) => (
                          <tr key={idx}>
                            <td><strong>{isOr && cr.crop_name_or ? cr.crop_name_or : cr.crop_name_en}</strong></td>
                            <td>{cr.crop_year} ({cr.crop_season})</td>
                            <td>{cr.cultivated_area_ha?.toLocaleString()}</td>
                            <td>{cr.yield_tonnes_per_ha}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <EmptyState />
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right: Village Directory List */}
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("explorer.directoryTitle")} ({filteredVillages.length})</h3>
          </div>
          <div className="ks-field" style={{ marginBottom: "12px" }}>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t("adminData.searchPlaceholder")}
            />
          </div>
          <div style={{ maxHeight: "480px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "6px" }}>
            {filteredVillages.length === 0 ? (
              <EmptyState />
            ) : (
              filteredVillages.map((v) => {
                const active = selectedVillage?.village_id === v.village_id;
                return (
                  <button
                    key={v.village_id}
                    type="button"
                    onClick={() => setSelectedVillage(v)}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      padding: "10px 12px",
                      borderRadius: "8px",
                      border: active ? "1.5px solid #123f2d" : "1px solid #e2e8f0",
                      background: active ? "#eef5f1" : "#ffffff",
                      textAlign: "left",
                    }}
                  >
                    <div>
                      <strong style={{ display: "block", fontSize: "13px", color: "#0f172a" }}>
                        {v.village_name_en}
                      </strong>
                      <span style={{ fontSize: "12px", color: "#64748b" }}>
                        {v.village_name_or || ""}
                      </span>
                    </div>
                    <span style={{ fontSize: "11px", fontWeight: 700, color: "#475569" }}>
                      LGD {v.lgd_code || "N/A"}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
