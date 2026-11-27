from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import json
import re
import threading
import time
import urllib.request
from typing import Any

from sqlalchemy import text

from config import Config
from database import engine
from routes.gis_routes import find_nearest_odisha_village
from services.ai_service import get_rl_recommendation_service, predict_crop_yield_service
from services.weather_service import fetch_village_weather_bundle

ODIA_UNICODE_RE = re.compile(r"[\u0B00-\u0B7F]")
_SOILGRIDS_CACHE: dict[str, tuple[float, dict | None]] = {}
_SATHI_LLM_CACHE: dict[str, tuple[float, str]] = {}
_SATHI_CACHE_LOCK = threading.Lock()
_SATHI_LLM_TTL = 600.0  # 10-minute response cache for instant repeat queries

# Official OUAT 10 Agro-Climatic Zones & Dominant Soil Groups of Odisha
OUAT_DISTRICT_PROFILES = {
    "Balasore": ("North Eastern Coastal Plain", "ଉତ୍ତର-ପୂର୍ବ ଉପକୂଳ ସମତଳ", "Alluvial & Coastal Saline-Alluvial", "ପଟୁ ଓ ଉପକୂଳ ମାଟି", "Balasore / Jaleswar / Nilagiri RMC"),
    "Bhadrak": ("North Eastern Coastal Plain", "ଉତ୍ତର-ପୂର୍ବ ଉପକୂଳ ସମତଳ", "Deltaic Alluvial", "ତ୍ରିକୋଣଭୂମି ପଟୁ ମାଟି", "Bhadrak / Chandbali RMC"),
    "Jajpur": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Deltaic Alluvial & Red Lateritic (upland)", "ପଟୁ ଓ ଲାଲ ମାଙ୍କଡ଼ା ମାଟି", "Jajpur Road / Chandikhole / Binjharpur RMC"),
    "Kendrapara": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Deltaic Alluvial & Coastal Saline", "ପଟୁ ଓ ଲୁଣିଆ ଉପକୂଳ ମାଟି", "Kendrapara / Pattamundai RMC"),
    "Jagatsinghpur": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Fertile Deltaic Alluvial", "ଉର୍ବର ପଟୁ ମାଟି", "Jagatsinghpur / Tirtol RMC"),
    "Cuttack": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Mahanadi Deltaic Alluvial & Lateritic", "ମହାନଦୀ ପଟୁ ଓ ମାଙ୍କଡ଼ା ମାଟି", "Cuttack / Banki / Athagarh RMC"),
    "Puri": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Coastal Alluvial & Sandy Loam", "ଉପକୂଳ ପଟୁ ଓ ବାଲିଆ ଦୋରସା ମାଟି", "Nimapada / Sakhigopal / Pipili RMC"),
    "Khordha": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Red Lateritic & Coastal Alluvial", "ଲାଲ ମାଙ୍କଡ଼ା ଓ ପଟୁ ମାଟି", "Jatni / Khordha / Balugaon RMC"),
    "Nayagarh": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Red Loamy & Lateritic", "ଲାଲ ଦୋରସା ଓ ମାଙ୍କଡ଼ା ମାଟି", "Nayagarh / Sarankul RMC"),
    "Ganjam": ("East & South Eastern Coastal Plain", "ପୂର୍ବ ଓ ଦକ୍ଷିଣ-ପୂର୍ବ ଉପକୂଳ", "Coastal Alluvial, Red & Black", "ପଟୁ, ଲାଲ ଓ କଳା ମାଟି", "Berhampur / Hinjilicut / Bhanjanagar RMC"),
    "Gajapati": ("North Eastern Ghat", "ଉତ୍ତର-ପୂର୍ବ ଘାଟ", "Red & Yellow Hill Loam", "ଲାଲ ଓ ହଳଦିଆ ପାହାଡ଼ିଆ ମାଟି", "Paralakhemundi / Kasinagar RMC"),
    "Kandhamal": ("North Eastern Ghat", "ଉତ୍ତର-ପୂର୍ବ ଘାଟ", "Brown Forest & Red Lateritic (Acidic)", "ବାଦାମୀ ଜଙ୍ଗଲ ଓ ଅମ୍ଳୀୟ ଲାଲ ମାଟି", "Phulbani / Tikabali RMC"),
    "Rayagada": ("North Eastern Ghat", "ଉତ୍ତର-ପୂର୍ବ ଘାଟ", "Red & Yellow Loamy", "ଲାଲ ଓ ହଳଦିଆ ଦୋରସା ମାଟି", "Rayagada / Gunupur RMC"),
    "Koraput": ("Eastern Ghat High Land", "ପୂର୍ବ ଘାଟ ଉଚ୍ଚଭୂମି", "Red & Yellow Highland Soil", "ଲାଲ ଓ ହଳଦିଆ ଉଚ୍ଚଭୂମି ମାଟି", "Jeypore / Koraput / Semiliguda RMC"),
    "Nabarangpur": ("Eastern Ghat High Land", "ପୂର୍ବ ଘାଟ ଉଚ୍ଚଭୂମି", "Red Sandy Loam & Mixed Yellow", "ଲାଲ ବାଲିଆ ଦୋରସା ମାଟି", "Nabarangpur / Umerkote RMC"),
    "Malkangiri": ("South Eastern Ghat", "ଦକ୍ଷିଣ-ପୂର୍ବ ଘାଟ", "Red & Mixed Red-Black Soil", "ଲାଲ ଓ ମିଶ୍ରିତ କଳା ମାଟି", "Malkangiri / Kalimela RMC"),
    "Kalahandi": ("Western Undulating Zone", "ପଶ୍ଚିମ ଢାଲୁ ଅଞ୍ଚଳ", "Black Cotton & Red Loamy", "କଳା ଓ ଲାଲ ଦୋରସା ମାଟି", "Bhawanipatna / Kesinga / Junagarh RMC"),
    "Nuapada": ("Western Undulating Zone", "ପଶ୍ଚିମ ଢାଲୁ ଅଞ୍ଚଳ", "Red & Black Medium Soil", "ଲାଲ ଓ କଳା ମାଟି", "Khariar Road / Nuapada RMC"),
    "Balangir": ("Western Central Table Land", "ପଶ୍ଚିମ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Mixed Red & Black Soil", "ମିଶ୍ରିତ ଲାଲ ଓ କଳା ମାଟି", "Balangir / Titilagarh / Kantabanji RMC"),
    "Bargarh": ("Western Central Table Land", "ପଶ୍ଚିମ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Irrigated Alluvial & Mixed Red-Black", "ଜଳସେଚିତ ପଟୁ ଓ ଲାଲ-କଳା ମାଟି", "Bargarh / Attabira / Padampur RMC"),
    "Boudh": ("Western Central Table Land", "ପଶ୍ଚିମ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Alluvial & Red Loam", "ପଟୁ ଓ ଲାଲ ଦୋରସା ମାଟି", "Boudh / Purunakatak RMC"),
    "Jharsuguda": ("Western Central Table Land", "ପଶ୍ଚିମ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Red & Yellow Loamy", "ଲାଲ ଓ ହଳଦିଆ ମାଟି", "Jharsuguda / Brajrajnagar RMC"),
    "Sambalpur": ("Western Central Table Land", "ପଶ୍ଚିମ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Irrigated Alluvial & Red-Yellow", "ଜଳସେଚିତ ପଟୁ ଓ ଲାଲ-ହଳଦିଆ ମାଟି", "Sambalpur / Kuchinda / Rairakhol RMC"),
    "Subarnapur": ("Western Central Table Land", "ପଶ୍ଚିମ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Alluvial & Mixed Red-Black", "ପଟୁ ଓ ମିଶ୍ରିତ ଲାଲ-କଳା ମାଟି", "Sonepur / Dunguripali / Binka RMC"),
    "Angul": ("Mid Central Table Land", "ମଧ୍ୟ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Red Loamy & Alluvial", "ଲାଲ ଦୋରସା ଓ ପଟୁ ମାଟି", "Angul / Athmallik / Talcher RMC"),
    "Dhenkanal": ("Mid Central Table Land", "ମଧ୍ୟ କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Red Lateritic & Alluvial", "ଲାଲ ମାଙ୍କଡ଼ା ଓ ପଟୁ ମାଟି", "Dhenkanal / Kamakhyanagar / Hindol RMC"),
    "Deogarh": ("North Western Plateau", "ଉତ୍ତର-ପଶ୍ଚିମ ମାଳଭୂମି", "Red & Yellow Plateau Soil", "ଲାଲ ଓ ହଳଦିଆ ମାଳଭୂମି ମାଟି", "Deogarh / Barkote RMC"),
    "Sundargarh": ("North Western Plateau", "ଉତ୍ତର-ପଶ୍ଚିମ ମାଳଭୂମି", "Red Lateritic & Sandy Loam", "ଲାଲ ମାଙ୍କଡ଼ା ଓ ବାଲିଆ ଦୋରସା ମାଟି", "Sundargarh / Rourkela / Bonai RMC"),
    "Keonjhar": ("North Central Plateau", "ଉତ୍ତର କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Red Loamy & Lateritic", "ଲାଲ ଦୋରସା ଓ ମାଙ୍କଡ଼ା ମାଟି", "Keonjhar / Anandapur / Champua RMC"),
    "Mayurbhanj": ("North Central Plateau", "ଉତ୍ତର କେନ୍ଦ୍ରୀୟ ମାଳଭୂମି", "Red Lateritic & Sandy Loam", "ଲାଲ ମାଙ୍କଡ଼ା ଓ ବାଲିଆ ମାଟି", "Baripada / Rairangpur / Karanjia RMC"),
}

