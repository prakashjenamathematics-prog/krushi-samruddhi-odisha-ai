import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Leaf, Lock, PhoneCall } from "lucide-react";
import { useApp } from "../context/AppContext";

export default function Footer() {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { user } = useApp();

  const isOfficial = user && ["Administrator", "Agricultural Officer", "Researcher"].includes(user.role_name);

  return (
    <footer className="ks-footer" role="contentinfo">
      {/* Authentic Red & Black Odisha Sambalpuri Pasapalli & Phula Handloom Border */}
      <div className="ks-sambalpuri-border" aria-hidden="true" />

      <div className="ks-footer-main">
        {/* Left Section: Language-Specific Brand Identity */}
        <div className="ks-footer-col ks-footer-brand-col">
          <div className="ks-footer-brand-row">
            <span className="ks-footer-leaf-icon" aria-hidden="true">
              <Leaf size={16} />
            </span>
            <strong>
              {isOr ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI" : "Krushi Samruddhi Odisha AI"}
            </strong>
          </div>
          <p className="ks-footer-tagline">
            {isOr
              ? "ଓଡ଼ିଶା ପାଇଁ AI-ଚାଳିତ ସ୍ମାର୍ଟ କୃଷି ପ୍ଲାଟଫର୍ମ"
              : "AI-Powered Smart Agriculture for Odisha"}
          </p>
        </div>

        {/* Center Section: Dedicated Language-Specific Screen Routes */}
        <nav
          className="ks-footer-col ks-footer-links-col"
          aria-label={isOr ? "ଫୁଟର୍ ସୂଚନା ଲିଙ୍କ୍" : "Footer Information Links"}
        >
          <Link to="/about" className="ks-footer-link">
            {isOr ? "ଆମ ବିଷୟରେ" : "About"}
          </Link>
          <span className="ks-sambalpuri-dot" aria-hidden="true" />
          <Link to="/privacy-policy" className="ks-footer-link">
            {isOr ? "ଗୋପନୀୟତା ନୀତି" : "Privacy Policy"}
          </Link>
          <span className="ks-sambalpuri-dot" aria-hidden="true" />
          <Link to="/terms" className="ks-footer-link">
            {isOr ? "ନିୟମ ଓ ସର୍ତ୍ତାବଳୀ" : "Terms & Conditions"}
          </Link>
          <span className="ks-sambalpuri-dot" aria-hidden="true" />
          <Link to="/contact" className="ks-footer-link">
            {isOr ? "ଯୋଗାଯୋଗ" : "Contact"}
          </Link>
        </nav>

        {/* Right Section: Language-Specific Odisha Agricultural Support */}
        <div className="ks-footer-col ks-footer-support-col">
          <span className="ks-footer-support-heading">
            {isOr ? "ଓଡ଼ିଶା କୃଷି ସହାୟତା" : "Odisha Agricultural Support"}
          </span>
          <div className="ks-footer-helpline">
            <PhoneCall size={14} aria-hidden="true" />
            <span>
              {isOr ? "କୃଷକ ହେଲ୍ପଲାଇନ୍ (ଆମ କୃଷି):" : "Farmer Helpline:"}{" "}
              <strong>155333</strong>
            </span>
          </div>
        </div>
      </div>

      {/* Thin Symmetrically Aligned Bottom Footer Bar */}
      <div className="ks-footer-bottom">
        <div className="ks-footer-bottom-inner">
          <span className="ks-footer-bottom-left">
            {isOr
              ? "© ୨୦୨୬ କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI। ସର୍ବସ୍ୱତ୍ୱ ସଂରକ୍ଷିତ।"
              : "© 2026 Krushi Samruddhi Odisha AI. All Rights Reserved."}
          </span>

          <span className="ks-footer-bottom-center">
            <span className="ks-sambalpuri-diamond" aria-hidden="true" />
            <span>
              {isOr
                ? "ସ୍ମାର୍ଟ ଓ ସ୍ଥାୟୀ କୃଷି ପାଇଁ ନିର୍ମିତ"
                : "Built for Smart & Sustainable Agriculture"}
            </span>
            <span className="ks-sambalpuri-diamond" aria-hidden="true" />
          </span>

          <div className="ks-footer-bottom-right">
            <Link
              to={isOfficial ? "/dashboard" : "/admin/login"}
              className="ks-footer-admin-link"
              aria-label={
                isOfficial
                  ? isOr
                    ? "ପ୍ରଶାସନ ପୋର୍ଟାଲ ଖୋଲନ୍ତୁ"
                    : "Open Admin Portal"
                  : isOr
                  ? "ପ୍ରଶାସନ ଲଗ୍ ଇନ୍"
                  : "Admin Login"
              }
            >
              <Lock size={12} aria-hidden="true" />
              <span>
                {isOfficial
                  ? isOr
                    ? "ପ୍ରଶାସନ ପୋର୍ଟାଲ"
                    : "Admin Portal"
                  : isOr
                  ? "ପ୍ରଶାସନ ଲଗ୍ ଇନ୍"
                  : "Admin Login"}
              </span>
            </Link>
          </div>
        </div>
      </div>

      {/* Bottom Edge Red & Black Sambalpuri Pasapalli Handloom Frame */}
      <div className="ks-sambalpuri-border" aria-hidden="true" />
    </footer>
  );
}
