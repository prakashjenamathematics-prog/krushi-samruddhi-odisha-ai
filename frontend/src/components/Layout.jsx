import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  AlertTriangle,
  BarChart3,
  CloudSun,
  Database,
  Globe,
  Home,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  MapPin,
  ScanSearch,
  ShieldCheck,
  Thermometer,
  TrendingUp,
  User,
  Wind,
} from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { RoleBadge } from "./UI";
import Footer from "./Footer";
import SathiWidget from "./SathiWidget";

export default function Layout() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { user, logout, language, switchLanguage, selectedVillage, selectedDistrictId, toast } = useApp();
  const isOr = language === "or";
  const [headerWeather, setHeaderWeather] = useState(null);

  const isOfficial = user && ["Administrator", "Agricultural Officer", "Researcher"].includes(user.role_name);
  const isAdminOrOfficer = user && ["Administrator", "Agricultural Officer"].includes(user.role_name);
  const isAdmin = user && user.role_name === "Administrator";

  useEffect(() => {
    let active = true;
    const pullLiveChip = () => {
      const q = selectedVillage?.village_id
        ? `?village_id=${selectedVillage.village_id}`
        : selectedDistrictId
        ? `?district_id=${selectedDistrictId}`
        : "";
      api
        .get(`/weather/live${q}`)
        .then((r) => {
          if (active && r.data?.status === "success") {
            setHeaderWeather(r.data.current);
          }
        })
        .catch(() => {});
    };
    pullLiveChip();
    const id = setInterval(pullLiveChip, 60000);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [selectedVillage?.village_id, selectedDistrictId]);

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const publicNavItems = [
    { to: "/", label: isOr ? "ମୁଖ୍ୟ ପୃଷ୍ଠା" : "Home", icon: Home, end: true },
    { to: "/weather", label: t("nav.weather"), icon: CloudSun },
    { to: "/disease-detection", label: t("nav.diseaseDetection"), icon: ScanSearch },
    { to: "/yield-prediction", label: t("nav.yieldAndRl"), icon: TrendingUp },
    { to: "/risk-alerts", label: t("nav.riskAlerts"), icon: AlertTriangle },
    { to: "/gis-map", label: t("nav.gisMap"), icon: MapIcon },
    { to: "/village-explorer", label: t("nav.villageExplorer"), icon: MapPin },
  ];

  const officialNavItems = [];
  if (isOfficial) {
    officialNavItems.push({ to: "/dashboard", label: t("nav.dashboard"), icon: LayoutDashboard });
  }
  if (isAdminOrOfficer) {
    officialNavItems.push({ to: "/administrative-data", label: t("nav.adminData"), icon: Database });
  }
  if (isOfficial) {
    officialNavItems.push({ to: "/reports", label: t("nav.reports"), icon: BarChart3 });
  }
  if (isAdmin) {
    officialNavItems.push({ to: "/administration", label: t("nav.administration"), icon: ShieldCheck });
  }

  return (
    <div className="ks-shell">
      <div className="ks-header-wrap">
        <div className="ks-ikat-ribbon" />

        {/* Main Institutional Header */}
        <header className="ks-topbar">
          <div className="ks-topbar-left">
            <div className="ks-brand-trigger" onClick={() => navigate("/")}>
              <div className="ks-brand-emblem ks-brand-logo-badge">
                <img src="/krushi-logo-transparent.png" alt="Krushi Samruddhi Odisha Logo" />
              </div>
              <div>
                <span className="ks-govt-tag">{t("app.govt")}</span>
                <strong className="ks-brand-title">{t("app.title")}</strong>
              </div>
            </div>
          </div>

          <div className="ks-topbar-right">
            {headerWeather && (
              <button
                type="button"
                className="ks-village-pill"
                onClick={() => navigate("/weather")}
                title={t("weather.title")}
              >
                <Thermometer size={14} />
                <span>{headerWeather.temperature}°C</span>
                <span style={{ opacity: 0.45 }}>•</span>
                <Wind size={13} />
                <span>{headerWeather.wind_speed} km/h</span>
              </button>
            )}

            {selectedVillage && (
              <button
                type="button"
                className="ks-village-pill"
                onClick={() => navigate("/village-explorer")}
              >
                <MapPin size={13} />
                <span>
                  {isOr && selectedVillage.village_name_or
                    ? selectedVillage.village_name_or
                    : selectedVillage.village_name_en}
                </span>
              </button>
            )}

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

            {user && (
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <RoleBadge role={user.role_name} />
                <button
                  type="button"
                  className="ks-btn ks-btn-secondary ks-btn-sm"
                  onClick={() => navigate("/profile")}
                  title={t("nav.profile")}
                >
                  <User size={15} />
                </button>
                <button
                  type="button"
                  className="ks-btn ks-btn-secondary ks-btn-sm"
                  onClick={handleLogout}
                  title={t("app.logout")}
                >
                  <LogOut size={15} />
                </button>
              </div>
            )}
          </div>
        </header>

        {/* Clean 1-Click Horizontal Navigation Strip (Zero Sidebar) */}
        <nav className="ks-subnav-bar" aria-label="Primary Navigation">
          <div className="ks-subnav-inner">
            {publicNavItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) => `ks-subnav-link ${isActive ? "active" : ""}`}
                >
                  <Icon size={15} />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}

            {officialNavItems.length > 0 && <span className="ks-subnav-divider" />}

            {officialNavItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) => `ks-subnav-link ${isActive ? "active" : ""}`}
                >
                  <Icon size={15} />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </div>
        </nav>
      </div>

      {toast && <div className={`ks-toast ks-toast-${toast.type}`}>{toast.message}</div>}

      <main className="ks-content">
        <Outlet />
      </main>

      {/* Global Agricultural Assistant Docked Cleanly Above Footer */}
      <SathiWidget />

      <Footer />
    </div>
  );
}