# Dynamic Odisha Crop Agronomy Knowledge Base (used to compose tailored crop answers, NOT static QA pairs)
CROP_AGRONOMY = {
    "Rice": {
        "aliases": ["rice", "paddy", "dhan", "ଧାନ", "ପ୍ୟାଡି"],
        "or_name": "ଧାନ (Paddy / Rice)",
        "sowing_window_en": "Kharif nursery: June–mid-July (transplanting July–early Aug); Rabi/Dalua nursery: Dec–Jan.",
        "sowing_window_or": "ଖରିଫ ତଳି: ଜୁନ୍–ମଧ୍ୟ ଜୁଲାଇ (ରୁଆ ଜୁଲାଇ–ଅଗଷ୍ଟ); ରବି/ଡାଳୁଆ: ଡିସେମ୍ବର–ଜାନୁଆରୀ।",
        "soil_en": "Best in clay-loam and alluvial soils with good water retention (ideal pH 5.5–7.0).",
        "soil_or": "ପାଣି ଧରି ରଖିପାରୁଥିବା ପଟୁ ଓ ଦୋରସା ମାଟି (pH 5.5–7.0) ଧାନ ପାଇଁ ସର୍ବୋତ୍ତମ।",
        "cultivation_en": "Use certified Odisha varieties (Swarna, Pooja, Swarna Sub-1 for flood-prone lowlands; Sahabhagi Dhan for uplands). Maintain 20×15 cm spacing, keep 2–3 cm shallow water during active tillering and flowering, and drain field 10–12 days before harvest.",
        "cultivation_or": "ପ୍ରମାଣିତ କିସମ (ସ୍ୱର୍ଣ୍ଣ, ପୂଜା, ସ୍ୱର୍ଣ୍ଣ ସବ୍-୧ କିମ୍ବା ସହଭାଗୀ ଧାନ) ବ୍ୟବହାର କରନ୍ତୁ। ୨୦×୧୫ ସେ.ମି. ଦୂରତାରେ ରୁଅନ୍ତୁ, ପିଲ ଓ ଫୁଲ ଅବସ୍ଥାରେ ୨–୩ ସେ.ମି. ହାଲୁକା ପାଣି ରଖନ୍ତୁ ଏବଂ ଅମଳର ୧୦–୧୨ ଦିନ ପୂର୍ବରୁ ପାଣି ନିଷ୍କାସନ କରନ୍ତୁ।",
        "fertilizer_en": "Apply organic compost/FYM during land preparation. Split Nitrogen into 3 doses (basal at transplanting, active tillering ~21 DAT, and panicle initiation ~45 DAT), with full Phosphorus and Potash as basal (or half Potash at panicle initiation). Always adjust exact quantities using your Soil Health Card.",
        "fertilizer_or": "ଜମି ପ୍ରସ୍ତୁତି ସମୟରେ ଗୋବର ଖତ ଦିଅନ୍ତୁ। ଯବକ୍ଷାରଜାନ (ୟୁରିଆ) କୁ ୩ ଭାଗରେ (ରୁଆ ସମୟରେ, ୨୧ ଦିନରେ ପିଲ ଅବସ୍ଥା ଓ ୪୫ ଦିନରେ ଥୋଡ଼ ଅବସ୍ଥା) ପ୍ରୟୋଗ କରନ୍ତୁ ଏବଂ ଫସଫରସ୍ ଓ ପଟାସ୍ ମୂଳ ସାର ଭାବେ ଦିଅନ୍ତୁ। ସଠିକ୍ ମାତ୍ରା ପାଇଁ ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ ଅନୁସରଣ କରନ୍ତୁ।",
        "yield_tips_en": "Use line transplanting, treat seeds before sowing, control weeds within the first 25–30 days (conoweeder), avoid excess urea that attracts BPH/Blast, and harvest at 80–85% golden panicles.",
        "yield_tips_or": "ଧାଡ଼ି ରୁଆ କରନ୍ତୁ, ବିହନ ବିଶୋଧନ କରନ୍ତୁ, ପ୍ରଥମ ୨୫–୩୦ ଦିନରେ ଘାସ ବାଛନ୍ତୁ, ଅତ୍ୟଧିକ ୟୁରିଆ ବନ୍ଦ କରନ୍ତୁ ଏବଂ ୮୦–୮୫% ପାଚିଗଲେ ଅମଳ କରନ୍ତୁ।",
    },
    "Moong(Green Gram)": {
        "aliases": ["moong", "mung", "green gram", "pulse", "pulses", "ମୁଗ", "ଡାଲି"],
        "or_name": "ମୁଗ (Green Gram)",
        "sowing_window_en": "Rabi residual moisture: Nov–Dec (best immediately after Kharif paddy harvest); Summer: Feb–Mar.",
        "sowing_window_or": "ରବି ଋତୁ: ନଭେମ୍ବର–ଡିସେମ୍ବର (ଖରିଫ ଧାନ ଅମଳ ପରେ ତୁରନ୍ତ); ଖରାଟିଆ: ଫେବୃଆରୀ–ମାର୍ଚ୍ଚ।",
        "soil_en": "Well-drained loamy to sandy-loam soils (pH 6.2–7.5); avoid waterlogged lowlands.",
        "soil_or": "ଭଲ ଜଳ ନିଷ୍କାସନ ଥିବା ଦୋରସା ଓ ବାଲିଆ-ଦୋରସା ମାଟି (pH 6.2–7.5) ଉପଯୁକ୍ତ।",
        "cultivation_en": "Treat seed with Rhizobium culture before sowing, sow in lines at 30×10 cm, keep field weed-free for the first 25 days, and provide 1–2 light irrigations at pre-flowering and pod-filling if soil dries.",
        "cultivation_or": "ବୁଣିବା ପୂର୍ବରୁ ରାଇଜୋବିଅମ୍ କଲଚରରେ ବିହନ ବିଶୋଧନ କରନ୍ତୁ, ୩୦×୧୦ ସେ.ମି. ଧାଡ଼ିରେ ବୁଣନ୍ତୁ ଏବଂ ଫୁଲ ଓ ଛୁଇଁ ଧରିବା ସମୟରେ ମାଟି ଶୁଖିଲେ ହାଲୁକା ଜଳସେଚନ ଦିଅନ୍ତୁ।",
        "fertilizer_en": "Pulses fix atmospheric nitrogen; apply light starter Nitrogen + full Phosphorus & Potash as basal dose at sowing (exact rate per Soil Health Card).",
        "fertilizer_or": "ମୁଗ ବାୟୁମଣ୍ଡଳରୁ ଯବକ୍ଷାରଜାନ ଗ୍ରହଣ କରେ, ତେଣୁ ବୁଣିବା ସମୟରେ ସ୍ୱଳ୍ପ ଯବକ୍ଷାରଜାନ ସହ ଫସଫରସ୍ ଓ ପଟାସ୍ ମୂଳ ସାର ଭାବେ ଦିଅନ୍ତୁ।",
        "yield_tips_en": "Use Yellow Mosaic Virus (YMV) tolerant varieties (IPM 02-14, PDM-139), inoculate with Rhizobium, and harvest pods promptly in 2 pickings to avoid shattering.",
        "yield_tips_or": "ହଳଦିଆ ମୋଜାଇକ୍ ପ୍ରତିରୋଧୀ କିସମ (IPM 02-14) ବ୍ୟବହାର କରନ୍ତୁ ଏବଂ ଛୁଇଁ ପାଚିଗଲେ ସମୟରେ ତୋଳନ୍ତୁ।",
    },
    "Groundnut": {
        "aliases": ["groundnut", "peanut", "ଚିନାବାଦାମ"],
        "or_name": "ଚିନାବାଦାମ (Groundnut)",
        "sowing_window_en": "Rabi: Nov–Dec (riverbanks & coastal light soils); Kharif: June–July.",
        "sowing_window_or": "ରବି: ନଭେମ୍ବର–ଡିସେମ୍ବର; ଖରିଫ: ଜୁନ୍–ଜୁଲାଇ।",
        "soil_en": "Friable well-drained sandy loam (pH 6.0–7.0) so pegs penetrate easily.",
        "soil_or": "ହଳୁକା ବାଲିଆ-ଦୋରସା ମାଟି (pH 6.0–7.0) ଚିନାବାଦାମ ପାଇଁ ସର୍ବୋତ୍ତମ।",
        "cultivation_en": "Sow kernels at 30×10 cm, apply gypsum at flowering (30–35 DAS) for well-filled pods, and avoid waterlogging during pegging.",
        "cultivation_or": "୩୦×୧୦ ସେ.ମି. ଦୂରତାରେ ବୁଣନ୍ତୁ, ଫୁଲ ଅବସ୍ଥାରେ (୩୦–୩୫ ଦିନରେ) ଜିପସମ୍ ପ୍ରୟୋଗ କରନ୍ତୁ ଏବଂ ଜଳବନ୍ଦୀ ଏଡ଼ାନ୍ତୁ।",
        "fertilizer_en": "Apply basal N-P-K per Soil Health Card plus Calcium/Sulphur via Gypsum at flowering for pod development.",
        "fertilizer_or": "ବୁଣିବା ସମୟରେ ମୂଳ N-P-K ସାର ଏବଂ ଫୁଲ ଆସିବା ସମୟରେ ଜିପସମ୍ ପ୍ରୟୋଗ କରନ୍ତୁ।",
        "yield_tips_en": "Ensure loose soil around pegs (earthing up at 30 DAS), maintain uniform moisture during pod filling, and dry pods thoroughly after harvest.",
        "yield_tips_or": "୩୦ ଦିନରେ ହୁଡ଼ା ଟେକି ଦିଅନ୍ତୁ ଏବଂ ଛୁଇଁ ପୂରିବା ସମୟରେ ଉପଯୁକ୍ତ ଆର୍ଦ୍ରତା ବଜାୟ ରଖନ୍ତୁ।",
    },
    "Mustard": {
        "aliases": ["mustard", "rapeseed", "ସୋରିଷ"],
        "or_name": "ସୋରିଷ (Mustard)",
        "sowing_window_en": "Rabi: Late Oct–Nov (timely sowing prevents aphid buildup in Jan–Feb).",
        "sowing_window_or": "ରବି: ଅକ୍ଟୋବର ଶେଷ–ନଭେମ୍ବର (ସମୟରେ ବୁଣିଲେ ଜଉ ପୋକ ଆକ୍ରମଣ କମ୍ ହୁଏ)।",
        "soil_en": "Light to medium loam soils with good drainage (pH 6.0–7.5).",
        "soil_or": "ଭଲ ଜଳ ନିଷ୍କାସନ ଥିବା ଦୋରସା ମାଟି (pH 6.0–7.5) ଉପଯୁକ୍ତ।",
        "cultivation_en": "Thin seedlings at 15–20 days to maintain 30×10 cm spacing, give light irrigation at pre-flowering (30 DAS) and siliqua formation (60 DAS), and watch for mustard aphids during cloudy winter mornings.",
        "cultivation_or": "୧୫–୨୦ ଦିନରେ ଅତିରିକ୍ତ ଗଛ ପତଳା କରନ୍ତୁ, ୩୦ ଓ ୬୦ ଦିନରେ ହାଲୁକା ଜଳସେଚନ ଦିଅନ୍ତୁ ଏବଂ ଶୀତୁଆ ମେଘୁଆ ପାଗରେ ଜଉ ପୋକ ପ୍ରତି ସତର୍କ ରୁହନ୍ତୁ।",
        "fertilizer_en": "Apply basal Phosphorus, Potash, Sulphur, and half Nitrogen at sowing; top-dress remaining Nitrogen after first irrigation (per Soil Health Card).",
        "fertilizer_or": "ବୁଣିବା ସମୟରେ ଫସଫରସ୍, ପଟାସ୍, ଗନ୍ଧକ ଓ ଅଧା ୟୁରିଆ ଦିଅନ୍ତୁ; ପ୍ରଥମ ଜଳସେଚନ ପରେ ବାକି ୟୁରିଆ ପ୍ରୟୋଗ କରନ୍ତୁ।",
        "yield_tips_en": "Sow by mid-November, include Sulphur nutrition for higher oil content, and harvest when 75% pods turn yellowish.",
        "yield_tips_or": "ନଭେମ୍ବର ମଧ୍ୟଭାଗ ସୁଦ୍ଧା ବୁଣନ୍ତୁ ଏବଂ ୭୫% ଛୁଇଁ ହଳଦିଆ ହେଲେ ଅମଳ କରନ୍ତୁ।",
    },
    "Potato": {
        "aliases": ["potato", "ଆଳୁ"],
        "or_name": "ଆଳୁ (Potato)",
        "sowing_window_en": "Rabi: Late Oct–Nov when night temperatures cool below 20 °C.",
        "sowing_window_or": "ରବି: ଅକ୍ଟୋବର ଶେଷ–ନଭେମ୍ବର (ରାତ୍ରି ତାପମାତ୍ରା ୨୦°C ତଳକୁ ଖସିଲେ)।",
        "soil_en": "Loose, well-drained sandy-loam to alluvial soils (pH 5.5–6.5).",
        "soil_or": "ଢିଲା ଓ ଭଲ ଜଳ ନିଷ୍କାସନ ଥିବା ବାଲିଆ-ଦୋରସା ବା ପଟୁ ମାଟି (pH 5.5–6.5) ଉପଯୁକ୍ତ।",
        "cultivation_en": "Plant disease-free seed tubers on ridges (50×20 cm), perform earthing-up at 25–30 days to cover developing tubers, irrigate lightly in furrows, and monitor for Early/Late Blight during foggy humid mornings.",
        "cultivation_or": "ରୋଗମୁକ୍ତ ବିହନ ଆଳୁକୁ ୫୦×୨୦ ସେ.ମି. ହୁଡ଼ାରେ ଲଗାନ୍ତୁ, ୨୫–୩୦ ଦିନରେ ମାଟି ଟେକି ଦିଅନ୍ତୁ ଏବଂ କୁହୁଡ଼ିଆ ପାଗରେ ପତ୍ର ପୋଡ଼ା ରୋଗ ଯାଞ୍ଚ କରନ୍ତୁ।",
        "fertilizer_en": "Well-decomposed FYM + basal Phosphorus, Potash, and half Nitrogen at planting; remaining Nitrogen at earthing-up (30 DAP).",
        "fertilizer_or": "ଲଗାଇବା ସମୟରେ ଗୋବର ଖତ, ଫସଫରସ୍, ପଟାସ୍ ଓ ଅଧା ୟୁରିଆ ଦିଅନ୍ତୁ; ୩୦ ଦିନରେ ମାଟି ଟେକିବା ବେଳେ ବାକି ୟୁରିଆ ପ୍ରୟୋଗ କରନ୍ତୁ।",
        "yield_tips_en": "Use certified tubers, never flood over ridges, and stop irrigation 10 days before digging for stronger tuber skin.",
        "yield_tips_or": "ପ୍ରମାଣିତ ବିହନ ବ୍ୟବହାର କରନ୍ତୁ, ହୁଡ଼ା ଉପରେ ପାଣି ବୁଡ଼ାନ୍ତୁ ନାହିଁ ଏବଂ ଖୋଳିବାର ୧୦ ଦିନ ପୂର୍ବରୁ ଜଳସେଚନ ବନ୍ଦ କରନ୍ତୁ।",
    },
    "Maize": {
        "aliases": ["maize", "corn", "ମକା"],
        "or_name": "ମକା (Maize)",
        "sowing_window_en": "Kharif: June–July; Rabi: Oct–Nov.",
        "sowing_window_or": "ଖରିଫ: ଜୁନ୍–ଜୁଲାଇ; ରବି: ଅକ୍ଟୋବର–ନଭେମ୍ବର।",
        "soil_en": "Well-drained fertile loamy soils (pH 6.0–7.5); maize is very sensitive to waterlogging.",
        "soil_or": "ଭଲ ଜଳ ନିଷ୍କାସନ ଥିବା ଉର୍ବର ଦୋରସା ମାଟି (pH 6.0–7.5); ମକା ଜଳବନ୍ଦୀ ସହିପାରେ ନାହିଁ।",
        "cultivation_en": "Sow on ridges at 60×25 cm, ensure drainage channels during rain, and irrigate critically at knee-high, tasseling, and grain-filling stages.",
        "cultivation_or": "୬୦×୨୫ ସେ.ମି. ହୁଡ଼ାରେ ବୁଣନ୍ତୁ, ଜଳ ନିଷ୍କାସନ ବ୍ୟବସ୍ଥା ରଖନ୍ତୁ ଏବଂ ଫୁଲ ଓ ଦାନା ଧରିବା ସମୟରେ ନିଶ୍ଚିତ ଜଳସେଚନ ଦିଅନ୍ତୁ।",
        "fertilizer_en": "Split Nitrogen into 3 doses (basal, knee-high ~25 DAS, tasseling ~45 DAS) along with basal Phosphorus and Potash.",
        "fertilizer_or": "ଯବକ୍ଷାରଜାନକୁ ୩ ଭାଗରେ (ମୂଳ, ୨୫ ଦିନ ଓ ୪୫ ଦିନ) ଏବଂ ଫସଫରସ୍ ଓ ପଟାସ୍ ମୂଳ ସାର ଭାବେ ଦିଅନ୍ତୁ।",
        "yield_tips_en": "Scout early for Fall Armyworm in leaf whorls and maintain timely weed control in the first 30 days.",
        "yield_tips_or": "ପତ୍ର ମଝିରେ ଫଲ୍ ଆର୍ମିୱର୍ମ ପୋକ ଯାଞ୍ଚ କରନ୍ତୁ ଏବଂ ପ୍ରଥମ ୩୦ ଦିନ ଘାସ ନିୟନ୍ତ୍ରଣ କରନ୍ତୁ।",
    },
}


