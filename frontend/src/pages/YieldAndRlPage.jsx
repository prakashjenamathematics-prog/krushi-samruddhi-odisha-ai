import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { TrendingUp, Droplets, Sprout } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { ErrorBanner, LocationCascadeBar, StatusBadge } from "../components/UI";

const GROWTH_STAGE_OPTIONS = [
  { value: 0, label: "0 — Germination / Nursery" },
  { value: 1, label: "1 — Vegetative / Tillering" },
  { value: 2, label: "2 — Flowering / Panicle Initiation" },
  { value: 3, label: "3 — Grain Filling / Pod Development" },
  { value: 4, label: "4 — Maturity / Pre-Harvest" },
];

export default function YieldAndRlPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { user, districts, selectedDistrictObj, selectedVillage } = useApp();
  const isOfficial = user && ["Administrator", "Agricultural Officer", "Researcher"].includes(user.role_name);

  const [activeTab, setActiveTab] = useState("yield");
  const [error, setError] = useState("");

  // XGBoost Yield State
  const [yieldMeta, setYieldMeta] = useState(null);
  const [yieldForm, setYieldForm] = useState({
    district: "Khordha",
    crop: "Rice",
    season: "Kharif",
    cultivated_area: "2.0",
    rainfall: "",
    temperature: "",
    soil_type: "Alluvial",
    irrigation: "Canal / Assured",
  });
  const [yieldResult, setYieldResult] = useState(null);
  const [yieldHistory, setYieldHistory] = useState([]);
  const [runningYield, setRunningYield] = useState(false);

  // RL Recommendation State
  const [rlReport, setRlReport] = useState(null);
  const [rlHistory, setRlHistory] = useState([]);
  const [rlForm, setRlForm] = useState({
    crop: "Rice",
    growth_stage: 1,
    soil_moisture: "44",
    rainfall: "15",
    temperature: "29.5",
    soil_type: "Alluvial",
    irrigation_available: true,
    fertilizer_status: "0.42",
  });
  const [rlResult, setRlResult] = useState(null);
  const [runningRl, setRunningRl] = useState(false);

  useEffect(() => {
    if (selectedDistrictObj?.district_name_en) {
      setYieldForm((prev) => ({ ...prev, district: selectedDistrictObj.district_name_en }));
    }
  }, [selectedDistrictObj?.district_name_en]);

  const loadMetadataAndHistory = async () => {
    try {
      const [ymRes, yhRes, rlRes] = await Promise.all([
        api.get("/predict/yield/metadata"),
        api.get("/predict/yield/history"),
        api.get("/recommendations/agriculture"),
      ]);
      setYieldMeta(ymRes.data);
      setYieldHistory(yhRes.data?.data || []);
      setRlReport(rlRes.data?.evaluation_report || null);
      setRlHistory(rlRes.data?.history || []);
    } catch {
      // ignore initial metadata load warning
    }
  };

  useEffect(() => {
    loadMetadataAndHistory();
  }, []);

  const handlePredictYield = async (e) => {
    e.preventDefault();
    try {
      setRunningYield(true);
      setError("");
      const resp = await api.post("/predict/yield", {
        ...yieldForm,
        village_id: selectedVillage?.village_id || null,
      });
      setYieldResult(resp.data?.data || null);
      loadMetadataAndHistory();
    } catch (err) {
      setError(err.response?.data?.message || "Crop-yield prediction failed.");
    } finally {
      setRunningYield(false);
    }
  };

  const handleRunRl = async (e) => {
    e.preventDefault();
    try {
      setRunningRl(true);
      setError("");
      const resp = await api.post("/recommendations/agriculture", {
        ...rlForm,
        growth_stage: Number(rlForm.growth_stage),
        village_id: selectedVillage?.village_id || null,
      });
      setRlResult(resp.data?.data || null);
      loadMetadataAndHistory();
    } catch (err) {
      setError(err.response?.data?.message || "RL recommendation failed.");
    } finally {
      setRunningRl(false);
    }
  };

  const yieldBenchmarkData = Object.entries(yieldMeta?.evaluation_report?.model_comparison || {}).map(
    ([name, m]) => ({
      model: name.replace("_", " "),
      test_mae: m.test?.mae ?? 0,
      test_rmse: m.test?.rmse ?? 0,
      test_r2: m.test?.r2 ?? 0,
    })
  );

  const rlBenchmarkData = Object.entries(rlReport?.policy_comparison || {}).map(([name, m]) => ({
    policy: name.replace(/_/g, " "),
    mean_reward: m.mean_reward,
    water_mm: m.mean_irrigation_mm,
    yield_index: Number(((m.mean_yield_index || 0) * 10).toFixed(2)),
  }));

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("yieldRl.title")}</h2>
          <p>{t("yieldRl.subtitle")}</p>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-card">
        <LocationCascadeBar showVillageSelect />
      </div>

      <div className="ks-tabs">
        <button
          type="button"
          className={`ks-tab ${activeTab === "yield" ? "active" : ""}`}
          onClick={() => setActiveTab("yield")}
          style={{ display: "inline-flex", alignItems: "center", gap: "7px" }}
        >
          <TrendingUp size={15} />
          <span>{t("yieldRl.tabYield")}</span>
        </button>
        <button
          type="button"
          className={`ks-tab ${activeTab === "rl" ? "active" : ""}`}
          onClick={() => setActiveTab("rl")}
          style={{ display: "inline-flex", alignItems: "center", gap: "7px" }}
        >
          <Droplets size={15} />
          <span>{t("yieldRl.tabRl")}</span>
        </button>
      </div>

      {activeTab === "yield" ? (
        <div className="ks-grid-2">
          {/* Model A Input Form */}
          <div className="ks-card">
            <div className="ks-card-header">
              <h3>{t("yieldRl.tabYield")}</h3>
              <StatusBadge status="DEPLOYED" />
            </div>
            <form onSubmit={handlePredictYield} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div className="ks-form-grid">
                <div className="ks-field">
                  <label>{t("app.district")}</label>
                  <select
                    value={yieldForm.district}
                    onChange={(e) => setYieldForm({ ...yieldForm, district: e.target.value })}
                  >
                    {districts.map((d) => (
                      <option key={d.district_id} value={d.district_name_en}>{d.district_name_en}</option>
                    ))}
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.crop")}</label>
                  <select
                    value={yieldForm.crop}
                    onChange={(e) => setYieldForm({ ...yieldForm, crop: e.target.value })}
                  >
                    {(yieldMeta?.supported_crops?.length ? yieldMeta.supported_crops : ["Rice", "Maize", "Groundnut", "Urad", "Moong(Green Gram)", "Potato", "Sugarcane"]).map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.season")}</label>
                  <select
                    value={yieldForm.season}
                    onChange={(e) => setYieldForm({ ...yieldForm, season: e.target.value })}
                  >
                    {["Kharif", "Rabi", "Autumn", "Winter", "Summer", "Whole Year"].map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.areaHa")}</label>
                  <input
                    type="number"
                    step="0.05"
                    min="0.05"
                    value={yieldForm.cultivated_area}
                    onChange={(e) => setYieldForm({ ...yieldForm, cultivated_area: e.target.value })}
                    required
                  />
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.rainfallMm")} (Auto District Median if blank)</label>
                  <input
                    type="number"
                    step="any"
                    value={yieldForm.rainfall}
                    onChange={(e) => setYieldForm({ ...yieldForm, rainfall: e.target.value })}
                    placeholder="e.g. 1050"
                  />
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.tempC")} (Auto if blank)</label>
                  <input
                    type="number"
                    step="any"
                    value={yieldForm.temperature}
                    onChange={(e) => setYieldForm({ ...yieldForm, temperature: e.target.value })}
                    placeholder="e.g. 28.2"
                  />
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.soilType")}</label>
                  <select
                    value={yieldForm.soil_type}
                    onChange={(e) => setYieldForm({ ...yieldForm, soil_type: e.target.value })}
                  >
                    <option value="Alluvial">Alluvial</option>
                    <option value="Red Lateritic">Red Lateritic</option>
                    <option value="Black Clay">Black Clay</option>
                    <option value="Sandy Loam">Sandy Loam</option>
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.irrigation")}</label>
                  <select
                    value={yieldForm.irrigation}
                    onChange={(e) => setYieldForm({ ...yieldForm, irrigation: e.target.value })}
                  >
                    <option value="Canal / Assured">Canal / Assured</option>
                    <option value="Borewell / Lift">Borewell / Lift</option>
                    <option value="Rainfed">Rainfed</option>
                  </select>
                </div>
              </div>

              <button type="submit" className="ks-btn ks-btn-primary" disabled={runningYield}>
                <TrendingUp size={17} />
                <span>{runningYield ? t("app.loading") : t("yieldRl.estimateBtn")}</span>
              </button>
            </form>
          </div>

          {/* Model A Output & Scientific Evaluation */}
          <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            {yieldResult && (
              <div className="ks-card" style={{ marginBottom: 0 }}>
                <div className="ks-card-header">
                  <h3>{yieldResult.model_name} (v{yieldResult.model_version})</h3>
                </div>
                <div className="ks-kv-list" style={{ marginBottom: "14px" }}>
                  <div className="ks-kv-item">
                    <span>{t("yieldRl.estimatedYield")}</span>
                    <strong style={{ fontSize: "20px", color: "#123f2d" }}>
                      {yieldResult.estimated_yield_t_ha} t/ha
                    </strong>
                    <span>({yieldResult.estimated_yield_quintal_ha} quintals/ha)</span>
                  </div>
                  <div className="ks-kv-item">
                    <span>{t("yieldRl.totalProduction")}</span>
                    <strong style={{ fontSize: "20px" }}>
                      {yieldResult.estimated_total_production_tonnes} tonnes
                    </strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>{t("yieldRl.interval80")}</span>
                    <strong>
                      {yieldResult.uncertainty_interval_80pct?.p10_low_t_ha} – {yieldResult.uncertainty_interval_80pct?.p90_high_t_ha} t/ha
                    </strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>OUAT Agro-Climatic Zone</span>
                    <strong>{yieldResult.input_summary?.agro_climatic_zone}</strong>
                  </div>
                </div>
                <p style={{ fontSize: "12px", color: "#64748b" }}>{yieldResult.limitations}</p>
              </div>
            )}

            {isOfficial && (
              <div className="ks-card" style={{ marginBottom: 0 }}>
                <div className="ks-card-header">
                  <h3>{t("yieldRl.benchmarkTitle")} (Test 2014–2015)</h3>
                </div>
                {yieldBenchmarkData.length > 0 && (
                  <div style={{ height: 220 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={yieldBenchmarkData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="model" fontSize={11} />
                        <YAxis fontSize={11} />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="test_mae" name="Test MAE (t/ha)" fill="#123f2d" />
                        <Bar dataKey="test_rmse" name="Test RMSE (t/ha)" fill="#c8922a" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="ks-grid-2">
          {/* Model B RL Decision Support Input */}
          <div className="ks-card">
            <div className="ks-card-header">
              <h3>{t("yieldRl.tabRl")}</h3>
            </div>
            {isOfficial && <div className="ks-info-banner">{t("yieldRl.simNotice")}</div>}
            <form onSubmit={handleRunRl} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div className="ks-form-grid">
                <div className="ks-field">
                  <label>{t("yieldRl.crop")}</label>
                  <select value={rlForm.crop} onChange={(e) => setRlForm({ ...rlForm, crop: e.target.value })}>
                    {["Rice", "Maize", "Pulses", "Groundnut", "Potato", "Vegetables"].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.growthStage")}</label>
                  <select
                    value={rlForm.growth_stage}
                    onChange={(e) => setRlForm({ ...rlForm, growth_stage: e.target.value })}
                  >
                    {GROWTH_STAGE_OPTIONS.map((st) => (
                      <option key={st.value} value={st.value}>{st.label}</option>
                    ))}
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.soilMoisture")}</label>
                  <input
                    type="number"
                    min="0"
                    max="100"
                    step="1"
                    value={rlForm.soil_moisture}
                    onChange={(e) => setRlForm({ ...rlForm, soil_moisture: e.target.value })}
                    required
                  />
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.forecastRain5d")}</label>
                  <input
                    type="number"
                    min="0"
                    max="400"
                    step="1"
                    value={rlForm.rainfall}
                    onChange={(e) => setRlForm({ ...rlForm, rainfall: e.target.value })}
                    required
                  />
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.tempC")}</label>
                  <input
                    type="number"
                    min="10"
                    max="48"
                    step="0.5"
                    value={rlForm.temperature}
                    onChange={(e) => setRlForm({ ...rlForm, temperature: e.target.value })}
                    required
                  />
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.soilType")}</label>
                  <select value={rlForm.soil_type} onChange={(e) => setRlForm({ ...rlForm, soil_type: e.target.value })}>
                    <option value="Alluvial">Alluvial</option>
                    <option value="Red Lateritic">Red Lateritic</option>
                    <option value="Black Clay">Black Clay</option>
                    <option value="Sandy Loam">Sandy Loam</option>
                  </select>
                </div>

                <div className="ks-field">
                  <label>{t("yieldRl.irrigation")}</label>
                  <select
                    value={rlForm.irrigation_available ? "true" : "false"}
                    onChange={(e) => setRlForm({ ...rlForm, irrigation_available: e.target.value === "true" })}
                  >
                    <option value="true">Irrigation Available (Canal / Borewell)</option>
                    <option value="false">Rainfed Only (No Irrigation)</option>
                  </select>
                </div>

                <div className="ks-field">
                  <label>Root-Zone Nutrient Index (0.1 – 1.0)</label>
                  <input
                    type="number"
                    min="0.1"
                    max="1.0"
                    step="0.05"
                    value={rlForm.fertilizer_status}
                    onChange={(e) => setRlForm({ ...rlForm, fertilizer_status: e.target.value })}
                  />
                </div>
              </div>

              <button type="submit" className="ks-btn ks-btn-primary" disabled={runningRl}>
                <Sprout size={17} />
                <span>{runningRl ? t("app.loading") : t("yieldRl.recommendBtn")}</span>
              </button>
            </form>
          </div>

          {/* Model B RL Output & Policy Comparison */}
          <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
            {rlResult && (
              <div className="ks-card" style={{ marginBottom: 0 }}>
                <div className="ks-card-header">
                  <h3>{rlResult.model_name} (v{rlResult.model_version})</h3>
                  <StatusBadge status={rlResult.validation_badge} />
                </div>
                <div style={{ padding: "14px", background: "#eef5f1", border: "1px solid #cce0d5", borderRadius: "8px", marginBottom: "12px" }}>
                  <span style={{ fontSize: "11.5px", fontWeight: 700, color: "#123f2d" }}>
                    {t("yieldRl.recommendedAction")}
                  </span>
                  <h4 style={{ fontSize: "16px", color: "#0f172a", marginTop: "4px" }}>
                    {isOr ? rlResult.recommended_action_or : rlResult.recommended_action_en}
                  </h4>
                </div>
                <p style={{ fontSize: "13px", color: "#334155", marginBottom: "12px" }}>
                  <strong>{t("yieldRl.rationale")}:</strong> {isOr ? rlResult.reason_or : rlResult.reason_en}
                </p>
                <div className="ks-kv-list" style={{ marginBottom: "10px" }}>
                  <div className="ks-kv-item">
                    <span>Planned Irrigation</span>
                    <strong>{rlResult.resource_considerations?.planned_irrigation_mm} mm</strong>
                  </div>
                  <div className="ks-kv-item">
                    <span>Nutrient Leaching Risk</span>
                    <strong>{rlResult.resource_considerations?.leaching_risk}</strong>
                  </div>
                </div>
                <p style={{ fontSize: "11.5px", color: "#64748b" }}>{rlResult.limitations}</p>
              </div>
            )}

            {isOfficial && (
              <div className="ks-card" style={{ marginBottom: 0 }}>
                <div className="ks-card-header">
                  <h3>Multi-Seed Policy Comparison (PPO vs DQN vs A2C vs Baselines)</h3>
                </div>
                {rlBenchmarkData.length > 0 && (
                  <div style={{ height: 230 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={rlBenchmarkData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="policy" fontSize={11} />
                        <YAxis fontSize={11} />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="mean_reward" name="Mean Episode Reward" fill="#123f2d" />
                        <Bar dataKey="yield_index" name="Yield Index (x10)" fill="#c8922a" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Recent Prediction / Recommendation History Table */}
      <div className="ks-card" style={{ marginTop: "20px" }}>
        <div className="ks-card-header">
          <h3>{activeTab === "yield" ? "Recent Yield Predictions" : "Recent RL Management Recommendations"}</h3>
        </div>
        <div className="ks-table-wrap">
          {activeTab === "yield" ? (
            <table className="ks-table">
              <thead>
                <tr>
                  <th>District</th>
                  <th>Crop / Season</th>
                  <th>Area (ha)</th>
                  <th>Predicted Yield (t/ha)</th>
                  <th>80% Interval</th>
                  <th>Total (t)</th>
                </tr>
              </thead>
              <tbody>
                {yieldHistory.map((h) => (
                  <tr key={h.prediction_id}>
                    <td>{h.district_name_en || "—"}</td>
                    <td><strong>{h.crop_name}</strong> ({h.crop_season})</td>
                    <td>{h.cultivated_area_ha}</td>
                    <td><strong>{h.predicted_yield_t_ha}</strong></td>
                    <td>{h.uncertainty_low_t_ha} – {h.uncertainty_high_t_ha}</td>
                    <td>{h.predicted_total_tonnes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table className="ks-table">
              <thead>
                <tr>
                  <th>Crop & Stage</th>
                  <th>Moisture / Rain / Temp</th>
                  <th>Recommended Action</th>
                  <th>Model</th>
                </tr>
              </thead>
              <tbody>
                {rlHistory.map((r) => (
                  <tr key={r.recommendation_id}>
                    <td><strong>{r.crop_name}</strong> — {r.growth_stage}</td>
                    <td>{r.soil_moisture_pct}% • {r.rainfall_mm}mm • {r.temperature_c}°C</td>
                    <td>{isOr && r.recommended_action_or ? r.recommended_action_or : r.recommended_action_en}</td>
                    <td>{r.model_name}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
