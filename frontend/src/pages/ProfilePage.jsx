import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Save, KeyRound, LogOut } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { ErrorBanner, PasswordInput, RoleBadge } from "../components/UI";

export default function ProfilePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, refreshProfile, switchLanguage, logout, districts, notify } = useApp();

  const [form, setForm] = useState({
    full_name: "",
    full_name_or: "",
    email: "",
    phone: "",
    preferred_language: "or",
    notifications_enabled: true,
    district_id: "",
  });

  const [pwForm, setPwForm] = useState({
    current_password: "",
    new_password: "",
  });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user) {
      setForm({
        full_name: user.full_name || "",
        full_name_or: user.full_name_or || "",
        email: user.email || "",
        phone: user.phone || "",
        preferred_language: user.preferred_language || "or",
        notifications_enabled: Boolean(user.notifications_enabled),
        district_id: user.district_id || "",
      });
    }
  }, [user]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    try {
      setSaving(true);
      setError("");
      await api.put("/auth/profile", form);
      switchLanguage(form.preferred_language);
      await refreshProfile();
      notify("Profile settings updated.");
    } catch (err) {
      setError(err.response?.data?.message || "Failed to update profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    try {
      setError("");
      await api.post("/auth/change-password", pwForm);
      setPwForm({ current_password: "", new_password: "" });
      notify("Password updated successfully.");
    } catch (err) {
      setError(err.response?.data?.message || "Password change failed.");
    }
  };

  if (!user) return null;

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("profile.title")}</h2>
          <p>{t("profile.subtitle")}</p>
        </div>
        <button
          type="button"
          className="ks-btn ks-btn-danger"
          onClick={async () => {
            await logout();
            navigate("/login");
          }}
        >
          <LogOut size={16} />
          <span>{t("app.logout")}</span>
        </button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="ks-grid-2">
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{user.username}</h3>
            <RoleBadge role={user.role_name} />
          </div>

          <form onSubmit={handleSaveProfile} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <div className="ks-field">
              <label>{t("profile.roleLocked")}</label>
              <input type="text" value={user.role_name} disabled />
            </div>

            <div className="ks-form-grid">
              <div className="ks-field">
                <label>{t("profile.fullName")}</label>
                <input
                  type="text"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  required
                />
              </div>
              <div className="ks-field">
                <label>{t("app.odiaName")}</label>
                <input
                  type="text"
                  value={form.full_name_or}
                  onChange={(e) => setForm({ ...form, full_name_or: e.target.value })}
                />
              </div>
            </div>

            <div className="ks-form-grid">
              <div className="ks-field">
                <label>{t("profile.email")}</label>
                <input
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  required
                />
              </div>
              <div className="ks-field">
                <label>{t("profile.phone")}</label>
                <input
                  type="text"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
            </div>

            <div className="ks-form-grid">
              <div className="ks-field">
                <label>{t("profile.preferredLang")}</label>
                <select
                  value={form.preferred_language}
                  onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}
                >
                  <option value="or">ଓଡ଼ିଆ (Odia — Primary)</option>
                  <option value="en">English</option>
                </select>
              </div>
              <div className="ks-field">
                <label>{t("app.district")}</label>
                <select
                  value={form.district_id || ""}
                  onChange={(e) => setForm({ ...form, district_id: e.target.value })}
                >
                  <option value="">{t("app.selectDistrict")}</option>
                  {districts.map((d) => (
                    <option key={d.district_id} value={d.district_id}>{d.district_name_en}</option>
                  ))}
                </select>
              </div>
            </div>

            <label style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "13.5px" }}>
              <input
                type="checkbox"
                checked={form.notifications_enabled}
                onChange={(e) => setForm({ ...form, notifications_enabled: e.target.checked })}
              />
              <span>{t("profile.notifications")}</span>
            </label>

            <button type="submit" className="ks-btn ks-btn-primary" disabled={saving}>
              <Save size={16} />
              <span>{t("app.save")}</span>
            </button>
          </form>
        </div>

        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("profile.changePasswordTitle")}</h3>
          </div>
          <form onSubmit={handleChangePassword} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <PasswordInput
              id="curr-pw"
              label={t("profile.currentPassword")}
              value={pwForm.current_password}
              onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
              required
            />
            <PasswordInput
              id="new-pw"
              label={t("profile.newPassword")}
              value={pwForm.new_password}
              onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
              autoComplete="new-password"
              required
            />
            <button type="submit" className="ks-btn ks-btn-primary">
              <KeyRound size={16} />
              <span>{t("profile.updatePasswordBtn")}</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
