import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

// Geographically authentic Odisha outer boundary silhouette extracted from Survey of India GIS data
const ODISHA_MAP_PATH =
  "M 149.8 169.7 L 148.4 169.7 L 148.0 169.6 L 148.0 168.7 L 150.4 161.5 L 152.9 159.9 L 154.6 160.0 " +
  "L 154.9 158.6 L 157.5 155.8 L 158.6 155.4 L 157.2 154.2 L 158.6 153.4 L 160.7 153.0 L 162.4 149.7 " +
  "L 163.7 149.4 L 162.2 145.4 L 161.9 141.0 L 162.7 140.0 L 161.5 140.0 L 161.0 138.4 L 159.7 138.5 " +
  "L 160.3 136.3 L 160.0 134.8 L 160.4 133.3 L 158.9 133.2 L 156.5 130.9 L 156.9 128.5 L 158.2 127.6 " +
  "L 163.5 129.4 L 165.5 132.5 L 167.4 131.1 L 170.3 132.0 L 172.2 132.7 L 172.3 129.4 L 170.3 129.7 " +
  "L 166.5 128.4 L 167.2 121.5 L 165.3 119.2 L 166.1 117.9 L 165.4 113.9 L 167.7 114.3 L 170.8 110.4 " +
  "L 171.0 108.3 L 173.1 108.1 L 176.9 107.6 L 180.0 109.2 L 182.5 104.2 L 185.0 104.7 L 183.8 101.9 " +
  "L 184.6 99.7 L 186.2 96.6 L 188.4 95.5 L 187.4 91.9 L 189.5 88.6 L 193.4 86.4 L 196.1 85.9 " +
  "L 195.6 83.2 L 198.5 84.0 L 200.6 85.8 L 205.8 84.9 L 215.4 83.8 L 216.1 86.5 L 214.9 90.3 " +
  "L 218.2 91.8 L 221.1 89.8 L 229.2 90.6 L 228.3 92.8 L 231.0 93.3 L 233.3 89.2 L 231.9 84.2 " +
  "L 233.5 82.3 L 244.5 87.8 L 246.0 88.7 L 250.4 91.2 L 251.6 92.1 L 251.5 95.1 L 254.2 93.1 " +
  "L 256.2 96.3 L 259.8 98.3 L 260.0 99.9 L 257.9 100.9 L 253.3 101.6 L 247.9 107.2 L 250.7 113.7 " +
  "L 251.1 116.7 L 247.0 119.8 L 247.0 123.3 L 239.8 130.3 L 220.7 137.1 L 210.0 146.4 L 208.4 144.8 " +
  "L 204.7 148.1 L 201.8 151.8 L 197.6 152.3 L 194.0 151.3 L 191.2 148.1 L 189.1 144.9 L 186.0 148.7 " +
  "L 183.3 147.9 L 185.0 150.8 L 181.5 152.8 L 180.1 151.8 L 177.8 154.4 L 179.3 156.2 L 178.6 159.3 " +
  "L 175.6 159.2 L 173.9 158.0 L 170.9 161.9 L 169.0 158.8 L 168.1 156.1 L 165.9 158.5 L 166.4 160.8 " +
  "L 165.4 165.2 L 162.6 166.0 L 159.9 165.2 L 154.1 168.5 L 152.2 169.5 L 149.8 169.7 Z";

// Individual golden paddy grains arcing cleanly over the emblem
const GOLDEN_GRAINS = [
  { cx: 108, cy: 76, rot: -52, delay: 1.32 },
  { cx: 122, cy: 62, rot: -38, delay: 1.38 },
  { cx: 139, cy: 52, rot: -24, delay: 1.44 },
  { cx: 158, cy: 47, rot: -10, delay: 1.50 },
  { cx: 177, cy: 48, rot: 8, delay: 1.56 },
  { cx: 195, cy: 54, rot: 22, delay: 1.62 },
  { cx: 211, cy: 64, rot: 36, delay: 1.68 },
];

