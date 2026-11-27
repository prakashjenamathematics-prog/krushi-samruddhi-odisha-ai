import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import "./i18n";
import "./App.css";
import { AppProvider, useApp } from "./context/AppContext";
import Layout from "./components/Layout";
import SplashScreen from "./components/SplashScreen";
import { LoadingState } from "./components/UI";

import LandingHubPage from "./pages/LandingHubPage";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import AdminDataPage from "./pages/AdminDataPage";
import VillageExplorerPage from "./pages/VillageExplorerPage";
import GisMapPage from "./pages/GisMapPage";
import WeatherPage from "./pages/WeatherPage";
import RiskAlertsPage from "./pages/RiskAlertsPage";
import YieldAndRlPage from "./pages/YieldAndRlPage";
import DiseaseDetectionPage from "./pages/DiseaseDetectionPage";
import ReportsPage from "./pages/ReportsPage";
import ProfilePage from "./pages/ProfilePage";
import AdministrationPage from "./pages/AdministrationPage";
import AboutPage from "./pages/AboutPage";
import PrivacyPolicyPage from "./pages/PrivacyPolicyPage";
import TermsPage from "./pages/TermsPage";
import ContactPage from "./pages/ContactPage";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [pathname]);
  return null;
}

function RoleRoute({ children, allowedRoles }) {
  const { user, authLoading } = useApp();
  if (authLoading) {
    return (
      <div style={{ minHeight: "60vh", display: "flex", alignItems: "center", justifyContent: "center" }}>
        <LoadingState />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/admin/login" replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role_name)) {
    return <Navigate to="/" replace />;
  }
  return children;
}

function AppRoutes() {
  const { user, authLoading } = useApp();

  return (
    <Routes>
      <Route
        path="/login"
        element={!authLoading && user ? <Navigate to="/" replace /> : <LoginPage />}
      />
      <Route
        path="/admin/login"
        element={!authLoading && user ? <Navigate to="/" replace /> : <LoginPage />}
      />

      {/* Dedicated Standalone Institutional & Support Screens (Separate from Home Shell) */}
      <Route path="/about" element={<AboutPage />} />
      <Route path="/privacy-policy" element={<PrivacyPolicyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/contact" element={<ContactPage />} />

      {/* Open Public Farmer Platform — ZERO Login Required, NO Sidebar */}
      <Route path="/" element={<Layout />}>
        <Route index element={<LandingHubPage />} />
        <Route path="weather" element={<WeatherPage />} />
        <Route path="disease-detection" element={<DiseaseDetectionPage />} />
        <Route path="yield-prediction" element={<YieldAndRlPage />} />
        <Route path="risk-alerts" element={<RiskAlertsPage />} />
        <Route path="gis-map" element={<GisMapPage />} />
        <Route path="village-explorer" element={<VillageExplorerPage />} />

        {/* Authorized Official / Governance Modules (Unlocked by Role) */}
        <Route
          path="dashboard"
          element={
            <RoleRoute allowedRoles={["Administrator", "Agricultural Officer", "Researcher"]}>
              <DashboardPage />
            </RoleRoute>
          }
        />
        <Route
          path="administrative-data"
          element={
            <RoleRoute allowedRoles={["Administrator", "Agricultural Officer"]}>
              <AdminDataPage />
            </RoleRoute>
          }
        />
        <Route
          path="reports"
          element={
            <RoleRoute allowedRoles={["Administrator", "Agricultural Officer", "Researcher"]}>
              <ReportsPage />
            </RoleRoute>
          }
        />
        <Route
          path="profile"
          element={
            <RoleRoute allowedRoles={["Administrator", "Agricultural Officer", "Researcher", "Farmer"]}>
              <ProfilePage />
            </RoleRoute>
          }
        />
        <Route
          path="administration"
          element={
            <RoleRoute allowedRoles={["Administrator"]}>
              <AdministrationPage />
            </RoleRoute>
          }
        />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  const [showSplash, setShowSplash] = useState(true);

  return (
    <AppProvider>
      {showSplash && <SplashScreen durationMs={5800} onComplete={() => setShowSplash(false)} />}
      <div className={`ks-app-stage ${showSplash ? "is-loading" : "is-revealed"}`}>
        <BrowserRouter>
          <ScrollToTop />
          <AppRoutes />
        </BrowserRouter>
      </div>
    </AppProvider>
  );
}
