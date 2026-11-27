import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { Download } from "lucide-react";
import api, { API_BASE_URL } from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, LoadingState, StatusBadge } from "../components/UI";

const PIE_COLORS = ["#123f2d", "#c8922a", "#b91c1c", "#1d4ed8", "#0f766e", "#6d28d9"];

export default function ReportsPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { districts } = useApp();

  const [districtFilter, setDistrictFilter] = useState("");
  const [cropFilter, setCropFilter] = useState("Rice");
  const [exportType, setExportType] = useState("administrative");
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchSummary = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const resp = await api.get(
        `/reports/summary?district_id=${districtFilter || ""}&crop=${encodeURIComponent(cropFilter)}`
      );
      setReport(resp.data?.data || null);
    } catch {
      setError("Unable to load analytics from database.");
    } finally {
      setLoading(false);
    }
  }, [districtFilter, cropFilter]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  const triggerExport = (format) => {
    const url = `${API_BASE_URL}/reports/export?format=${format}&report_type=${exportType}${
      districtFilter ? `&district_id=${districtFilter}` : ""
    }`;
    window.open(url, "_blank");
  };

  if (loading) return <LoadingState />;

  const distSummary = report?.administrative_district_summary || [];
  const supportedCrops = report?.supported_crops?.length
    ? report.supported_crops
    : ["Rice", "Maize", "Groundnut", "Urad", "Moong(Green Gram)", "Potato", "Ragi", "Sugarcane"];
  const cropTrends = report?.crop_yield_trends || [];
  const alertBreakdown = report?.risk_alert_breakdown || [];
  const modelPerf = report?.model_performance || [];

  const totals = distSummary.reduce(
    (acc, d) => ({
      blocks: acc.blocks + (d.blocks || 0),
      gps: acc.gps + (d.gps || 0),
      villages: acc.villages + (d.villages || 0),
      lgd: acc.lgd + (d.lgd_villages || 0),
      census: acc.census + (d.census_villages || 0),
      gis: acc.gis + (d.gis_villages || 0),
    }),
    { blocks: 0, gps: 0, villages: 0, lgd: 0, census: 0, gis: 0 }
  );

  return (
    <div>
      <div className="ks-page-header" style={{ flexWrap: "wrap", gap: "10px" }}>
        <div>
          <h2>{t("reports.title")}</h2>
          <p>{t("reports.subtitle")}</p>
        </div>
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button type="button" className="ks-btn ks-btn-secondary" onClick={() => triggerExport("csv")}>
            <Download size={15} />
            <span>{t("reports.exportCsv")}</span>
          </button>
          <button type="button" className="ks-btn ks-btn-secondary" onClick={() => triggerExport("xlsx")}>
            <Download size={15} />
            <span>{t("reports.exportExcel")}</span>
          </button>
          <button type="button" className="ks-btn ks-btn-primary" onClick={() => triggerExport("pdf")}>
            <Download size={15} />
            <span>{t("reports.exportPdf")}</span>
          </button>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-card">
        <div className="ks-form-grid">
          <div className="ks-field">
            <label>{t("app.district")}</label>
            <select value={districtFilter} onChange={(e) => setDistrictFilter(e.target.value)}>
              <option value="">{t("app.allDistricts")} (30)</option>
              {districts.map((d) => (
                <option key={d.district_id} value={d.district_id}>
                  {d.district_name_en} — {d.district_name_or}
                </option>
              ))}
            </select>
          </div>

          <div className="ks-field">
            <label>{t("yieldRl.crop")} ({supportedCrops.length} Odisha Crops)</label>
            <select value={cropFilter} onChange={(e) => setCropFilter(e.target.value)}>
              {supportedCrops.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>

          <div className="ks-field">
            <label>{t("reports.reportType")}</label>
            <select value={exportType} onChange={(e) => setExportType(e.target.value)}>
              <option value="administrative">30-District Administrative, Census & GIS Coverage</option>
              <option value="villages">Complete Village Master Directory (All 49,413 Villages)</option>
              <option value="yield">Complete Historical Crop Yield & Weather (All 13,517 Rows)</option>
              <option value="live_weather">Live 30-District Environmental Telemetry</option>
              <option value="alerts">Agricultural Risk Alerts</option>
              <option value="models">AI Model Registry & Benchmarks</option>
            </select>
          </div>
        </div>
      </div>

      <div className="ks-grid-2">
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("reports.yieldAnalytics")} ({cropFilter})</h3>
          </div>
          {cropTrends.length === 0 ? (
            <EmptyState />
          ) : (
            <div style={{ height: 290 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={cropTrends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="year" fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="avg_yield_t_ha" name="Mean Yield (t/ha)" stroke="#123f2d" strokeWidth={2.5} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("reports.alertSummary")}</h3>
          </div>
          {alertBreakdown.length === 0 ? (
            <EmptyState message="No active alerts recorded right now." />
          ) : (
            <div style={{ height: 290 }}>
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={alertBreakdown}
                    dataKey="count"
                    nameKey="category"
                    innerRadius={55}
                    outerRadius={95}
                    label
                  >
                    {alertBreakdown.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Complete All-30 Odisha Districts Chart */}
      <div className="ks-card">
        <div className="ks-card-header">
          <h3>{t("reports.adminCoverage")} — All 30 Odisha Districts</h3>
        </div>
        <div style={{ height: 340 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={distSummary} margin={{ bottom: 45 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="district_name_en" fontSize={10.5} angle={-35} textAnchor="end" interval={0} />
              <YAxis fontSize={11} />
              <Tooltip />
              <Legend verticalAlign="top" />
              <Bar dataKey="villages" name="Total Villages" fill="#123f2d" />
              <Bar dataKey="gis_villages" name="GIS Georeferenced" fill="#c8922a" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Complete 30-District Master Verification Table */}
      <div className="ks-card">
        <div className="ks-card-header">
          <h3>Statewide 30-District Master Verification Table</h3>
        </div>
        <div className="ks-table-wrap">
          <table className="ks-table">
            <thead>
              <tr>
                <th>#</th>
                <th>{t("app.district")}</th>
                <th>{t("app.block")}</th>
                <th>{t("app.gp")}</th>
                <th>Total Villages</th>
                <th>LGD Mapped</th>
                <th>Census 2011 Verified</th>
                <th>WGS84 GIS Mapped</th>
              </tr>
            </thead>
            <tbody>
              {distSummary.map((d, i) => (
                <tr key={d.district_id}>
                  <td>{i + 1}</td>
                  <td>
                    <strong>{isOr && d.district_name_or ? `${d.district_name_or} (${d.district_name_en})` : d.district_name_en}</strong>
                  </td>
                  <td>{d.blocks.toLocaleString()}</td>
                  <td>{d.gps.toLocaleString()}</td>
                  <td><strong>{d.villages.toLocaleString()}</strong></td>
                  <td>{d.lgd_villages.toLocaleString()}</td>
                  <td>{d.census_villages.toLocaleString()}</td>
                  <td>{d.gis_villages.toLocaleString()}</td>
                </tr>
              ))}
              <tr style={{ background: "#eef5f1", fontWeight: 700 }}>
                <td colSpan={2}>ODISHA STATE TOTAL (30 Districts)</td>
                <td>{totals.blocks.toLocaleString()}</td>
                <td>{totals.gps.toLocaleString()}</td>
                <td>{totals.villages.toLocaleString()}</td>
                <td>{totals.lgd.toLocaleString()}</td>
                <td>{totals.census.toLocaleString()}</td>
                <td>{totals.gis.toLocaleString()}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div className="ks-card">
        <div className="ks-card-header">
          <h3>{t("reports.modelBenchmarks")}</h3>
        </div>
        <div className="ks-table-wrap">
          <table className="ks-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>Algorithm</th>
                <th>Dataset</th>
                <th>Trained Samples</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {modelPerf.map((m) => (
                <tr key={m.model_key}>
                  <td><strong>{m.model_name}</strong></td>
                  <td>{m.algorithm}</td>
                  <td>{m.dataset_name}</td>
                  <td>{(m.trained_samples || 0).toLocaleString()}</td>
                  <td><StatusBadge status={m.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
