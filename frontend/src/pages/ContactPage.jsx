import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  PhoneCall,
  ShieldAlert,
  Building2,
  MessageSquareHeart,
  Send,
  CheckCircle2,
  Clock,
  MapPin,
} from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import StandaloneScreenLayout from "../components/StandaloneScreenLayout";

export default function ContactPage() {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const navigate = useNavigate();
  const { districts, selectedDistrictId, notify } = useApp();

  const openSathiFromHome = () => {
    navigate("/");
    setTimeout(() => window.dispatchEvent(new CustomEvent("open-sathi")), 140);
  };

  const [fullName, setFullName] = useState("");
  const [contactInfo, setContactInfo] = useState("");
  const [districtId, setDistrictId] = useState(selectedDistrictId || "");
  const [topic, setTopic] = useState("crop");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [submittedRef, setSubmittedRef] = useState("");

  const helplines = [
    {
      icon: PhoneCall,
      tone: "tone-green",
      labelEn: "Ama Krushi Odisha Farmer Helpline",
      labelOr: "ଆମ କୃଷି ଓଡ଼ିଶା କୃଷକ ହେଲ୍ପଲାଇନ୍",
      number: "155333",
      tel: "tel:155333",
      descEn: "Toll-free Odisha agricultural advisory for crops, pests, seeds, and state schemes.",
      descOr: "ଫସଲ, ରୋଗ-ପୋକ, ବିହନ ଏବଂ ଓଡ଼ିଶା କୃଷି ଯୋଜନା ପାଇଁ ଦେୟମୁକ୍ତ ସହାୟତା।",
    },
    {
      icon: ShieldAlert,
      tone: "tone-amber",
      labelEn: "PMFBY Crop Insurance Helpline",
      labelOr: "PMFBY ଫସଲ ବୀମା ହେଲ୍ପଲାଇନ୍",
      number: "14447",
      tel: "tel:14447",
      descEn: "Crop loss reporting, insurance enrollment status, and claim assistance.",
      descOr: "ଫସଲ କ୍ଷତି ସୂଚନା, ବୀମା ପଞ୍ଜୀକରଣ ସ୍ଥିତି ଏବଂ କ୍ଷତିପୂରଣ ସହାୟତା।",
    },
    {
      icon: PhoneCall,
      tone: "tone-red",
      labelEn: "Odisha Disaster Control Room (OSDMA)",
      labelOr: "ଓଡ଼ିଶା ବିପର୍ଯ୍ୟୟ ନିୟନ୍ତ୍ରଣ କକ୍ଷ (OSDMA)",
      number: "1070 / 1077",
      tel: "tel:1070",
      descEn: "24×7 state & district emergency assistance during cyclones, floods, or extreme weather.",
      descOr: "ବାତ୍ୟା, ବନ୍ୟା ଓ ଅତ୍ୟଧିକ ପ୍ରତିକୂଳ ପାଗ ସମୟରେ ୨୪×୭ ରାଜ୍ୟ ଓ ଜିଲ୍ଲା ଜରୁରୀ ସହାୟତା।",
    },
  ];

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (!fullName.trim() || !message.trim()) {
      setError(
        isOr
          ? "ଦୟାକରି ଆପଣଙ୍କ ନାମ ଏବଂ ବାର୍ତ୍ତା ଲେଖନ୍ତୁ।"
          : "Please enter your name and message before submitting."
      );
      return;
    }
    try {
      setSubmitting(true);
      const resp = await api.post("/contact/inquiries", {
        full_name: fullName.trim(),
        contact_info: contactInfo.trim() || null,
        district_id: districtId ? Number(districtId) : null,
        topic,
        message: message.trim(),
        language: isOr ? "or" : "en",
      });
      const refCode = resp.data?.data?.reference_code || "KSO-SUBMITTED";
      setSubmittedRef(refCode);
      notify(
        isOr
          ? `ଆପଣଙ୍କ ବାର୍ତ୍ତା ପ୍ରଶାସନକୁ ପଠାଯାଇଛି (${refCode})`
          : `Inquiry sent to Admin Desk (${refCode})`
      );
      setFullName("");
      setContactInfo("");
      setMessage("");
    } catch (err) {
      setError(
        err.response?.data?.message ||
          (isOr
            ? "ବାର୍ତ୍ତା ପଠାଇବାରେ ଅସୁବିଧା ହେଲା। ଦୟାକରି ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।"
            : "Unable to submit inquiry right now. Please try again.")
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <StandaloneScreenLayout screenLabelEn="Contact & Support" screenLabelOr="ଯୋଗାଯୋଗ ଓ ସହାୟତା">
      <div className="ks-info-page">

      <div className="ks-page-header">
        <div>
          <span className="ks-section-kicker">
            {isOr ? "ଓଡ଼ିଶା କୃଷି ସହାୟତା କେନ୍ଦ୍ର" : "ODISHA AGRICULTURAL SUPPORT DESK"}
          </span>
          <h2>{isOr ? "ଯୋଗାଯୋଗ ଓ କୃଷକ ସହାୟତା" : "Contact & Farmer Support"}</h2>
          <p>
            {isOr
              ? "ଓଡ଼ିଶାର ସମସ୍ତ ୩୦ ଜିଲ୍ଲାର ଚାଷୀ ଓ ଅଧିକାରୀଙ୍କ ପାଇଁ ପ୍ରତ୍ୟକ୍ଷ ହେଲ୍ପଲାଇନ୍, ସାଥୀ ସହାୟତା ଏବଂ ମତାମତ ଫର୍ମ।"
              : "Verified Odisha farmer helplines, local KVK/BAO guidance, and direct inquiry support across all 30 districts."}
          </p>
        </div>
      </div>

      {/* Verified Helplines Row */}
      <section className="ks-info-grid-3" style={{ marginBottom: "24px" }}>
        {helplines.map((h) => {
          const Icon = h.icon;
          return (
            <div key={h.number} className="ks-helpline-card">
              <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "10px" }}>
                <div className={`ks-kpi-icon ${h.tone}`} style={{ width: "42px", height: "42px" }}>
                  <Icon size={19} />
                </div>
                <div>
                  <span className="ks-helpline-label">{isOr ? h.labelOr : h.labelEn}</span>
                  <a href={h.tel} className="ks-helpline-number">
                    {h.number}
                  </a>
                </div>
              </div>
              <p>{isOr ? h.descOr : h.descEn}</p>
            </div>
          );
        })}
      </section>

      {/* Main Two-Column Contact Layout */}
      <div className="ks-grid-sidebar">
        {/* Left: Inquiry & Feedback Form */}
        <section className="ks-card" style={{ marginBottom: 0 }}>
          <div className="ks-card-header">
            <h3>{isOr ? "ସହାୟତା ବା ମତାମତ ପଠାନ୍ତୁ" : "Send an Agricultural Support Inquiry"}</h3>
            <span className="ks-badge badge-live">
              {isOr ? "୩୦ ଜିଲ୍ଲା ସହାୟତା" : "All 30 Districts"}
            </span>
          </div>

          {submittedRef && (
            <div className="ks-contact-success">
              <CheckCircle2 size={20} />
              <div>
                <strong>
                  {isOr
                    ? `ଧନ୍ୟବାଦ! ଆପଣଙ୍କ ବାର୍ତ୍ତା ଗ୍ରହଣ କରାଯାଇଛି (${submittedRef})`
                    : `Thank you! Your inquiry has been logged (${submittedRef})`}
                </strong>
                <p>
                  {isOr
                    ? "ତୁରନ୍ତ ଫସଲ କିମ୍ବା ପାଣିପାଗ ସହାୟତା ପାଇଁ ଆମ କୃଷି 155333 ରେ କଲ୍ କରନ୍ତୁ କିମ୍ବା ସାଥୀ ସହାୟକ ବ୍ୟବହାର କରନ୍ତୁ।"
                    : "For urgent field or crop assistance, call Ama Krushi 155333 or ask SATHI for instant Odia/English guidance."}
                </p>
              </div>
            </div>
          )}

          {error && <div className="ks-error-banner">{error}</div>}

          <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <div className="ks-form-grid">
              <div className="ks-field">
                <label htmlFor="ks-contact-name">
                  {isOr ? "ଆପଣଙ୍କ ନାମ *" : "Full Name *"}
                </label>
                <input
                  id="ks-contact-name"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder={isOr ? "ଆପଣଙ୍କ ପୂରା ନାମ ଲେଖନ୍ତୁ" : "Enter your name"}
                  required
                />
              </div>

              <div className="ks-field">
                <label htmlFor="ks-contact-phone">
                  {isOr ? "ଫୋନ୍ କିମ୍ବା ଇମେଲ୍ (ଇଚ୍ଛାଧୀନ)" : "Phone or Email (Optional)"}
                </label>
                <input
                  id="ks-contact-phone"
                  type="text"
                  value={contactInfo}
                  onChange={(e) => setContactInfo(e.target.value)}
                  placeholder={isOr ? "ମୋବାଇଲ୍ ନମ୍ବର କିମ୍ବା ଇମେଲ୍" : "Mobile number or email"}
                />
              </div>
            </div>

            <div className="ks-form-grid">
              <div className="ks-field">
                <label htmlFor="ks-contact-dist">
                  {isOr ? "ଓଡ଼ିଶା ଜିଲ୍ଲା" : "Odisha District"}
                </label>
                <select
                  id="ks-contact-dist"
                  value={districtId}
                  onChange={(e) => setDistrictId(e.target.value)}
                >
                  <option value="">{isOr ? "ଜିଲ୍ଲା ବାଛନ୍ତୁ" : "Select District"}</option>
                  {districts.map((d) => (
                    <option key={d.district_id} value={d.district_id}>
                      {isOr && d.district_name_or
                        ? `${d.district_name_or} (${d.district_name_en})`
                        : d.district_name_en}
                    </option>
                  ))}
                </select>
              </div>

              <div className="ks-field">
                <label htmlFor="ks-contact-topic">
                  {isOr ? "ସହାୟତା ବିଷୟ" : "Support Topic"}
                </label>
                <select
                  id="ks-contact-topic"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                >
                  <option value="crop">
                    {isOr ? "ଫସଲ ରୋଗ ଓ ସାର ପରାମର୍ଶ" : "Crop Health & Fertilizer Advisory"}
                  </option>
                  <option value="weather">
                    {isOr ? "ପାଣିପାଗ ଓ ବିପଦ ସତର୍କତା" : "Weather & Risk Alerts"}
                  </option>
                  <option value="village">
                    {isOr ? "ଗ୍ରାମ ତଥ୍ୟ ଓ GIS ମାନଚିତ୍ର" : "Village Data & GIS Boundaries"}
                  </option>
                  <option value="officer">
                    {isOr ? "ଅଧିକାରୀ ପୋର୍ଟାଲ ସହାୟତା" : "Officer / Admin Portal Support"}
                  </option>
                  <option value="feedback">
                    {isOr ? "ପ୍ଲାଟଫର୍ମ ମତାମତ" : "General Platform Feedback"}
                  </option>
                </select>
              </div>
            </div>

            <div className="ks-field">
              <label htmlFor="ks-contact-msg">
                {isOr ? "ଆପଣଙ୍କ ପ୍ରଶ୍ନ କିମ୍ବା ବାର୍ତ୍ତା *" : "Your Question or Message *"}
              </label>
              <textarea
                id="ks-contact-msg"
                rows={4}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder={
                  isOr
                    ? "ଆପଣଙ୍କ ଗ୍ରାମ, ଫସଲ କିମ୍ବା ସମସ୍ୟା ବିଷୟରେ ବିସ୍ତୃତ ଲେଖନ୍ତୁ..."
                    : "Describe your village, crop issue, or support request..."
                }
                required
              />
            </div>

            <div>
              <button type="submit" className="ks-btn ks-btn-primary" disabled={submitting}>
                <Send size={15} />
                <span>
                  {submitting
                    ? isOr
                      ? "ପଠାଯାଉଛି..."
                      : "Submitting..."
                    : isOr
                    ? "ବାର୍ତ୍ତା ପଠାନ୍ତୁ"
                    : "Submit Inquiry"}
                </span>
              </button>
            </div>
          </form>
        </section>

        {/* Right: Field Offices & Instant SATHI Desk */}
        <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          <section className="ks-card" style={{ marginBottom: 0 }}>
            <div className="ks-card-header">
              <h3>{isOr ? "କ୍ଷେତ୍ର କୃଷି କାର୍ଯ୍ୟାଳୟ" : "Odisha Agricultural Field Offices"}</h3>
            </div>
            <div className="ks-office-list">
              <div className="ks-office-item">
                <Building2 size={16} />
                <div>
                  <strong>{isOr ? "କୃଷି ଭବନ, ଭୁବନେଶ୍ୱର" : "Krushi Bhawan, Bhubaneswar"}</strong>
                  <span>
                    {isOr
                      ? "କୃଷି ଓ କୃଷକ ସଶକ୍ତିକରଣ ବିଭାଗ, ଓଡ଼ିଶା ସରକାର"
                      : "Department of Agriculture & Farmers' Empowerment, Govt. of Odisha"}
                  </span>
                </div>
              </div>
              <div className="ks-office-item">
                <MapPin size={16} />
                <div>
                  <strong>{isOr ? "ବ୍ଲକ କୃଷି କାର୍ଯ୍ୟାଳୟ (BAO) ଓ KVK" : "Block Agriculture Office (BAO) & KVK"}</strong>
                  <span>
                    {isOr
                      ? "ମାଟି ପରୀକ୍ଷା, ବିହନ ଓ ସରକାରୀ ସବସିଡି ପାଇଁ ନିଜ ବ୍ଲକ କୃଷି ଅଧିକାରୀଙ୍କୁ ଯୋଗାଯୋଗ କରନ୍ତୁ।"
                      : "Visit your nearest Block Agriculture Office or district KVK for soil testing and subsidies."}
                  </span>
                </div>
              </div>
              <div className="ks-office-item">
                <Clock size={16} />
                <div>
                  <strong>{isOr ? "ସହାୟତା ସମୟ" : "Support Hours"}</strong>
                  <span>
                    {isOr
                      ? "ଅନଲାଇନ୍ ପ୍ଲାଟଫର୍ମ ଓ ସାଥୀ: ୨୪×୭ ଉପଲବ୍ଧ | ଆମ କୃଷି 155333"
                      : "Portal & SATHI Assistant: 24×7 Online | Ama Krushi Helpline: 155333"}
                  </span>
                </div>
              </div>
            </div>
          </section>

          <section className="ks-card ks-sathi-contact-card" style={{ marginBottom: 0 }}>
            <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "10px" }}>
              <img
                src="/sathi-logo.png"
                alt={isOr ? "ସାଥୀ ଲୋଗୋ" : "SATHI Logo"}
                style={{ width: "44px", height: "44px", objectFit: "contain", background: "#fff", borderRadius: "50%", padding: "3px", border: "1px solid #cce0d5" }}
              />
              <div>
                <h3 style={{ fontSize: "15.5px" }}>
                  {isOr ? "ତୁରନ୍ତ ଉତ୍ତର ଦରକାର କି?" : "Need an Instant Answer?"}
                </h3>
                <span style={{ fontSize: "12.5px", color: "#465a50" }}>
                  {isOr ? "ସାଥୀ କୃଷି ସହାୟକ ୨୪ ଘଣ୍ଟା ଉପଲବ୍ଧ" : "SATHI Agri Assistant is ready 24×7"}
                </span>
              </div>
            </div>
            <p style={{ fontSize: "13px", color: "#465a50", marginBottom: "14px" }}>
              {isOr
                ? "ଓଡ଼ିଆ କିମ୍ବା ଇଂରାଜୀରେ ପାଣିପାଗ, ମାଟି, ଫସଲ ରୋଗ ଓ ଯୋଜନା ବିଷୟରେ ତୁରନ୍ତ ପଚାରନ୍ତୁ।"
                : "Ask live village weather, crop calendar, pest management, or Odisha scheme questions in Odia or English."}
            </p>
            <button
              type="button"
              className="ks-btn ks-btn-primary"
              style={{ width: "100%" }}
              onClick={openSathiFromHome}
            >
              <MessageSquareHeart size={16} />
              <span>{isOr ? "ସାଥୀ ସହ କଥା ହୁଅନ୍ତୁ" : "Open SATHI Assistant"}</span>
            </button>
          </section>
        </div>
      </div>
      </div>
    </StandaloneScreenLayout>
  );
}
