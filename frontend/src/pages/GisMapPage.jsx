import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  MapContainer,
  TileLayer,
  LayersControl,
  GeoJSON,
  Marker,
  Popup,
  useMap,
  useMapEvents,
} from "react-leaflet";
import { Navigation, Sprout } from "lucide-react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { ErrorBanner, LocationCascadeBar } from "../components/UI";

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

function GisViewportController({ boundary, village }) {
  const map = useMap();
  useEffect(() => {
    if (boundary?.geometry) {
      try {
        const layer = L.geoJSON(boundary.geometry);
        const b = layer.getBounds();
        if (b.isValid()) {
          map.fitBounds(b, { padding: [36, 36], maxZoom: 15 });
          return;
        }
      } catch {
        // fallback below
      }
    }
    if (village?.latitude && village?.longitude) {
      map.flyTo([Number(village.latitude), Number(village.longitude)], 13, { duration: 0.8 });
    }
  }, [boundary, village, map]);
  return null;
}

function MapClickSnapping({ onMapClick }) {
  useMapEvents({
    click(e) {
      onMapClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export default function GisMapPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { selectedVillage, selectVillageFromMap } = useApp();

  const [districtsGeo, setDistrictsGeo] = useState(null);
  const [villageBoundary, setVillageBoundary] = useState(null);
  const [snapshotWeather, setSnapshotWeather] = useState(null);
  const [snapshotAlerts, setSnapshotAlerts] = useState([]);
  const [gisMeta, setGisMeta] = useState(null);
  const [showDistricts, setShowDistricts] = useState(true);
  const [showVillagePoly, setShowVillagePoly] = useState(true);
  const [quickSearch, setQuickSearch] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [loadingBoundary, setLoadingBoundary] = useState(false);
  const [snapping, setSnapping] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.get("/gis/districts"), api.get("/gis/metadata")])
      .then(([dRes, mRes]) => {
        if (dRes.data?.status === "success") setDistrictsGeo(dRes.data.data);
        if (mRes.data?.status === "success") setGisMeta(mRes.data.data);
      })
      .catch(() => setError("Unable to load Survey of India GIS layers."));
  }, []);

  useEffect(() => {
    if (!selectedVillage?.village_id) {
      setVillageBoundary(null);
      setSnapshotWeather(null);
      setSnapshotAlerts([]);
      return;
    }
    let active = true;
    async function fetchSnapshot() {
      try {
        setLoadingBoundary(true);
        setError("");
        const resp = await api.get(`/gis/quick-snapshot/${selectedVillage.village_id}`);
        if (!active) return;
        if (resp.data?.status === "success") {
          const d = resp.data.data;
          setVillageBoundary(d.boundary || null);
          setSnapshotWeather(d.weather || null);
          setSnapshotAlerts(d.active_alerts || []);
        }
      } catch (err) {
        if (!active) return;
        setVillageBoundary(null);
        setSnapshotWeather(null);
        setError(err.response?.data?.message || "Verified GIS polygon unavailable for this village.");
      } finally {
        if (active) setLoadingBoundary(false);
      }
    }
    fetchSnapshot();
    return () => {
      active = false;
    };
  }, [selectedVillage?.village_id]);

  const snapToCoordinates = async (lat, lon) => {
    try {
      setSnapping(true);
      setError("");
      const resp = await api.get(`/gis/nearest-village?lat=${lat.toFixed(6)}&lon=${lon.toFixed(6)}&boundary=1`);
      if (resp.data?.status === "success") {
        const { village, boundary } = resp.data.data;
        if (boundary) setVillageBoundary(boundary);
        await selectVillageFromMap(village);
      }
    } catch (err) {
      setError(err.response?.data?.message || "Clicked location is outside mapped Odisha villages.");
    } finally {
      setSnapping(false);
    }
  };

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setError("Geolocation is not supported in this browser.");
      return;
    }
    setSnapping(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => snapToCoordinates(pos.coords.latitude, pos.coords.longitude),
      () => {
        setSnapping(false);
        setError("Location permission denied. Click directly on any village on the Odisha map.");
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const askSathiAboutPin = () => {
    if (!selectedVillage) return;
    const vName = isOr && selectedVillage.village_name_or ? selectedVillage.village_name_or : selectedVillage.village_name_en;
    const autoQuery = isOr
      ? `${vName} ଗ୍ରାମ ପାଇଁ ସମ୍ପୂର୍ଣ୍ଣ କୃଷି ବିବରଣୀ, ଆଜିର ପାଣିପାଗ, ମାଟି ଓ ଫସଲ ପରାମର୍ଶ ଦିଅନ୍ତୁ`
      : `Give complete agricultural profile, live weather, soil and crop advice for ${vName}`;
    window.dispatchEvent(
      new CustomEvent("open-sathi", {
        detail: { autoQuery, village: selectedVillage },
      })
    );
  };

  const handleVillageSearch = async (e) => {
    e.preventDefault();
    if (quickSearch.trim().length < 2) return;
    try {
      const resp = await api.get(`/villages?q=${encodeURIComponent(quickSearch.trim())}&per_page=10`);
      setSearchResults(resp.data?.data || []);
    } catch {
      setSearchResults([]);
    }
  };

  return (
    <div>
      <div className="ks-page-header" style={{ flexWrap: "wrap", gap: "10px" }}>
        <div>
          <h2>{t("gis.title")}</h2>
          <p>
            {isOr
              ? "ଓଡ଼ିଶା ମାନଚିତ୍ରର ଯେକୌଣସି ସ୍ଥାନରେ କ୍ଲିକ୍ କରନ୍ତୁ — ତୁରନ୍ତ ଗ୍ରାମ, ପାଣିପାଗ ଓ ସାଥୀ ପରାମର୍ଶ ପାଆନ୍ତୁ।"
              : "Click anywhere on the Odisha map to instantly snap to the nearest village, live weather & SATHI guidance."}
          </p>
        </div>
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button type="button" className="ks-btn ks-btn-secondary" onClick={handleUseGps} disabled={snapping}>
            <Navigation size={15} />
            <span>{snapping ? "..." : isOr ? "ମୋ GPS ସ୍ଥାନ" : "Locate My Village"}</span>
          </button>
          {selectedVillage && (
            <button type="button" className="ks-btn ks-btn-primary" onClick={askSathiAboutPin}>
              <Sprout size={15} />
              <span>{isOr ? "ଏହି ସ୍ଥାନ ବିଷୟରେ ସାଥୀଙ୍କୁ ପଚାରନ୍ତୁ" : "Ask SATHI About This Village"}</span>
            </button>
          )}
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-card">
        <LocationCascadeBar showVillageSelect />
      </div>

      <div className="ks-grid-sidebar">
        <div className="ks-card" style={{ padding: "14px" }}>
          <div className="ks-map-box">
            <MapContainer center={[20.2961, 85.8245]} zoom={7} preferCanvas className="ks-leaflet">
              <LayersControl position="topright">
                <LayersControl.BaseLayer checked name="OpenStreetMap">
                  <TileLayer
                    attribution="&copy; OpenStreetMap contributors"
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  />
                </LayersControl.BaseLayer>
                <LayersControl.BaseLayer name="Satellite Imagery (Esri)">
                  <TileLayer
                    attribution="Tiles &copy; Esri"
                    url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
                  />
                </LayersControl.BaseLayer>
              </LayersControl>

              <MapClickSnapping onMapClick={snapToCoordinates} />

              {showDistricts && districtsGeo && (
                <GeoJSON
                  data={districtsGeo}
                  style={() => ({
                    color: "#123f2d",
                    weight: 1.5,
                    fillColor: "#52b788",
                    fillOpacity: 0.1,
                  })}
                  onEachFeature={(feature, layer) => {
                    const p = feature.properties || {};
                    layer.bindTooltip(
                      `<strong>${isOr ? p.district_name_or || p.district_name_en : p.district_name_en}</strong> • ${p.village_count} villages`
                    );
                  }}
                />
              )}

              {showVillagePoly && villageBoundary?.geometry && (
                <GeoJSON
                  key={villageBoundary.lgd_code}
                  data={villageBoundary.geometry}
                  style={{
                    color: "#b91c1c",
                    weight: 3.5,
                    fillColor: "#ef4444",
                    fillOpacity: 0.18,
                    dashArray: "6 4",
                  }}
                />
              )}

              {selectedVillage?.latitude && selectedVillage?.longitude && (
                <Marker position={[Number(selectedVillage.latitude), Number(selectedVillage.longitude)]}>
                  <Popup>
                    <div style={{ minWidth: "180px" }}>
                      <strong>{selectedVillage.village_name_en}</strong>
                      {selectedVillage.village_name_or && <div>{selectedVillage.village_name_or}</div>}
                      <div style={{ fontSize: "11.5px", color: "#475569", marginTop: "3px" }}>
                        LGD: {selectedVillage.lgd_code || "N/A"}
                        {snapshotWeather && (
                          <div style={{ marginTop: "4px", color: "#0f172a" }}>
                            🌡 {snapshotWeather.temperature}°C • 💧 {snapshotWeather.humidity}% • 💨 {snapshotWeather.wind_speed} km/h
                          </div>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={askSathiAboutPin}
                        style={{
                          marginTop: "8px",
                          width: "100%",
                          padding: "5px 8px",
                          borderRadius: "6px",
                          border: "none",
                          background: "#123f2d",
                          color: "#ffffff",
                          fontSize: "12px",
                          fontWeight: 600,
                          cursor: "pointer",
                        }}
                      >
                        {isOr ? "ସାଥୀଙ୍କୁ ପଚାରନ୍ତୁ" : "Ask SATHI"}
                      </button>
                    </div>
                  </Popup>
                </Marker>
              )}

              <GisViewportController boundary={villageBoundary} village={selectedVillage} />
            </MapContainer>
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div className="ks-card" style={{ marginBottom: 0 }}>
            <div className="ks-card-header">
              <h3>{t("gis.layersTitle")}</h3>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "8px", marginBottom: "14px", fontSize: "13px" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "8px", cursor: "pointer" }}>
                <input type="checkbox" checked={showDistricts} onChange={(e) => setShowDistricts(e.target.checked)} />
                <span>{t("gis.showDistricts")}</span>
              </label>
              <label style={{ display: "flex", alignItems: "center", gap: "8px", cursor: "pointer" }}>
                <input type="checkbox" checked={showVillagePoly} onChange={(e) => setShowVillagePoly(e.target.checked)} />
                <span>{t("gis.showVillagePoly")}</span>
              </label>
            </div>

            <form onSubmit={handleVillageSearch} style={{ display: "flex", gap: "6px" }}>
              <input
                type="text"
                style={{ flex: 1, minHeight: "38px", padding: "0 10px", border: "1px solid #cbd5e1", borderRadius: "8px" }}
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Quick search village / LGD..."
              />
              <button type="submit" className="ks-btn ks-btn-primary ks-btn-sm">{t("app.search")}</button>
            </form>

            {searchResults.length > 0 && (
              <div style={{ marginTop: "10px", maxHeight: "150px", overflowY: "auto", display: "flex", flexDirection: "column", gap: "4px" }}>
                {searchResults.map((v) => (
                  <button
                    key={v.village_id}
                    type="button"
                    className="ks-demo-btn"
                    onClick={() => {
                      selectVillageFromMap(v);
                      setSearchResults([]);
                    }}
                  >
                    <strong>{isOr && v.village_name_or ? v.village_name_or : v.village_name_en}</strong> — GP: {isOr && v.gp_name_or ? v.gp_name_or : v.gp_name_en}, {v.block_name_en} ({v.district_name_en}) • LGD {v.lgd_code}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="ks-card" style={{ marginBottom: 0 }}>
            <div className="ks-card-header">
              <h3>{t("gis.selectedDetails")}</h3>
            </div>
            {loadingBoundary || snapping ? (
              <p style={{ fontSize: "13px" }}>{t("app.loading")}</p>
            ) : selectedVillage ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                <div className="ks-kv-list">
                  <div className="ks-kv-item">
                    <span>{t("app.village")}</span>
                    <strong>{isOr && selectedVillage.village_name_or ? selectedVillage.village_name_or : selectedVillage.village_name_en}</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>{t("app.lgdCode")}</span>
                    <strong>{selectedVillage.lgd_code || villageBoundary?.lgd_code || "N/A"}</strong>
                  </div>
                  {snapshotWeather && (
                    <>
                      <div className="ks-kv-item">
                        <span>{t("weather.currentTemp")}</span>
                        <strong>{snapshotWeather.temperature} °C ({snapshotWeather.humidity}% RH)</strong>
                      </div>
                      <div className="ks-kv-item">
                        <span>{t("weather.soilTemp")}</span>
                        <strong>{snapshotWeather.soil_temp_0cm_c ?? "—"} °C • {snapshotWeather.soil_moisture_pct ?? "—"}%</strong>
                      </div>
                    </>
                  )}
                </div>

                {snapshotAlerts.length > 0 && (
                  <div style={{ padding: "8px 10px", borderRadius: "8px", background: "#fef2f2", border: "1px solid #fecaca", fontSize: "12px", color: "#991b1b" }}>
                    <strong>⚠️ {isOr ? snapshotAlerts[0].title_or || snapshotAlerts[0].title_en : snapshotAlerts[0].title_en}</strong>
                  </div>
                )}

                <button type="button" className="ks-btn ks-btn-primary" onClick={askSathiAboutPin}>
                  <Sprout size={15} />
                  <span>{isOr ? "ସାଥୀରୁ ସମ୍ପୂର୍ଣ୍ଣ ତଥ୍ୟ ଆଣନ୍ତୁ" : "Get Instant SATHI Guidance"}</span>
                </button>
              </div>
            ) : (
              <div style={{ fontSize: "12.5px", color: "#64748b" }}>
                <p><strong>{t("gis.legendTitle")}:</strong></p>
                <p style={{ marginTop: "6px" }}>🟩 {t("gis.districtBorder")}</p>
                <p style={{ marginTop: "4px" }}>🟥 {t("gis.villageBorder")}</p>
                {gisMeta?.shapefile_audit && (
                  <p style={{ marginTop: "8px" }}>
                    Survey of India Features: {gisMeta.shapefile_audit.total_shapefile_features?.toLocaleString()} | Indexed LGDs: {gisMeta.shapefile_audit.indexed_unique_lgd_codes?.toLocaleString()}
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
