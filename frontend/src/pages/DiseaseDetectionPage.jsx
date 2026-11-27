import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { UploadCloud, ScanSearch } from "lucide-react";
import api from "../services/api";
import { useApp } from "../context/AppContext";
import { EmptyState, ErrorBanner, StatusBadge } from "../components/UI";

export default function DiseaseDetectionPage() {
  const { t, i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const { user, selectedVillage } = useApp();
  const isOfficial = user && ["Administrator", "Agricultural Officer", "Researcher"].includes(user.role_name);
  const fileInputRef = useRef(null);

  const [meta, setMeta] = useState(null);
  const [history, setHistory] = useState([]);
  const [modelChoice, setModelChoice] = useState("both");
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const loadMetaAndHistory = async () => {
    try {
      const [mRes, hRes] = await Promise.all([
        api.get("/predict/disease/metadata"),
        api.get("/predict/disease/history"),
      ]);
      setMeta(mRes.data);
      setHistory(hRes.data?.data || []);
    } catch {
      // ignore initial metadata load warning
    }
  };

  useEffect(() => {
    loadMetaAndHistory();
  }, []);

  const handleFilePick = (picked) => {
    setError("");
    if (!picked) return;
    const ext = picked.name.split(".").pop()?.toLowerCase() || "";
    if (!["jpg", "jpeg", "png", "webp"].includes(ext)) {
      setError("Unsupported file format. Please select a JPG, PNG, or WEBP leaf photograph.");
      return;
    }
    if (picked.size > 10 * 1024 * 1024) {
      setError("File exceeds 10 MB limit.");
      return;
    }
    setFile(picked);
    setPreviewUrl(URL.createObjectURL(picked));
    setResult(null);
  };

  const handleAnalyze = async (e) => {
    e.preventDefault();
    if (!file) {
      setError("Please upload a plant leaf image first.");
      return;
    }
    try {
      setAnalyzing(true);
      setError("");
      const fd = new FormData();
      fd.append("image", file);
      fd.append("model", modelChoice);
      fd.append("gradcam", "true");
      if (selectedVillage?.village_id) {
        fd.append("village_id", String(selectedVillage.village_id));
      }
      const resp = await api.post("/predict/disease", fd);
      setResult(resp.data);
      loadMetaAndHistory();
    } catch (err) {
      setError(err.response?.data?.message || "Plant disease analysis unavailable right now.");
    } finally {
      setAnalyzing(false);
    }
  };

  const modelsEval = meta?.evaluation_report?.models || {};

  return (
    <div>
      <div className="ks-page-header">
        <div>
          <h2>{t("disease.title")}</h2>
          <p>{t("disease.subtitle")}</p>
        </div>
        <StatusBadge status={t("disease.aiLabel")} />
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {/* Field Leaf Photography Guide Strip */}
      <div className="ks-field-guide">
        <img src="/images/odisha-leaf-inspection.jpg" alt="Close-up Crop Leaf Photography Guide" />
        <div className="ks-field-guide-body">
          <strong style={{ fontSize: "14.5px", color: "#0f3b2a" }}>
            {isOr ? "ସଠିକ୍ ପତ୍ର ଫଟୋ ଉଠାଇବାର ନିୟମ" : "How to Take a Clear Leaf Photo"}
          </strong>
          <div className="ks-field-guide-tips">
            <span>{isOr ? "୧. ଗୋଟିଏ ପତ୍ରକୁ ପାଖରୁ ଫଟୋ ଉଠାନ୍ତୁ" : "1. Close-up of a single leaf"}</span>
            <span>{isOr ? "୨. ସ୍ପଷ୍ଟ ସକାଳ ବା ଦିନ ଆଲୋକରେ ଉଠାନ୍ତୁ" : "2. Natural daylight, no blur"}</span>
            <span>{isOr ? "୩. ରୋଗ ଓ ସାର ପରାମର୍ଶ ତୁରନ୍ତ ପାଆନ୍ତୁ" : "3. Instant disease & fertilizer plan"}</span>
          </div>
        </div>
      </div>

      <div className="ks-grid-2">
        {/* Upload & Analysis Configuration */}
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("disease.uploadHeader")}</h3>
          </div>
          <form onSubmit={handleAnalyze} style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
            <div className="ks-field">
              <label>{t("disease.modelChoice")}</label>
              <select value={modelChoice} onChange={(e) => setModelChoice(e.target.value)}>
                <option value="both">{t("disease.bothModels")}</option>
                <option value="efficientnet">{t("disease.standardScan")}</option>
                <option value="mobilenetv3">{t("disease.fastScan")}</option>
              </select>
            </div>

            <div
              className="ks-dropzone"
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                if (e.dataTransfer.files?.[0]) handleFilePick(e.dataTransfer.files[0]);
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".jpg,.jpeg,.png,.webp"
                style={{ display: "none" }}
                onChange={(e) => handleFilePick(e.target.files?.[0])}
              />
              {previewUrl ? (
                <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "10px" }}>
                  <img
                    src={previewUrl}
                    alt="Selected Leaf Preview"
                    style={{ width: "224px", height: "224px", objectFit: "cover", borderRadius: "10px", border: "1px solid #cbd5e1" }}
                  />
                  <span style={{ fontSize: "12.5px", fontWeight: 600 }}>{file?.name}</span>
                </div>
              ) : (
                <>
                  <UploadCloud size={34} style={{ color: "#123f2d", marginBottom: "8px" }} />
                  <p style={{ fontWeight: 600 }}>{t("disease.uploadPrompt")}</p>
                  <span style={{ fontSize: "12px", color: "#64748b" }}>{t("disease.uploadHint")}</span>
                </>
              )}
            </div>

            <button type="submit" className="ks-btn ks-btn-primary" disabled={analyzing || !file}>
              <ScanSearch size={17} />
              <span>{analyzing ? t("disease.analyzing") : t("disease.analyzeBtn")}</span>
            </button>
          </form>
        </div>

        {/* Crop Health Assessment Output */}
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("disease.resultHeader")}</h3>
          </div>

          {!result?.data ? (
            <EmptyState message={t("disease.emptyPrompt")} />
          ) : result.status === "not_a_plant_leaf" ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              <div
                style={{
                  padding: "16px",
                  borderRadius: "10px",
                  border: "1px solid #fecaca",
                  background: "#fef2f2",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", marginBottom: "8px" }}>
                  <strong style={{ fontSize: "15.5px", color: "#991b1b" }}>
                    {t("disease.nonLeafTitle")}
                  </strong>
                  <StatusBadge status="FAILED" />
                </div>
                <p style={{ fontSize: "14px", fontWeight: 700, color: "#0f172a", marginBottom: "6px" }}>
                  {t("disease.detectedAs")}: {isOr ? result.data.detected_object_or : result.data.detected_object_en}
                </p>
                <p style={{ fontSize: "13px", color: "#475569" }}>
                  {isOr ? result.data.reason_or : result.data.reason_en}
                </p>
              </div>

              {result.data.imagenet_top_3?.length > 0 && (
                <div className="ks-kv-list">
                  {result.data.imagenet_top_3.map((obj, idx) => (
                    <div key={idx} className="ks-kv-item">
                      <span>{t("disease.visualMatch")} #{idx + 1}</span>
                      <strong>
                        {obj.label} ({(obj.confidence * 100).toFixed(1)}%)
                      </strong>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
              {result.data.gemini_verified && result.data.primary_prediction && (
                <div
                  style={{
                    padding: "14px 16px",
                    borderRadius: "10px",
                    border: "1px solid #99c7ad",
                    background: "#f2f8f4",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "12px",
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <span style={{ fontSize: "11.5px", fontWeight: 700, color: "#123f2d", letterSpacing: "0.03em" }}>
                      {isOr ? "ଗୁଗୁଲ୍ ଜେମିନି ଭିଜନ୍ ଯାଞ୍ଚିତ ନିଦାନ" : "GOOGLE GEMINI VISION VERIFIED DIAGNOSIS"}
                    </span>
                    <h4 style={{ fontSize: "18px", color: "#0f2d20", marginTop: "3px" }}>
                      {result.data.primary_prediction.predicted_crop} — {result.data.primary_prediction.predicted_disease}
                    </h4>
                  </div>
                  <span
                    style={{
                      padding: "4px 10px",
                      borderRadius: "999px",
                      background: "#123f2d",
                      color: "#ffffff",
                      fontSize: "12px",
                      fontWeight: 700,
                    }}
                  >
                    {t("disease.confidence")}: {(result.data.primary_prediction.confidence * 100).toFixed(1)}%
                  </span>
                </div>
              )}

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: "12px" }}>
                {Object.values(result.data.model_comparison || {}).map((m) => (
                  <div
                    key={m.model_key}
                    style={{
                      padding: "12px",
                      borderRadius: "10px",
                      border: "1px solid #e2e8f0",
                      background: "#f8fafc",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <strong>{m.model_name}</strong>
                      <span style={{ fontSize: "11.5px", color: "#64748b" }}>{m.inference_ms} ms</span>
                    </div>
                    <div style={{ marginTop: "8px" }}>
                      <span style={{ fontSize: "11.5px", color: "#64748b" }}>{m.predicted_crop}</span>
                      <h4 style={{ fontSize: "16px", color: "#123f2d" }}>{m.predicted_disease}</h4>
                      <span style={{ fontSize: "13px", fontWeight: 700 }}>
                        {t("disease.confidence")}: {(m.confidence * 100).toFixed(2)}%
                      </span>
                    </div>
                    {m.gradcam_overlay && (
                      <div style={{ marginTop: "10px" }}>
                        <span style={{ display: "block", fontSize: "11px", color: "#64748b", marginBottom: "4px" }}>
                          {t("disease.gradcamTitle")}
                        </span>
                        <img
                          src={m.gradcam_overlay}
                          alt={`${m.model_name} Grad-CAM`}
                          style={{ width: "100%", maxWidth: "180px", borderRadius: "8px", border: "1px solid #cbd5e1" }}
                        />
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <div className="ks-info-banner" style={{ marginBottom: 0 }}>
                <strong>{t("disease.advisoryTitle")}:</strong>{" "}
                {isOr ? result.data.advisory_or : result.data.advisory_en}
              </div>

              {(result.data.fertilizer_en || result.data.fertilizer_or) && (
                <div
                  style={{
                    padding: "12px 14px",
                    borderRadius: "10px",
                    border: "1px solid #cce0d5",
                    background: "#eef5f1",
                    fontSize: "13px",
                    color: "#0f172a",
                  }}
                >
                  <strong style={{ color: "#123f2d" }}>🌱 {t("disease.fertilizerTitle")}:</strong>{" "}
                  {isOr ? result.data.fertilizer_or : result.data.fertilizer_en}
                </div>
              )}

              <p style={{ fontSize: "11.5px", color: "#64748b" }}>
                {isOr
                  ? "ଔଷଧ କିମ୍ବା ସାର ପ୍ରୟୋଗ ପୂର୍ବରୁ ଆପଣଙ୍କ ବ୍ଲକ କୃଷି ଅଧିକାରୀ କିମ୍ବା ଆମ କୃଷି (155333) ସହ ପରାମର୍ଶ କରନ୍ତୁ।"
                  : "Confirm agrochemical or fertilizer dosage with your local Odisha Block Agriculture Officer or Ama Krushi (155333)."}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Scientific Comparison Table — Shown to Officials/Researchers/Admins only */}
      {isOfficial && (
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>{t("disease.comparisonTitle")}</h3>
          </div>
          {Object.keys(modelsEval).length === 0 ? (
            <EmptyState message="Model evaluation metrics will appear here once training completes." />
          ) : (
            <div className="ks-table-wrap">
              <table className="ks-table">
                <thead>
                  <tr>
                    <th>Architecture</th>
                    <th>Val Accuracy</th>
                    <th>Held-Out Test Accuracy</th>
                    <th>Macro Precision</th>
                    <th>Macro Recall</th>
                    <th>Macro F1</th>
                    <th>Latency (ms)</th>
                    <th>Size (MB)</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.values(modelsEval).map((m) => (
                    <tr key={m.model_key}>
                      <td><strong>{m.display_name}</strong></td>
                      <td>{(m.validation_accuracy * 100).toFixed(2)}%</td>
                      <td><strong>{(m.test_accuracy * 100).toFixed(2)}%</strong></td>
                      <td>{(m.test_precision_macro * 100).toFixed(2)}%</td>
                      <td>{(m.test_recall_macro * 100).toFixed(2)}%</td>
                      <td>{(m.test_f1_macro * 100).toFixed(2)}%</td>
                      <td>{m.inference_ms} ms</td>
                      <td>{m.model_size_mb} MB</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Prediction History */}
      {history.length > 0 && (
        <div className="ks-card">
          <div className="ks-card-header">
            <h3>Recent Disease Screening History</h3>
          </div>
          <div className="ks-table-wrap">
            <table className="ks-table">
              <thead>
                <tr>
                  <th>Image</th>
                  <th>Predicted Crop & Disease</th>
                  <th>Confidence</th>
                  <th>Model</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.disease_pred_id}>
                    <td>{h.image_filename}</td>
                    <td><strong>{h.canonical_label}</strong></td>
                    <td>{(h.confidence * 100).toFixed(1)}%</td>
                    <td>{h.model_used}</td>
                    <td>{h.created_at?.slice(0, 16).replace("T", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
