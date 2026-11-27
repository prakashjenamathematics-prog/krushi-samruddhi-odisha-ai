import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { ArrowLeft, Globe } from "lucide-react";
import { useApp } from "../context/AppContext";

export default function StandaloneScreenLayout({ screenLabelEn, screenLabelOr, children }) {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();
  const { language, switchLanguage, toast } = useApp();

  return (
    <div className="ks-standalone-shell">
      {/* Top Red & Black Sambalpuri Pasapalli Border */}
      <div className="ks-sambalpuri-border" aria-hidden="true" />

      {/* Minimal Dedicated Screen Header (Independent of Home Dashboard) */}
      <header className="ks-standalone-header">
        <div className="ks-standalone-header-inner">
          <div className="ks-standalone-brand" onClick={() => navigate("/")}>
            <div className="ks-brand-emblem ks-brand-logo-badge">
              <img src="/krushi-logo-transparent.png" alt="Krushi Samruddhi Odisha Logo" />
            </div>
            <div>
              <span className="ks-govt-tag">
                {isOr ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI" : "Krushi Samruddhi Odisha AI"}
              </span>
              <strong className="ks-brand-title">
                {isOr ? screenLabelOr : screenLabelEn}
              </strong>
            </div>
          </div>

          <div className="ks-standalone-actions">
            <div className="ks-lang-switch" role="group" aria-label="Language Switcher">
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

            <Link to="/" className="ks-btn ks-btn-secondary ks-btn-sm" style={{ textDecoration: "none" }}>
              <ArrowLeft size={14} />
              <span>{isOr ? "ମୁଖ୍ୟ ପୃଷ୍ଠା" : "Back to Home"}</span>
            </Link>
          </div>
        </div>
      </header>

      {toast && <div className={`ks-toast ks-toast-${toast.type}`}>{toast.message}</div>}

      <main className="ks-standalone-main">{children}</main>

      {/* Minimal Standalone Screen Footer */}
      <footer className="ks-standalone-footer">
        <div className="ks-standalone-footer-inner">
          <span>
            {isOr
              ? "© ୨୦୨୬ କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI। ସର୍ବସ୍ୱତ୍ୱ ସଂରକ୍ଷିତ।"
              : "© 2026 Krushi Samruddhi Odisha AI. All Rights Reserved."}
          </span>
          <Link to="/" className="ks-footer-link">
            {isOr ? "← ମୁଖ୍ୟ ପୃଷ୍ଠାକୁ ଫେରନ୍ତୁ" : "← Return to Portal Home"}
          </Link>
        </div>
        <div className="ks-sambalpuri-border" aria-hidden="true" />
      </footer>
    </div>
  );
}
