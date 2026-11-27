# SATHI — Odia-First Conversational Agricultural AI Assistant

## 1. Identity & Vision
- **Name:** **SATHI** (*Smart Agricultural Technology and Helpful Intelligence*)
- **Odia Tagline:** `ଆପଣଙ୍କ ସ୍ମାର୍ଟ କୃଷି ସାଥୀ` (*Your Smart Agricultural Companion*)
- **Primary Language:** Odia (`or`, Unicode `U+0B00–U+0B7F`)
- **Secondary Language:** English (`en`)

## 2. Architecture & Tool-Calling Pipeline (`services/sathi_service.py`)

```mermaid
flowchart LR
    UserMsg["User Message (Odia / English)\n+ Active Village/District Context"]
    LangDetect["Script & Preference Detector\n([\\u0B00-\\u0B7F] -> 'or' else UI lang)"]
    Intent["Multi-Intent Classifier\n(Weather, Crop, RL, Yield, Disease, Risk, Village)"]
    Tools["Backend Tool Router\n1. get_village_information()\n2. get_weather()\n3. get_risk_alerts()\n4. get_crop_information()\n5. get_agricultural_recommendation()\n6. predict_crop_yield()"]
    Safety["Safety & Trust Filter\n(No fake weather, no pesticide dosages,\ncite source & uncertainty)"]
    DB[("MySQL sathi_conversations")]

    UserMsg --> LangDetect --> Intent --> Tools --> Safety --> DB
```

## 3. Context Awareness
Whenever a user selects a District, Block, Gram Panchayat, or Village anywhere in the React application (`AppContext`), `SathiWidget.jsx` automatically attaches `{ village_id, district_id, district, language }` to `POST /api/sathi/chat`. Even if no village is pre-selected, SATHI scans the message text for any of Odisha's 30 district names (in Odia or English) and resolves a verified geo-referenced village context automatically.

## 4. Safety & Trust Principles
1. **Zero Fabricated Weather:** SATHI calls `fetch_village_weather_bundle()` directly and quotes the exact Open-Meteo `REAL_LIVE` or `CACHED` source and timestamp.
2. **Zero Unverified Chemical Prescriptions:** SATHI never invents chemical pesticide or herbicide dosages; it directs farmers to confirm visual leaf symptoms with a Block Agricultural Officer or Krushi Vigyan Kendra (KVK).
3. **Explicit Model Provenance:** Yield answers include the 80% quantile range (`P10–P90`), and irrigation/NPK suggestions carry the `SIMULATION-BASED RL MODEL` disclosure.
