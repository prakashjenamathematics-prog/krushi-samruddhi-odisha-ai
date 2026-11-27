import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Eye, EyeOff, Inbox, AlertCircle, X } from "lucide-react";
import { useApp } from "../context/AppContext";

export function RoleBadge({ role }) {
  const { t } = useTranslation();
  const roleColorMap = {
    Administrator: "badge-role-admin",
    "Agricultural Officer": "badge-role-officer",
    Researcher: "badge-role-researcher",
    Farmer: "badge-role-farmer",
  };
  return (
    <span className={`ks-badge ${roleColorMap[role] || "badge-neutral"}`}>
      {t(`roles.${role}`, role)}
    </span>
  );
}

export function StatusBadge({ status }) {
  const s = String(status || "").toUpperCase();
  let cls = "badge-neutral";
  if (["DEPLOYED", "TRAINED", "EVALUATED", "ACTIVE", "REAL_LIVE", "RESOLVED"].includes(s)) {
    cls = "badge-success";
  } else if (["MEDIUM", "FORECAST", "CACHED", "TRAINING", "IN_PROGRESS"].includes(s)) {
    cls = "badge-warning";
  } else if (["FAILED", "UNAVAILABLE", "HIGH", "OPEN"].includes(s)) {
    cls = "badge-danger";
  }
  return <span className={`ks-badge ${cls}`}>{status}</span>;
}

export function PasswordInput({
  id,
  label,
  value,
  onChange,
  placeholder,
  required = false,
  autoComplete = "current-password",
}) {
  const { t } = useTranslation();
  const [visible, setVisible] = useState(false);

  return (
    <div className="ks-field">
      {label && <label htmlFor={id}>{label}</label>}
      <div className="ks-password-wrap">
        <input
          id={id}
          type={visible ? "text" : "password"}
          value={value}
          onChange={onChange}
          placeholder={placeholder}
          required={required}
          autoComplete={autoComplete}
        />
        <button
          type="button"
          className="ks-pw-toggle"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? t("auth.hidePassword") : t("auth.showPassword")}
          title={visible ? t("auth.hidePassword") : t("auth.showPassword")}
        >
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </div>
  );
}

export function KpiCard({ label, value, sub, icon: Icon, tone = "green" }) {
  return (
    <div className="ks-kpi-card">
      <div className={`ks-kpi-icon tone-${tone}`}>
        {Icon && <Icon size={20} />}
      </div>
      <div className="ks-kpi-body">
        <span className="ks-kpi-label">{label}</span>
        <strong className="ks-kpi-value">{value}</strong>
        {sub && <span className="ks-kpi-sub">{sub}</span>}
      </div>
    </div>
  );
}

export function LoadingState({ message }) {
  const { t } = useTranslation();
  return (
    <div className="ks-state-box">
      <div className="ks-spinner" />
      <p>{message || t("app.loading")}</p>
    </div>
  );
}

export function EmptyState({ message }) {
  const { t } = useTranslation();
  return (
    <div className="ks-state-box">
      <Inbox size={28} className="ks-muted-icon" />
      <p>{message || t("app.noData")}</p>
    </div>
  );
}

export function ErrorBanner({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div className="ks-error-banner" role="alert">
      <AlertCircle size={18} />
      <span>{message}</span>
      {onDismiss && (
        <button type="button" className="ks-icon-btn" onClick={onDismiss}>
          <X size={16} />
        </button>
      )}
    </div>
  );
}

export function Modal({ open, title, onClose, children }) {
  if (!open) return null;
  return (
    <div className="ks-modal-backdrop" onClick={onClose}>
      <div className="ks-modal" onClick={(e) => e.stopPropagation()}>
        <div className="ks-modal-header">
          <h3>{title}</h3>
          <button type="button" className="ks-icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="ks-modal-body">{children}</div>
      </div>
    </div>
  );
}

export function LocationCascadeBar({ showVillageSelect = true }) {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const {
    districts,
    ensureDistricts,
    loadingCascade,
    blocks,
    gps,
    villages,
    selectedDistrictId,
    selectedBlockId,
    selectedGpId,
    selectedVillage,
    setSelectedVillage,
    selectDistrict,
    selectBlock,
    selectGP,
  } = useApp();

  const fmtName = (en, orName) => {
    if (isOr && orName && orName !== en) return `${orName} (${en})`;
    return en;
  };

  return (
    <div className={`ks-cascade-grid ${showVillageSelect ? "cols-4" : "cols-3"}`}>
      <div className="ks-field">
        <label>{t("app.district")}</label>
        <select
          value={selectedDistrictId}
          onFocus={() => {
            if (!districts.length && ensureDistricts) ensureDistricts();
          }}
          onChange={(e) => selectDistrict(e.target.value)}
        >
          <option value="">
            {loadingCascade?.districts ? t("app.loading") : t("app.selectDistrict")}
          </option>
          {districts.map((d) => (
            <option key={d.district_id} value={d.district_id}>
              {fmtName(d.district_name_en, d.district_name_or)}
            </option>
          ))}
        </select>
      </div>

      <div className="ks-field">
        <label>{t("app.block")}</label>
        <select
          value={selectedBlockId}
          onChange={(e) => selectBlock(e.target.value)}
          disabled={!selectedDistrictId}
        >
          <option value="">
            {loadingCascade?.blocks ? t("app.loading") : t("app.selectBlock")}
          </option>
          {blocks.map((b) => (
            <option key={b.block_id} value={b.block_id}>
              {fmtName(b.block_name_en, b.block_name_or)}
            </option>
          ))}
        </select>
      </div>

      <div className="ks-field">
        <label>{t("app.gp")}</label>
        <select
          value={selectedGpId}
          onChange={(e) => selectGP(e.target.value)}
          disabled={!selectedBlockId}
        >
          <option value="">
            {loadingCascade?.gps ? t("app.loading") : t("app.selectGP")}
          </option>
          {gps.map((g) => (
            <option key={g.gp_id} value={g.gp_id}>
              {fmtName(g.gp_name_en, g.gp_name_or)}
            </option>
          ))}
        </select>
      </div>

      {showVillageSelect && (
        <div className="ks-field">
          <label>{t("app.village")}</label>
          <select
            value={selectedVillage?.village_id || ""}
            onChange={(e) => {
              const v = villages.find((x) => String(x.village_id) === e.target.value);
              setSelectedVillage(v || null);
            }}
            disabled={!selectedGpId}
          >
            <option value="">
              {loadingCascade?.villages ? t("app.loading") : t("app.selectVillage")}
            </option>
            {villages.map((v) => (
              <option key={v.village_id} value={v.village_id}>
                {fmtName(v.village_name_en, v.village_name_or)}
              </option>
            ))}
          </select>
        </div>
      )}
    </div>
  );
}
