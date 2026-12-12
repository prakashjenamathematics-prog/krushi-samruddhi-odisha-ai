import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  CloudSun,
  ScanSearch,
  TrendingUp,
  AlertTriangle,
  Map as MapIcon,
  Sprout,
  LayoutDashboard,
  Database,
  BarChart3,
  ShieldCheck,
  Navigation,
  ArrowRight,
  PhoneCall,
  Calendar,
  Thermometer,
  Wind,
  CloudRain,
  MapPin,
} from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { LocationCascadeBar, StatusBadge } from "../components/UI";

const SEASONAL_CROPS = [
  { key: "Rice", emoji: "🌾", en: "Paddy / Rice", or: "ଧାନ", stageEn: "Harvest & Drying", stageOr: "ଅମଳ ଓ ଶୁଖାଇବା" },
  { key: "Moong(Green Gram)", emoji: "🌱", en: "Moong (Green Gram)", or: "ମୁଗ (ରବି)", stageEn: "Rabi Sowing Now", stageOr: "ରବି ବୁଣା ସମୟ" },
  { key: "Mustard", emoji: "🌼", en: "Mustard", or: "ସୋରିଷ", stageEn: "Rabi Sowing Now", stageOr: "ରବି ବୁଣା ସମୟ" },
  { key: "Potato", emoji: "🥔", en: "Potato", or: "ଆଳୁ", stageEn: "Ridge Planting", stageOr: "ହୁଡ଼ା ରୋପଣ" },
];

