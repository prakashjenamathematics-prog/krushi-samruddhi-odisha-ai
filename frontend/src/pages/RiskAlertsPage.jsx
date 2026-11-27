import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { AlertTriangle, CheckCircle2, Plus, CloudLightning, Radar, PhoneCall, Sprout } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, KpiCard, LoadingState, LocationCascadeBar, Modal, StatusBadge } from "../components/UI";

const RISK_CATEGORIES = [
  { key: "Heavy rainfall", or: "ପ୍ରବଳ ବର୍ଷା" },
  { key: "Low rainfall", or: "କମ୍ ବର୍ଷା" },
  { key: "High temperature", or: "ଅଧିକ ତାପମାତ୍ରା" },
  { key: "High wind", or: "ତୀବ୍ର ପବନ" },
  { key: "Water stress", or: "ଜଳ ଅଭାବ" },
  { key: "Agricultural weather risk", or: "କୃଷି ପାଣିପାଗ ବିପଦ" },
  { key: "High humidity pest risk", or: "ଅଧିକ ଆର୍ଦ୍ରତା ଓ ପୋକ ବିପଦ" },
];

const RISK_CATEGORY_OR_MAP = Object.fromEntries(RISK_CATEGORIES.map((c) => [c.key, c.or]));

export default function RiskAlertsPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { user, selectedVillage, selectedDistrictId, selectedBlockId, selectedGpId, notify } = useApp();

  const canCreate = user && ["Administrator", "Agricultural Officer", "Researcher"].includes(user.role_name);
  const canResolve = user && ["Administrator", "Agricultural Officer"].includes(user.role_name);

  const [tab, setTab] = useState("ACTIVE");
  const [severityFilter, setSeverityFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [search, setSearch] = useState("");
  const [alerts, setAlerts] = useState([]);
  const [summary, setSummary] = useState({});
  const [liveVillageCard, setLiveVillageCard] = useState(null);
  const [loading, setLoading] = useState(false);
  const [scanningState, setScanningState] = useState(false);
  const [error, setError] = useState("");

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({
    alert_category: "Heavy rainfall",
    severity: "Medium",
    title_en: "",
    title_or: "",
    description_en: "",
    description_or: "",
  });

  const villageId = selectedVillage?.village_id || "";

  const loadAlerts = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const params = new URLSearchParams({
        status: tab,
        severity: severityFilter,
        category: categoryFilter,
        district_id: selectedDistrictId || "",
        block_id: selectedBlockId || "",
        gp_id: selectedGpId || "",
        village_id: villageId ? String(villageId) : "",
        q: search,
      });
      const resp = await api.get(`/alerts?${params.toString()}`);
      setAlerts(resp.data?.data || []);
      setSummary(resp.data?.summary || {});
      setLiveVillageCard(resp.data?.live_village_assessment || null);
    } catch {
      setError("Failed to fetch agricultural risk alerts.");
    } finally {
      setLoading(false);
    }
  }, [tab, severityFilter, categoryFilter, selectedDistrictId, selectedBlockId, selectedGpId, villageId, search]);

  useEffect(() => {
    loadAlerts();
  }, [loadAlerts]);

  const handleScanAllOdisha = async () => {
    try {
      setScanningState(true);
      setError("");
      const resp = await api.post("/alerts/scan-odisha-live");
      notify(resp.data?.message || "Scanned all 30 Odisha districts live.");
      await loadAlerts();
    } catch {
      setError("Statewide Odisha weather risk scan failed.");
    } finally {
      setScanningState(false);
    }
  };

  const handleEvaluateVillageWeather = async () => {
    if (!selectedVillage?.village_id) {
      await handleScanAllOdisha();
      return;
    }
    try {
      setScanningState(true);
      setError("");
      const resp = await api.post(`/alerts/evaluate-village/${selectedVillage.village_id}`);
      const cnt = resp.data?.generated_alerts_count ?? 0;
      notify(
        cnt > 0
          ? `Generated ${cnt} live agro-weather alert(s) for ${selectedVillage.village_name_en}.`
          : `Evaluated live weather for ${selectedVillage.village_name_en}: conditions within normal thresholds.`
      );
      await loadAlerts();
    } catch {
      setError("Unable to evaluate village weather risks.");
    } finally {
      setScanningState(false);
    }
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    if (!selectedVillage?.village_id) {
      setError("Please select a target District, Block, Gram Panchayat, and Village first.");
      return;
    }
    try {
      await api.post("/alerts", {
        ...form,
        village_id: selectedVillage.village_id,
      });
      setCreateOpen(false);
      setForm({
        alert_category: "Heavy rainfall",
        severity: "Medium",
        title_en: "",
        title_or: "",
        description_en: "",
        description_or: "",
      });
      notify("Agricultural risk alert created.");
      loadAlerts();
    } catch (err) {
      setError(err.response?.data?.message || "Failed to create alert.");
    }
  };

  const handleResolve = async (alertId) => {
    try {
      await api.post(`/alerts/${alertId}/resolve`);
      notify("Alert marked as resolved.");
      loadAlerts();
    } catch (err) {
      setError(err.response?.data?.message || "Failed to resolve alert.");
    }
  };

  const handleAskSathiForAlert = (a) => {
    const dist = isOr && a.district_name_or ? a.district_name_or : a.district_name_en;
    const title = isOr && a.title_or ? a.title_or : a.title_en;
    const autoQuery = isOr
      ? `${dist} ଜିଲ୍ଲାରେ "${title}" ସତର୍କତା ପାଇଁ ଆଗାମୀ ୨୪-୪୮ ଘଣ୍ଟାରେ ଫସଲ ସୁରକ୍ଷା, ଜଳସେଚନ ଓ ସାର ପଦକ୍ଷେପ କୁହନ୍ତୁ`
      : `For the active alert "${title}" in ${dist}, what exact 24-48 hour crop protection, fertilizer and irrigation steps should farmers take?`;
    window.dispatchEvent(
      new CustomEvent("open-sathi", {
        detail: {
          autoQuery,
          village: {
            village_id: a.village_id,
            village_name_en: a.village_name_en,
            village_name_or: a.village_name_or,
            district_id: a.district_id,
            district_name_en: a.district_name_en,
            district_name_or: a.district_name_or,
            block_name_en: a.block_name_en,
            gp_name_en: a.gp_name_en,
          },
        },
      })
    );
  };

  return (
    <div style={{ paddingBottom: "84px" }}>
      <div className="ks-page-header" style={{ flexWrap: "wrap", gap: "10px" }}>
        <div>
          <h2>{t("alerts.title")}</h2>
          <p>{t("alerts.subtitle")}</p>
        </div>
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button
            type="button"
            className="ks-btn ks-btn-secondary"
            onClick={handleScanAllOdisha}
            disabled={scanningState}
          >
            <Radar size={16} />
            <span>{scanningState ? "..." : t("alerts.scanAllOdisha")}</span>
          </button>

          {selectedVillage?.village_id && (
            <button
              type="button"
              className="ks-btn ks-btn-secondary"
              onClick={handleEvaluateVillageWeather}
              disabled={scanningState}
            >
              <CloudLightning size={16} />
              <span>{t("alerts.evaluateWeather")}</span>
            </button>
          )}

          {canCreate && (
            <button type="button" className="ks-btn ks-btn-primary" onClick={() => setCreateOpen(true)}>
              <Plus size={16} />
              <span>{t("alerts.createAlert")}</span>
            </button>
          )}
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {/* Practical Odisha Farmer Emergency & Advisory Helpline Strip */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "12px",
          padding: "11px 16px",
          marginBottom: "16px",
          borderRadius: "10px",
          background: "#eef5f1",
          border: "1px solid #cce0d5",
          fontSize: "13px",
          color: "#123f2d",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <PhoneCall size={15} />
          <strong>{isOr ? "ଓଡ଼ିଶା କୃଷକ ସହାୟତା:" : "Odisha Farmer Helplines:"}</strong>
          <span>{isOr ? "ଆମ କୃଷି:" : "Ama Krushi:"} <strong>155333</strong></span>
          <span>•</span>
          <span>{isOr ? "ବିପର୍ଯ୍ୟୟ ନିୟନ୍ତ୍ରଣ:" : "Disaster Control:"} <strong>1070 / 1077</strong></span>
          <span>•</span>
          <span>{isOr ? "ଫସଲ ବୀମା (PMFBY):" : "PMFBY Insurance:"} <strong>14447</strong></span>
        </div>
      </div>

      <div className="ks-kpi-grid">
        <KpiCard label={t("alerts.activeTab")} value={summary.active_count ?? 0} icon={AlertTriangle} tone="red" />
        <KpiCard label={t("alerts.highSeverity")} value={summary.high_active ?? 0} icon={AlertTriangle} tone="red" />
        <KpiCard label={t("alerts.mediumSeverity")} value={summary.medium_active ?? 0} icon={AlertTriangle} tone="amber" />
        <KpiCard label={t("alerts.lowSeverity")} value={summary.low_active ?? 0} icon={AlertTriangle} tone="blue" />
        <KpiCard label={t("alerts.resolvedTab")} value={summary.resolved_count ?? 0} icon={CheckCircle2} tone="green" />
      </div>

      <div className="ks-card">
        <LocationCascadeBar showVillageSelect />
      </div>

      <div className="ks-tabs">
        <button type="button" className={`ks-tab ${tab === "ACTIVE" ? "active" : ""}`} onClick={() => setTab("ACTIVE")}>
          {t("alerts.activeTab")} ({summary.active_count ?? 0})
        </button>
        <button type="button" className={`ks-tab ${tab === "RESOLVED" ? "active" : ""}`} onClick={() => setTab("RESOLVED")}>
          {t("alerts.resolvedTab")} ({summary.resolved_count ?? 0})
        </button>
      </div>

      <div className="ks-card">
        <div className="ks-form-grid" style={{ marginBottom: "16px" }}>
          <div className="ks-field">
            <label>{t("alerts.severity")}</label>
            <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
              <option value="">{t("alerts.allSeverities")}</option>
              <option value="High">{t("alerts.high")}</option>
              <option value="Medium">{t("alerts.medium")}</option>
              <option value="Low">{t("alerts.low")}</option>
            </select>
          </div>
          <div className="ks-field">
            <label>{t("alerts.category")}</label>
            <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
              <option value="">{isOr ? "ସବୁ ବର୍ଗ" : "All Categories"}</option>
              {RISK_CATEGORIES.map((c) => (
                <option key={c.key} value={c.key}>{isOr ? c.or : c.key}</option>
              ))}
            </select>
          </div>
          <div className="ks-field">
            <label>{t("app.search")}</label>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={isOr ? "ଜିଲ୍ଲା, ବ୍ଲକ, ଗ୍ରାମ ବା ପରାମର୍ଶ ଖୋଜନ୍ତୁ..." : "Search district, block, village, or advisory..."}
            />
          </div>
        </div>

        {loading ? (
          <LoadingState />
        ) : alerts.length === 0 ? (
          liveVillageCard ? (
            <div
              style={{
                padding: "16px",
                borderRadius: "10px",
                border: "1px solid #cce0d5",
                background: "#f2f8f4",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: "12px",
                flexWrap: "wrap",
              }}
            >
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "4px" }}>
                  <StatusBadge status={liveVillageCard.severity} />
                  <strong style={{ color: "#123f2d" }}>
                    {isOr ? liveVillageCard.title_or : liveVillageCard.title_en}
                  </strong>
                </div>
                <p style={{ fontSize: "13px", color: "#334155" }}>
                  {isOr ? liveVillageCard.description_or : liveVillageCard.description_en}
                </p>
              </div>
              <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                {(severityFilter || categoryFilter) && (
                  <button
                    type="button"
                    className="ks-btn ks-btn-secondary ks-btn-sm"
                    onClick={() => {
                      setSeverityFilter("");
                      setCategoryFilter("");
                    }}
                  >
                    {isOr ? "ସବୁ ଦେଖନ୍ତୁ" : "Show All"}
                  </button>
                )}
                <button
                  type="button"
                  className="ks-btn ks-btn-primary ks-btn-sm"
                  onClick={() => handleAskSathiForAlert(liveVillageCard)}
                >
                  <Sprout size={14} />
                  <span>{isOr ? "ସାଥୀ ପରାମର୍ଶ" : "Action Plan"}</span>
                </button>
              </div>
            </div>
          ) : (
            <EmptyState />
          )
        ) : (
          <div className="ks-table-wrap">
            <table className="ks-table">
              <thead>
                <tr>
                  <th style={{ minWidth: "145px" }}>{t("app.district")} / {t("app.village")}</th>
                  <th style={{ minWidth: "150px" }}>{t("alerts.category")}</th>
                  <th style={{ whiteSpace: "nowrap" }}>{t("alerts.severity")}</th>
                  <th>{t("alerts.description")}</th>
                  <th style={{ whiteSpace: "nowrap" }}>{isOr ? "ଯାଞ୍ଚ" : "Verification"}</th>
                  <th style={{ whiteSpace: "nowrap" }}>{isOr ? "ତାରିଖ" : "Date"}</th>
                  <th style={{ whiteSpace: "nowrap" }}>{t("app.actions")}</th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((a) => (
                  <tr key={a.alert_id}>
                    <td>
                      <strong>{isOr && a.district_name_or ? a.district_name_or : a.district_name_en}</strong>
                      <div style={{ fontSize: "12px", color: "#475569" }}>
                        {isOr && a.village_name_or ? a.village_name_or : a.village_name_en}
                        {a.block_name_en ? ` • ${a.block_name_en}` : ""}
                      </div>
                    </td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      {isOr ? RISK_CATEGORY_OR_MAP[a.alert_category] || a.alert_category : a.alert_category}
                    </td>
                    <td style={{ whiteSpace: "nowrap" }}><StatusBadge status={a.severity} /></td>
                    <td style={{ minWidth: "260px", maxWidth: "440px" }}>
                      <strong>{isOr && a.title_or ? a.title_or : a.title_en}</strong>
                      <p style={{ fontSize: "12px", color: "#475569", marginTop: "2px" }}>
                        {isOr && a.description_or ? a.description_or : a.description_en}
                      </p>
                    </td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      <span className={`ks-badge ${a.is_verified_advisory ? "badge-role-officer" : a.source_type === "LIVE_VILLAGE_TELEMETRY" ? "badge-live" : "badge-neutral"}`}>
                        {a.is_verified_advisory
                          ? t("alerts.verifiedBadge")
                          : a.source_type === "LIVE_VILLAGE_TELEMETRY"
                          ? isOr
                            ? "ଲାଇଭ୍ ଗ୍ରାମ ପାଣିପାଗ"
                            : "Live Village Telemetry"
                          : t("alerts.ruleBadge")}
                      </span>
                    </td>
                    <td style={{ whiteSpace: "nowrap" }}>{a.alert_date ? a.alert_date.slice(0, 10) : "—"}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      <div style={{ display: "flex", gap: "6px", alignItems: "center" }}>
                        <button
                          type="button"
                          className="ks-btn ks-btn-primary ks-btn-sm"
                          onClick={() => handleAskSathiForAlert(a)}
                        >
                          <Sprout size={13} />
                          <span>{isOr ? "ସାଥୀ ପରାମର୍ଶ" : "Action Plan"}</span>
                        </button>
                        {canResolve && tab === "ACTIVE" && typeof a.alert_id === "number" && (
                          <button type="button" className="ks-btn ks-btn-secondary ks-btn-sm" onClick={() => handleResolve(a.alert_id)}>
                            {t("alerts.resolveBtn")}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <Modal open={createOpen} title={t("alerts.createAlert")} onClose={() => setCreateOpen(false)}>
        <div style={{ marginBottom: "12px" }}>
          <LocationCascadeBar showVillageSelect />
        </div>
        <p style={{ fontSize: "12.5px", color: "#475569", marginBottom: "12px" }}>
          Target Village:{" "}
          <strong>
            {selectedVillage
              ? `${selectedVillage.village_name_en}${selectedVillage.village_name_or ? ` (${selectedVillage.village_name_or})` : ""}`
              : "Select District → Block → GP → Village above"}
          </strong>
        </p>
        <form onSubmit={handleCreateSubmit} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          <div className="ks-form-grid">
            <div className="ks-field">
              <label>{t("alerts.category")}</label>
              <select
                value={form.alert_category}
                onChange={(e) => setForm({ ...form, alert_category: e.target.value })}
              >
                {RISK_CATEGORIES.map((c) => (
                  <option key={c.key} value={c.key}>{isOr ? c.or : c.key}</option>
                ))}
              </select>
            </div>
            <div className="ks-field">
              <label>{t("alerts.severity")}</label>
              <select value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>
                <option value="Low">Low</option>
                <option value="Medium">Medium</option>
                <option value="High">High</option>
              </select>
            </div>
          </div>

          <div className="ks-field">
            <label>Advisory Title (English)</label>
            <input
              type="text"
              value={form.title_en}
              onChange={(e) => setForm({ ...form, title_en: e.target.value })}
              required
            />
          </div>

          <div className="ks-field">
            <label>Advisory Title (Odia — Optional)</label>
            <input
              type="text"
              value={form.title_or}
              onChange={(e) => setForm({ ...form, title_or: e.target.value })}
            />
          </div>

          <div className="ks-field">
            <label>{t("alerts.description")} (English)</label>
            <textarea
              value={form.description_en}
              onChange={(e) => setForm({ ...form, description_en: e.target.value })}
              required
            />
          </div>

          <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px" }}>
            <button type="button" className="ks-btn ks-btn-secondary" onClick={() => setCreateOpen(false)}>
              {t("app.cancel")}
            </button>
            <button type="submit" className="ks-btn ks-btn-primary">{t("app.create")}</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