def get_current_and_next_odisha_stage() -> dict:
    month = dt.date.today().month
    if month in (6, 7):
        return {
            "stage_idx": 0, "season": "Kharif", "next_season": "Rabi (Nov–Feb)",
            "stage_en": "Kharif Sowing & Transplanting (June–July)",
            "stage_or": "ଖରିଫ ବିହନ ବୁଣା ଓ ରୁଆ ସମୟ (ଜୁନ୍–ଜୁଲାଇ)",
            "next_crops_en": "Rabi pulses (Moong, Urad), Mustard, Groundnut, Potato, and winter vegetables after Kharif harvest.",
            "next_crops_or": "ଖରିଫ ଅମଳ ପରେ ରବି ମୁଗ, ବିରି, ସୋରିଷ, ଚିନାବାଦାମ, ଆଳୁ ଓ ଶୀତকালীন ପନିପରିବା।",
        }
    if month in (8, 9):
        return {
            "stage_idx": 1, "season": "Kharif", "next_season": "Rabi (Nov–Feb)",
            "stage_en": "Kharif Tillering & Panicle Initiation (Aug–Sep)",
            "stage_or": "ଖରିଫ ପିଲ ବାହାରିବା ଓ ଥୋଡ଼ ଅବସ୍ଥା (ଅଗଷ୍ଟ–ସେପ୍ଟେମ୍ବର)",
            "next_crops_en": "Rabi Moong, Urad, Mustard, Groundnut, Potato, and winter vegetables utilizing post-monsoon soil moisture.",
            "next_crops_or": "ବର୍ଷା ପରବର୍ତ୍ତୀ ମାଟି ଆର୍ଦ୍ରତାରେ ରବି ମୁଗ, ବିରି, ସୋରିଷ, ଚିନାବାଦାମ, ଆଳୁ ଓ ପନିପରିବା।",
        }
    if month == 10:
        return {
            "stage_idx": 3, "season": "Kharif", "next_season": "Rabi (Nov–Feb)",
            "stage_en": "Kharif Grain Filling & Pre-Harvest (October)",
            "stage_or": "ଖରିଫ ଦାନା ପୂରିବା ଓ ଅମଳ ପୂର୍ବ ଅବସ୍ଥା (ଅକ୍ଟୋବର)",
            "next_crops_en": "Rabi Moong, Urad, Mustard, Groundnut, Potato, Sunflower, and winter vegetables (Nov–Dec sowing).",
            "next_crops_or": "ନଭେମ୍ବର–ଡିସେମ୍ବରରେ ରବି ମୁଗ, ବିରି, ସୋରିଷ, ଚିନାବାଦାମ, ଆଳୁ ଓ ଶୀତকালীন ପନିପରିବା।",
        }
    if month in (11, 12):
        return {
            "stage_idx": 4, "season": "Rabi", "next_season": "Summer / Dalua (Feb–May)",
            "stage_en": "Kharif Harvesting & Rabi Sowing Window (Nov–Dec)",
            "stage_or": "ଖରିଫ ଧାନ ଅମଳ ଓ ରବି ଫସଲ ବୁଣିବା ସମୟ (ନଭେମ୍ବର–ଡିସେମ୍ବର)",
            "next_crops_en": "Summer / Dalua Paddy (in canal/assured irrigated belts), Summer Moong, Sesame (Til), Groundnut, Sunflower, and cucurbit vegetables (Cucumber, Bitter Gourd, Okra).",
            "next_crops_or": "ଜଳସେଚିତ ଅଞ୍ଚଳରେ ଖରାଟିଆ/ଡାଳୁଆ ଧାନ, ଖରାଟିଆ ମୁଗ, ରାଶି, ଚିନାବାଦାମ, ସୂର୍ଯ୍ୟମୁଖୀ ଓ ପନିପରିବା (କାକୁଡ଼ି, କଲରା, ଭେଣ୍ଡି)।",
        }
    if month in (1, 2):
        return {
            "stage_idx": 2, "season": "Rabi", "next_season": "Summer / Pre-Kharif (Mar–May)",
            "stage_en": "Rabi Vegetative, Flowering & Pod Formation (Jan–Feb)",
            "stage_or": "ରବି ଫସଲ ବୃଦ୍ଧି, ଫୁଲ ଓ ଛୁଇଁ ଅବସ୍ଥା (ଜାନୁଆରୀ–ଫେବୃଆରୀ)",
            "next_crops_en": "Summer Moong, Sesame, Groundnut, Okra, and leafy/cucurbit vegetables (where irrigation is available), followed by Kharif Paddy & Maize in June.",
            "next_crops_or": "ଖରାଟିଆ ମୁଗ, ରାଶି, ଚିନାବାଦାମ ଓ ପନିପରିବା, ତା'ପରେ ଜୁନ୍ ରେ ଖରିଫ ଧାନ ଓ ମକା।",
        }
    return {
        "stage_idx": 1, "season": "Summer", "next_season": "Kharif (June–Oct)",
        "stage_en": "Summer / Dalua Crop & Pre-Kharif Preparation (Mar–May)",
        "stage_or": "ଖରାଟିଆ ଚାଷ ଓ ପ୍ରାକ୍-ଖରିଫ ପ୍ରସ୍ତୁତି (ମାର୍ଚ୍ଚ–ମଇ)",
        "next_crops_en": "Kharif Paddy (Swarna, Pooja, Sahabhagi Dhan), Maize, Finger Millet (Ragi), Arhar (Red Gram), and Cotton (in western Odisha).",
        "next_crops_or": "ଖରିଫ ଧାନ, ମକା, ମାଣ୍ଡିଆ, ହରଡ଼ ଓ କପା (ପଶ୍ଚିମ ଓଡ଼ିଶାରେ)।",
    }


def detect_preferred_language(message: str, explicit_lang: str | None = None) -> str:
    if ODIA_UNICODE_RE.search(message or ""):
        return "or"
    if explicit_lang in ("or", "en"):
        return explicit_lang
    return "en"


def _extract_crop_from_text(text_str: str) -> str | None:
    low = (text_str or "").lower()
    for canon_crop, info in CROP_AGRONOMY.items():
        if any(alias in low for alias in info["aliases"]):
            return canon_crop
    if any(w in low for w in ["urad", "black gram", "ବିରି"]):
        return "Urad"
    if any(w in low for w in ["ragi", "millet", "ମାଣ୍ଡିଆ"]):
        return "Ragi"
    if any(w in low for w in ["sugarcane", "ଆଖୁ"]):
        return "Sugarcane"
    if any(w in low for w in ["tomato", "brinjal", "vegetable", "ଟମାଟୋ", "ବାଇଗଣ", "ପନିପରିବା"]):
        return "Vegetables"
    return None