export default function LandingHubPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();
  const { user, selectedVillage, selectedDistrictId } = useApp();

  const [liveWeather, setLiveWeather] = useState(null);
  const [activeAlertCount, setActiveAlertCount] = useState(null);

  const isOfficial = user && ["Administrator", "Agricultural Officer", "Researcher"].includes(user.role_name);
  const isAdminOrOfficer = user && ["Administrator", "Agricultural Officer"].includes(user.role_name);
  const isAdmin = user && user.role_name === "Administrator";

  useEffect(() => {
    let active = true;
    const wQuery = selectedVillage?.village_id
      ? `/weather/live?village_id=${selectedVillage.village_id}&refresh=0`
      : selectedDistrictId
      ? `/weather/live?district_id=${selectedDistrictId}&refresh=0`
      : "/weather/live?refresh=0";

    Promise.all([
      api.get(wQuery).catch(() => ({ data: null })),
      api.get("/alerts?status=ACTIVE&summary_only=1").catch(() => ({ data: null })),
    ]).then(([wResp, aResp]) => {
      if (!active) return;
      if (wResp.data?.status === "success") {
        setLiveWeather(wResp.data);
      }
      if (aResp.data?.status === "success") {
        setActiveAlertCount(aResp.data.summary?.active_count ?? 0);
      }
    });

    return () => {
      active = false;
    };
  }, [selectedVillage?.village_id, selectedDistrictId]);

  const supportingTools = [
    {
      num: "01",
      key: "weather",
      title: t("landing.cardWeatherTitle"),
      desc: t("landing.cardWeatherDesc"),
      btn: t("landing.openWeather"),
      icon: CloudSun,
      tone: "blue",
      onClick: () => navigate("/weather"),
    },
    {
      num: "02",
      key: "yield",
      title: t("landing.cardYieldTitle"),
      desc: t("landing.cardYieldDesc"),
      btn: t("landing.openYield"),
      icon: TrendingUp,
      tone: "amber",
      onClick: () => navigate("/yield-prediction"),
    },
    {
      num: "03",
      key: "alerts",
      title: t("landing.cardAlertsTitle"),
      desc: t("landing.cardAlertsDesc"),
      btn: t("landing.openAlerts"),
      icon: AlertTriangle,
      tone: "red",
      badge: activeAlertCount !== null ? `${activeAlertCount} ${t("app.active")}` : null,
      onClick: () => navigate("/risk-alerts"),
    },
    {
      num: "04",
      key: "sathi",
      title: t("landing.cardSathiTitle"),
      desc: t("landing.cardSathiDesc"),
      btn: t("landing.openSathi"),
      icon: Sprout,
      tone: "green",
      onClick: () => window.dispatchEvent(new Event("open-sathi")),
    },
  ];

  const officialModules = [];
  if (isOfficial) {
    officialModules.push({
      key: "dashboard",
      title: t("nav.dashboard"),
      desc: t("landing.officialDashboardDesc"),
      icon: LayoutDashboard,
      onClick: () => navigate("/dashboard"),
    });
  }
  if (isAdminOrOfficer) {
    officialModules.push({
      key: "adminData",
      title: t("nav.adminData"),
      desc: t("landing.officialAdminDataDesc"),
      icon: Database,
      onClick: () => navigate("/administrative-data"),
    });
  }
  if (isOfficial) {
    officialModules.push({
      key: "reports",
      title: t("nav.reports"),
      desc: t("landing.officialReportsDesc"),
      icon: BarChart3,
      onClick: () => navigate("/reports"),
    });
  }
  if (isAdmin) {
    officialModules.push({
      key: "administration",
      title: t("nav.administration"),
      desc: t("landing.officialSystemDesc"),
      icon: ShieldCheck,
      onClick: () => navigate("/administration"),
    });
  }

  const cur = liveWeather?.current;
  const loc = liveWeather?.village;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "26px" }}>
      {/* Editorial Odisha Paddy Field Hero + Live Local Field Weather Card */}
      <section
        className="ks-farmer-hero"
        style={{ backgroundImage: "url('/images/odisha-paddy-hero.jpg')" }}
      >
        <div>
          <span
            style={{
              display: "inline-block",
              fontSize: "11.5px",
              fontWeight: 700,
              letterSpacing: "0.08em",
              color: "#f3dfb0",
              textTransform: "uppercase",
            }}
          >
            {t("app.govt")} • {t("landing.openAccessTag")}
          </span>
          <h1
            className="ks-editorial-title"
            style={{
              color: "#ffffff",
              fontSize: "34px",
              marginTop: "10px",
              lineHeight: 1.18,
            }}
          >
            {t("landing.heroTitle")}
          </h1>
          <p style={{ color: "#e6f0eb", fontSize: "14.5px", marginTop: "10px", maxWidth: "540px" }}>
            {t("landing.heroSubtitle")}
          </p>
          <div style={{ display: "flex", gap: "10px", marginTop: "20px", flexWrap: "wrap" }}>
            <button
              type="button"
              className="ks-btn"
              style={{ background: "#c68b22", color: "#ffffff", border: "1px solid #ae7717" }}
              onClick={() => navigate("/disease-detection")}
            >
              <ScanSearch size={16} />
              <span>{t("landing.openDisease")}</span>
            </button>
            <button
              type="button"
              className="ks-btn"
              style={{ background: "rgba(255,255,255,0.14)", color: "#ffffff", border: "1px solid rgba(255,255,255,0.38)" }}
              onClick={() => window.dispatchEvent(new Event("open-sathi"))}
            >
              <Sprout size={16} />
              <span>{t("landing.openSathi")}</span>
            </button>
          </div>
        </div>

        {cur && (
          <div className="ks-hero-weather-card" onClick={() => navigate("/weather")}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px" }}>
              <div>
                <strong style={{ fontSize: "14.5px", color: "#0f3b2a", display: "flex", alignItems: "center", gap: "5px" }}>
                  <MapPin size={14} color="#0f3b2a" />
                  <span>{isOr && loc?.village_name_or ? loc.village_name_or : loc?.village_name_en || "Odisha"}</span>
                </strong>
                <span style={{ fontSize: "11.5px", color: "#64776d" }}>
                  {isOr && loc?.district_name_or ? loc.district_name_or : loc?.district_name_en} •{" "}
                  {isOr ? cur.weather_condition_or : cur.weather_condition}
                </span>
              </div>
              <StatusBadge status={liveWeather.data_type} />
            </div>

            <div className="ks-hero-weather-grid">
              <div className="ks-hero-metric">
                <span>{t("weather.currentTemp")}</span>
                <strong><Thermometer size={14} color="#c68b22" /> {cur.temperature} °C</strong>
              </div>
              <div className="ks-hero-metric">
                <span>{t("weather.soilTemp")}</span>
                <strong><Sprout size={14} color="#0f3b2a" /> {cur.soil_temp_0cm_c ?? "—"} °C</strong>
              </div>
              <div className="ks-hero-metric">
                <span>{t("weather.wind")}</span>
                <strong><Wind size={14} color="#1d4ed8" /> {cur.wind_speed} km/h ({cur.wind_cardinal || "—"})</strong>
              </div>
              <div className="ks-hero-metric">
                <span>{t("weather.rainfall")}</span>
                <strong><CloudRain size={14} color="#1d4ed8" /> {cur.rain_live_mm ?? 0} mm • {cur.humidity}%</strong>
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Authentic Odisha Administrative Coverage Strip */}
      <section className="ks-atlas-band" aria-label="Odisha Administrative Coverage">
        <div className="ks-atlas-stat">
          <strong>30</strong>
          <span>{isOr ? "ଓଡ଼ିଶା ଜିଲ୍ଲା (ଲାଇଭ୍ ପାଣିପାଗ)" : "Odisha Districts Covered Live"}</span>
        </div>
        <div className="ks-atlas-stat">
          <strong>314</strong>
          <span>{isOr ? "ବ୍ଲକ (ସଠିକ୍ ତାଲିକା)" : "Administrative Blocks Mapped"}</span>
        </div>
        <div className="ks-atlas-stat">
          <strong>6,794</strong>
          <span>{isOr ? "ଗ୍ରାମ ପଞ୍ଚାୟତ" : "Gram Panchayats Indexed"}</span>
        </div>
        <div className="ks-atlas-stat">
          <strong>50,000+</strong>
          <span>{isOr ? "ସର୍ଭେ ଅଫ୍ ଇଣ୍ଡିଆ ଗ୍ରାମ ସୀମା" : "Villages with GIS Boundaries"}</span>
        </div>
      </section>

      {/* Village Selector Bar — Strict District -> Block -> GP -> Village */}
      <section className="ks-card" style={{ marginBottom: 0 }}>
        <div className="ks-card-header" style={{ marginBottom: "14px" }}>
          <div>
            <span className="ks-section-kicker">{isOr ? "ସ୍ଥାନ ଚୟନ" : "LOCATION CONTEXT"}</span>
            <h3 style={{ marginTop: "2px" }}>{t("landing.selectAreaTitle")}</h3>
            <span style={{ fontSize: "12.5px", color: "#64776d" }}>{t("landing.selectAreaSub")}</span>
          </div>
          {selectedVillage && (
            <button
              type="button"
              className="ks-btn ks-btn-secondary ks-btn-sm"
              onClick={() => navigate("/village-explorer")}
            >
              <Navigation size={14} />
              <span>{t("landing.viewVillageProfile")}</span>
            </button>
          )}
        </div>
        <LocationCascadeBar showVillageSelect />
      </section>

      {/* Asymmetric Editorial Services Showcase: 2 Photographic Spotlights + 4 Numbered Field Tools */}
      <section>
        <div className="ks-section-rule">
          <div>
            <span className="ks-section-kicker">{isOr ? "କୃଷକ ସେବା" : "FIELD SERVICES"}</span>
            <h2 className="ks-editorial-title" style={{ fontSize: "23px", color: "#102019", marginTop: "2px" }}>
              {t("landing.farmerServicesTitle")}
            </h2>
          </div>
        </div>

        {/* 2 Editorial Photo Spotlight Cards */}
        <div className="ks-spotlight-grid">
          <div className="ks-spotlight-card" onClick={() => navigate("/disease-detection")}>
            <div className="ks-spotlight-media">
              <img src="/images/odisha-leaf-inspection.jpg" alt="Odisha Farmer Inspecting Paddy Leaf" />
            </div>
            <div className="ks-spotlight-body">
              <div>
                <span className="ks-section-kicker">{isOr ? "ପତ୍ର ପରୀକ୍ଷା ଓ ସାର" : "LEAF HEALTH & FERTILIZER"}</span>
                <h3 className="ks-editorial-title" style={{ fontSize: "19px", marginTop: "4px", color: "#0f3b2a" }}>
                  {t("landing.cardDiseaseTitle")}
                </h3>
                <p style={{ fontSize: "13px", color: "#465a50", marginTop: "6px" }}>
                  {t("landing.cardDiseaseDesc")}
                </p>
              </div>
              <div style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "13.5px", fontWeight: 700, color: "#0f3b2a" }}>
                <span>{t("landing.openDisease")}</span>
                <ArrowRight size={15} />
              </div>
            </div>
          </div>

          <div className="ks-spotlight-card" onClick={() => navigate("/gis-map")}>
            <div className="ks-spotlight-media">
              <img src="/images/odisha-rural-farmland.jpg" alt="Coastal Odisha Agricultural Farmland Map" />
            </div>
            <div className="ks-spotlight-body">
              <div>
                <span className="ks-section-kicker">{isOr ? "ମାନଚିତ୍ର ଓ ଗ୍ରାମ ସୀମା" : "VILLAGE BOUNDARY ATLAS"}</span>
                <h3 className="ks-editorial-title" style={{ fontSize: "19px", marginTop: "4px", color: "#0f3b2a" }}>
                  {t("landing.cardMapTitle")}
                </h3>
                <p style={{ fontSize: "13px", color: "#465a50", marginTop: "6px" }}>
                  {t("landing.cardMapDesc")}
                </p>
              </div>
              <div style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "13.5px", fontWeight: 700, color: "#0f3b2a" }}>
                <span>{t("landing.openMap")}</span>
                <ArrowRight size={15} />
              </div>
            </div>
          </div>
        </div>

        {/* 4 Clean Numbered Field Tools */}
        <div className="ks-tool-grid">
          {supportingTools.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.key} className="ks-tool-card" onClick={item.onClick}>
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" }}>
                    <div className={`ks-kpi-icon tone-${item.tone}`}>
                      <Icon size={20} />
                    </div>
                    {item.badge ? <StatusBadge status={item.badge} /> : <span className="ks-tool-num">{item.num}</span>}
                  </div>
                  <h3 style={{ fontSize: "15.5px", fontWeight: 700, color: "#102019" }}>{item.title}</h3>
                  <p style={{ fontSize: "12.8px", color: "#465a50", marginTop: "5px" }}>{item.desc}</p>
                </div>
                <div style={{ display: "inline-flex", alignItems: "center", gap: "6px", fontSize: "13px", fontWeight: 700, color: "#0f3b2a" }}>
                  <span>{item.btn}</span>
                  <ArrowRight size={14} />
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* Odisha Seasonal Crop Calendar Strip */}
      <section>
        <div className="ks-section-rule">
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Calendar size={17} color="#0f3b2a" />
            <h2 className="ks-editorial-title" style={{ fontSize: "19px", color: "#102019" }}>
              {t("landing.seasonStripTitle")}
            </h2>
          </div>
        </div>
        <div className="ks-season-strip">
          {SEASONAL_CROPS.map((c) => (
            <button
              key={c.key}
              type="button"
              className="ks-crop-pill"
              onClick={() => navigate("/yield-prediction")}
            >
              <span className="ks-crop-emoji">{c.emoji}</span>
              <div>
                <strong style={{ display: "block", fontSize: "14px", color: "#102019" }}>
                  {isOr ? c.or : c.en}
                </strong>
                <span style={{ fontSize: "12px", color: "#465a50" }}>
                  {isOr ? c.stageOr : c.stageEn}
                </span>
              </div>
            </button>
          ))}
        </div>
      </section>

      {/* Farmer Field Support & SATHI Companion Banner */}
      <section className="ks-companion-banner">
        <img
          src="/images/odisha-farmer-advisory.jpg"
          alt="Odisha Farmer Checking Crop Advisory"
        />
        <div className="ks-companion-body">
          <span className="ks-section-kicker">{isOr ? "ଦ୍ୱିଭାଷୀ କୃଷି ସହାୟକ" : "ODIA & ENGLISH FIELD ADVISOR"}</span>
          <h3 className="ks-editorial-title" style={{ fontSize: "22px", color: "#0f3b2a" }}>
            {t("landing.companionTitle")}
          </h3>
          <p style={{ fontSize: "13.8px", color: "#465a50", maxWidth: "560px" }}>
            {t("landing.companionDesc")}
          </p>
          <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap", marginTop: "6px" }}>
            <button
              type="button"
              className="ks-btn ks-btn-primary"
              onClick={() => window.dispatchEvent(new Event("open-sathi"))}
            >
              <Sprout size={16} />
              <span>{t("landing.openSathi")}</span>
            </button>
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
                padding: "9px 14px",
                borderRadius: "10px",
                background: "#fdf6e7",
                border: "1px solid #eed7a7",
                fontSize: "13px",
                fontWeight: 700,
                color: "#7a510e",
              }}
            >
              <PhoneCall size={15} />
              <span>{t("landing.helplineLabel")}: 155333</span>
            </div>
          </div>
        </div>
      </section>

      {/* Role-Based Government & Official Access Section (Hidden for Farmers) */}
      {officialModules.length > 0 && (
        <section style={{ marginTop: "4px" }}>
          <div className="ks-section-rule">
            <div>
              <span className="ks-section-kicker">{isOr ? "ଅଧିକାରୀ ପୋର୍ଟାଲ" : "OFFICIAL GOVERNANCE"}</span>
              <h2 className="ks-editorial-title" style={{ fontSize: "20px", color: "#102019", marginTop: "2px" }}>
                {t("landing.officialToolsTitle")} ({t(`roles.${user.role_name}`, user.role_name)})
              </h2>
            </div>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(265px, 1fr))",
              gap: "14px",
            }}
          >
            {officialModules.map((mod) => {
              const Icon = mod.icon;
              return (
                <div
                  key={mod.key}
                  className="ks-card"
                  onClick={mod.onClick}
                  style={{
                    marginBottom: 0,
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    gap: "14px",
                  }}
                >
                  <div className="ks-kpi-icon tone-green">
                    <Icon size={20} />
                  </div>
                  <div style={{ flex: 1 }}>
                    <h3 style={{ fontSize: "15px", fontWeight: 700 }}>{mod.title}</h3>
                    <p style={{ fontSize: "12.5px", color: "#465a50", marginTop: "2px" }}>{mod.desc}</p>
                  </div>
                  <ArrowRight size={16} color="#0f3b2a" />
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
