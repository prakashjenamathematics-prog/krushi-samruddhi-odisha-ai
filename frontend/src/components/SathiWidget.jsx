import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Send,
  Trash2,
  Minimize2,
  Maximize2,
  X,
  ThumbsUp,
  ThumbsDown,
  MapPin,
  Navigation,
} from "lucide-react";
import { MapContainer, TileLayer, Marker, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import api from "../services/api";
import { useApp } from "../context/AppContext";

delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

const SATHI_PROJECT_CHIPS = [
  {
    key: "village",
    labelEn: "Village Profile",
    labelOr: "ଗ୍ରାମ ବିବରଣୀ",
    queryEn: "Give complete agricultural profile, crops, soil, weather and schemes for my village",
    queryOr: "ମୋ ଗ୍ରାମ ପାଇଁ ସମ୍ପୂର୍ଣ୍ଣ କୃଷି ବିବରଣୀ, ଫସଲ, ମାଟି, ପାଣିପାଗ ଓ ଯୋଜନା ତଥ୍ୟ ଦିଅନ୍ତୁ",
  },
  {
    key: "weather",
    labelEn: "Weather",
    labelOr: "ପାଣିପାଗ",
    queryEn: "What is today's live weather, 7-day forecast and field spraying advice for my area?",
    queryOr: "ମୋ ଅଞ୍ଚଳର ଆଜିର ଲାଇଭ୍ ପାଣିପାଗ, ୭ ଦିନିଆ ପୂର୍ବାନୁମାନ ଓ ସିଞ୍ଚନ ପରାମର୍ଶ ଦିଅନ୍ତୁ",
  },
  {
    key: "crops",
    labelEn: "Crop Calendar",
    labelOr: "ଫସଲ କ୍ୟାଲେଣ୍ଡର",
    queryEn: "Which seasonal crops are best to grow right now in my area?",
    queryOr: "ବର୍ତ୍ତମାନ ଋତୁରେ ମୋ ଅଞ୍ଚଳରେ କେଉଁ ଫସଲ ଚାଷ କରିବା ସବୁଠାରୁ ଭଲ?",
  },
  {
    key: "fertilizer",
    labelEn: "Fertilizer & Soil",
    labelOr: "ସାର ଓ ମାଟି",
    queryEn: "Give soil health insights and balanced fertilizer recommendations for my area",
    queryOr: "ମୋ ଅଞ୍ଚଳର ମାଟି ସ୍ୱାସ୍ଥ୍ୟ ଓ ସନ୍ତୁଳିତ ସାର ପ୍ରୟୋଗ ପରାମର୍ଶ ଦିଅନ୍ତୁ",
  },
  {
    key: "schemes",
    labelEn: "Govt Schemes",
    labelOr: "ସରକାରୀ ଯୋଜନା",
    queryEn: "Tell me about Odisha CM-KISAN, PM-KISAN, PMFBY insurance and farmer subsidies",
    queryOr: "ଓଡ଼ିଶାର CM-KISAN, PM-KISAN, PMFBY ଫସଲ ବୀମା ଓ ସରକାରୀ ଯୋଜନା ବିଷୟରେ କୁହନ୍ତୁ",
  },
  {
    key: "disease",
    labelEn: "Pest & Disease",
    labelOr: "ରୋଗ ଓ ପୋକ",
    queryEn: "How to prevent crop leaf diseases and pests in current local weather?",
    queryOr: "ବର୍ତ୍ତମାନ ପାଗରେ ଫସଲର ପତ୍ର ରୋଗ ଓ ପୋକ ନିୟନ୍ତ୍ରଣ କିପରି କରିବି?",
  },
  {
    key: "irrigation",
    labelEn: "Irrigation",
    labelOr: "ଜଳସେଚନ",
    queryEn: "Give irrigation and water management schedule for my field right now",
    queryOr: "ବର୍ତ୍ତମାନ ମୋ ଜମି ପାଇଁ ଜଳସେଚନ ଓ ଜଳ ପରିଚାଳନା ପରାମର୍ଶ ଦିଅନ୍ତୁ",
  },
  {
    key: "market",
    labelEn: "Yield & Market",
    labelOr: "ଅମଳ ଓ ବଜାର",
    queryEn: "How to improve crop yield and check nearby Odisha mandi / MSP procurement?",
    queryOr: "ଅମଳ କିପରି ବଢ଼ାଇବି ଏବଂ ନିକଟସ୍ଥ ଓଡ଼ିଶା ମଣ୍ଡି ଓ MSP ସୂଚନା ଦିଅନ୍ତୁ",
  },
  {
    key: "alerts",
    labelEn: "Risk Alerts",
    labelOr: "ବିପଦ ସତର୍କତା",
    queryEn: "Are there any active weather or crop risk alerts for my district and what precautions should I take?",
    queryOr: "ମୋ ଜିଲ୍ଲାରେ କୌଣସି ସକ୍ରିୟ ପାଣିପାଗ ବା ଫସଲ ବିପଦ ସତର୍କତା ଅଛି କି ଏବଂ କଣ ସାବଧାନତା ନେବି?",
  },
];

function MiniMapEvents({ onPick, center }) {
  const map = useMap();
  useEffect(() => {
    if (center) {
      map.setView(center, Math.max(map.getZoom(), 10), { animate: true });
    }
  }, [center, map]);
  useMapEvents({
    click(e) {
      onPick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

function getSessionId() {
  let sid = localStorage.getItem("sathi_session_id");
  if (!sid) {
    sid = "sathi-" + Math.random().toString(36).slice(2, 11);
    localStorage.setItem("sathi_session_id", sid);
  }
  return sid;
}

function renderFormattedLine(line) {
  const parts = String(line || "").split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return <span key={i}>{part}</span>;
  });
}

export default function SathiWidget() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const {
    selectedVillage,
    selectVillageFromMap,
    selectedDistrictId,
    selectedDistrictObj,
    blocks,
    gps,
    selectedBlockId,
    selectedGpId,
    language,
  } = useApp();

  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [showMiniMap, setShowMiniMap] = useState(false);
  const [snappingMap, setSnappingMap] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const bottomRef = useRef(null);
  const sessionId = useRef(getSessionId());
  const pendingAutoQueryRef = useRef(null);

  const selectedBlockObj = blocks?.find((b) => String(b.block_id) === String(selectedBlockId));
  const selectedGpObj = gps?.find((g) => String(g.gp_id) === String(selectedGpId));

  const sendMessage = useCallback(
    async (customText, overrideVillage = null) => {
      const textToSend = (customText ?? input).trim();
      if (!textToSend || sending) return;
      if (!customText) setInput("");

      const targetVillage = overrideVillage || selectedVillage;
      const userMsg = {
        message_id: "u-" + Date.now(),
        sender: "user",
        message_text: textToSend,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMsg]);
      setSending(true);

      try {
        const resp = await api.post("/sathi/chat", {
          session_id: sessionId.current,
          message: textToSend,
          language: i18n.language || language || "or",
          context: {
            country: "India",
            state: "Odisha",
            village_id: targetVillage?.village_id || null,
            district_id: targetVillage?.district_id || (selectedDistrictId ? Number(selectedDistrictId) : null),
            district: targetVillage?.district_name_en || selectedDistrictObj?.district_name_en || null,
            block: targetVillage?.block_name_en || selectedBlockObj?.block_name_en || null,
            gp: targetVillage?.gp_name_en || selectedGpObj?.gp_name_en || null,
            latitude: targetVillage?.latitude || null,
            longitude: targetVillage?.longitude || null,
            language: i18n.language || "or",
          },
        });
        const d = resp.data?.data;
        setMessages((prev) => [
          ...prev,
          {
            message_id: d?.message_id || "a-" + Date.now(),
            sender: "sathi",
            message_text: d?.reply || "...",
            gemini_verified: Boolean(d?.gemini_verified),
            created_at: new Date().toISOString(),
          },
        ]);
      } catch {
        setMessages((prev) => [
          ...prev,
          {
            message_id: "err-" + Date.now(),
            sender: "sathi",
            message_text:
              i18n.language === "or"
                ? "କ୍ଷମା କରିବେ, ବର୍ତ୍ତମାନ ସର୍ଭର ସହ ଯୋଗାଯୋଗ ହୋଇପାରୁ ନାହିଁ। ଦୟାକରି ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।"
                : "Unable to reach SATHI assistant right now. Please check backend connectivity.",
            created_at: new Date().toISOString(),
          },
        ]);
      } finally {
        setSending(false);
      }
    },
    [
      input,
      sending,
      selectedVillage,
      selectedDistrictId,
      selectedDistrictObj,
      selectedBlockObj,
      selectedGpObj,
      i18n.language,
      language,
    ]
  );

  useEffect(() => {
    const handleOpen = (ev) => {
      setOpen(true);
      if (ev?.detail?.autoQuery) {
        pendingAutoQueryRef.current = {
          query: ev.detail.autoQuery,
          village: ev.detail.village || null,
        };
      }
    };
    window.addEventListener("open-sathi", handleOpen);
    return () => window.removeEventListener("open-sathi", handleOpen);
  }, []);

  useEffect(() => {
    if (!open) return;
    let active = true;
    async function loadHistory() {
      try {
        const resp = await api.get(`/sathi/history?session_id=${sessionId.current}`);
        if (!active) return;
        const rows = resp.data?.data || [];
        if (rows.length > 0) {
          setMessages(rows);
        } else {
          setMessages([
            {
              message_id: "welcome",
              sender: "sathi",
              message_text: t("sathi.greeting"),
              created_at: new Date().toISOString(),
            },
          ]);
        }
      } catch {
        if (!active) return;
        setMessages([
          {
            message_id: "welcome",
            sender: "sathi",
            message_text: t("sathi.greeting"),
            created_at: new Date().toISOString(),
          },
        ]);
      }
      if (pendingAutoQueryRef.current) {
        const { query, village } = pendingAutoQueryRef.current;
        pendingAutoQueryRef.current = null;
        sendMessage(query, village);
      }
    }
    loadHistory();
    return () => {
      active = false;
    };
  }, [open, t]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setMessages((prev) => {
      if (prev.length === 1 && String(prev[0].message_id || "").startsWith("welcome")) {
        return [{ ...prev[0], message_text: t("sathi.greeting") }];
      }
      return prev;
    });
  }, [i18n.language, t]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleMiniMapPick = async (lat, lon) => {
    try {
      setSnappingMap(true);
      const resp = await api.get(`/gis/nearest-village?lat=${lat.toFixed(6)}&lon=${lon.toFixed(6)}&boundary=0`);
      if (resp.data?.status === "success" && resp.data.data?.village) {
        const v = resp.data.data.village;
        await selectVillageFromMap(v);
        // Pre-warm weather cache in background so SATHI responds faster immediately
        api.get(`/gis/quick-snapshot/${v.village_id}`).catch(() => {});
        setShowMiniMap(false);
      }
    } catch {
      // ignore clicks outside Odisha
    } finally {
      setSnappingMap(false);
    }
  };

  const handleSathiGps = () => {
    if (!navigator.geolocation) return;
    setSnappingMap(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => handleMiniMapPick(pos.coords.latitude, pos.coords.longitude),
      () => setSnappingMap(false),
      { enableHighAccuracy: true, timeout: 7000 }
    );
  };

  const handleClear = async () => {
    try {
      await api.delete(`/sathi/history?session_id=${sessionId.current}`);
    } catch {
      // ignore
    }
    setMessages([
      {
        message_id: "welcome-" + Date.now(),
        sender: "sathi",
        message_text: t("sathi.greeting"),
        created_at: new Date().toISOString(),
      },
    ]);
  };

  const handleFeedback = async (msgId, rating) => {
    if (!msgId || String(msgId).startsWith("w") || String(msgId).startsWith("a-")) return;
    try {
      await api.post("/sathi/feedback", { message_id: msgId, rating });
      setMessages((prev) =>
        prev.map((m) => (m.message_id === msgId ? { ...m, feedback_rating: rating } : m))
      );
    } catch {
      // ignore
    }
  };

  if (!open) {
    return (
      <div className="sathi-dock-wrap">
        <button
          type="button"
          className="sathi-fab"
          onClick={() => setOpen(true)}
          aria-label={
            isOr
              ? "ସାଥୀ କୃଷି ସହାୟକ ଖୋଲନ୍ତୁ"
              : "Open SATHI Agricultural Assistant"
          }
        >
          <span className="sathi-fab-logo">
            <img src="/sathi-logo.png" alt={isOr ? "ସାଥୀ ଲୋଗୋ" : "SATHI Logo"} />
          </span>
          <span className="sathi-fab-text">
            <strong>{t("sathi.name")}</strong>
            <small>{isOr ? "ସ୍ମାର୍ଟ କୃଷି ସହାୟକ" : "Smart Agri Assistant"}</small>
          </span>
          <span className="sathi-fab-motif" aria-hidden="true" />
        </button>
      </div>
    );
  }

  const mapCenter =
    selectedVillage?.latitude && selectedVillage?.longitude
      ? [Number(selectedVillage.latitude), Number(selectedVillage.longitude)]
      : [20.2961, 85.8245];

  return (
    <aside
      className={`sathi-panel ${expanded ? "sathi-expanded" : ""}`}
      aria-label={isOr ? "ସାଥୀ କୃଷି ସହାୟକ" : "SATHI Assistant"}
    >
      <div className="ks-sambalpuri-kumbha" aria-hidden="true" />
      <div className="sathi-header">
        <div className="sathi-brand">
          <div className="sathi-avatar sathi-avatar-logo">
            <img src="/sathi-logo.png" alt={isOr ? "ସାଥୀ ଲୋଗୋ" : "SATHI Logo"} />
          </div>
          <div>
            <strong>{t("sathi.name")}</strong>
            <span>{t("sathi.tagline")}</span>
          </div>
        </div>
        <div className="sathi-controls">
          <button
            type="button"
            onClick={() => setShowMiniMap((v) => !v)}
            title={isOr ? "ମାନଚିତ୍ରରୁ ସ୍ଥାନ ବାଛନ୍ତୁ" : "Pick Village on Map"}
          >
            <MapPin size={15} />
          </button>
          <button type="button" onClick={handleClear} title={t("sathi.clear")}>
            <Trash2 size={15} />
          </button>
          <button
            type="button"
            onClick={() => setExpanded((e) => !e)}
            title={isOr ? "ଆକାର ବଦଳାନ୍ତୁ" : "Resize"}
          >
            {expanded ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
          </button>
          <button type="button" onClick={() => setOpen(false)} title={t("app.close")}>
            <X size={16} />
          </button>
        </div>
      </div>

      <div
        className="sathi-context-bar"
        style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", flexWrap: "wrap" }}
      >
        <div>
          <strong style={{ display: "block", fontSize: "12.5px" }}>
            📍{" "}
            {selectedVillage
              ? isOr && selectedVillage.village_name_or
                ? selectedVillage.village_name_or
                : selectedVillage.village_name_en
              : selectedDistrictObj
              ? isOr && selectedDistrictObj.district_name_or
                ? selectedDistrictObj.district_name_or
                : selectedDistrictObj.district_name_en
              : isOr
              ? "ଓଡ଼ିଶା, ଭାରତ"
              : "Odisha, India"}
          </strong>
          <span style={{ fontSize: "11px", opacity: 0.88 }}>
            {[
              isOr
                ? selectedVillage?.gp_name_or || selectedGpObj?.gp_name_or || selectedVillage?.gp_name_en || selectedGpObj?.gp_name_en
                : selectedVillage?.gp_name_en || selectedGpObj?.gp_name_en,
              isOr
                ? selectedVillage?.block_name_or || selectedBlockObj?.block_name_or || selectedVillage?.block_name_en || selectedBlockObj?.block_name_en
                : selectedVillage?.block_name_en || selectedBlockObj?.block_name_en,
              isOr
                ? selectedVillage?.district_name_or || selectedDistrictObj?.district_name_or || selectedVillage?.district_name_en || selectedDistrictObj?.district_name_en
                : selectedVillage?.district_name_en || selectedDistrictObj?.district_name_en,
              isOr ? "ଓଡ଼ିଶା" : "Odisha",
            ]
              .filter(Boolean)
              .join(" | ")}
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
          <button
            type="button"
            onClick={() => setShowMiniMap((v) => !v)}
            disabled={snappingMap}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              fontSize: "11px",
              fontWeight: 700,
              padding: "4px 8px",
              borderRadius: "6px",
              border: "1px solid #b8d8c7",
              background: showMiniMap ? "#123f2d" : "#eef5f1",
              color: showMiniMap ? "#ffffff" : "#123f2d",
              cursor: "pointer",
            }}
          >
            <MapPin size={12} />
            <span>{snappingMap ? "..." : isOr ? "ମାନଚିତ୍ର" : "Map"}</span>
          </button>
          <button
            type="button"
            onClick={handleSathiGps}
            disabled={snappingMap}
            title={isOr ? "ମୋ GPS ସ୍ଥାନ" : "Use My GPS"}
            style={{
              display: "inline-flex",
              alignItems: "center",
              padding: "4px 6px",
              borderRadius: "6px",
              border: "1px solid #cbd5e1",
              background: "#ffffff",
              color: "#123f2d",
              cursor: "pointer",
            }}
          >
            <Navigation size={12} />
          </button>
        </div>
      </div>

      {showMiniMap && (
        <div style={{ padding: "8px 10px", background: "#f4f8f5", borderBottom: "1px solid #d5e2db" }}>
          <div style={{ fontSize: "11px", color: "#123f2d", fontWeight: 600, marginBottom: "5px" }}>
            {isOr
              ? "ଓଡ଼ିଶା ମାନଚିତ୍ରରେ କ୍ଲିକ୍ କରି ତୁରନ୍ତ ଆପଣଙ୍କ ଗ୍ରାମ ଚୟନ କରନ୍ତୁ:"
              : "Tap anywhere on the Odisha map to snap to your village:"}
          </div>
          <div style={{ height: "190px", borderRadius: "8px", overflow: "hidden", border: "1px solid #cbd5e1" }}>
            <MapContainer center={mapCenter} zoom={selectedVillage ? 11 : 7} preferCanvas style={{ width: "100%", height: "100%" }}>
              <TileLayer
                attribution="&copy; OpenStreetMap"
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              <MiniMapEvents onPick={handleMiniMapPick} center={selectedVillage?.latitude ? mapCenter : null} />
              {selectedVillage?.latitude && selectedVillage?.longitude && (
                <Marker position={[Number(selectedVillage.latitude), Number(selectedVillage.longitude)]} />
              )}
            </MapContainer>
          </div>
        </div>
      )}

      <div className="sathi-quick-chips">
        {SATHI_PROJECT_CHIPS.map((chip) => (
          <button
            key={chip.key}
            type="button"
            disabled={sending}
            onClick={() => sendMessage(isOr ? chip.queryOr : chip.queryEn)}
          >
            {isOr ? chip.labelOr : chip.labelEn}
          </button>
        ))}
      </div>

      <div className="sathi-messages">
        {messages.map((m) => (
          <div key={m.message_id} className={`sathi-msg sathi-msg-${m.sender}`}>
            <div className={m.sender === "sathi" ? "sathi-msg-row" : ""}>
              {m.sender === "sathi" && (
                <img src="/sathi-logo.png" alt="SATHI" className="sathi-msg-avatar" />
              )}
              <div className="sathi-bubble">
                {String(m.message_text || "").split("\n").map((line, idx) => (
                  <p key={idx}>{renderFormattedLine(line)}</p>
                ))}
              </div>
            </div>
            <div className="sathi-msg-footer">
              <span>
                {m.created_at ? new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}
              </span>
              {m.sender === "sathi" && typeof m.message_id === "number" && (
                <div className="sathi-feedback">
                  <button
                    type="button"
                    className={m.feedback_rating === 1 ? "active" : ""}
                    onClick={() => handleFeedback(m.message_id, 1)}
                  >
                    <ThumbsUp size={12} />
                  </button>
                  <button
                    type="button"
                    className={m.feedback_rating === -1 ? "active" : ""}
                    onClick={() => handleFeedback(m.message_id, -1)}
                  >
                    <ThumbsDown size={12} />
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
        {sending && (
          <div className="sathi-msg sathi-msg-sathi">
            <div className="sathi-msg-row">
              <img src="/sathi-logo.png" alt="SATHI" className="sathi-msg-avatar" />
              <div className="sathi-bubble sathi-typing">
                <span />
                <span />
                <span />
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        className="sathi-input-bar"
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage();
        }}
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t("sathi.placeholder")}
        />
        <button type="submit" disabled={sending || !input.trim()}>
          <Send size={16} />
        </button>
      </form>
      <div className="ks-sambalpuri-kumbha" aria-hidden="true" />
    </aside>
  );
}