def _load_session_context(session_id: str) -> dict:
    """Reconstructs recent crop & location memory from conversation history for multi-turn follow-ups."""
    mem = {"last_crop": None, "last_village_id": None, "recent_user_messages": []}
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT sender, message_text, village_id
                FROM sathi_conversations
                WHERE session_id = :sid
                ORDER BY message_id DESC
                LIMIT 10
            """),
            {"sid": session_id[:80]},
        ).mappings().all()

    for r in rows:
        if mem["last_village_id"] is None and r["village_id"]:
            mem["last_village_id"] = int(r["village_id"])
        if r["sender"] == "user":
            mem["recent_user_messages"].append(r["message_text"] or "")
            if mem["last_crop"] is None:
                found_c = _extract_crop_from_text(r["message_text"] or "")
                if found_c:
                    mem["last_crop"] = found_c
    return mem


def _tool_resolve_location(village_id: int | None, district_id: int | None, text_query: str) -> tuple[dict | None, list[dict]]:
    q_raw = (text_query or "").strip()
    low_q = q_raw.lower()

    with engine.connect() as conn:
        # 1. Explicit 6-digit LGD code in message
        lgd_match = re.search(r"\b(\d{6})\b", q_raw)
        if lgd_match:
            row = conn.execute(
                text("""
                    SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code, v.census_code,
                           v.latitude, v.longitude, gp.gp_id, gp.gp_name_en, gp.gp_name_or,
                           b.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or
                    FROM villages v
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    JOIN districts d ON b.district_id = d.district_id
                    WHERE v.lgd_code = :lgd LIMIT 1
                """),
                {"lgd": lgd_match.group(1)},
            ).mappings().first()
            if row:
                return dict(row), [dict(row)]

        # 2. Explicit village name mentioned in message (with Block -> District -> GP disambiguation)
        stop = {
            "weather", "rain", "wind", "temp", "temperature", "crop", "crops", "rice", "paddy", "yield",
            "disease", "leaf", "leaves", "blast", "blight", "alert", "risk", "soil", "water", "irrigation",
            "fertilizer", "urea", "stage", "current", "odisha", "village", "block", "district", "india",
            "panchayat", "gram", "scheme", "schemes", "kalia", "kisan", "help", "what", "which", "when",
            "today", "tomorrow", "about", "tell", "give", "show", "problem", "solution", "advice", "best",
            "suitable", "cultivate", "plant", "improve", "market", "price", "prices", "nearby", "heavy",
            "rainfall", "precautions", "season", "next", "yellow", "turning", "apply", "should", "farmer",
            "farmers", "available", "area", "location", "selected", "during", "take", "from", "with", "that",
        }
        tokens = [w for w in re.findall(r"[a-zA-Z\u0B00-\u0B7F]{4,}", q_raw) if w.lower() not in stop]
        for tok in tokens:
            clean_tok = re.sub(r"(ଠାରେ|ରେ|କୁ|ର)$", "", tok) if ODIA_UNICODE_RE.search(tok) else tok
            if len(clean_tok) < 4:
                continue
            v_matches = conn.execute(
                text("""
                    SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code, v.census_code,
                           v.latitude, v.longitude, gp.gp_id, gp.gp_name_en, gp.gp_name_or,
                           b.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or
                    FROM villages v
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    JOIN districts d ON b.district_id = d.district_id
                    WHERE v.village_name_en = :exact OR v.village_name_or = :exact
                """),
                {"exact": clean_tok},
            ).mappings().all()
            if v_matches:
                cands = [dict(r) for r in v_matches]
                blk_hits = [c for c in cands if c["block_name_en"].lower() in low_q or (c["block_name_or"] and c["block_name_or"] in q_raw)]
                if blk_hits:
                    cands = blk_hits
                dist_hits = [c for c in cands if c["district_name_en"].lower() in low_q or (c["district_name_or"] and c["district_name_or"] in q_raw)]
                if dist_hits:
                    cands = dist_hits
                gp_hits = [
                    c for c in cands
                    if (c["gp_name_en"].lower() != clean_tok.lower() and c["gp_name_en"].lower() in low_q)
                    or (c["gp_name_or"] and c["gp_name_or"] != clean_tok and c["gp_name_or"] in q_raw)
                ]
                if gp_hits:
                    return gp_hits[0], gp_hits
                return cands[0], cands

        # 3. Active UI / Session Village Context
        if village_id:
            row = conn.execute(
                text("""
                    SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code, v.census_code,
                           v.latitude, v.longitude, gp.gp_id, gp.gp_name_en, gp.gp_name_or,
                           b.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or
                    FROM villages v
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    JOIN districts d ON b.district_id = d.district_id
                    WHERE v.village_id = :vid
                """),
                {"vid": int(village_id)},
            ).mappings().first()
            if row:
                return dict(row), [dict(row)]

        # 4. Mentioned District name in message
        districts = conn.execute(text("SELECT district_id, district_name_en, district_name_or FROM districts")).mappings().all()
        for d in districts:
            if d["district_name_en"].lower() in low_q or (d["district_name_or"] and d["district_name_or"] in q_raw):
                row = conn.execute(
                    text("""
                        SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code, v.census_code,
                               v.latitude, v.longitude, gp.gp_id, gp.gp_name_en, gp.gp_name_or,
                               b.block_id, b.block_name_en, b.block_name_or,
                               d.district_id, d.district_name_en, d.district_name_or
                        FROM villages v
                        JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                        JOIN blocks b ON gp.block_id = b.block_id
                        JOIN districts d ON b.district_id = d.district_id
                        WHERE d.district_id = :did AND v.latitude IS NOT NULL
                        ORDER BY v.village_id LIMIT 1
                    """),
                    {"did": d["district_id"]},
                ).mappings().first()
                if row:
                    return dict(row), [dict(row)]

        # 5. Active UI District Context
        if district_id:
            row = conn.execute(
                text("""
                    SELECT v.village_id, v.village_name_en, v.village_name_or, v.lgd_code, v.census_code,
                           v.latitude, v.longitude, gp.gp_id, gp.gp_name_en, gp.gp_name_or,
                           b.block_id, b.block_name_en, b.block_name_or,
                           d.district_id, d.district_name_en, d.district_name_or
                    FROM villages v
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    JOIN districts d ON b.district_id = d.district_id
                    WHERE d.district_id = :did AND v.latitude IS NOT NULL
                    ORDER BY v.village_id LIMIT 1
                """),
                {"did": int(district_id)},
            ).mappings().first()
            if row:
                return dict(row), [dict(row)]

    return None, []


def _tool_get_risk_alerts(village_id: int | None, district_id: int | None) -> list[dict]:
    with engine.connect() as conn:
        if village_id:
            rows = conn.execute(
                text("""
                    SELECT alert_id, alert_category, severity, title_en, title_or, description_en, description_or
                    FROM risk_alerts
                    WHERE village_id = :vid AND status = 'ACTIVE'
                    ORDER BY FIELD(severity, 'High', 'Medium', 'Low'), alert_date DESC LIMIT 4
                """),
                {"vid": int(village_id)},
            ).mappings().all()
            if rows:
                return [dict(r) for r in rows]
        if district_id:
            rows = conn.execute(
                text("""
                    SELECT ra.alert_id, ra.alert_category, ra.severity, ra.title_en, ra.title_or,
                           ra.description_en, ra.description_or, v.village_name_en
                    FROM risk_alerts ra
                    JOIN villages v ON ra.village_id = v.village_id
                    JOIN gram_panchayats gp ON v.gp_id = gp.gp_id
                    JOIN blocks b ON gp.block_id = b.block_id
                    WHERE b.district_id = :did AND ra.status = 'ACTIVE'
                    ORDER BY FIELD(ra.severity, 'High', 'Medium', 'Low'), ra.alert_date DESC LIMIT 4
                """),
                {"did": int(district_id)},
            ).mappings().all()
            return [dict(r) for r in rows]
    return []


def _tool_fetch_soilgrids(lat: float | None, lon: float | None) -> dict | None:
    """
    Retrieves real geospatial topsoil properties (0-5 cm: pH, clay %, sand %, silt %, organic carbon)
    from ISRIC SoilGrids v2.0 REST API for the exact village WGS84 coordinates.
    """
    if lat is None or lon is None:
        return None
    cache_key = f"{lat:.3f},{lon:.3f}"
    now_ts = time.time()
    cached = _SOILGRIDS_CACHE.get(cache_key)
    if cached and (now_ts - cached[0]) < 86400.0:
        return cached[1]

    url = (
        f"https://rest.isric.org/soilgrids/v2.0/properties/query?"
        f"lon={lon:.5f}&lat={lat:.5f}"
        f"&property=phh2o&property=soc&property=clay&property=sand"
        f"&depth=0-5cm&value=mean"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "KrushiSamruddhiOdisha/1.0"})
        with urllib.request.urlopen(req, timeout=min(2.5, Config.SOILGRIDS_TIMEOUT_SECONDS)) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        layers = {
            layer["name"]: layer["depths"][0]["values"].get("mean")
            for layer in raw.get("properties", {}).get("layers", [])
            if layer.get("depths")
        }
        ph = round(layers["phh2o"] / 10.0, 2) if layers.get("phh2o") is not None else None
        clay = round(layers["clay"] / 10.0, 1) if layers.get("clay") is not None else None
        sand = round(layers["sand"] / 10.0, 1) if layers.get("sand") is not None else None
        silt = round(max(0.0, 100.0 - clay - sand), 1) if (clay is not None and sand is not None) else None
        soc = round(layers["soc"] / 10.0, 1) if layers.get("soc") is not None else None
        if ph is None and clay is None:
            _SOILGRIDS_CACHE[cache_key] = (now_ts, None)
            return None
        out = {
            "ph": ph,
            "clay_pct": clay,
            "sand_pct": sand,
            "silt_pct": silt,
            "organic_carbon_g_kg": soc,
            "source": "ISRIC SoilGrids v2.0 (0–5 cm spatial estimate)",
        }
        _SOILGRIDS_CACHE[cache_key] = (now_ts, out)
        return out
    except Exception:
        # Short negative cache (10 min) so slow ISRIC outages never stall repeated SATHI turns
        _SOILGRIDS_CACHE[cache_key] = (now_ts - 85800.0, None)
        return None


def _synthesize_with_llm(
    message: str,
    lang: str,
    location_label: str,
    active_crop: str,
    stage_info: dict,
    history_lines: list[str],
    grounded_facts: str,
) -> str | None:
    """
    Optional backend-only LLM synthesis using GEMINI_API_KEY or OPENAI_API_KEY.
    Strictly grounded on retrieved live facts; returns None on missing key or API error
    so the dynamic compositional engine serves an immediate reliable fallback.
    """
    lang_name = "Odia (ଓଡ଼ିଆ script)" if lang == "or" else "simple, clear English"
    system_prompt = (
        f"You are SATHI, the Google Gemini-powered agricultural assistant for farmers in Odisha, India.\n"
        f"Respond in {lang_name}. Keep language simple, warm, practical, and easy to read for rural farmers.\n"
        f"Location: {location_label} | Crop Focus: {active_crop} | Current Odisha Stage: {stage_info['stage_en']}.\n"
        f"CAPABILITIES: You can answer ANY question across the entire Odisha agricultural project — including village profiles, "
        f"live weather & 7-day spray/irrigation windows, seasonal crop selection (paddy, pulses, oilseeds, vegetables, fruits, spices), "
        f"soil health & balanced fertilizer dosages, pest/disease management, yield improvement, active weather risk alerts, "
        f"farm mechanization, market/MSP guidance, and Odisha/Central farmer schemes (CM-KISAN, PM-KISAN, PMFBY, KCC, MKUY, P-PAS, 155333).\n"
        f"STRICT RULES:\n"
        f"1. Use ONLY the grounded live data below for weather, soil pH/moisture, yields, and active alerts. NEVER fabricate live mandi auction prices, fake sensor readings, or fake numbers.\n"
        f"2. If asked for today's live market price, advise verifying on e-NAM / Agmarknet / local RMC mandi and share practical storage/MSP guidance separately.\n"
        f"3. NEVER mention internal ML algorithm names (XGBoost, RL, DQN, CNN, EfficientNet, MobileNet, etc.).\n"
        f"4. Be concise for simple questions and structured with clean bullet points for detailed data requests.\n"
        f"5. Do not ask the farmer to repeat their location since it is already known.\n\n"
        f"RECENT CONVERSATION:\n{chr(10).join(history_lines[-4:])}\n\n"
        f"GROUNDED LIVE PROJECT DATA:\n{grounded_facts}"
    )

    # Fast 10-minute response cache keyed on location + crop + lang + normalized prompt
    cache_key = hashlib.sha256(
        f"{lang}|{location_label}|{active_crop}|{message.strip().lower()}|{grounded_facts[:400]}".encode("utf-8")
    ).hexdigest()
    now_ts = time.time()
    with _SATHI_CACHE_LOCK:
        cached = _SATHI_LLM_CACHE.get(cache_key)
        if cached and (now_ts - cached[0]) < _SATHI_LLM_TTL:
            return cached[1]

    if Config.GEMINI_API_KEY:
        candidate_models = list(dict.fromkeys([
            m for m in [
                Config.GEMINI_MODEL,
                "gemini-3.5-flash-lite",
                "gemini-3-flash-preview",
                "gemini-flash-lite-latest",
                "gemini-3.8-flash",
            ] if m
        ]))
        body = json.dumps({
            "contents": [{"role": "user", "parts": [{"text": f"{system_prompt}\n\nFarmer question: {message}"}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 1150},
        }).encode("utf-8")
        for g_model in candidate_models:
            try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{g_model}:generateContent?key={Config.GEMINI_API_KEY}"
                )
                req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=13) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                text_parts = [p.get("text", "") for p in parts if not p.get("thought") and p.get("text")]
                txt = "\n".join(text_parts).strip()
                if txt:
                    with _SATHI_CACHE_LOCK:
                        if len(_SATHI_LLM_CACHE) > 250:
                            oldest = sorted(_SATHI_LLM_CACHE.items(), key=lambda kv: kv[1][0])[:125]
                            for k, _ in oldest:
                                _SATHI_LLM_CACHE.pop(k, None)
                        _SATHI_LLM_CACHE[cache_key] = (time.time(), txt)
                    return txt
            except Exception:
                continue

    if Config.OPENAI_API_KEY:
        try:
            body = json.dumps({
                "model": Config.OPENAI_MODEL,
                "temperature": 0.35,
                "max_tokens": 650,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": message},
                ],
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=body,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {Config.OPENAI_API_KEY}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            txt = data["choices"][0]["message"]["content"].strip()
            if txt:
                return txt
        except Exception:
            pass

    return None


def _tool_get_district_top_crops(district_id: int | None) -> list[dict]:
    if not district_id:
        return []
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT c.crop_name_en, c.crop_name_or, ar.crop_season,
                       ROUND(AVG(ar.yield_tonnes_per_ha), 2) AS avg_yield_t_ha,
                       ROUND(SUM(ar.cultivated_area_ha), 0) AS total_area_ha
                FROM agricultural_records ar
                JOIN crops c ON ar.crop_id = c.crop_id
                WHERE ar.district_id = :did
                GROUP BY c.crop_id, ar.crop_season
                ORDER BY total_area_ha DESC
                LIMIT 6
            """),
            {"did": int(district_id)},
        ).mappings().all()
    return [dict(r) for r in rows]


