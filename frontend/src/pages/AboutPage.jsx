import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  CloudSun,
  ScanSearch,
  TrendingUp,
  Map as MapIcon,
  AlertTriangle,
  MessageSquareHeart,
  Database,
  ArrowRight,
  PhoneCall,
} from "lucide-react";
import StandaloneScreenLayout from "../components/StandaloneScreenLayout";

export default function AboutPage() {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();

  const openSathiFromHome = () => {
    navigate("/");
    setTimeout(() => window.dispatchEvent(new CustomEvent("open-sathi")), 140);
  };

  const capabilities = [
    {
      num: "01",
      icon: CloudSun,
      tone: "tone-blue",
      titleEn: "Live Village Weather & Soil Telemetry",
      titleOr: "ଲାଇଭ୍ ଗ୍ରାମ ପାଣିପାଗ ଓ ମାଟି ତାପମାତ୍ରା",
      descEn:
        "Real-time air temperature, 0 cm soil surface temperature, wind speed, rainfall, and 7-day field spraying outlook for any Odisha village.",
      descOr:
        "ଓଡ଼ିଶାର ଯେକୌଣସି ଗ୍ରାମ ପାଇଁ ବର୍ତ୍ତମାନର ବାୟୁ ଓ ମାଟି ତାପମାତ୍ରା, ପବନ ବେଗ, ବର୍ଷା ଏବଂ ୭ ଦିନିଆ କୃଷି ପୂର୍ବାନୁମାନ।",
      to: "/weather",
    },
    {
      num: "02",
      icon: ScanSearch,
      tone: "tone-green",
      titleEn: "Crop Leaf Disease Screening",
      titleOr: "ପତ୍ର ରୋଗ ପରୀକ୍ଷା ଓ ପୋଷକ ଯୋଜନା",
      descEn:
        "Instant leaf photo screening with visual attention heatmaps, integrated pest guidance, and balanced fertilizer recovery plans.",
      descOr:
        "ପତ୍ର ଫଟୋ ଅପଲୋଡ୍ କରି ତୁରନ୍ତ ରୋଗ ଚିହ୍ନଟ, ଆକ୍ରାନ୍ତ ଅଂଶ ଦର୍ଶନ, ନିରାପଦ ଉପଚାର ଓ ସନ୍ତୁଳିତ ସାର ଯୋଜନା।",
      to: "/disease-detection",
    },
    {
      num: "03",
      icon: TrendingUp,
      tone: "tone-amber",
      titleEn: "Yield Estimation & Smart Irrigation",
      titleOr: "ଅମଳ ଆକଳନ ଓ ଜଳସେଚନ ପରାମର୍ଶ",
      descEn:
        "District-calibrated seasonal yield estimation paired with soil-moisture and rainfall-aware irrigation and NPK timing guidance.",
      descOr:
        "ଜିଲ୍ଲା ଆଧାରିତ ସମ୍ଭାବ୍ୟ ଅମଳ ଆକଳନ ସହ ମାଟିର ଆର୍ଦ୍ରତା ଓ ବର୍ଷା ଅନୁଯାୟୀ ଜଳସେଚନ ଓ ସାର ପ୍ରୟୋଗ ପରାମର୍ଶ।",
      to: "/yield-prediction",
    },
    {
      num: "04",
      icon: AlertTriangle,
      tone: "tone-red",
      titleEn: "All-Odisha Agro-Weather Risk Alerts",
      titleOr: "ସମସ୍ତ ୩୦ ଜିଲ୍ଲା କୃଷି ବିପଦ ସତର୍କତା",
      descEn:
        "Automated IMD/OUAT agro-meteorological threshold scanning across all 30 districts and village-level live risk advisories.",
      descOr:
        "ଓଡ଼ିଶାର ସମସ୍ତ ୩୦ ଜିଲ୍ଲା ଓ ଗ୍ରାମ ସ୍ତରରେ ଲାଇଭ୍ ପାଣିପାଗ ବିପଦ ଯାଞ୍ଚ ଏବଂ କୃଷି ଅଧିକାରୀଙ୍କ ସତର୍କତା।",
      to: "/risk-alerts",
    },
    {
      num: "05",
      icon: MapIcon,
      tone: "tone-green",
      titleEn: "Survey of India Odisha GIS Atlas",
      titleOr: "ସର୍ଭେ ଅଫ୍ ଇଣ୍ଡିଆ ଓଡ଼ିଶା GIS ମାନଚିତ୍ର",
      descEn:
        "Interactive EPSG:4326 district and village boundary exploration with one-tap GPS snapping to the nearest Odisha village.",
      descOr:
        "ଜିଲ୍ଲା ଓ ଗ୍ରାମ ସୀମା ମାନଚିତ୍ର ସହିତ GPS କିମ୍ବା କ୍ଲିକ୍ ମାଧ୍ୟମରେ ନିଜ ଗାଁର ସଠିକ୍ କୃଷି ତଥ୍ୟ ଦେଖନ୍ତୁ।",
      to: "/gis-map",
    },
    {
      num: "06",
      icon: MessageSquareHeart,
      tone: "tone-amber",
      titleEn: "SATHI Bilingual Agri Companion",
      titleOr: "ସାଥୀ ଦ୍ୱିଭାଷୀ କୃଷି ସହାୟକ",
      descEn:
        "Ask farming, crop calendar, fertilizer, mandi, or government scheme questions in natural Odia or English with location awareness.",
      descOr:
        "ନିଜ ଗ୍ରାମର ପାଣିପାଗ, ମାଟି, ଫସଲ କ୍ୟାଲେଣ୍ଡର, ରୋଗ ଓ ସରକାରୀ ଯୋଜନା ବିଷୟରେ ଓଡ଼ିଆ କିମ୍ବା ଇଂରାଜୀରେ ପଚାରନ୍ତୁ।",
      onClick: openSathiFromHome,
    },
  ];

  const dataSources = [
    {
      titleEn: "Survey of India & LGD Administrative Registry",
      titleOr: "ସର୍ଭେ ଅଫ୍ ଇଣ୍ଡିଆ ଏବଂ LGD ପ୍ରଶାସନିକ ତଥ୍ୟ",
      detailEn: "Verified EPSG:4326 Odisha district boundaries and 30-district to village hierarchy.",
      detailOr: "ଯାଞ୍ଚ ହୋଇଥିବା ଓଡ଼ିଶା ଜିଲ୍ଲା ସୀମା ଏବଂ ୩୦ ଜିଲ୍ଲାରୁ ଗ୍ରାମ ସ୍ତର ପର୍ଯ୍ୟନ୍ତ ପ୍ରଶାସନିକ ତଥ୍ୟ।",
    },
    {
      titleEn: "Open-Meteo Agro-Weather Telemetry",
      titleOr: "Open-Meteo କୃଷି ପାଣିପାଗ ସେନ୍ସର୍ ତଥ୍ୟ",
      detailEn: "Live village-coordinate temperature, humidity, wind, precipitation, and 0 cm soil temperature.",
      detailOr: "ଗ୍ରାମ ସ୍ଥାନାଙ୍କ ଅନୁଯାୟୀ ଲାଇଭ୍ ତାପମାତ୍ରା, ଆର୍ଦ୍ରତା, ପବନ, ବର୍ଷା ଏବଂ ମାଟି ତାପମାତ୍ରା।",
    },
    {
      titleEn: "ISRIC SoilGrids v2.0 & OUAT Agronomy",
      titleOr: "ISRIC SoilGrids v2.0 ଏବଂ OUAT କୃଷି ମାର୍ଗଦର୍ଶିକା",
      detailEn: "Regional soil pH, organic carbon, texture indicators, and Odisha seasonal crop calendars.",
      detailOr: "ଅଞ୍ଚଳଭିତ୍ତିକ ମାଟି pH, ଜୈବିକ ଅଙ୍ଗାରକ ଏବଂ ଓଡ଼ିଶା ଋତୁକାଳୀନ ଫସଲ କ୍ୟାଲେଣ୍ଡର।",
    },
    {
      titleEn: "Odisha Farmer Helpline & Civic Portals",
      titleOr: "ଓଡ଼ିଶା କୃଷକ ହେଲ୍ପଲାଇନ୍ ଓ ସରକାରୀ ସେବା",
      detailEn: "Direct linkage to Ama Krushi (155333), PMFBY (14447), and Odisha agricultural advisories.",
      detailOr: "ଆମ କୃଷି (155333), PMFBY ଫସଲ ବୀମା (14447) ଏବଂ ଓଡ଼ିଶା କୃଷି ପରାମର୍ଶ ସହ ସଂଯୋଗ।",
    },
  ];

  return (
    <StandaloneScreenLayout screenLabelEn="About Us" screenLabelOr="ଆମ ବିଷୟରେ">
      <div className="ks-info-page">

      {/* Editorial About Hero Banner */}
      <section
        className="ks-info-hero"
        style={{ backgroundImage: "url('/images/odisha-rural-farmland.jpg')" }}
      >
        <div className="ks-info-hero-inner">
          <span className="ks-info-kicker">
            {isOr ? "ଆମ ବିଷୟରେ • ଓଡ଼ିଶା ସ୍ମାର୍ଟ କୃଷି ପ୍ଲାଟଫର୍ମ" : "ABOUT US • SMART AGRICULTURE FOR ODISHA"}
          </span>
          <h1 className="ks-editorial-title">
            {isOr
              ? "ଓଡ଼ିଶାର ପ୍ରତ୍ୟେକ ଗ୍ରାମ ପାଇଁ ସ୍ମାର୍ଟ କୃଷି ନିଷ୍ପତ୍ତି ସହାୟତା"
              : "Village-Level Agricultural Intelligence Built for Every Corner of Odisha"}
          </h1>
          <p>
            {isOr
              ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI ହେଉଛି ଚାଷୀ, କୃଷି ଅଧିକାରୀ ଏବଂ ଗବେଷକଙ୍କ ପାଇଁ ଏକ ଖୋଲା, ଦ୍ୱିଭାଷୀ (ଓଡ଼ିଆ ଓ ଇଂରାଜୀ) କୃଷି ସହାୟତା ପ୍ଲାଟଫର୍ମ—ଯାହା ଲାଇଭ୍ ପାଣିପାଗ, GIS ମାନଚିତ୍ର, ପତ୍ର ରୋଗ ପରୀକ୍ଷା ଏବଂ ଫସଲ ପରାମର୍ଶକୁ ଗୋଟିଏ ସ୍ଥାନରେ ଏକତ୍ରିତ କରେ।"
              : "Krushi Samruddhi Odisha AI brings open, zero-login village weather, Survey of India GIS mapping, crop leaf health screening, yield & irrigation planning, and bilingual SATHI guidance together for Odisha farmers and agricultural officers."}
          </p>
        </div>
      </section>

      {/* Statewide Odisha Coverage Band */}
      <section className="ks-atlas-band" style={{ marginBottom: "24px" }}>
        <div className="ks-atlas-stat">
          <strong>30</strong>
          <span>{isOr ? "ଓଡ଼ିଶା ଜିଲ୍ଲା କଭରେଜ୍" : "Odisha Districts Covered"}</span>
        </div>
        <div className="ks-atlas-stat">
          <strong>314</strong>
          <span>{isOr ? "ବ୍ଲକ ସ୍ତରୀୟ ତଥ୍ୟ" : "Administrative Blocks"}</span>
        </div>
        <div className="ks-atlas-stat">
          <strong>6,794</strong>
          <span>{isOr ? "ଗ୍ରାମ ପଞ୍ଚାୟତ" : "Gram Panchayats"}</span>
        </div>
        <div className="ks-atlas-stat">
          <strong>50,000+</strong>
          <span>{isOr ? "ସଂଯୁକ୍ତ ଓଡ଼ିଶା ଗ୍ରାମ" : "Mapped Odisha Villages"}</span>
        </div>
      </section>

      {/* Core Platform Modules */}
      <div className="ks-section-rule">
        <span className="ks-section-kicker">
          {isOr ? "ପ୍ଲାଟଫର୍ମର ପ୍ରମୁଖ ସେବା" : "CORE PLATFORM CAPABILITIES"}
        </span>
      </div>

      <section className="ks-info-grid-3" style={{ marginBottom: "26px" }}>
        {capabilities.map((cap) => {
          const Icon = cap.icon;
          return (
            <article
              key={cap.num}
              className="ks-info-feature-card"
              onClick={() => (cap.onClick ? cap.onClick() : navigate(cap.to))}
            >
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "12px" }}>
                <div className={`ks-kpi-icon ${cap.tone}`} style={{ width: "40px", height: "40px" }}>
                  <Icon size={19} />
                </div>
                <span className="ks-tool-num">{cap.num}</span>
              </div>
              <h3>{isOr ? cap.titleOr : cap.titleEn}</h3>
              <p>{isOr ? cap.descOr : cap.descEn}</p>
              <span className="ks-info-card-cta">
                <span>{isOr ? "ସେବା ଖୋଲନ୍ତୁ" : "Explore Module"}</span>
                <ArrowRight size={14} />
              </span>
            </article>
          );
        })}
      </section>

      {/* Data & Scientific Foundations */}
      <div className="ks-section-rule">
        <span className="ks-section-kicker">
          {isOr ? "ବୈଜ୍ଞାନିକ ଓ ପ୍ରଶାସନିକ ତଥ୍ୟ ଉତ୍ସ" : "DATA & SCIENTIFIC FOUNDATIONS"}
        </span>
      </div>

      <section className="ks-card" style={{ marginBottom: "24px" }}>
        <div className="ks-info-grid-2">
          {dataSources.map((src, idx) => (
            <div key={idx} className="ks-info-source-item">
              <div className="ks-info-source-icon">
                <Database size={16} />
              </div>
              <div>
                <h4>{isOr ? src.titleOr : src.titleEn}</h4>
                <p>{isOr ? src.detailOr : src.detailEn}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Creator Spotlight Section */}
      <div className="ks-section-rule">
        <span className="ks-section-kicker">
          {isOr ? "ପ୍ଲାଟଫର୍ମ ନିର୍ମାତା" : "PLATFORM CREATOR"}
        </span>
      </div>

      <section className="ks-creator-card" style={{ marginBottom: "26px" }}>
        <div className="ks-creator-media">
          <img
            src="/images/creator.jpg"
            alt={isOr ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI ନିର୍ମାତା" : "Creator of Krushi Samruddhi Odisha AI"}
          />
        </div>

        <div className="ks-creator-body">
          <span className="ks-creator-role-badge">
            {isOr ? "ନିର୍ମାତା ଓ ମୁଖ୍ୟ ବିକାଶକାରୀ" : "Creator & Lead Developer"}
          </span>
          <h2 className="ks-editorial-title">
            {isOr
              ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI ର ପରିକଳ୍ପନା ଓ ନିର୍ମାଣ"
              : "Architecting Smart Agriculture for Every Village in Odisha"}
          </h2>
          <p className="ks-creator-sub">
            {isOr
              ? "MCA ପ୍ରମୁଖ ପ୍ରକଳ୍ପ • ଓଡ଼ିଶା କୃଷି ଓ ଗ୍ରାମ-ସ୍ତରୀୟ AI ପ୍ଲାଟଫର୍ମ"
              : "MCA Major Project • Krushi Samruddhi Odisha AI"}
          </p>
          <p className="ks-creator-bio">
            {isOr
              ? "ଓଡ଼ିଶାର ୩୦ଟି ଜିଲ୍ଲା ଓ ୫୦,୦୦୦+ ଗ୍ରାମର ଚାଷୀଙ୍କ ହାତରେ ସରଳ, ଲଗ୍ ଇନ୍ ବିହୀନ ଏବଂ ବୈଜ୍ଞାନିକ କୃଷି ସହାୟତା ପହଞ୍ଚାଇବା ଲକ୍ଷ୍ୟରେ ଏହି ପ୍ଲାଟଫର୍ମ ନିର୍ମିତ ହୋଇଛି। ଏଥିରେ ସର୍ଭେ ଅଫ୍ ଇଣ୍ଡିଆ GIS, ଲାଇଭ୍ ପାଣିପାଗ, ଡିପ୍ ଲର୍ଣ୍ଣିଂ ପତ୍ର ରୋଗ ପରୀକ୍ଷା, ଅମଳ ଓ ଜଳସେଚନ ମଡେଲ୍ ଏବଂ ଓଡ଼ିଆ-ପ୍ରଥମ ସାଥୀ AI କୁ ଏକତ୍ରିତ କରାଯାଇଛି।"
              : "Designed and engineered to bring accessible, zero-login agricultural decision intelligence to every village across Odisha's 30 districts. Built end-to-end combining Survey of India GIS boundaries, live weather and soil telemetry, dual-CNN crop leaf diagnostics, yield & irrigation planning, and the bilingual SATHI agricultural companion."}
          </p>

          <div className="ks-creator-tags">
            <span>{isOr ? "ଫୁଲ୍-ଷ୍ଟାକ୍ ଓ GIS" : "Full-Stack & GIS"}</span>
            <span>{isOr ? "AI ଓ ଡିପ୍ ଲର୍ଣ୍ଣିଂ" : "AI & Deep Learning"}</span>
            <span>{isOr ? "ଓଡ଼ିଶା କୃଷି ପ୍ରଯୁକ୍ତି" : "Odisha AgriTech"}</span>
            <span>{isOr ? "ଓଡ଼ିଆ ଭାଷା ସହାୟତା" : "Odia-First Design"}</span>
          </div>
        </div>
      </section>

      {/* Bottom Action Banner */}
      <section className="ks-info-cta-bar">
        <div>
          <h3>
            {isOr
              ? "କୃଷି ପରାମର୍ଶ କିମ୍ବା ସହାୟତା ଦରକାର କି?"
              : "Need Assistance for Your Village or Crop?"}
          </h3>
          <p>
            {isOr
              ? "ଆମ କୃଷି ହେଲ୍ପଲାଇନ୍ 155333 ରେ କଲ୍ କରନ୍ତୁ କିମ୍ବା ସିଧାସଳଖ ଯୋଗାଯୋଗ ପୃଷ୍ଠାକୁ ଯାଆନ୍ତୁ।"
              : "Call Ama Krushi Helpline 155333 or visit our Contact page for district and technical support."}
          </p>
        </div>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <button
            type="button"
            className="ks-btn ks-btn-primary"
            onClick={() => navigate("/contact")}
          >
            <PhoneCall size={15} />
            <span>{isOr ? "ଯୋଗାଯୋଗ କରନ୍ତୁ" : "Go to Contact"}</span>
          </button>
          <button
            type="button"
            className="ks-btn ks-btn-secondary"
            onClick={openSathiFromHome}
          >
            <span>{isOr ? "ସାଥୀ ସହ କଥା ହୁଅନ୍ତୁ" : "Ask SATHI"}</span>
          </button>
        </div>
      </section>
      </div>
    </StandaloneScreenLayout>
  );
}
