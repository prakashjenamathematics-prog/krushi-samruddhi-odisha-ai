import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Globe, ShieldCheck, ArrowLeft } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { ErrorBanner, Modal, PasswordInput } from "../components/UI";

export default function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { login, language, switchLanguage, notify } = useApp();
  const isOr = language === "or";

  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [resetOpen, setResetOpen] = useState(false);
  const [resetEmail, setResetEmail] = useState("");
  const [resetMessage, setResetMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!identifier.trim() || !password) {
      setError(t("auth.invalidCredentials"));
      return;
    }
    try {
      setSubmitting(true);
      await login(identifier.trim(), password, remember);
      notify(isOr ? "ସଫଳତାର ସହ ଲଗ୍ ଇନ୍ ହୋଇଛି" : "Welcome to Krushi Samruddhi Odisha AI");
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.message || t("auth.invalidCredentials"));
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetSubmit = async (e) => {
    e.preventDefault();
    try {
      const resp = await api.post("/auth/forgot-password", { email: resetEmail });
      setResetMessage(resp.data?.message || "Request logged.");
    } catch (err) {
      setResetMessage(err.response?.data?.message || "Unable to submit request.");
    }
  };

  return (
    <div className="ks-login-page">
      <div className="ks-sambalpuri-border ks-login-trim-top" aria-hidden="true" />
      <div className="ks-login-sambalpuri-frame">
        <span className="ks-lf-edge ks-lf-top" aria-hidden="true" />
        <span className="ks-lf-edge ks-lf-bottom" aria-hidden="true" />
        <span className="ks-lf-edge ks-lf-left" aria-hidden="true" />
        <span className="ks-lf-edge ks-lf-right" aria-hidden="true" />
        <span className="ks-lf-corner ks-lf-tl" aria-hidden="true" />
        <span className="ks-lf-corner ks-lf-tr" aria-hidden="true" />
        <span className="ks-lf-corner ks-lf-bl" aria-hidden="true" />
        <span className="ks-lf-corner ks-lf-br" aria-hidden="true" />
        <div className="ks-login-split">
        {/* Left: Editorial Odisha Farmland Visual & Institutional Identity */}
        <div
          className="ks-login-photo"
          style={{ backgroundImage: "url('/images/odisha-rural-farmland.jpg')" }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <div className="ks-brand-emblem ks-brand-logo-badge">
              <img src="/krushi-logo-transparent.png" alt="Krushi Samruddhi Odisha Logo" />
            </div>
            <div>
              <span className="ks-govt-tag" style={{ color: "#f3dfb0" }}>{t("app.govt")}</span>
              <strong style={{ fontSize: "16px", color: "#ffffff" }}>{t("app.title")}</strong>
            </div>
          </div>

          <div>
            <h1 className="ks-editorial-title" style={{ color: "#ffffff", fontSize: "28px", lineHeight: 1.22 }}>
              {isOr
                ? "ଓଡ଼ିଶାର ପ୍ରତ୍ୟେକ ଗ୍ରାମ ପାଇଁ ସ୍ମାର୍ଟ କୃଷି ଓ ପାଣିପାଗ ସହାୟତା"
                : "Village-Level Agricultural Intelligence Across All 30 Odisha Districts"}
            </h1>
            <p style={{ color: "#dceae2", fontSize: "13.5px", marginTop: "10px", lineHeight: 1.55 }}>
              {isOr
                ? "କୃଷି ଅଧିକାରୀ, ଗବେଷକ ଏବଂ ପ୍ରଶାସକଙ୍କ ପାଇଁ ସୁରକ୍ଷିତ ପରିଚାଳନା ପୋର୍ଟାଲ।"
                : "Authorized gateway for Agricultural Officers, Researchers, and District Administrators."}
            </p>
            <div
              style={{
                display: "flex",
                gap: "14px",
                marginTop: "18px",
                paddingTop: "14px",
                borderTop: "1px solid rgba(255,255,255,0.22)",
                fontSize: "12px",
                color: "#f3dfb0",
                fontWeight: 600,
              }}
            >
              <span>30 {isOr ? "ଜିଲ୍ଲା" : "Districts"}</span>
              <span>•</span>
              <span>314 {isOr ? "ବ୍ଲକ" : "Blocks"}</span>
              <span>•</span>
              <span>50,000+ {isOr ? "ଗ୍ରାମ" : "Villages"}</span>
            </div>
          </div>
        </div>

        {/* Right: Clean Institutional Sign-In Form */}
        <div className="ks-login-form-pane">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "22px" }}>
            <button
              type="button"
              className="ks-btn ks-btn-secondary ks-btn-sm"
              onClick={() => navigate("/")}
            >
              <ArrowLeft size={14} />
              <span>{t("landing.backHome")}</span>
            </button>

            <div className="ks-lang-switch">
              <Globe size={14} style={{ marginLeft: "4px" }} />
              <button
                type="button"
                className={language === "or" ? "active" : ""}
                onClick={() => switchLanguage("or")}
              >
                ଓଡ଼ିଆ
              </button>
              <button
                type="button"
                className={language === "en" ? "active" : ""}
                onClick={() => switchLanguage("en")}
              >
                EN
              </button>
            </div>
          </div>

          <span className="ks-section-kicker">{isOr ? "ଅଧିକାରୀ ପ୍ରବେଶ" : "OFFICIAL ACCESS"}</span>
          <h2 className="ks-editorial-title" style={{ fontSize: "24px", marginTop: "4px", marginBottom: "4px" }}>
            {t("auth.welcomeTitle")}
          </h2>
          <p style={{ fontSize: "13.5px", color: "#64776d", marginBottom: "20px" }}>
            {t("auth.welcomeSubtitle")}
          </p>

          <ErrorBanner message={error} onDismiss={() => setError("")} />

          <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "15px" }}>
            <div className="ks-field">
              <label htmlFor="ks-login-user">{t("auth.usernameOrEmail")}</label>
              <input
                id="ks-login-user"
                type="text"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder={t("auth.usernamePlaceholder")}
                required
                autoComplete="username"
              />
            </div>

            <PasswordInput
              id="ks-login-pw"
              label={t("auth.password")}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={t("auth.passwordPlaceholder")}
              required
            />

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "13px" }}>
              <label style={{ display: "flex", alignItems: "center", gap: "7px", cursor: "pointer", color: "#465a50" }}>
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                />
                <span>{t("auth.rememberMe")}</span>
              </label>
              <button
                type="button"
                style={{ background: "none", border: 0, color: "#0f3b2a", fontWeight: 700 }}
                onClick={() => {
                  setResetMessage("");
                  setResetOpen(true);
                }}
              >
                {t("auth.forgotPassword")}
              </button>
            </div>

            <button type="submit" className="ks-btn ks-btn-primary" disabled={submitting} style={{ marginTop: "4px" }}>
              <ShieldCheck size={17} />
              <span>{submitting ? t("auth.signingIn") : t("auth.signInBtn")}</span>
            </button>
          </form>
        </div>
      </div>
      </div>

      <Modal open={resetOpen} title={t("auth.resetTitle")} onClose={() => setResetOpen(false)}>
        <p style={{ fontSize: "13px", color: "#465a50", marginBottom: "14px" }}>
          {t("auth.resetSubtitle")}
        </p>
        <form onSubmit={handleResetSubmit} style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          <div className="ks-field">
            <label>Email</label>
            <input
              type="email"
              value={resetEmail}
              onChange={(e) => setResetEmail(e.target.value)}
              placeholder="name@krushiodisha.in"
              required
            />
          </div>
          {resetMessage && <div className="ks-info-banner">{resetMessage}</div>}
          <button type="submit" className="ks-btn ks-btn-primary">{t("auth.sendReset")}</button>
        </form>
      </Modal>
      <div className="ks-sambalpuri-border ks-login-trim-bottom" aria-hidden="true" />
    </div>
  );
}