def classify_question_intents(message: str) -> list[str]:
    q = (message or "").lower()
    intents = []

    if any(k in q for k in ["tomorrow", "rain tomorrow", "forecast", "next week", "ଆସନ୍ତାକାଲି", "ପୂର୍ବାନୁମାନ"]):
        intents.append("WEATHER_FORECAST")
    if any(k in q for k in ["heavy rain", "flood", "cyclone", "storm", "precaution", "ପ୍ରବଳ ବର୍ଷା", "ବନ୍ୟା", "ବାତ୍ୟା", "ସତର୍କତା"]):
        intents.append("HEAVY_RAIN_PRECAUTION")
    if any(k in q for k in ["weather", "temperature", "humidity", "wind", "climate", "rain", "ପାଗ", "ବର୍ଷା", "ତାପମାତ୍ରା", "ଆର୍ଦ୍ରତା", "ପବନ", "ଖରା"]):
        if "WEATHER_FORECAST" not in intents and "HEAVY_RAIN_PRECAUTION" not in intents:
            intents.append("WEATHER_CURRENT")

    if any(k in q for k in ["market", "price", "mandi", "rate", "sell", "msp", "ବଜାର", "ଦର", "ମଣ୍ଡି", "ବିକ୍ରି"]):
        intents.append("MARKET")
    if any(k in q for k in ["scheme", "subsidy", "insurance", "kalia", "kisan", "pmfby", "loan", "govt", "government", "helpline", "ଯୋଜନା", "କାଳିଆ", "କିଷାନ", "ବୀମା", "ସହାୟତା"]):
        intents.append("SCHEMES")
    if any(k in q for k in ["equipment", "machine", "tractor", "harvester", "tiller", "weeder", "ଯନ୍ତ୍ରପାତି", "ଟ୍ରାକ୍ଟର"]):
        intents.append("EQUIPMENT")

    if any(k in q for k in ["next season", "upcoming season", "ଆଗାମୀ ଋତୁ", "ପରବର୍ତ୍ତୀ ଋତୁ"]):
        intents.append("NEXT_SEASON_CROPS")
    if any(k in q for k in ["suitable for my soil", "my soil", "soil", "ph", "ମାଟି"]):
        intents.append("SOIL")
    if any(k in q for k in ["fertilizer", "fertiliser", "urea", "dap", "potash", "npk", "manure", "compost", "ସାର", "ୟୁରିଆ"]):
        intents.append("FERTILIZER")
    if any(k in q for k in ["irrigat", "water", "moisture", "ପାଣି", "ଜଳସେଚନ"]):
        intents.append("IRRIGATION")
    if any(k in q for k in ["when should i plant", "when to plant", "when to sow", "planting", "sowing", "କେବେ ବୁଣିବି", "କେବେ ଲଗାଇବି"]):
        intents.append("PLANTING_TIMING")
    if any(k in q for k in ["how should i cultivate", "how to cultivate", "how to grow", "cultivation", "harvest", "କିପରି ଚାଷ", "ଚାଷ ପ୍ରଣାଳୀ", "ଅମଳ"]):
        intents.append("CULTIVATION")
    if any(k in q for k in ["improve", "increase", "boost", "yield", "production", "productivity", "ଅମଳ ବଢ଼ାଇବା", "ଅମଳ", "ଉତ୍ପାଦନ"]):
        intents.append("YIELD")
    if any(k in q for k in ["disease", "yellow", "spot", "blight", "blast", "tungro", "bph", "hopper", "borer", "aphid", "wilt", "pest", "insect", "leaf", "leaves", "ରୋଗ", "ପତ୍ର", "ପୋକ", "ହଳଦିଆ", "ମହିଷା", "ଦାଗ"]):
        intents.append("DISEASE_PEST")
    if any(k in q for k in ["which crop", "what crop", "suitable", "best crop", "what about", "କେଉଁ ଫସଲ", "ଭଲ ଫସଲ"]):
        if "SOIL" not in intents and "NEXT_SEASON_CROPS" not in intents:
            intents.append("CROP_SUITABILITY")
    if any(k in q for k in ["village profile", "village info", "about my village", "complete agricultural profile", "all data", "full profile", "district info", "ଗ୍ରାମ ବିବରଣୀ", "ମୋ ଗ୍ରାମ", "ସମ୍ପୂର୍ଣ୍ଣ ତଥ୍ୟ"]):
        intents.extend(["WEATHER_CURRENT", "SOIL", "CROP_SUITABILITY", "SCHEMES", "RISK"])
    if any(k in q for k in ["risk", "alert", "drought", "warning", "ବିପଦ", "ମରୁଡ଼ି", "ସତର୍କତା"]):
        if "RISK" not in intents:
            intents.append("RISK")
    if not intents or any(k in q for k in ["what should i do", "my crop", "କଣ କରିବି"]):
        if not intents:
            intents.append("GENERAL_CROP_ACTION")
    return list(dict.fromkeys(intents))