// Subtle AI telemetry particles & connection nodes
const AI_NODES = [
  { cx: 88, cy: 174, delay: 2.34 },
  { cx: 102, cy: 158, delay: 2.42 },
  { cx: 114, cy: 170, delay: 2.50 },
  { cx: 186, cy: 106, delay: 2.56 },
  { cx: 214, cy: 114, delay: 2.62 },
  { cx: 234, cy: 100, delay: 2.68 },
];

export default function SplashScreen({ durationMs = 5800, onComplete }) {
  const { i18n } = useTranslation();
  const isOr = i18n.language === "or";
  const [exiting, setExiting] = useState(false);

  // Scale factor lets caller adjust total duration smoothly while keeping all phases synchronized
  const scale = Math.max(0.5, durationMs / 5800);

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    const effectiveTotal = prefersReduced ? 1200 : durationMs;
    const exitAt = Math.max(400, effectiveTotal - 600);

    const tExit = setTimeout(() => setExiting(true), exitAt);
    const tDone = setTimeout(() => onComplete?.(), effectiveTotal);

    return () => {
      clearTimeout(tExit);
      clearTimeout(tDone);
    };
  }, [durationMs, onComplete]);

  const handleSkip = () => {
    if (exiting) return;
    setExiting(true);
    setTimeout(() => onComplete?.(), 320);
  };

  return (
    <div
      className={`ks-cinematic-splash ${exiting ? "is-exiting" : ""}`}
      style={{ "--sp-scale": scale }}
      role="status"
      aria-label="Krushi Samruddhi Odisha Loading"
    >
      <div className="ks-ikat-ribbon ks-sp-trim-top" />

      <button type="button" className="ks-sp-skip" onClick={handleSkip}>
        {isOr ? "ଆଗକୁ ବଢ଼ନ୍ତୁ →" : "Skip →"}
      </button>

      {/* Phase 1 (0.0–0.3s): Subtle centered daylight-green ambient glow */}
      <div className="ks-sp-ambient-glow" aria-hidden="true" />

      <div className="ks-sp-stage-wrap">
        {/* Piece-by-Piece Dynamic SVG Construction (0.3s–3.3s) + Unified Emblem Lock-in */}
        <div className="ks-sp-emblem-stage">
          <svg
            className="ks-sp-svg"
            viewBox="0 0 320 260"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="ksStemGrad" x1="120" y1="200" x2="135" y2="95" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#0d3b27" />
                <stop offset="100%" stopColor="#2e7d32" />
              </linearGradient>
              <linearGradient id="ksLeafGrad" x1="0%" y1="100%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#14532d" />
                <stop offset="100%" stopColor="#4caf50" />
              </linearGradient>
              <linearGradient id="ksGoldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#f3c64f" />
                <stop offset="100%" stopColor="#c68b22" />
              </linearGradient>
              <linearGradient id="ksSkyGrad" x1="0%" y1="0%" x2="0%" y2="100%">
                <stop offset="0%" stopColor="#fef9e7" />
                <stop offset="65%" stopColor="#e8f5e9" />
                <stop offset="100%" stopColor="#c8e6c9" />
              </linearGradient>
              <radialGradient id="ksSunGrad" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="#f59e0b" />
                <stop offset="100%" stopColor="#fbbf24" stopOpacity="0.85" />
              </radialGradient>
              <clipPath id="ksOdishaClip">
                <path d={ODISHA_MAP_PATH} />
              </clipPath>
            </defs>

            {/* Subtle Orbital Horizon Ring */}
            <circle className="sp-orbit-ring" cx="160" cy="128" r="106" stroke="#1b5e3f" strokeOpacity="0.14" strokeWidth="1.2" strokeDasharray="4 5" />

            {/* Outer Framing Growth Arc (converges during assembly) */}
            <path
              className="sp-outer-arc"
              d="M 104 68 A 92 92 0 1 0 230 198"
              stroke="url(#ksLeafGrad)"
              strokeWidth="4.5"
              strokeLinecap="round"
            />

            {/* Phase 2A (0.3–0.8s): Green Seed Drops & Grows into a Young Plant Stem */}
            <g className="sp-seed-group">
              <ellipse className="sp-seed" cx="122" cy="188" rx="6.5" ry="9" fill="#15803d" transform="rotate(-18 122 188)" />
              <path
                className="sp-stem"
                d="M 122 186 C 122 158, 123 136, 126 112"
                stroke="url(#ksStemGrad)"
                strokeWidth="5.5"
                strokeLinecap="round"
              />
            </g>

            {/* Phase 2B (0.8–1.3s): Green Leaves Emerge & Rotate Gently into Position */}
            <g className="sp-leaves-group">
              <path
                className="sp-leaf-left"
                d="M 124 146 C 98 140, 82 120, 88 102 C 106 106, 120 124, 124 146 Z"
                fill="url(#ksLeafGrad)"
              />
              <path
                className="sp-leaf-right"
                d="M 126 118 C 134 90, 158 76, 182 82 C 174 106, 150 122, 126 118 Z"
                fill="url(#ksLeafGrad)"
              />
              {/* Crisp leaf midrib highlight */}
              <path className="sp-leaf-vein" d="M 126 118 Q 152 98 174 86" stroke="#ffffff" strokeOpacity="0.55" strokeWidth="1.4" strokeLinecap="round" />
            </g>

            {/* Phase 2C (1.3–1.8s): Golden Rice / Paddy Stalk & Individual Grains */}
            <g className="sp-paddy-group">
              <path
                className="sp-paddy-arc"
                d="M 102 88 Q 158 34 222 70"
                stroke="url(#ksGoldGrad)"
                strokeWidth="2.8"
                strokeLinecap="round"
              />
              {GOLDEN_GRAINS.map((g, i) => (
                <ellipse
                  key={i}
                  className="sp-grain"
                  cx={g.cx}
                  cy={g.cy}
                  rx="7.5"
                  ry="3.6"
                  fill="url(#ksGoldGrad)"
                  transform={`rotate(${g.rot} ${g.cx} ${g.cy})`}
                  style={{ "--grain-delay": `calc(${g.delay}s * var(--sp-scale))` }}
                />
              ))}
            </g>

            {/* Phase 2D (1.8–2.3s): True Odisha State Map Outline Stroke Animation */}
            <g className="sp-odisha-group">
              {/* Phase 2E (2.3–2.8s): Agricultural Landscape (Sunrise + Terraced Green Fields) Clipped Inside Odisha */}
              <g className="sp-odisha-landscape" clipPath="url(#ksOdishaClip)">
                <rect x="144" y="78" width="122" height="96" fill="url(#ksSkyGrad)" />
                <circle className="sp-sunrise" cx="206" cy="118" r="14" fill="url(#ksSunGrad)" />
                <path d="M 145 142 Q 182 122 222 132 T 266 130 L 266 176 L 145 176 Z" fill="#4caf50" fillOpacity="0.88" />
                <path d="M 145 154 Q 188 136 234 146 T 266 144 L 266 176 L 145 176 Z" fill="#1b5e3f" fillOpacity="0.92" />
                {/* Terraced paddy contour lines */}
                <path d="M 152 152 Q 190 142 232 150" stroke="#d9f99d" strokeWidth="1.2" strokeOpacity="0.7" />
                <path d="M 150 162 Q 192 152 226 160" stroke="#d9f99d" strokeWidth="1.2" strokeOpacity="0.65" />
              </g>

              <path
                className="sp-odisha-stroke"
                d={ODISHA_MAP_PATH}
                stroke="#0f3b2a"
                strokeWidth="2.2"
                strokeLinejoin="round"
                strokeLinecap="round"
                fill="none"
              />
            </g>

            {/* Phase 2E (2.3–2.8s): Subtle AI Circuit Lines, Connection Nodes & Smart Satellite Signal */}
            <g className="sp-ai-tech-group">
              {/* Left subtle digital agriculture circuit traces */}
              <path
                className="sp-circuit-line"
                d="M 88 174 L 102 158 L 114 170 L 122 162"
                stroke="#0f3b2a"
                strokeWidth="1.6"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              {/* Digital agro-analytics micro bars on leaf */}
              <rect className="sp-bar sp-bar-1" x="132" y="136" width="5" height="12" rx="1.5" fill="#0f3b2a" />
              <rect className="sp-bar sp-bar-2" x="140" y="129" width="5" height="19" rx="1.5" fill="#1b6b45" />
              <rect className="sp-bar sp-bar-3" x="148" y="121" width="5" height="27" rx="1.5" fill="#c68b22" />

              {/* Smart Agriculture Satellite + Signal Waves beaming onto Odisha */}
              <g className="sp-satellite">
                <g transform="translate(242, 54) rotate(32)">
                  <rect x="-14" y="-3.5" width="9" height="7" rx="1" fill="#0f3b2a" />
                  <rect x="5" y="-3.5" width="9" height="7" rx="1" fill="#0f3b2a" />
                  <rect x="-3.5" y="-4.5" width="7" height="9" rx="1.5" fill="#17543c" />
                  <line x1="0" y1="4.5" x2="0" y2="9" stroke="#0f3b2a" strokeWidth="1.5" />
                </g>
                <path className="sp-wave sp-wave-1" d="M 227 66 A 12 12 0 0 0 239 76" stroke="#157347" strokeWidth="1.7" strokeLinecap="round" />
                <path className="sp-wave sp-wave-2" d="M 222 70 A 19 19 0 0 0 241 84" stroke="#157347" strokeWidth="1.5" strokeLinecap="round" />
                <path className="sp-wave sp-wave-3" d="M 217 74 A 26 26 0 0 0 243 92" stroke="#c68b22" strokeWidth="1.3" strokeLinecap="round" />
              </g>

              {/* Glowing AI Data Nodes */}
              {AI_NODES.map((n, idx) => (
                <circle
                  key={idx}
                  className="sp-node"
                  cx={n.cx}
                  cy={n.cy}
                  r="3"
                  fill={idx >= 3 ? "#c68b22" : "#15803d"}
                  stroke="#ffffff"
                  strokeWidth="1.2"
                  style={{ "--node-delay": `calc(${n.delay}s * var(--sp-scale))` }}
                />
              ))}
            </g>

            {/* Curved Terraced Base Fields */}
            <path className="sp-base-field" d="M 112 206 Q 160 190 212 206" stroke="#15803d" strokeWidth="3.5" strokeLinecap="round" />
            <path className="sp-base-field sp-base-field-2" d="M 128 214 Q 162 202 198 214" stroke="#4caf50" strokeWidth="2.4" strokeLinecap="round" />
          </svg>

          {/* Phase 3 (2.8–3.3s): Seamless Convergence into Unified Official Emblem */}
          <div className="ks-sp-final-emblem">
            <img
              src="/krushi-logo-transparent.png"
              alt="Krushi Samruddhi Odisha Official Emblem"
            />
          </div>
        </div>

        {/* Phase 4 (3.3–3.8s): Brand Name Typography & Tagline */}
        <div className="ks-sp-brand">
          <h1 className="ks-sp-title">
            KRUSHI <span>SAMRUDDHI</span>
          </h1>
          <div className="ks-sp-state">
            <span className="ks-sp-state-line" />
            <strong>ODISHA</strong>
            <span className="ks-sp-state-line" />
          </div>
          <p className="ks-sp-tagline">
            {isOr
              ? "ଓଡ଼ିଶା ପାଇଁ ସ୍ମାର୍ଟ କୃଷି ଓ ପାଣିପାଗ ପ୍ଲାଟଫର୍ମ"
              : "AI-Powered Smart Agriculture for Odisha"}
          </p>

          {/* Phase 5 (3.8–5.2s): Minimal Green Progress Line */}
          <div className="ks-sp-progress-track" aria-hidden="true">
            <div className="ks-sp-progress-fill" />
          </div>
        </div>
      </div>

      <div className="ks-ikat-ribbon ks-sp-trim-bottom" />
    </div>
  );
}
