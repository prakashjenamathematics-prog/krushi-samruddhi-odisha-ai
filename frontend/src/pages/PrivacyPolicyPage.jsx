import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { ShieldCheck, Lock, EyeOff, MapPin, Camera, Server, Mail } from "lucide-react";
import StandaloneScreenLayout from "../components/StandaloneScreenLayout";

export default function PrivacyPolicyPage() {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();

  const sections = [
    {
      id: "zero-login",
      icon: EyeOff,
      titleEn: "1. Zero-Login Open Farmer Access",
      titleOr: "୧. ଲଗ୍ ଇନ୍ ବିହୀନ ମୁକ୍ତ କୃଷକ ସେବା",
      bodyEn:
        "All farmer-facing modules—Live Weather, Crop Leaf Health Scan, Yield & Irrigation Guide, Agro-Weather Risk Alerts, GIS Map, Village Explorer, and the SATHI assistant—are accessible without creating an account. We do not ask farmers for Aadhaar numbers, bank credentials, or mandatory personal identity details.",
      bodyOr:
        "ସମସ୍ତ କୃଷକ ସେବା—ଲାଇଭ୍ ପାଣିପାଗ, ପତ୍ର ରୋଗ ପରୀକ୍ଷା, ଅମଳ ଓ ଜଳସେଚନ ପରାମର୍ଶ, କୃଷି ବିପଦ ସତର୍କତା, GIS ମାନଚିତ୍ର, ଗ୍ରାମ ଅନ୍ୱେଷଣ ଏବଂ ସାଥୀ ସହାୟକ—କୌଣସି ଲଗ୍ ଇନ୍ ବିନା ବ୍ୟବହାର କରାଯାଇପାରିବ। ଆମେ ଚାଷୀଙ୍କଠାରୁ ଆଧାର ନମ୍ବର, ବ୍ୟାଙ୍କ ତଥ୍ୟ କିମ୍ବା ବାଧ୍ୟତାମୂଳକ ବ୍ୟକ୍ତିଗତ ପରିଚୟ ମାଗୁନାହୁଁ।",
    },
    {
      id: "leaf-images",
      icon: Camera,
      titleEn: "2. Uploaded Crop Leaf Photographs",
      titleOr: "୨. ଅପଲୋଡ୍ ହୋଇଥିବା ପତ୍ର ଫଟୋର ସୁରକ୍ଷା",
      bodyEn:
        "Images uploaded to the Plant Leaf Disease Analyzer are processed solely to detect foliar health conditions, generate visual attention maps, and prepare management and nutrient recovery guidance. Non-leaf or personal photos are automatically screened out and rejected without building personal identity profiles.",
      bodyOr:
        "ପତ୍ର ରୋଗ ପରୀକ୍ଷା ପାଇଁ ଅପଲୋଡ୍ ହୋଇଥିବା ଫଟୋ କେବଳ ରୋଗ ଚିହ୍ନଟ, ଆକ୍ରାନ୍ତ ଅଂଶ ଦର୍ଶନ ଏବଂ କୃଷି ଉପଚାର ପରାମର୍ଶ ପ୍ରସ୍ତୁତ ପାଇଁ ବ୍ୟବହୃତ ହୁଏ। ପତ୍ର ନଥିବା କିମ୍ବା ବ୍ୟକ୍ତିଗତ ଫଟୋ ସ୍ୱୟଂଚାଳିତ ଭାବେ ବାଦ୍ ଦିଆଯାଏ।",
    },
    {
      id: "location-data",
      icon: MapPin,
      titleEn: "3. Village Selection & Optional GPS Coordinates",
      titleOr: "୩. ଗ୍ରାମ ଚୟନ ଏବଂ ଇଚ୍ଛାଧୀନ GPS ସ୍ଥାନାଙ୍କ",
      bodyEn:
        "When you select a District, Block, Gram Panchayat, Village, or tap the optional 'Use My GPS' button, coordinates are used only to snap to the nearest Odisha village and retrieve local weather, soil surface temperature, GIS boundaries, and district alerts. Your browser's GPS permission remains strictly under your control.",
      bodyOr:
        "ଆପଣ ଜିଲ୍ଲା, ବ୍ଲକ, ପଞ୍ଚାୟତ, ଗ୍ରାମ ବାଛିଲେ କିମ୍ବା ଇଚ୍ଛାଧୀନ GPS ବଟନ୍ ବ୍ୟବହାର କଲେ, ସ୍ଥାନାଙ୍କ କେବଳ ନିକଟସ୍ଥ ଓଡ଼ିଶା ଗ୍ରାମ ଚିହ୍ନଟ ଏବଂ ସ୍ଥାନୀୟ ପାଣିପାଗ, ମାଟି ଓ ସତର୍କତା ତଥ୍ୟ ଆଣିବା ପାଇଁ ବ୍ୟବହୃତ ହୁଏ।",
    },
    {
      id: "sathi-sessions",
      icon: Server,
      titleEn: "4. SATHI Assistant Sessions & Preferences",
      titleOr: "୪. ସାଥୀ ସହାୟକ ସେସନ୍ ଓ ଭାଷା ପସନ୍ଦ",
      bodyEn:
        "Your preferred display language (Odia or English) and an anonymous browser session ID for SATHI chat continuity are stored locally on your device. You may clear your SATHI conversation history at any time using the Clear button inside the chat window.",
      bodyOr:
        "ଆପଣଙ୍କ ପସନ୍ଦର ଭାଷା (ଓଡ଼ିଆ କିମ୍ବା ଇଂରାଜୀ) ଏବଂ ସାଥୀ ବାର୍ତ୍ତାଳାପର ଅନାମୀ ସେସନ୍ ID କେବଳ ଆପଣଙ୍କ ଡିଭାଇସ୍‌ରେ ସଂରକ୍ଷିତ ରହେ। ଆପଣ ଯେକୌଣସି ସମୟରେ 'ସଫା କରନ୍ତୁ' ବଟନ୍ ଦବାଇ ଚ୍ୟାଟ୍ ଇତିହାସ ଲିଭାଇପାରିବେ।",
    },
    {
      id: "official-rbac",
      icon: Lock,
      titleEn: "5. Official Accounts, Security & Audit Controls",
      titleOr: "୫. ଅଧିକାରୀ ଆକାଉଣ୍ଟ, ସୁରକ୍ଷା ଏବଂ ଅଡିଟ୍ ନିୟନ୍ତ୍ରଣ",
      bodyEn:
        "Authorized Administrator, Agricultural Officer, and Researcher accounts are separated from farmer routes via dedicated authentication, encrypted password hashing, role-based access control (RBAC), and security audit logging to protect statewide master data and verified advisories.",
      bodyOr:
        "ଅଧିକୃତ ପ୍ରଶାସକ, କୃଷି ଅଧିକାରୀ ଏବଂ ଗବେଷକ ଆକାଉଣ୍ଟଗୁଡ଼ିକ କୃଷକ ପୃଷ୍ଠାରୁ ପୃଥକ ରଖାଯାଇଛି। ଏଗୁଡ଼ିକ ଏନକ୍ରିପ୍ଟେଡ୍ ପାସୱାର୍ଡ, ଭୂମିକା-ଆଧାରିତ ପ୍ରବେଶ ନିୟନ୍ତ୍ରଣ (RBAC) ଏବଂ ସୁରକ୍ଷା ଅଡିଟ୍ ଲଗ୍ ଦ୍ୱାରା ସୁରକ୍ଷିତ।",
    },
    {
      id: "third-party",
      icon: ShieldCheck,
      titleEn: "6. Scientific & Mapping Service Providers",
      titleOr: "୬. ବୈଜ୍ଞାନିକ ଓ ମାନଚିତ୍ର ସେବା ଉତ୍ସ",
      bodyEn:
        "To deliver live agro-meteorological and spatial insights, the backend retrieves public scientific datasets from Open-Meteo (weather & soil telemetry), ISRIC SoilGrids (soil properties), and OpenStreetMap map tiles. No personal farmer contact details are shared with external parties.",
      bodyOr:
        "ଲାଇଭ୍ ପାଣିପାଗ, ମାଟି ଏବଂ ମାନଚିତ୍ର ସୂଚନା ପାଇଁ ପ୍ଲାଟଫର୍ମ Open-Meteo, ISRIC SoilGrids ଏବଂ OpenStreetMap ଭଳି ସାର୍ବଜନୀନ ବୈଜ୍ଞାନିକ ଉତ୍ସ ବ୍ୟବହାର କରେ। କୌଣସି ଚାଷୀଙ୍କ ବ୍ୟକ୍ତିଗତ ସୂଚନା ବାହ୍ୟ ସଂସ୍ଥାକୁ ଦିଆଯାଏ ନାହିଁ।",
    },
  ];

  return (
    <StandaloneScreenLayout screenLabelEn="Privacy Policy" screenLabelOr="ଗୋପନୀୟତା ନୀତି">
      <div className="ks-info-page">

      <div className="ks-page-header">
        <div>
          <span className="ks-section-kicker">
            {isOr ? "ଡାଟା ସୁରକ୍ଷା ଓ ସ୍ୱଚ୍ଛତା" : "DATA PROTECTION & TRANSPARENCY"}
          </span>
          <h2>{isOr ? "ଗୋପନୀୟତା ନୀତି" : "Privacy Policy"}</h2>
          <p>
            {isOr
              ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI କିପରି ଆପଣଙ୍କ ତଥ୍ୟ, ଫଟୋ ଏବଂ ସ୍ଥାନ ସୂଚନାକୁ ସୁରକ୍ଷିତ ରଖେ।"
              : "How Krushi Samruddhi Odisha AI protects farmer privacy, leaf scans, and location queries."}
          </p>
        </div>
        <span className="ks-badge badge-live">
          {isOr ? "ଶେଷ ଅପଡେଟ୍: ୨୦୨୬" : "Last Updated: 2026"}
        </span>
      </div>

      {/* Key Privacy Highlights */}
      <div className="ks-info-grid-3" style={{ marginBottom: "22px" }}>
        <div className="ks-info-pill-card">
          <EyeOff size={18} />
          <div>
            <strong>{isOr ? "ଲଗ୍ ଇନ୍ ଆବଶ୍ୟକ ନାହିଁ" : "No Mandatory Login"}</strong>
            <span>{isOr ? "ଚାଷୀ ସେବା ସମ୍ପୂର୍ଣ୍ଣ ମୁକ୍ତ ଓ ବ୍ୟକ୍ତିଗତ ତଥ୍ୟ ବିହୀନ" : "Open farmer tools with zero personal registration"}</span>
          </div>
        </div>
        <div className="ks-info-pill-card">
          <Lock size={18} />
          <div>
            <strong>{isOr ? "ସୁରକ୍ଷିତ ଭୂମିକା ନିୟନ୍ତ୍ରଣ" : "Role-Protected Admin"}</strong>
            <span>{isOr ? "ଅଧିକାରୀ ପୋର୍ଟାଲ ପାଇଁ ପୃଥକ ପ୍ରମାଣୀକରଣ ଓ ଅଡିଟ୍" : "Isolated official routes with encrypted RBAC"}</span>
          </div>
        </div>
        <div className="ks-info-pill-card">
          <ShieldCheck size={18} />
          <div>
            <strong>{isOr ? "କୌଣସି ଡାଟା ବିକ୍ରୟ ନାହିଁ" : "Zero Commercial Sharing"}</strong>
            <span>{isOr ? "ତଥ୍ୟ କେବଳ କୃଷି ପରାମର୍ଶ ଓ ସହାୟତା ପାଇଁ ବ୍ୟବହୃତ" : "Inputs used strictly for agricultural decision support"}</span>
          </div>
        </div>
      </div>

      {/* Two-Column Policy Reader */}
      <div className="ks-doc-layout">
        <aside className="ks-doc-toc">
          <h4>{isOr ? "ସୂଚୀପତ୍ର" : "On This Page"}</h4>
          <ul>
            {sections.map((sec) => (
              <li key={sec.id}>
                <a href={`#${sec.id}`}>{isOr ? sec.titleOr : sec.titleEn}</a>
              </li>
            ))}
          </ul>
          <div className="ks-doc-toc-note">
            <Mail size={15} />
            <p>
              {isOr
                ? "ଗୋପନୀୟତା ସମ୍ବନ୍ଧୀୟ ପ୍ରଶ୍ନ ପାଇଁ ଯୋଗାଯୋଗ ପୃଷ୍ଠା ମାଧ୍ୟମରେ ଆମ ସହ ସମ୍ପର୍କ କରନ୍ତୁ।"
                : "Questions about data handling? Reach our support desk via the Contact page."}
            </p>
            <button
              type="button"
              className="ks-btn ks-btn-secondary ks-btn-sm"
              style={{ width: "100%", marginTop: "8px" }}
              onClick={() => navigate("/contact")}
            >
              {isOr ? "ଯୋଗାଯୋଗ ପୃଷ୍ଠା" : "Contact Support"}
            </button>
          </div>
        </aside>

        <div className="ks-doc-body">
          {sections.map((sec) => {
            const Icon = sec.icon;
            return (
              <section key={sec.id} id={sec.id} className="ks-card ks-doc-section">
                <div className="ks-doc-sec-head">
                  <span className="ks-doc-sec-icon">
                    <Icon size={17} />
                  </span>
                  <h3>{isOr ? sec.titleOr : sec.titleEn}</h3>
                </div>
                <p>{isOr ? sec.bodyOr : sec.bodyEn}</p>
              </section>
            );
          })}
        </div>
      </div>
      </div>
    </StandaloneScreenLayout>
  );
}