def process_sathi_chat(
    session_id: str,
    message: str,
    context: dict | None = None,
    explicit_lang: str | None = None,
    user_id: int | None = None,
) -> dict:
    context = context or {}
    msg_clean = (message or "").strip()
    if not msg_clean:
        return {"status": "error", "message": "Message cannot be empty."}

    lang = detect_preferred_language(msg_clean, explicit_lang or context.get("language"))
    mem = _load_session_context(session_id)

    # Maintain location context across turns, supporting Map pin coordinates (lat/lon) as well as IDs
    village_id = context.get("village_id") or mem.get("last_village_id")
    district_id = context.get("district_id")
    if not village_id and context.get("latitude") is not None and context.get("longitude") is not None:
        try:
            snapped = find_nearest_odisha_village(float(context["latitude"]), float(context["longitude"]))
            if snapped:
                village_id = snapped["village_id"]
                district_id = snapped["district_id"]
        except Exception:
            pass

    v_info, matched_candidates = _tool_resolve_location(village_id, district_id, msg_clean)
    if v_info:
        village_id = v_info["village_id"]
        district_id = v_info["district_id"]

    # Resolve crop context from current message -> UI selected crop -> conversation memory -> Odisha default
    msg_crop = _extract_crop_from_text(msg_clean)
    active_crop = msg_crop or context.get("crop") or mem.get("last_crop") or "Rice"
    crop_profile = CROP_AGRONOMY.get(active_crop, CROP_AGRONOMY["Rice"])

    intents = classify_question_intents(msg_clean)
    stage_info = get_current_and_next_odisha_stage()
    tools_called = []

    # Parallel retrieval of live external/DB sources (Open-Meteo + ISRIC SoilGrids + Top Crops + Risk Alerts)
    needs_weather = any(i in intents for i in (
        "WEATHER_CURRENT", "WEATHER_FORECAST", "HEAVY_RAIN_PRECAUTION",
        "IRRIGATION", "FERTILIZER", "DISEASE_PEST", "SOIL", "RISK", "GENERAL_CROP_ACTION",
    ))
    needs_soil = "SOIL" in intents
    needs_crops = "CROP_SUITABILITY" in intents
    needs_risk = "RISK" in intents

    weather_bundle = None
    prefetched_soil = None
    prefetched_crops: list[dict] = []
    prefetched_alerts: list[dict] = []

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_weather = pool.submit(fetch_village_weather_bundle, int(village_id)) if (village_id and needs_weather) else None
        f_soil = (
            pool.submit(
                _tool_fetch_soilgrids,
                float(v_info["latitude"]),
                float(v_info["longitude"]),
            )
            if (needs_soil and v_info and v_info.get("latitude") is not None and v_info.get("longitude") is not None)
            else None
        )
        f_crops = pool.submit(_tool_get_district_top_crops, district_id) if (needs_crops and district_id) else None
        f_alerts = pool.submit(_tool_get_risk_alerts, village_id, district_id) if needs_risk else None

        if f_weather is not None:
            weather_bundle = f_weather.result()
            tools_called.append("get_weather")
        if f_soil is not None:
            prefetched_soil = f_soil.result()
        if f_crops is not None:
            prefetched_crops = f_crops.result()
        if f_alerts is not None:
            prefetched_alerts = f_alerts.result()

    dist_en = v_info["district_name_en"] if v_info else "Odisha"
    dist_or = (v_info["district_name_or"] or dist_en) if v_info else "ଓଡ଼ିଶା"
    zone_en, zone_or, soil_en, soil_or, mandi_en = OUAT_DISTRICT_PROFILES.get(
        dist_en,
        ("Odisha Agro-Climatic Region", "ଓଡ଼ିଶା କୃଷି-ଜଳବାୟୁ ଅଞ୍ଚଳ", "Alluvial & Red Loamy", "ପଟୁ ଓ ଲାଲ ଦୋରସା ମାଟି", "Local Regulated Market Committee (RMC)"),
    )

    sections_en: list[str] = []
    sections_or: list[str] = []

    # Compact natural location badge header (only when location is resolved)
    if v_info:
        tools_called.append("get_village_information")
        sections_en.append(
            f"📍 **{v_info['village_name_en']}** ({v_info['gp_name_en']} GP, {v_info['block_name_en']} Block, {dist_en}, Odisha) | Crop: **{active_crop}**"
        )
        sections_or.append(
            f"📍 **{v_info['village_name_or'] or v_info['village_name_en']}** ({v_info['gp_name_or'] or v_info['gp_name_en']} ପଞ୍ଚାୟତ, {v_info['block_name_or'] or v_info['block_name_en']} ବ୍ଲକ, {dist_or}) | ଫସଲ: **{crop_profile['or_name']}**"
        )
        if len(matched_candidates) > 1:
            dup_en = "\n".join(
                f"- **{c['village_name_en']}** — {c['gp_name_en']} GP, {c['block_name_en']} Block (LGD: {c['lgd_code']})"
                for c in matched_candidates[:5]
            )
            dup_or = "\n".join(
                f"- **{c['village_name_or'] or c['village_name_en']}** — {c['gp_name_or'] or c['gp_name_en']} ପଞ୍ଚାୟତ, {c['block_name_or'] or c['block_name_en']} ବ୍ଲକ (LGD: {c['lgd_code']})"
                for c in matched_candidates[:5]
            )
            sections_en.append(f"🔎 **Multiple villages match this name (by Gram Panchayat):**\n{dup_en}")
            sections_or.append(f"🔎 **ଏହି ନାମରେ ଏକାଧିକ ଗ୍ରାମ ଅଛି (ଗ୍ରାମ ପଞ୍ଚାୟତ ଅନୁଯାୟୀ):**\n{dup_or}")

    cur = (weather_bundle or {}).get("current") if (weather_bundle and weather_bundle.get("status") == "success") else None
    fc = (weather_bundle or {}).get("forecast", []) if cur else []

    # 1. Tomorrow / Forecast Rain Direct Answer
    if "WEATHER_FORECAST" in intents:
        if len(fc) >= 2:
            tmrw = fc[1]
            rain_mm = float(tmrw.get("rainfall_mm") or 0.0)
            prob = tmrw.get("rain_prob_pct")
            will_rain_en = "Yes, rain is expected tomorrow." if rain_mm >= 1.0 or (prob is not None and prob >= 50) else "No significant rain is expected tomorrow."
            will_rain_or = "ହଁ, ଆସନ୍ତାକାଲି ବର୍ଷା ହେବାର ସମ୍ଭାବନା ଅଛି।" if rain_mm >= 1.0 or (prob is not None and prob >= 50) else "ନା, ଆସନ୍ତାକାଲି ବିଶେଷ ବର୍ଷା ସମ୍ଭାବନା ନାହିଁ।"
            prob_txt = f" ({prob}% probability)" if prob is not None else ""
            rain_5d = round(sum(float(d.get("rainfall_mm") or 0.0) for d in fc[:5]), 1)
            sections_en.append(
                f"🌧️ **Tomorrow ({tmrw['date']}): {will_rain_en}**\n"
                f"- Expected Rainfall: **{rain_mm} mm**{prob_txt} | Condition: **{tmrw['condition_en']}**\n"
                f"- Temperature: **{tmrw['temp_min']}°C – {tmrw['temp_max']}°C** | Max Wind: **{tmrw['wind_speed_max']} km/h**\n"
                f"- 5-Day Total Forecast Rain: **{rain_5d} mm** (Source: Live Forecast)"
            )
            sections_or.append(
                f"🌧️ **ଆସନ୍ତାକାଲି ({tmrw['date']}): {will_rain_or}**\n"
                f"- ସମ୍ଭାବ୍ୟ ବର୍ଷା: **{rain_mm} ମି.ମି.** | ଅବସ୍ଥା: **{tmrw['condition_or']}**\n"
                f"- ତାପମାତ୍ରା: **{tmrw['temp_min']}°C – {tmrw['temp_max']}°C** | ପବନ: **{tmrw['wind_speed_max']} km/h**\n"
                f"- ଆଗାମୀ ୫ ଦିନର ମୋଟ ବର୍ଷା: **{rain_5d} ମି.ମି.**"
            )
        else:
            sections_en.append("⚠️ Live forecast data is currently unavailable for this location. Select a georeferenced Odisha village to load tomorrow's rainfall forecast.")
            sections_or.append("⚠️ ବର୍ତ୍ତମାନ ଏହି ସ୍ଥାନ ପାଇଁ ଲାଇଭ୍ ପାଣିପାଗ ପୂର୍ବାନୁମାନ ଉପଲବ୍ଧ ନାହିଁ। ଦୟାକରି ଆପଣଙ୍କ ଜିଲ୍ଲା ଓ ଗାଁ ବାଛନ୍ତୁ।")

    # 2. Current Live Weather
    if "WEATHER_CURRENT" in intents:
        if cur:
            sections_en.append(
                f"🌦️ **Current Local Weather ({weather_bundle['data_type']}):**\n"
                f"- Condition: **{cur['weather_condition']}** | Air Temp: **{cur['temperature']}°C** (Min {cur['temp_min']}° / Max {cur['temp_max']}°)\n"
                f"- Soil Surface Temp (0cm): **{cur.get('soil_temp_0cm_c', '—')}°C** | Topsoil Moisture: **{cur.get('soil_moisture_pct', '—')}%**\n"
                f"- Wind: **{cur['wind_speed']} km/h** ({cur.get('wind_cardinal', '—')}, gusts {cur.get('wind_gusts', '—')} km/h) | Rain: **{cur.get('rain_live_mm', 0)} mm** | Humidity: **{cur['humidity']}%**"
            )
            sections_or.append(
                f"🌦️ **ବର୍ତ୍ତମାନର ସ୍ଥାନୀୟ ପାଣିପାଗ ({weather_bundle['data_type']}):**\n"
                f"- ଅବସ୍ଥା: **{cur['weather_condition_or']}** | ବାୟୁ ତାପମାତ୍ରା: **{cur['temperature']}°C** (ସର୍ବନିମ୍ନ {cur['temp_min']}° / ସର୍ବାଧିକ {cur['temp_max']}°)\n"
                f"- ମାଟି ତାପମାତ୍ରା (0cm): **{cur.get('soil_temp_0cm_c', '—')}°C** | ମାଟି ଆର୍ଦ୍ରତା: **{cur.get('soil_moisture_pct', '—')}%**\n"
                f"- ପବନ: **{cur['wind_speed']} km/h** ({cur.get('wind_cardinal', '—')}) | ବର୍ଷା: **{cur.get('rain_live_mm', 0)} ମି.ମି.** | ଆର୍ଦ୍ରତା: **{cur['humidity']}%**"
            )
        else:
            sections_en.append("⚠️ Live weather could not be retrieved right now. Select an Odisha village or retry shortly.")
            sections_or.append("⚠️ ବର୍ତ୍ତମାନ ଲାଇଭ୍ ପାଣିପାଗ ମିଳିପାରିଲା ନାହିଁ। ଦୟାକରି ଗାଁ ବାଛି ପୁଣି ଚେଷ୍ଟା କରନ୍ତୁ।")

    # 3. Heavy Rainfall Precautions
    if "HEAVY_RAIN_PRECAUTION" in intents:
        rain_3d = round(sum(float(d.get("rainfall_mm") or 0.0) for d in fc[:3]), 1) if fc else None
        live_status_en = f"Current 3-day local forecast rainfall is **{rain_3d} mm**." if rain_3d is not None else "Live local rainfall data is not loaded."
        live_status_or = f"ଆଗାମୀ ୩ ଦିନ ପାଇଁ ସ୍ଥାନୀୟ ବର୍ଷା ପୂର୍ବାନୁମାନ **{rain_3d} ମି.ମି.** ଅଛି।" if rain_3d is not None else ""
        sections_en.append(
            f"⛈️ **Heavy Rainfall Precautions ({active_crop}):** {live_status_en}\n"
            f"- **Drainage:** Open bund outlets immediately in lowland paddy, vegetable, and pulse plots to prevent root asphyxiation.\n"
            f"- **Harvest Protection:** Move harvested paddy/grain to covered elevated platforms or cover stacks with waterproof tarpaulins.\n"
            f"- **Pause Inputs:** Postpone urea top-dressing and foliar spraying until rainfall stops so nutrients are not washed away.\n"
            f"- **Post-Rain Scouting:** Inspect leaves 2–3 days after heavy rain for fungal spots (Blast/Blight) as humidity rises."
        )
        sections_or.append(
            f"⛈️ **ପ୍ରବଳ ବର୍ଷା ସମୟରେ ସତର୍କତା ({crop_profile['or_name']}):** {live_status_or}\n"
            f"- **ଜଳ ନିଷ୍କାସନ:** ତଳିଆ ଧାନ, ପନିପରିବା ଓ ଡାଲି ଜମିରୁ ତୁରନ୍ତ ପାଣି ନିଷ୍କାସନ ନାଳ ଖୋଲା ରଖନ୍ତୁ।\n"
            f"- **ଅମଳ ସୁରକ୍ଷା:** ଖଳାରେ ଥିବା ଅମଳ ଫସଲକୁ ଉଚ୍ଚ ସ୍ଥାନରେ ରଖି ତାରପୋଲିନ୍ ରେ ଘୋଡ଼ାଇ ଦିଅନ୍ତୁ।\n"
            f"- **ସାର ଓ ସିଞ୍ଚନ ସ୍ଥଗିତ:** ବର୍ଷା ସମୟରେ ୟୁରିଆ କିମ୍ବା ଔଷଧ ସିଞ୍ଚନ କରନ୍ତୁ ନାହିଁ।\n"
            f"- **ପରବର୍ତ୍ତୀ ଯାଞ୍ଚ:** ବର୍ଷା କମିବାର ୨–୩ ଦିନ ପରେ ପତ୍ରରେ କବକ ରୋଗ ଲକ୍ଷଣ ଯାଞ୍ଚ କରନ୍ତୁ।"
        )

    # 4. Crop Suitability (Current Season)
    if "CROP_SUITABILITY" in intents:
        top_crops = prefetched_crops
        tools_called.append("district_crop_history")
        if top_crops:
            lines_en = "\n".join(f"- **{c['crop_name_en']}** ({c['crop_season']}): District historical average **{c['avg_yield_t_ha']} t/ha**" for c in top_crops[:5])
            lines_or = "\n".join(f"- **{c['crop_name_or'] or c['crop_name_en']}** ({c['crop_season']}): ଜିଲ୍ଲା ହାରାହାରି ଅମଳ **{c['avg_yield_t_ha']} ଟନ୍/ହେକ୍ଟର**" for c in top_crops[:5])
            sections_en.append(
                f"🌾 **Suitable Crops for {dist_en} ({zone_en}):**\n{lines_en}\n"
                f"- **Current Window ({stage_info['stage_en']}):** Ideal for Rabi Moong, Urad, Mustard, Groundnut, Potato, and winter vegetables where moisture/irrigation permits."
            )
            sections_or.append(
                f"🌾 **{dist_or} ({zone_or}) ପାଇଁ ଉପଯୁକ୍ତ ଫସଲ:**\n{lines_or}\n"
                f"- **ବର୍ତ୍ତମାନ ସମୟ ({stage_info['stage_or']}):** ମୁଗ, ବିରି, ସୋରିଷ, ଚିନାବାଦାମ, ଆଳୁ ଓ ଶୀତকালীন ପନିପରିବା ପାଇଁ ଅନୁକୂଳ।"
            )
        else:
            sections_en.append(f"🌾 **Odisha Crop Suitability ({stage_info['stage_en']}):** Paddy, Maize, and Ragi excel in Kharif; Moong, Urad, Groundnut, Mustard, Potato, and vegetables suit Rabi.")
            sections_or.append(f"🌾 **ଓଡ଼ିଶା ଫସଲ ପରାମର୍ଶ ({stage_info['stage_or']}):** ଖରିଫରେ ଧାନ, ମକା, ମାଣ୍ଡିଆ ଏବଂ ରବିରେ ମୁଗ, ବିରି, ଚିନାବାଦାମ, ସୋରିଷ ଓ ପନିପରିବା ଭଲ ହୁଏ।")

    # 5. Next Season Crop Planning
    if "NEXT_SEASON_CROPS" in intents:
        sections_en.append(
            f"📅 **Next Season Plan ({stage_info['next_season']}) for {dist_en}:**\n"
            f"- Recommended crops: {stage_info['next_crops_en']}\n"
            f"- **Tip:** Choose short-duration pulse or oilseed rotations after paddy to restore soil nitrogen naturally."
        )
        sections_or.append(
            f"📅 **{dist_or} ପାଇଁ ଆଗାମୀ ଋତୁ ({stage_info['next_season']}) ଫସଲ ଯୋଜନା:**\n"
            f"- ଉପଯୁକ୍ତ ଫସଲ: {stage_info['next_crops_or']}\n"
            f"- **ପରାମର୍ଶ:** ଧାନ ପରେ ଡାଲି କିମ୍ବା ତୈଳବୀଜ ଫସଲ ଚାଷ କଲେ ମାଟିର ଉର୍ବରତା ବଢ଼େ।"
        )

    # 6. Soil Suitability & Health (Live ISRIC SoilGrids v2.0 + Open-Meteo Moisture + OUAT Soil Group)
    if "SOIL" in intents:
        sg = prefetched_soil
        sm_txt_en = f"Live topsoil moisture is **{cur['soil_moisture_pct']}%** at **{cur['soil_temp_0cm_c']}°C**." if (cur and cur.get("soil_moisture_pct") is not None) else ""
        sm_txt_or = f"ବର୍ତ୍ତମାନ ମାଟି ପୃଷ୍ଠ ଆର୍ଦ୍ରତା **{cur['soil_moisture_pct']}%** ଓ ତାପମାତ୍ରା **{cur['soil_temp_0cm_c']}°C** ଅଛି।" if (cur and cur.get("soil_moisture_pct") is not None) else ""
        sg_en = ""
        sg_or = ""
        if sg:
            tools_called.append("soilgrids_lookup")
            sg_en = (
                f"- **Spatial Topsoil Estimate (0–5 cm, ISRIC SoilGrids):** "
                f"pH **{sg['ph']}**, Clay **{sg['clay_pct']}%**, Sand **{sg['sand_pct']}%**, Silt **{sg['silt_pct']}%**, Organic Carbon **{sg['organic_carbon_g_kg']} g/kg**.\n"
            )
            sg_or = (
                f"- **ଭୌଗୋଳିକ ମାଟି ଆକଳନ (ISRIC SoilGrids 0–5 cm):** "
                f"pH **{sg['ph']}**, ଚିକିଟା **{sg['clay_pct']}%**, ବାଲି **{sg['sand_pct']}%**, ଜୈବ ଅଙ୍ଗାରକ **{sg['organic_carbon_g_kg']} g/kg**।\n"
            )
        sections_en.append(
            f"🌱 **Soil Insights for {active_crop} in {dist_en}:**\n"
            f"- **Regional Soil Profile ({zone_en}):** {soil_en}. {sm_txt_en}\n"
            f"{sg_en}"
            f"- **Crop Soil Requirement:** {crop_profile['soil_en']}\n"
            f"- **Note:** Confirm plot-specific pH & N-P-K via your **Soil Health Card** at the Block Agriculture Office before lime or micronutrient application."
        )
        sections_or.append(
            f"🌱 **{dist_or} ରେ {crop_profile['or_name']} ପାଇଁ ମାଟି ବିଶ୍ଳେଷଣ:**\n"
            f"- **ଆଞ୍ଚଳିକ ମାଟି ({zone_or}):** {soil_or}। {sm_txt_or}\n"
            f"{sg_or}"
            f"- **ଫସଲ ଆବଶ୍ୟକତା:** {crop_profile['soil_or']}\n"
            f"- **ସୂଚନା:** ଜମିର ସଠିକ୍ pH ଓ N-P-K ମାତ୍ରା ପାଇଁ **ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ (Soil Health Card)** ପରୀକ୍ଷା କରାନ୍ତୁ।"
        )

    # 7. Planting / Sowing Timing
    if "PLANTING_TIMING" in intents:
        sections_en.append(
            f"🗓️ **Best Planting Time for {active_crop} ({dist_en}):**\n"
            f"- {crop_profile['sowing_window_en']}\n"
            f"- **Current Stage:** {stage_info['stage_en']}."
        )
        sections_or.append(
            f"🗓️ **{crop_profile['or_name']} ବୁଣିବା / ଲଗାଇବାର ଉପଯୁକ୍ତ ସମୟ ({dist_or}):**\n"
            f"- {crop_profile['sowing_window_or']}\n"
            f"- **ବର୍ତ୍ତମାନର ଅବସ୍ଥା:** {stage_info['stage_or']}।"
        )

    # 8. Crop Cultivation How-To
    if "CULTIVATION" in intents:
        sections_en.append(
            f"📘 **Cultivation Guide for {active_crop} ({dist_en}):**\n"
            f"- **Timing:** {crop_profile['sowing_window_en']}\n"
            f"- **Field Practice:** {crop_profile['cultivation_en']}\n"
            f"- **Soil Fit:** {crop_profile['soil_en']}"
        )
        sections_or.append(
            f"📘 **{crop_profile['or_name']} ଚାଷ ପ୍ରଣାଳୀ ({dist_or}):**\n"
            f"- **ସମୟ:** {crop_profile['sowing_window_or']}\n"
            f"- **ଚାଷ ପଦ୍ଧତି:** {crop_profile['cultivation_or']}\n"
            f"- **ମାଟି:** {crop_profile['soil_or']}"
        )

    # 9. Fertilizer & Irrigation Advisory (Live Weather + Smart Advisory Engine, ZERO ML jargon!)
    if "FERTILIZER" in intents or "IRRIGATION" in intents or "GENERAL_CROP_ACTION" in intents:
        cur_rain_5d = sum(float(d.get("rainfall_mm") or 0.0) for d in fc[:5]) if fc else 10.0
        cur_temp = float(cur["temperature"]) if cur else 26.0
        cur_sm = float(cur["soil_moisture_pct"]) if (cur and cur.get("soil_moisture_pct") is not None) else 40.0

        rl_res, rl_code = get_rl_recommendation_service({
            "crop": active_crop,
            "growth_stage": context.get("growth_stage") if context.get("growth_stage") is not None else stage_info["stage_idx"],
            "soil_moisture": cur_sm,
            "rainfall": cur_rain_5d,
            "temperature": cur_temp,
            "soil_type": "Alluvial",
            "irrigation_available": True,
            "village_id": village_id,
        }, user_id=user_id)
        tools_called.append("get_agricultural_recommendation")

        if "FERTILIZER" in intents:
            rain_warn_en = " ⚠️ Heavy rain is forecast in the next 5 days—delay top-dressing to prevent nutrient leaching." if cur_rain_5d >= 45 else " ✅ Low 5-day rain forecast allows safe split application."
            rain_warn_or = " ⚠️ ଆଗାମୀ ୫ ଦିନରେ ଅଧିକ ବର୍ଷା ସମ୍ଭାବନା ଅଛି—ସାର ପ୍ରୟୋଗ ସ୍ଥଗିତ ରଖନ୍ତୁ।" if cur_rain_5d >= 45 else " ✅ ବର୍ଷା ସମ୍ଭାବନା କମ୍ ଥିବାରୁ ସାର ପ୍ରୟୋଗ ସୁରକ୍ଷିତ।"
            sections_en.append(
                f"🧪 **Fertilizer Guidance for {active_crop}:**\n"
                f"- {crop_profile['fertilizer_en']}\n"
                f"- **Local Timing Check:**{rain_warn_en}"
            )
            sections_or.append(
                f"🧪 **{crop_profile['or_name']} ପାଇଁ ସାର ପରାମର୍ଶ:**\n"
                f"- {crop_profile['fertilizer_or']}\n"
                f"- **ସ୍ଥାନୀୟ ପାଗ ସୂଚନା:**{rain_warn_or}"
            )
        elif rl_code == 200:
            rd = rl_res["data"]
            sections_en.append(
                f"💧 **Local Farming Recommendation ({stage_info['stage_en']}):**\n"
                f"- **Recommended Action:** {rd['recommended_action_en']}\n"
                f"- **Why:** {rd['reason_en']}"
            )
            sections_or.append(
                f"💧 **ସ୍ଥାନୀୟ କୃଷି ପରାମର୍ଶ ({stage_info['stage_or']}):**\n"
                f"- **ସୁପାରିଶ:** {rd['recommended_action_or']}\n"
                f"- **କାରଣ:** {rd['reason_or']}"
            )

    # 10. Yield Estimation & Productivity Improvement
    if "YIELD" in intents:
        y_res, y_code = predict_crop_yield_service({
            "district": dist_en if dist_en != "Odisha" else "Khordha",
            "crop": active_crop,
            "season": stage_info["season"],
            "cultivated_area": context.get("cultivated_area") or 1.0,
            "village_id": village_id,
        }, user_id=user_id)
        tools_called.append("predict_crop_yield")
        est_line_en = ""
        est_line_or = ""
        if y_code == 200:
            yd = y_res["data"]
            ui = yd["uncertainty_interval_80pct"]
            est_line_en = f"- **Expected District Benchmark ({yd['input_summary']['district']}):** ~**{yd['estimated_yield_t_ha']} t/ha** ({yd['estimated_yield_quintal_ha']} quintals/ha; typical range {ui['p10_low_t_ha']}–{ui['p90_high_t_ha']} t/ha).\n"
            est_line_or = f"- **ଜିଲ୍ଲା ସମ୍ଭାବ୍ୟ ଅମଳ ({yd['input_summary']['district']}):** ~**{yd['estimated_yield_t_ha']} ଟନ୍/ହେକ୍ଟର** ({yd['estimated_yield_quintal_ha']} କୁଇଣ୍ଟାଲ/ହେକ୍ଟର; ପରିସର {ui['p10_low_t_ha']}–{ui['p90_high_t_ha']} ଟନ୍/ହେକ୍ଟର)।\n"
        sections_en.append(
            f"📈 **Improving {active_crop} Yield in {dist_en}:**\n"
            f"{est_line_en}"
            f"- **Key Actions:** {crop_profile['yield_tips_en']}"
        )
        sections_or.append(
            f"📈 **{dist_or} ରେ {crop_profile['or_name']} ଅମଳ ବୃଦ୍ଧି ପରାମର୍ଶ:**\n"
            f"{est_line_or}"
            f"- **ମୁଖ୍ୟ ପଦକ୍ଷେପ:** {crop_profile['yield_tips_or']}"
        )

    # 11. Leaf Disease & Pest Symptoms (Connected to Live Local Humidity!)
    if "DISEASE_PEST" in intents:
        low = msg_clean.lower()
        hum_note_en = f" Local humidity is currently **{cur['humidity']}%** — elevated humidity accelerates fungal spread." if (cur and float(cur.get("humidity") or 0) >= 80) else ""
        hum_note_or = f" ବର୍ତ୍ତମାନ ସ୍ଥାନୀୟ ଆର୍ଦ୍ରତା **{cur['humidity']}%** ଅଛି, ଯାହା କବକ ରୋଗ ବଢ଼ାଇପାରେ।" if (cur and float(cur.get("humidity") or 0) >= 80) else ""

        if any(w in low for w in ["yellow", "ହଳଦିଆ", "chlorosis"]):
            sections_en.append(
                f"🍃 **Why {active_crop} Leaves Turn Yellow:**{hum_note_en}\n"
                f"1. **Nutrient Deficiency:** Nitrogen deficiency yellows older lower leaves uniformly; Zinc deficiency causes rusty-brown spots near leaf bases.\n"
                f"2. **Waterlogging / Root Stress:** Standing stagnant water suffocates roots—drain excess water intermittently.\n"
                f"3. **Viral / Fungal Infection (e.g., Rice Tungro or Blast):** Stunted yellow-orange leaves may indicate Tungro spread by green leafhoppers.\n"
                f"- **Next Step:** Upload a clear leaf photo in **Plant Leaf Disease Scan** for visual confirmation, and consult your Block Agriculture Officer before spraying."
            )
            sections_or.append(
                f"🍃 **{crop_profile['or_name']} ପତ୍ର ହଳଦିଆ ପଡ଼ିବାର କାରଣ:**{hum_note_or}\n"
                f"1. **ପୋଷକ ତତ୍ତ୍ୱ ଅଭାବ:** ଯବକ୍ଷାରଜାନ ଅଭାବରେ ତଳ ପତ୍ର ହଳଦିଆ ପଡ଼େ ଏବଂ ଜିଙ୍କ୍ ଅଭାବରେ ମାଟିଆ ଦାଗ ଦେଖାଯାଏ।\n"
                f"2. **ଜଳବନ୍ଦୀ:** ଜମିରେ ଦୀର୍ଘ ଦିନ ପାଣି ଜମି ରହିଲେ ମୂଳ ଦୁର୍ବଳ ହୁଏ—ଅତିରିକ୍ତ ପାଣି ନିଷ୍କାସନ କରନ୍ତୁ।\n"
                f"3. **ରୋଗ / ଭୂତାଣୁ (ଟୁଙ୍ଗ୍ରୋ ବା ମହିଷା):** ଗଛ ବଢ଼ିବା ବନ୍ଦ ହୋଇ ହଳଦିଆ ପଡ଼ିଲେ ତୁରନ୍ତ **ପତ୍ର ରୋଗ ପରୀକ୍ଷା** ରେ ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ ଏବଂ କୃଷି ଅଧିକାରୀଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।"
            )
        else:
            sections_en.append(
                f"🍃 **Crop Health & Pest Guidance ({active_crop}):**{hum_note_en}\n"
                f"- Upload a clear close-up photo of the affected leaf in **Plant Leaf Disease Scan** for instant screening.\n"
                f"- Avoid standing water and excess urea, remove severely infected leaves early, and confirm any agrochemical dosage with your local Block Agriculture Officer or Odisha Helpline (**155333**)."
            )
            sections_or.append(
                f"🍃 **ଫସଲ ସ୍ୱାସ୍ଥ୍ୟ ଓ ରୋଗ ପରାମର୍ଶ ({crop_profile['or_name']}):**{hum_note_or}\n"
                f"- ସଠିକ୍ ପରୀକ୍ଷା ପାଇଁ **ପତ୍ର ରୋଗ ପରୀକ୍ଷା** ରେ ଆକ୍ରାନ୍ତ ପତ୍ରର ସ୍ପଷ୍ଟ ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ।\n"
                f"- ଅତ୍ୟଧିକ ୟୁରିଆ ଓ ଜଳବନ୍ଦୀ ଏଡ଼ାନ୍ତୁ ଏବଂ କୌଣସି ଔଷଧ ପ୍ରୟୋଗ ପୂର୍ବରୁ ସ୍ଥାନୀୟ କୃଷି ଅଧିକାରୀ କିମ୍ବା **155333** ରେ ପରାମର୍ଶ ନିଅନ୍ତୁ।"
            )

    # 12. Market Prices & Nearby Markets (STRICT ZERO FABRICATION!)
    if "MARKET" in intents:
        tools_called.append("market_directory")
        sections_en.append(
            f"🏪 **Market Insights for {active_crop} ({dist_en}):**\n"
            f"- **Live Price Notice:** Real-time daily mandi auction prices are not directly connected to this portal right now, so I will not guess or fabricate today's rate.\n"
            f"- **Nearby Regulated Markets:** {mandi_en} and local **PACS / LAMPCS Paddy Procurement Centres**.\n"
            f"- **Where to Check Today's Official Rate:** Check **e-NAM** (`enam.gov.in`), **Agmarknet** (`agmarknet.gov.in`), or the **Odisha Food Supplies P-PAS** portal for current Minimum Support Price (MSP) procurement rates."
        )
        sections_or.append(
            f"🏪 **{dist_or} ରେ {crop_profile['or_name']} ବଜାର ଓ ମଣ୍ଡି ସୂଚନା:**\n"
            f"- **ସୂଚନା:** ଆଜିର ଲାଇଭ୍ ମଣ୍ଡି ଦର ବର୍ତ୍ତମାନ ଏହି ପୋର୍ଟାଲରେ ସିଧାସଳଖ ସଂଯୁକ୍ତ ନାହିଁ, ତେଣୁ ଅନୁମାନରେ କୌଣସି ଦର ଦିଆଯାଉ ନାହିଁ।\n"
            f"- **ନିକଟସ୍ଥ ନିୟନ୍ତ୍ରିତ ବଜାର (RMC):** {mandi_en} ଏବଂ ସ୍ଥାନୀୟ **PACS ଧାନ ମଣ୍ଡି**।\n"
            f"- **ସଠିକ୍ ଦର ଜାଣିବା ପାଇଁ:** **e-NAM**, **Agmarknet**, କିମ୍ବା ଓଡ଼ିଶା ସରକାରଙ୍କ **P-PAS / କୃଷି ହେଲ୍ପଲାଇନ୍ (155333)** ରେ ଯାଞ୍ଚ କରନ୍ତୁ।"
        )

    # 13. Government Schemes & Crop Insurance
    if "SCHEMES" in intents:
        tools_called.append("govt_schemes")
        sections_en.append(
            f"🏛️ **Government Schemes for Odisha Farmers ({dist_en}):**\n"
            f"- **CM-KISAN (Odisha) & PM-KISAN:** Direct financial assistance to eligible small, marginal, and landless farming households.\n"
            f"- **PMFBY (Crop Insurance):** Insurance cover for notified Kharif/Rabi crops against cyclone, flood, drought, and unseasonal rain.\n"
            f"- **P-PAS (Odisha Paddy Procurement):** Guaranteed MSP paddy sale through registered local PACS/LAMPCS.\n"
            f"- **Soil Health Card & MKUY:** Free soil testing and capital subsidy for agri-enterprises.\n"
            f"- **How to Apply:** Register via **Krushak Odisha** (`krushak.odisha.gov.in`), nearest **Mo Seba Kendra / CSC**, or call **Ama Krushi Helpline 155333**."
        )
        sections_or.append(
            f"🏛️ **ଓଡ଼ିଶା କୃଷକଙ୍କ ପାଇଁ ସରକାରୀ ଯୋଜନା ({dist_or}):**\n"
            f"- **CM-KISAN (ଓଡ଼ିଶା) ଓ PM-KISAN:** ଯୋଗ୍ୟ କ୍ଷୁଦ୍ର, ନାମମାତ୍ର ଓ ଭୂମିହୀନ ଚାଷୀଙ୍କ ପାଇଁ ପ୍ରତ୍ୟକ୍ଷ ଆର୍ଥିକ ସହାୟତା।\n"
            f"- **PMFBY (ପ୍ରଧାନମନ୍ତ୍ରୀ ଫସଲ ବୀମା):** ବାତ୍ୟା, ବନ୍ୟା, ମରୁଡ଼ି ଓ ଅଦିନିଆ ବର୍ଷା କ୍ଷତି ପାଇଁ ବୀମା ସୁରକ୍ଷା।\n"
            f"- **P-PAS ଧାନ ସଂଗ୍ରହ:** ପଞ୍ଜୀକୃତ PACS ମଣ୍ଡି ମାଧ୍ୟମରେ ସରକାରୀ ସର୍ବନିମ୍ନ ସହାୟକ ମୂଲ୍ୟ (MSP) ରେ ଧାନ ବିକ୍ରି।\n"
            f"- **ଆବେଦନ:** **କୃଷକ ଓଡ଼ିଶା (Krushak Odisha)** ପୋର୍ଟାଲ୍, ନିକଟସ୍ଥ **ମୋ ସେବା କେନ୍ଦ୍ର (CSC)** କିମ୍ବା **155333** ହେଲ୍ପଲାଇନ୍ ରେ ଯୋଗାଯୋଗ କରନ୍ତୁ।"
        )

    # 14. Farm Equipment & Mechanization
    if "EQUIPMENT" in intents:
        sections_en.append(
            "🚜 **Farming Equipment & Odisha Subsidy Support:**\n"
            "- For current field operations, consider conoweeders (rice weed control), power tillers, zero-till seed drills (for fast Rabi pulse sowing), and tarpaulins/mini-threshers for harvest safety.\n"
            "- **Subsidy Application:** Check Odisha Farm Mechanization subsidies through **Krushak Odisha / GO-SUGAM** (`sugam.odisha.gov.in`) or your Block Agriculture Officer."
        )
        sections_or.append(
            "🚜 **କୃଷି ଯନ୍ତ୍ରପାତି ଓ ସବସିଡି ସୂଚନା:**\n"
            "- କୋନୋୱିଡର୍, ପାୱାର ଟିଲର୍, ଜିରୋ-ଟିଲ୍ ସିଡ୍ ଡ୍ରିଲ୍ (ରବି ଡାଲି ବୁଣା ପାଇଁ) ଏବଂ ଅମଳ ସୁରକ୍ଷା ପାଇଁ ଥ୍ରେସର୍ ବ୍ୟବହାର କରିପାରିବେ।\n"
            "- **ସବସିଡି ଆବେଦନ:** ଓଡ଼ିଶା ସରକାରଙ୍କ **GO-SUGAM** ପୋର୍ଟାଲ୍ କିମ୍ବା ବ୍ଲକ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ଯୋଗାଯୋଗ କରନ୍ତୁ।"
        )

    # 15. Active Risk Alerts
    if "RISK" in intents:
        alerts = prefetched_alerts
        tools_called.append("risk_alerts")
        if alerts:
            a_en = "\n".join(f"- [{a['severity']}] **{a['title_en']}**: {a['description_en']}" for a in alerts[:3])
            a_or = "\n".join(f"- [{a['severity']}] **{a.get('title_or') or a['title_en']}**: {a.get('description_or') or a['description_en']}" for a in alerts[:3])
            sections_en.append(f"⚠️ **Active Local Risk Alerts:**\n{a_en}")
            sections_or.append(f"⚠️ **ସକ୍ରିୟ ସ୍ଥାନୀୟ କୃଷି ସତର୍କତା:**\n{a_or}")
        else:
            sections_en.append("✅ No high-severity weather alerts are currently active for this area in the database.")
            sections_or.append("✅ ବର୍ତ୍ତମାନ ଏହି ଅଞ୍ଚଳ ପାଇଁ କୌଣସି ଗୁରୁତର ପାଣିପାଗ ସତର୍କତା ନାହିଁ।")

    fallback_reply = "\n\n".join(sections_or if lang == "or" else sections_en)
    loc_label = (
        f"{v_info['village_name_en']}, {v_info['gp_name_en']} GP, {v_info['block_name_en']} Block, {dist_en}, Odisha, India"
        if v_info
        else "Odisha, India"
    )
    llm_reply = _synthesize_with_llm(
        message=msg_clean,
        lang=lang,
        location_label=loc_label,
        active_crop=active_crop,
        stage_info=stage_info,
        history_lines=list(reversed(mem.get("recent_user_messages", []))),
        grounded_facts="\n\n".join(sections_en),
    )
    reply_text = llm_reply or fallback_reply

    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO sathi_conversations (session_id, user_id, village_id, language, sender, message_text, tools_used_json)
                VALUES (:sid, :uid, :vid, :lang, 'user', :msg, NULL)
            """),
            {"sid": session_id[:80], "uid": user_id, "vid": int(village_id) if village_id else None, "lang": lang, "msg": msg_clean},
        )
        res = conn.execute(
            text("""
                INSERT INTO sathi_conversations (session_id, user_id, village_id, language, sender, message_text, tools_used_json)
                VALUES (:sid, :uid, :vid, :lang, 'sathi', :msg, :tools)
            """),
            {
                "sid": session_id[:80],
                "uid": user_id,
                "vid": int(village_id) if village_id else None,
                "lang": lang,
                "msg": reply_text,
                "tools": json.dumps(tools_called),
            },
        )
        assistant_msg_id = res.lastrowid

    return {
        "status": "success",
        "data": {
            "message_id": assistant_msg_id,
            "session_id": session_id,
            "language": lang,
            "gemini_verified": bool(llm_reply),
            "intents_detected": intents,
            "active_crop": active_crop,
            "current_stage": stage_info,
            "tools_used": tools_called,
            "context_resolved": {
                "country": "India",
                "state": "Odisha",
                "village_id": v_info["village_id"] if v_info else None,
                "village_name_en": v_info["village_name_en"] if v_info else None,
                "village_name_or": v_info["village_name_or"] if v_info else None,
                "gp_name_en": v_info["gp_name_en"] if v_info else None,
                "block_name_en": v_info["block_name_en"] if v_info else None,
                "district_name_en": v_info["district_name_en"] if v_info else None,
                "district_name_or": v_info["district_name_or"] if v_info else None,
            },
            "reply": reply_text,
            "reply_or": "\n\n".join(sections_or),
            "reply_en": "\n\n".join(sections_en),
        },
    }
