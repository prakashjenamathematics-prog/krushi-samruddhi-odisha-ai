import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  FileText,
  Sprout,
  AlertTriangle,
  Scale,
  ShieldAlert,
  BookOpen,
  PhoneCall,
} from "lucide-react";
import StandaloneScreenLayout from "../components/StandaloneScreenLayout";

export default function TermsPage() {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();

  const clauses = [
    {
      id: "scope",
      icon: FileText,
      titleEn: "1. Platform Purpose & Decision-Support Scope",
      titleOr: "୧. ପ୍ଲାଟଫର୍ମର ଉଦ୍ଦେଶ୍ୟ ଓ କୃଷି ସହାୟତା ପରିସର",
      bodyEn:
        "Krushi Samruddhi Odisha AI provides village-level weather intelligence, crop health leaf screening, yield estimation, irrigation & fertilizer planning, GIS visualization, and bilingual SATHI guidance as an agricultural decision-support platform for farmers, officers, and researchers in Odisha.",
      bodyOr:
        "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI ଓଡ଼ିଶାର ଚାଷୀ, କୃଷି ଅଧିକାରୀ ଏବଂ ଗବେଷକଙ୍କ ପାଇଁ ଗ୍ରାମ-ସ୍ତରୀୟ ପାଣିପାଗ, ପତ୍ର ରୋଗ ପରୀକ୍ଷା, ଅମଳ ଆକଳନ, ଜଳସେଚନ ଓ ସାର ପରାମର୍ଶ, GIS ମାନଚିତ୍ର ଏବଂ ସାଥୀ ସହାୟତା ପ୍ରଦାନ କରୁଥିବା ଏକ କୃଷି ନିଷ୍ପତ୍ତି ସହାୟତା ପ୍ଲାଟଫର୍ମ।",
    },
    {
      id: "agronomy",
      icon: Sprout,
      titleEn: "2. Agrochemical & Crop Treatment Verification",
      titleOr: "୨. ଔଷଧ, ସାର ଓ ଫସଲ ଉପଚାର ଯାଞ୍ଚ",
      bodyEn:
        "Leaf disease screening results and nutrient recovery plans are generated using computer vision and agronomic models. Before applying chemical fungicides, insecticides, or specialized fertilizer dosages, farmers are advised to verify product labels, waiting periods, and local Soil Health Card recommendations with their Block Agriculture Officer (BAO) or Krishi Vigyan Kendra (KVK).",
      bodyOr:
        "ପତ୍ର ରୋଗ ପରୀକ୍ଷା ଫଳାଫଳ ଏବଂ ସାର ପରାମର୍ଶ ବୈଜ୍ଞାନିକ ମଡେଲ୍ ମାଧ୍ୟମରେ ପ୍ରସ୍ତୁତ କରାଯାଏ। ରାସାୟନିକ ଔଷଧ କିମ୍ବା ବିଶେଷ ସାର ପ୍ରୟୋଗ ପୂର୍ବରୁ ଔଷଧ ପ୍ୟାକେଟ୍ ନିର୍ଦ୍ଦେଶ, ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ ଏବଂ ନିକଟସ୍ଥ ବ୍ଲକ କୃଷି ଅଧିକାରୀ କିମ୍ବା KVK ସହ ପରାମର୍ଶ କରିବାକୁ ଅନୁରୋଧ।",
    },
    {
      id: "weather-alerts",
      icon: AlertTriangle,
      titleEn: "3. Weather Telemetry & Statutory Warnings",
      titleOr: "୩. ପାଣିପାଗ ସୂଚନା ଓ ସରକାରୀ ବିପର୍ଯ୍ୟୟ ସତର୍କତା",
      bodyEn:
        "Live agro-weather advisories and risk alerts assist with day-to-day farm operations such as spraying, drainage, and harvesting. For severe cyclones, floods, heatwaves, or statutory emergency evacuations, always follow official bulletins from IMD Bhubaneswar and Odisha State Disaster Management Authority (OSDMA — Helpline 1070 / 1077).",
      bodyOr:
        "ଲାଇଭ୍ କୃଷି ପାଣିପାଗ ସତର୍କତା ସିଞ୍ଚନ, ଜଳ ନିଷ୍କାସନ ଓ ଅମଳ ପରିଚାଳନାରେ ସହାୟତା କରେ। ବାତ୍ୟା, ବନ୍ୟା କିମ୍ବା ଜରୁରୀ ବିପର୍ଯ୍ୟୟ ସମୟରେ ସର୍ବଦା IMD ଭୁବନେଶ୍ୱର ଏବଂ OSDMA (ହେଲ୍ପଲାଇନ୍ 1070 / 1077) ର ସରକାରୀ ବିଜ୍ଞପ୍ତି ଅନୁସରଣ କରନ୍ତୁ।",
    },
    {
      id: "market-yield",
      icon: Scale,
      titleEn: "4. Yield Estimates & Market / MSP Information",
      titleOr: "୪. ଅମଳ ଆକଳନ ଏବଂ ବଜାର / MSP ସୂଚନା",
      bodyEn:
        "Yield predictions, seasonal harvest intervals, and MSP / mandi guidance are indicative analytical outputs influenced by local weather, seed variety, and field practices. Always check live daily procurement and auction rates on official Odisha RMC and e-NAM portals prior to commercial sale.",
      bodyOr:
        "ଅମଳ ଆକଳନ ଏବଂ MSP / ମଣ୍ଡି ସୂଚନା ସମ୍ଭାବ୍ୟ ବୈଜ୍ଞାନିକ ହିସାବ ଅଟେ ଯାହା ପାଣିପାଗ, ବିହନ କିସମ ଓ ଚାଷ ପଦ୍ଧତି ଉପରେ ନିର୍ଭର କରେ। ଫସଲ ବିକ୍ରୟ ପୂର୍ବରୁ ସଦ୍ୟ ମଣ୍ଡି ଦର ପାଇଁ ସରକାରୀ RMC କିମ୍ବା e-NAM ପୋର୍ଟାଲ୍ ଯାଞ୍ଚ କରନ୍ତୁ।",
    },
    {
      id: "official-use",
      icon: ShieldAlert,
      titleEn: "5. Authorized Official Access & Acceptable Use",
      titleOr: "୫. ଅଧିକୃତ ପ୍ରଶାସନିକ ବ୍ୟବହାର ଓ ନିୟମ",
      bodyEn:
        "Access to administrative data management, officer verification, reports, and system governance routes (/admin/login and protected dashboards) is restricted to authorized personnel. Users must not attempt unauthorized access, automated abuse, or submission of falsified agricultural alerts.",
      bodyOr:
        "ପ୍ରଶାସନିକ ତଥ୍ୟ ପରିଚାଳନା, ଅଧିକାରୀ ଯାଞ୍ଚ, ରିପୋର୍ଟ ଏବଂ ସିଷ୍ଟମ୍ ନିୟନ୍ତ୍ରଣ ପୃଷ୍ଠାଗୁଡ଼ିକ କେବଳ ଅଧିକୃତ ବ୍ୟକ୍ତିଙ୍କ ପାଇଁ ସଂରକ୍ଷିତ। ଅନଧିକୃତ ପ୍ରବେଶ ଚେଷ୍ଟା କିମ୍ବା ଭୁଲ୍ ସତର୍କତା ପ୍ରକାଶନ ସମ୍ପୂର୍ଣ୍ଣ ନିଷିଦ୍ଧ।",
    },
    {
      id: "updates",
      icon: BookOpen,
      titleEn: "6. Service Continuity & Policy Updates",
      titleOr: "୬. ସେବା ନିରନ୍ତରତା ଓ ନିୟମ ପରିବର୍ତ୍ତନ",
      bodyEn:
        "Krushi Samruddhi Odisha AI continuously improves its village GIS registry, regional crop models, and bilingual advisories. Terms may be updated periodically to reflect new Odisha agricultural programs, model upgrades, or civic compliance standards.",
      bodyOr:
        "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI ନିୟମିତ ଭାବେ ଗ୍ରାମ GIS ତଥ୍ୟ, ଫସଲ ମଡେଲ୍ ଏବଂ ଓଡ଼ିଆ ପରାମର୍ଶକୁ ଉନ୍ନତ କରୁଛି। ନୂତନ କୃଷି ଯୋଜନା ଓ ବୈଷୟିକ ଉନ୍ନତି ଅନୁଯାୟୀ ଏହି ନିୟମାବଳୀ ସମୟ ସମୟରେ ଅପଡେଟ୍ ହୋଇପାରେ।",
    },
  ];

  return (
    <StandaloneScreenLayout screenLabelEn="Terms & Conditions" screenLabelOr="ନିୟମ ଓ ସର୍ତ୍ତାବଳୀ">
      <div className="ks-info-page">

      <div className="ks-page-header">
        <div>
          <span className="ks-section-kicker">
            {isOr ? "ବ୍ୟବହାର ମାର୍ଗଦର୍ଶିକା" : "PLATFORM USAGE GUIDELINES"}
          </span>
          <h2>{isOr ? "ନିୟମ ଓ ସର୍ତ୍ତାବଳୀ" : "Terms & Conditions"}</h2>
          <p>
            {isOr
              ? "କୃଷି ସମୃଦ୍ଧି ଓଡ଼ିଶା AI ସେବା, ପରାମର୍ଶ ଏବଂ ପ୍ରଶାସନିକ ପୋର୍ଟାଲ ବ୍ୟବହାର ପାଇଁ ସର୍ତ୍ତାବଳୀ।"
              : "Terms governing use of Krushi Samruddhi Odisha AI farmer advisories and authorized officer modules."}
          </p>
        </div>
        <span className="ks-badge badge-neutral">
          {isOr ? "କାର୍ଯ୍ୟକାରୀ: ୨୦୨୬" : "Effective: 2026"}
        </span>
      </div>

      <div className="ks-doc-layout">
        <aside className="ks-doc-toc">
          <h4>{isOr ? "ନିୟମ ସୂଚୀ" : "Sections"}</h4>
          <ul>
            {clauses.map((c) => (
              <li key={c.id}>
                <a href={`#${c.id}`}>{isOr ? c.titleOr : c.titleEn}</a>
              </li>
            ))}
          </ul>
          <div className="ks-doc-toc-note">
            <PhoneCall size={15} />
            <p>
              {isOr
                ? "ଆମ କୃଷି ହେଲ୍ପଲାଇନ୍ 155333 କିମ୍ବା ଯୋଗାଯୋଗ ପୃଷ୍ଠା ମାଧ୍ୟମରେ ଅଧିକ ସୂଚନା ପାଆନ୍ତୁ।"
                : "Need clarification on advisories or official onboarding? Reach out via Contact."}
            </p>
            <button
              type="button"
              className="ks-btn ks-btn-secondary ks-btn-sm"
              style={{ width: "100%", marginTop: "8px" }}
              onClick={() => navigate("/contact")}
            >
              {isOr ? "ଯୋଗାଯୋଗ କରନ୍ତୁ" : "Contact Desk"}
            </button>
          </div>
        </aside>

        <div className="ks-doc-body">
          {clauses.map((c) => {
            const Icon = c.icon;
            return (
              <section key={c.id} id={c.id} className="ks-card ks-doc-section">
                <div className="ks-doc-sec-head">
                  <span className="ks-doc-sec-icon">
                    <Icon size={17} />
                  </span>
                  <h3>{isOr ? c.titleOr : c.titleEn}</h3>
                </div>
                <p>{isOr ? c.bodyOr : c.bodyEn}</p>
              </section>
            );
          })}
        </div>
      </div>
      </div>
    </StandaloneScreenLayout>
  );
}
