import base64
import datetime as dt
import gc
import io
import json
import re
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from pymongo import ASCENDING

from config import Config
from database import clean_doc, db, get_next_sequence
from project_paths import PROJECT_DIR

ML_DIR = PROJECT_DIR / "ml"
sys.path.insert(0, str(ML_DIR / "recommendation_engine"))
sys.path.insert(0, str(ML_DIR / "plant_disease"))

_LOCK = threading.Lock()
_YIELD_BUNDLE: dict | None = None
_RL_MODEL: Any = None
_RL_REPORT: dict | None = None
_DL_MODELS: dict[str, Any] = {}
_ONNX_DL_MODELS: dict[str, Any] = {}
_DL_CLASS_META: dict | None = None
_OOD_MODEL: Any = None
_OOD_CATEGORIES: list[str] = []
_TORCH_CONFIGURED = False


class _NumpyDQNPolicy:
    """Bit-exact NumPy forward pass for the trained Champion DQN (9->64->64->8 MLP) using ~20 KB RAM (zero PyTorch)."""

    def __init__(self, weights_path: Path):
        data = np.load(weights_path)
        self.W0 = data["W0"].astype(np.float32)
        self.b0 = data["b0"].astype(np.float32)
        self.W1 = data["W1"].astype(np.float32)
        self.b1 = data["b1"].astype(np.float32)
        self.W2 = data["W2"].astype(np.float32)
        self.b2 = data["b2"].astype(np.float32)

    def predict(self, obs, deterministic: bool = True):
        x = np.asarray(obs, dtype=np.float32).reshape(-1)
        h1 = np.maximum(0.0, x @ self.W0.T + self.b0)
        h2 = np.maximum(0.0, h1 @ self.W1.T + self.b1)
        q = h2 @ self.W2.T + self.b2
        return int(np.argmax(q)), None


def _generate_lesion_heatmap_overlay_base64(pil_img: Image.Image) -> str | None:
    """
    Lightweight pure-NumPy/PIL foliar lesion & chlorosis visual attention overlay (<2 MB RAM, zero PyTorch autograd).
    Highlights necrotic brown/dark spots and chlorotic yellow-orange patches on the leaf canvas.
    """
    try:
        base_img = pil_img.convert("RGB").resize((224, 224), Image.BILINEAR)
        arr = np.asarray(base_img, dtype=np.float32)
        hsv = np.asarray(base_img.convert("HSV"), dtype=np.float32)

        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        h_deg = hsv[..., 0] * (360.0 / 255.0)
        s_norm = hsv[..., 1] / 255.0
        v_norm = hsv[..., 2] / 255.0

        leaf_mask = ((s_norm >= 0.14) & (v_norm >= 0.08) & (v_norm <= 0.94)).astype(np.float32)
        chlorosis = np.clip((58.0 - np.abs(h_deg - 42.0)) / 30.0, 0.0, 1.0) * s_norm
        necrosis = np.clip((r - g + 18.0) / 70.0, 0.0, 1.0) * np.clip(1.0 - v_norm * 0.75, 0.0, 1.0)
        excess_g = np.clip((2.0 * g - r - b) / 140.0, 0.0, 1.0)
        anomaly = leaf_mask * np.clip(0.55 * chlorosis + 0.65 * necrosis + 0.25 * (1.0 - excess_g), 0.0, 1.0)

        heat_small = Image.fromarray(np.uint8(np.clip(anomaly * 255.0, 0, 255))).resize((28, 28), Image.BILINEAR)
        heat_smooth = np.asarray(heat_small.resize((224, 224), Image.BILINEAR), dtype=np.float32)
        h_min, h_max = float(heat_smooth.min()), float(heat_smooth.max())
        norm = ((heat_smooth - h_min) / (h_max - h_min)) if (h_max - h_min > 1e-4) else np.zeros_like(heat_smooth)

        cr = np.clip(1.5 - np.abs(4.0 * norm - 3.0), 0.0, 1.0) * 255.0
        cg = np.clip(1.5 - np.abs(4.0 * norm - 2.0), 0.0, 1.0) * 255.0
        cb = np.clip(1.5 - np.abs(4.0 * norm - 1.0), 0.0, 1.0) * 255.0
        cmap = np.stack([cr, cg, cb], axis=-1)

        alpha = np.clip(0.15 + 0.45 * norm, 0.12, 0.60)[..., None]
        blended = np.uint8(np.clip((1.0 - alpha) * arr + alpha * cmap, 0, 255))
        buf = io.BytesIO()
        Image.fromarray(blended).save(buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def _import_torch():
    global _TORCH_CONFIGURED
    import torch

    if not _TORCH_CONFIGURED and Config.LOW_MEMORY_MODE:
        try:
            torch.set_num_threads(1)
        except Exception:
            pass
        _TORCH_CONFIGURED = True
    return torch

BOTANICAL_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(re.escape(k) for k in [
        "leaf", "plant", "cabbage", "head cabbage", "broccoli", "cauliflower",
        "zucchini", "cucumber", "artichoke", "bell pepper", "cardoon",
        "mushroom", "agaric", "gyromitra", "stinkhorn", "earthstar",
        "hen-of-the-woods", "bolete", "coral fungus", "ear", "corn",
        "strawberry", "orange", "lemon", "fig", "pineapple", "banana",
        "jackfruit", "custard apple", "pomegranate", "granny smith", "apple",
        "acorn", "hip", "buckeye", "rapeseed", "daisy", "lady's slipper",
        "hay", "pot", "greenhouse", "squash", "pumpkin", "gourd", "vine",
        "flower", "moss", "fern", "mantis", "leafhopper", "ladybug",
        "grasshopper", "cricket", "butterfly", "monarch", "lycaenid",
        "walking stick", "caterpillar", "leaf beetle", "weevil", "cicada",
        "slug", "snail", "tree frog", "green snake", "vine snake",
        "green mamba", "chameleon", "anole", "green lizard", "bee", "ant",
        "dragonfly", "damselfly", "lacewing",
    ])
    + r")\b",
    re.IGNORECASE,
)

SCREENSHOT_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(re.escape(k) for k in [
        "web site", "website", "crt screen", "monitor", "menu", "desktop computer",
        "laptop", "notebook", "scoreboard", "crossword", "book jacket",
        "comic book", "digital clock", "television", "oscilloscope",
        "typewriter", "computer keyboard", "space bar", "mouse", "modem",
        "printer", "photocopier", "cash machine", "binder",
    ])
    + r")\b",
    re.IGNORECASE,
)

NON_PLANT_STRONG_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(re.escape(k) for k in [
        "suit", "gown", "academic gown", "mortarboard", "jersey", "jean",
        "trench coat", "lab coat", "sarong", "miniskirt", "pajama", "sunglasses",
        "groom", "bride", "person", "bikini", "maillot", "sweatshirt", "cardigan",
        "kimono", "abaya", "vestment", "military uniform", "wig", "sombrero",
        "palace", "monastery", "library", "cinema", "theater", "stage",
        "triumphal arch", "church", "mosque", "stupa", "fountain", "restaurant",
        "bookshop", "planetarium", "dome", "castle", "prison", "barn", "bridge",
        "viaduct", "lighthouse", "dam", "dock", "grocery store", "bakery",
        "barbershop", "patio", "dining table", "car", "sports car", "convertible",
        "cab", "minivan", "limousine", "jeep", "bus", "school bus", "trolleybus",
        "truck", "pickup", "bicycle", "motorcycle", "moped", "scooter",
        "airplane", "airliner", "warplane", "boat", "speedboat", "canoe", "liner",
        "train", "locomotive", "dog", "retriever", "terrier", "shepherd",
        "poodle", "husky", "cat", "tabby", "persian cat", "siamese cat",
        "horse", "cow", "ox", "elephant", "lion", "tiger", "bear", "monkey",
        "chair", "table", "desk", "sofa", "couch", "bed", "wardrobe", "bookcase",
        "bottle", "wine bottle", "water bottle", "cup", "coffee mug", "mug",
        "plate", "clock", "wall clock", "cellular telephone", "mobile phone",
        "ipod", "camera", "reflex camera", "watch", "stopwatch", "shoe",
        "running shoe", "loafer", "sandal", "boot", "backpack", "handbag",
        "suitcase", "umbrella", "keyboard", "remote control", "joystick",
        "guitar", "piano", "violin", "drum",
    ])
    + r")\b",
    re.IGNORECASE,
)


def _load_ood_gatekeeper():
    global _OOD_MODEL, _OOD_CATEGORIES
    with _LOCK:
        if _OOD_MODEL is not None:
            return _OOD_MODEL, _OOD_CATEGORIES
        _import_torch()
        from torchvision import models as tv_models

        weights = tv_models.MobileNet_V3_Large_Weights.DEFAULT
        _OOD_CATEGORIES = list(weights.meta["categories"])
        m = tv_models.mobilenet_v3_large(weights=weights)
        m.eval()
        _OOD_MODEL = m
        return _OOD_MODEL, _OOD_CATEGORIES


def _foliar_pixel_stats(rgb_arr: np.ndarray, hsv_arr: np.ndarray) -> tuple[float, float, float]:
    """Compute green, chlorotic yellow-olive, and total organic foliar pixel fractions."""
    r, g, b = rgb_arr[..., 0], rgb_arr[..., 1], rgb_arr[..., 2]
    h_deg = hsv_arr[..., 0] * (360.0 / 255.0)
    s_norm = hsv_arr[..., 1] / 255.0
    v_norm = hsv_arr[..., 2] / 255.0

    # Pure green & yellow-green chlorophyll foliage (includes dark evergreen tree leaves)
    green_mask = (
        (h_deg >= 50.0) & (h_deg <= 170.0)
        & (s_norm >= 0.12) & (v_norm >= 0.08) & (v_norm <= 0.96)
        & (g >= b + 4.0)
    )
    # Chlorotic / yellowing diseased leaves (e.g. Citrus HLB, Rice Tungro, sunlit/dry leaves)
    # Strictly excludes human skin tones (h < 35, R >> G) and beige/tan building walls
    chlorotic_mask = (
        (h_deg >= 35.0) & (h_deg < 50.0)
        & (s_norm >= 0.28) & (v_norm >= 0.22) & (v_norm <= 0.95)
        & (g >= 0.72 * r) & ((g - b) >= 24.0)
    )
    combined = green_mask | chlorotic_mask
    return float(green_mask.mean()), float(chlorotic_mask.mean()), float(combined.mean())


def _analyze_leaf_with_gemini(pil_img: Image.Image, crop_selected: str | None = None) -> dict | None:
    """
    Layer-1 Google Gemini Multimodal Vision Analyzer (backend-only Config.GEMINI_API_KEY).
    Distinguishes plant leaves from people/buildings/screenshots/objects and returns
    structured bilingual disease + fertilizer recovery guidance.
    """
    if not Config.GEMINI_API_KEY:
        return None
    try:
        buf = io.BytesIO()
        pil_img.convert("RGB").resize((512, 512), Image.BILINEAR).save(buf, format="JPEG", quality=85)
        img_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        crop_hint = f"Farmer selected crop hint: {crop_selected}." if crop_selected else "Auto-detect crop."
        prompt = (
            "You are an Odisha agricultural plant-pathology expert. Inspect this image carefully.\n"
            f"{crop_hint}\n"
            "Return ONLY valid JSON with these exact keys:\n"
            "{\n"
            '  "is_plant_leaf": true or false,\n'
            '  "detected_object_en": "If not a plant leaf, describe exactly what the photo shows (e.g., Group photo of people in front of a building); else Plant Leaf",\n'
            '  "detected_object_or": "Odia translation of detected_object_en",\n'
            '  "predicted_crop": "Crop name (e.g., Rice, Tomato, Potato) or Unknown",\n'
            '  "predicted_disease": "Disease name or Healthy or Not Applicable",\n'
            '  "confidence": 0.0 to 1.0,\n'
            '  "advisory_en": "Practical disease management & field hygiene advice in simple English",\n'
            '  "advisory_or": "Same advice in clear Odia script",\n'
            '  "fertilizer_en": "Specific balanced fertilizer & nutrient recovery advice (e.g., reduce excess urea, apply Potash/Zinc/FYM, verify with Soil Health Card)",\n'
            '  "fertilizer_or": "Same fertilizer & nutrient recovery advice in clear Odia script"\n'
            "}\n"
            "Be 100% honest: if the image shows people, buildings, screenshots, documents, vehicles, or anything other than a plant/crop leaf, set is_plant_leaf to false."
        )
        candidate_models = list(dict.fromkeys([
            m for m in [
                Config.GEMINI_MODEL,
                "gemini-2.5-flash-lite",
                "gemini-2.5-flash",
                "gemini-3-flash-preview",
                "gemini-flash-lite-latest",
            ] if m
        ]))
        body = json.dumps({
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": img_b64}},
                ],
            }],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
        }).encode("utf-8")
        for g_model in candidate_models:
            try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{g_model}:generateContent?key={Config.GEMINI_API_KEY}"
                )
                req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                parts = raw.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                text_parts = [p.get("text", "") for p in parts if not p.get("thought") and p.get("text")]
                txt = "\n".join(text_parts).strip()
                txt = txt.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                parsed = json.loads(txt)
                if isinstance(parsed, dict) and "is_plant_leaf" in parsed:
                    parsed["_gemini_model"] = g_model
                    return parsed
            except Exception:
                continue
    except Exception:
        pass
    return None


def _screen_leaf_vs_non_leaf(pil_img: Image.Image) -> dict:
    """
    Calibrated Local Out-of-Distribution (OOD) Gatekeeper (works 100% offline):
      1. Full-frame & center-weighted organic green + chlorotic yellow-olive foliage ratio
         (accepts dark evergreen & sunlit/diseased tree leaves while excluding skin & beige walls).
      2. Flat-UI / screenshot geometry detector.
      3. Word-boundary-safe ImageNet-1K 1,000-class object identification.
    """
    small = pil_img.convert("RGB").resize((224, 224), Image.BILINEAR)
    arr = np.asarray(small, dtype=np.float32)
    hsv = np.asarray(small.convert("HSV"), dtype=np.float32)

    dx = np.abs(np.diff(arr, axis=1)).mean(axis=2)
    dy = np.abs(np.diff(arr, axis=0)).mean(axis=2)
    flat_ratio = float(np.mean((dx[:-1, :] < 1.5) & (dy[:, :-1] < 1.5)))
    bright_bg_ratio = float(np.mean((arr[:, :, 0] > 235) & (arr[:, :, 1] > 235) & (arr[:, :, 2] > 235)))

    green_ratio, chlorotic_ratio, foliar_ratio = _foliar_pixel_stats(arr, hsv)
    # Center 60% crop handles a single tree leaf placed on white paper, desk, or held in hand
    _, _, center_foliar_ratio = _foliar_pixel_stats(arr[45:179, 45:179], hsv[45:179, 45:179])

    # Under LOW_MEMORY_MODE (Render Free 512 MB), use fast zero-PyTorch HSV + UI gatekeeper
    if Config.LOW_MEMORY_MODE:
        is_ui_screenshot = (
            (flat_ratio > 0.65 and foliar_ratio < 0.08 and center_foliar_ratio < 0.12)
            or (bright_bg_ratio > 0.58 and flat_ratio > 0.52 and foliar_ratio < 0.07 and center_foliar_ratio < 0.10)
        )
        has_clear_foliage = (foliar_ratio >= 0.05) or (center_foliar_ratio >= 0.08)
        non_plant_detected = is_ui_screenshot or (not has_clear_foliage)
        det_en = "Computer Screenshot / App Interface" if is_ui_screenshot else ("Non-Plant Image (Insufficient Foliage)" if non_plant_detected else "Plant Foliage")
        det_or = "କମ୍ପ୍ୟୁଟର ସ୍କ୍ରିନ୍‌ସଟ୍ / ୱେବ୍ ପୃଷ୍ଠା" if is_ui_screenshot else ("ଗଛର ପତ୍ର ନୁହେଁ" if non_plant_detected else "ଗଛର ପତ୍ର")
        return {
            "is_plant_leaf": not non_plant_detected,
            "is_screenshot": is_ui_screenshot,
            "is_botanical": has_clear_foliage,
            "detected_object_en": det_en,
            "detected_object_or": det_or,
            "detected_confidence": round(max(foliar_ratio, center_foliar_ratio, flat_ratio), 4),
            "imagenet_top_3": [{"label": det_en, "confidence": round(max(foliar_ratio, center_foliar_ratio, flat_ratio), 4)}],
            "foliage_green_ratio": round(foliar_ratio, 4),
            "center_foliar_ratio": round(center_foliar_ratio, 4),
            "flat_ui_ratio": round(flat_ratio, 4),
        }

    torch = _import_torch()
    from torchvision import transforms

    ood_model, categories = _load_ood_gatekeeper()
    eval_tf = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    x = eval_tf(small).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(ood_model(x)[0], dim=0).cpu().numpy()

    top5_idx = np.argsort(probs)[::-1][:5]
    top3 = [
        {"label": categories[int(i)], "confidence": round(float(probs[int(i)]), 4)}
        for i in top5_idx[:3]
    ]
    top1_label = top3[0]["label"]
    top1_conf = top3[0]["confidence"]

    is_ui_label = bool(SCREENSHOT_PATTERN.search(top1_label))
    is_ui_screenshot = (
        (is_ui_label and (top1_conf >= 0.55 or (foliar_ratio < 0.20 and center_foliar_ratio < 0.25)))
        or (flat_ratio > 0.65 and foliar_ratio < 0.08 and center_foliar_ratio < 0.12)
        or (bright_bg_ratio > 0.58 and flat_ratio > 0.52 and foliar_ratio < 0.07 and center_foliar_ratio < 0.10)
    )
    is_botanical_imagenet = any(
        bool(BOTANICAL_PATTERN.search(categories[int(i)]))
        for i in top5_idx[:3]
    )
    is_strong_non_plant_top1 = bool(NON_PLANT_STRONG_PATTERN.search(top1_label))
    is_strong_non_plant_any = any(
        bool(NON_PLANT_STRONG_PATTERN.search(item["label"]))
        for item in top3
    )
    has_clear_foliage = (foliar_ratio >= 0.12) or (center_foliar_ratio >= 0.16)

    non_plant_detected = False
    detected_en = top1_label.title()
    detected_or = f"ଅନ୍ୟ ଫଟୋ ({top1_label.title()})"

    if is_ui_screenshot:
        non_plant_detected = True
        detected_en = f"Computer Screenshot / App Interface ({top1_label.title()})"
        detected_or = f"କମ୍ପ୍ୟୁଟର ସ୍କ୍ରିନ୍‌ସଟ୍ / ୱେବ୍ ପୃଷ୍ଠା ({top1_label.title()})"
    elif is_strong_non_plant_top1 and top1_conf >= 0.28 and foliar_ratio < 0.30 and center_foliar_ratio < 0.35:
        non_plant_detected = True
        detected_en = f"People / Building / Non-Plant Photo ({top1_label.title()})"
        detected_or = f"ବ୍ୟକ୍ତି / କୋଠା / ଅନ୍ୟ ବସ୍ତୁ ଫଟୋ ({top1_label.title()})"
    elif is_strong_non_plant_any and foliar_ratio < 0.16 and center_foliar_ratio < 0.20:
        non_plant_detected = True
        detected_en = f"People / Building / Non-Plant Photo ({top1_label.title()})"
        detected_or = f"ବ୍ୟକ୍ତି / କୋଠା / ଅନ୍ୟ ବସ୍ତୁ ଫଟୋ ({top1_label.title()})"
    elif (not is_botanical_imagenet) and (not has_clear_foliage):
        non_plant_detected = True
        detected_en = f"Non-Plant Image ({top1_label.title()})"
        detected_or = f"ଗଛର ପତ୍ର ନୁହେଁ ({top1_label.title()})"
    elif (not is_botanical_imagenet) and top1_conf >= 0.50 and foliar_ratio < 0.18 and center_foliar_ratio < 0.22:
        non_plant_detected = True
        detected_en = f"Non-Plant Object ({top1_label.title()})"
        detected_or = f"ଗଛର ପତ୍ର ନୁହେଁ ({top1_label.title()})"

    return {
        "is_plant_leaf": not non_plant_detected,
        "is_screenshot": is_ui_screenshot,
        "is_botanical": is_botanical_imagenet,
        "detected_object_en": detected_en,
        "detected_object_or": detected_or,
        "detected_confidence": top1_conf,
        "imagenet_top_3": top3,
        "foliage_green_ratio": round(foliar_ratio, 4),
        "center_foliar_ratio": round(center_foliar_ratio, 4),
        "flat_ui_ratio": round(flat_ratio, 4),
    }


def get_disease_and_fertilizer_advisory(predicted_crop: str, predicted_disease: str) -> dict:
    d_low = (predicted_disease or "").lower()
    if "healthy" in d_low:
        return {
            "advisory_en": f"{predicted_crop} leaf appears healthy. Maintain balanced irrigation, weed-free bunds, and routine weekly scouting.",
            "advisory_or": f"{predicted_crop} ପତ୍ର ସୁସ୍ଥ ଦେଖାଯାଉଛି। ସନ୍ତୁଳିତ ଜଳସେଚନ, ଘାସ ନିୟନ୍ତ୍ରଣ ଏବଂ ସାପ୍ତାହିକ କ୍ଷେତ ନିରୀକ୍ଷଣ ଜାରି ରଖନ୍ତୁ।",
            "fertilizer_en": "Continue scheduled split NPK nutrition per your Soil Health Card plus well-decomposed Farmyard Manure (FYM) / compost.",
            "fertilizer_or": "ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ ଅନୁଯାୟୀ ନିୟମିତ ବିଭାଜିତ N-P-K ସାର ଏବଂ ପଚା ଗୋବର ଖତ ପ୍ରୟୋଗ ଜାରି ରଖନ୍ତୁ।",
        }
    if "blast" in d_low:
        return {
            "advisory_en": "Signs of Blast fungal infection. Maintain shallow moisture (avoid drought stress and deep stagnation), remove severely infected leaves, and consult your Block Agriculture Officer for approved fungicide.",
            "advisory_or": "ମହିଷା (Blast) କବକ ରୋଗର ଲକ୍ଷଣ। ଜମିରେ ହାଲୁକା ଆର୍ଦ୍ରତା ରଖନ୍ତୁ ଏବଂ ଉପଯୁକ୍ତ କବକନାଶକ ପାଇଁ ବ୍ଲକ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
            "fertilizer_en": "STOP excess Urea (Nitrogen) top-dressing immediately, as high nitrogen accelerates blast spread. Apply balanced Muriate of Potash (MOP) to strengthen leaf cell walls.",
            "fertilizer_or": "ଅତ୍ୟଧିକ ୟୁରିଆ (ଯବକ୍ଷାରଜାନ) ପ୍ରୟୋଗ ତୁରନ୍ତ ବନ୍ଦ କରନ୍ତୁ। ପତ୍ରକୁ ଶକ୍ତ କରିବା ପାଇଁ ସନ୍ତୁଳିତ ପଟାସ୍ (MOP) ସାର ପ୍ରୟୋଗ କରନ୍ତୁ।",
        }
    if "brown spot" in d_low:
        return {
            "advisory_en": "Signs of Brown Spot (commonly linked to nutrient-deficient or water-stressed soils). Ensure uniform moisture and consult your Block Agriculture Officer.",
            "advisory_or": "ମାଟିଆ ଚିତା (Brown Spot) ରୋଗର ଲକ୍ଷଣ — ଏହା ସାଧାରଣତଃ ପୋଷକ ତତ୍ତ୍ୱ ଅଭାବରୁ ହୋଇଥାଏ। ସଠିକ୍ ଜଳ ପରିଚାଳନା କରନ୍ତୁ।",
            "fertilizer_en": "Correct Potassium (MOP) and Zinc Sulphate deficiency along with organic FYM/compost; balanced potash significantly reduces Brown Spot severity.",
            "fertilizer_or": "ପଟାସ୍ (MOP) ଏବଂ ଜିଙ୍କ୍ ସଲଫେଟ୍ ଅଭାବ ପୂରଣ କରନ୍ତୁ ଓ ଗୋବର ଖତ ପ୍ରୟୋଗ କରନ୍ତୁ — ସନ୍ତୁଳିତ ପଟାସ୍ ଏହି ରୋଗକୁ କମାଏ।",
        }
    if "sheath blight" in d_low or "blight" in d_low:
        return {
            "advisory_en": f"Signs of {predicted_disease} ({predicted_crop}). Improve canopy airflow, drain excess standing water intermittently, avoid wetting foliage in evening, and consult your Block Agriculture Officer.",
            "advisory_or": f"{predicted_crop} ରେ {predicted_disease} (ପତ୍ର ପୋଡ଼ା / ମୂଳ ପଚା) ରୋଗର ଲକ୍ଷଣ। ଜମିରୁ ଅତିରିକ୍ତ ପାଣି ନିଷ୍କାସନ କରନ୍ତୁ ଓ କୃଷି ଅଧିକାରୀଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
            "fertilizer_en": "Reduce heavy Nitrogen (Urea) doses that create dense humid canopies; supplement with Potassium (MOP) and Calcium-rich organic manure to boost plant resistance.",
            "fertilizer_or": "ଅତ୍ୟଧିକ ୟୁରିଆ ପ୍ରୟୋଗ କମାନ୍ତୁ ଏବଂ ଗଛର ରୋଗ ପ୍ରତିରୋଧକ ଶକ୍ତି ବଢ଼ାଇବା ପାଇଁ ପଟାସ୍ (MOP) ଓ ଜୈବ ଖତ ପ୍ରୟୋଗ କରନ୍ତୁ।",
        }
    if "tungro" in d_low or "virus" in d_low or "mosaic" in d_low or "curl" in d_low:
        return {
            "advisory_en": f"Signs of viral complex ({predicted_disease}), spread by sucking insects (leafhoppers/whiteflies/aphids). Uproot severely stunted plants early, install yellow sticky traps, and consult your Block Agriculture Officer.",
            "advisory_or": f"ଭୂତାଣୁ ଜନିତ ରୋଗ ({predicted_disease}) ର ଲକ୍ଷଣ, ଯାହା ଶୋଷକ ପୋକ ଦ୍ୱାରା ବ୍ୟାପେ। ଆକ୍ରାନ୍ତ ଗଛକୁ ଅଲଗା କରନ୍ତୁ, ହଳଦିଆ ଅଠାଳିଆ ଯନ୍ତା ଲଗାନ୍ତୁ ଓ କୃଷି ଅଧିକାରୀଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
            "fertilizer_en": "Avoid excess Nitrogen that attracts sap-sucking vectors; support healthy plants with balanced Potash (MOP) and micronutrient foliar nutrition (Zinc/Boron) per Soil Health Card.",
            "fertilizer_or": "ଅତ୍ୟଧିକ ୟୁରିଆ ବନ୍ଦ କରନ୍ତୁ (ଏହା ଶୋଷକ ପୋକଙ୍କୁ ଆକର୍ଷିତ କରେ); ସୁସ୍ଥ ଗଛ ପାଇଁ ସନ୍ତୁଳିତ ପଟାସ୍ ଓ ସୂକ୍ଷ୍ମ ପୋଷକ ତତ୍ତ୍ୱ (ଜିଙ୍କ୍/ବୋରନ୍) ପ୍ରୟୋଗ କରନ୍ତୁ।",
        }
    if "rust" in d_low or "mildew" in d_low or "scab" in d_low or "spot" in d_low or "mold" in d_low or "smut" in d_low or "rot" in d_low or "scorch" in d_low:
        return {
            "advisory_en": f"Signs of foliar infection ({predicted_disease} in {predicted_crop}). Remove heavily infected lower leaves, avoid overhead evening watering, keep spacing airy, and confirm targeted treatment with your Block Agriculture Officer.",
            "advisory_or": f"{predicted_crop} ରେ {predicted_disease} ରୋଗର ଲକ୍ଷଣ। ଆକ୍ରାନ୍ତ ତଳ ପତ୍ର କାଢ଼ି ଦିଅନ୍ତୁ, ସନ୍ଧ୍ୟାରେ ପତ୍ର ଉପରେ ପାଣି ସିଞ୍ଚନ୍ତୁ ନାହିଁ ଏବଂ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
            "fertilizer_en": "Avoid high Nitrogen bursts; apply balanced Potassium (MOP) + Phosphorus + organic compost (and Sulphur/Calcium where needed) per your Soil Health Card to strengthen foliage.",
            "fertilizer_or": "ଅତ୍ୟଧିକ ୟୁରିଆ ଏଡ଼ାନ୍ତୁ; ପତ୍ରକୁ ଶକ୍ତ କରିବା ପାଇଁ ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ ଅନୁଯାୟୀ ସନ୍ତୁଳିତ ପଟାସ୍ (MOP), ଫସଫରସ୍ ଓ ଜୈବ ଖତ ପ୍ରୟୋଗ କରନ୍ତୁ।",
        }
    return {
        "advisory_en": f"Potential foliar stress ({predicted_disease} in {predicted_crop}). Inspect multiple leaves across the plot, ensure proper drainage, and consult your Block Agriculture Officer or Odisha Helpline (155333).",
        "advisory_or": f"{predicted_crop} ପତ୍ରରେ {predicted_disease} ଲକ୍ଷଣ ଦେଖାଯାଇଛି। ଏକାଧିକ ପତ୍ର ଯାଞ୍ଚ କରନ୍ତୁ ଏବଂ ବ୍ଲକ କୃଷି ଅଧିକାରୀ କିମ୍ବା ହେଲ୍ପଲାଇନ୍ (155333) ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
        "fertilizer_en": "Apply balanced NPK and micronutrients (Zinc/Boron) strictly based on your Soil Health Card; avoid blind excess urea application.",
        "fertilizer_or": "ମାଟି ସ୍ୱାସ୍ଥ୍ୟ କାର୍ଡ ଅନୁଯାୟୀ ସନ୍ତୁଳିତ N-P-K ଓ ସୂକ୍ଷ୍ମ ପୋଷକ ତତ୍ତ୍ୱ ପ୍ରୟୋଗ କରନ୍ତୁ; ଅତ୍ୟଧିକ ୟୁରିଆ ଏଡ଼ାନ୍ତୁ।",
    }

DISEASE_ADVISORIES = {
    "Healthy": (
        "Leaf tissue appears healthy. Continue balanced irrigation, weed control, and routine weekly crop scouting.",
        "ପତ୍ର ସୁସ୍ଥ ଦେଖାଯାଉଛି। ସନ୍ତୁଳିତ ଜଳସେଚନ, ଘାସ ନିୟନ୍ତ୍ରଣ ଏବଂ ସାପ୍ତାହିକ କ୍ଷେତ ନିରୀକ୍ଷଣ ଜାରି ରଖନ୍ତୁ।",
    ),
    "Blast": (
        "Preliminary AI sign of Rice Blast (Magnaporthe oryzae). Avoid excess urea top-dressing, maintain shallow water, and consult your Block Agricultural Officer for recommended fungicidal management.",
        "ଧାନର ମହିଷା ରୋଗ (Blast) ର ପ୍ରାଥମିକ AI ସଙ୍କେତ। ଅତ୍ୟଧିକ ୟୁରିଆ ପ୍ରୟୋଗ ବନ୍ଦ କରନ୍ତୁ ଏବଂ ଉପଯୁକ୍ତ କବକନାଶକ ପରାମର୍ଶ ପାଇଁ ସ୍ଥାନୀୟ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ଯୋଗାଯୋଗ କରନ୍ତୁ।",
    ),
    "Brown Spot": (
        "Preliminary AI sign of Rice Brown Spot (often linked to potassium/nutrient deficiency or water stress). Ensure balanced potash nutrition and proper soil moisture; consult an Agricultural Officer for confirmation.",
        "ଧାନର ମାଟିଆ ଚିତା ରୋଗ (Brown Spot) ର ପ୍ରାଥମିକ ସଙ୍କେତ। ପଟାସ୍ ସାର ଓ ସଠିକ୍ ଜଳ ପରିଚାଳନା ପ୍ରତି ଧ୍ୟାନ ଦିଅନ୍ତୁ ଏବଂ କୃଷି ଅଧିକାରୀଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
    ),
    "Sheath Blight": (
        "Preliminary AI sign of Rice Sheath Blight. Improve canopy aeration, drain stagnant excess water intermittently, avoid dense nitrogen, and consult a local KVK / Agricultural Officer.",
        "ଧାନର ମୂଳ ପଚା / ସିଥ୍ ବ୍ଲାଇଟ୍ (Sheath Blight) ସଙ୍କେତ। ଜମିରୁ ମଝିରେ ମଝିରେ ପାଣି ନିଷ୍କାସନ କରନ୍ତୁ ଏବଂ କୃଷି ବିଜ୍ଞାନ କେନ୍ଦ୍ର (KVK) ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
    ),
    "Rice Tungro": (
        "Preliminary AI sign of Rice Tungro viral complex (transmitted by green leafhopper). Remove severely stunted yellow plants early and consult an Agricultural Officer for vector management.",
        "ଧାନର ଟୁଙ୍ଗ୍ରୋ ଭୂତାଣୁ ରୋଗ ସଙ୍କେତ (ସବୁଜ ପତ୍ର ଡିଆଁ ପୋକ ଦ୍ୱାରା ବ୍ୟାପିଥାଏ)। ଆକ୍ରାନ୍ତ ଗଛକୁ ଅଲଗା କରନ୍ତୁ ଏବଂ କୃଷି ଅଧିକାରୀଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
    ),
    "Leaf Smut": (
        "Preliminary AI sign of Rice Leaf Smut. Practice field sanitation of crop residues, use clean seed, and consult a local Agricultural Officer if infection spreads.",
        "ଧାନର ପତ୍ର କଳା ଚିତା (Leaf Smut) ସଙ୍କେତ। କ୍ଷେତ ପରିଷ୍କାର ରଖନ୍ତୁ ଏବଂ ଆବଶ୍ୟକ ସ୍ଥଳେ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
    ),
    "Early Blight": (
        "Preliminary AI sign of Early Blight (Alternaria). Remove infected lower leaves, avoid overhead evening watering, and consult your Agricultural Officer for targeted management.",
        "ଆଗୁଆ ପତ୍ର ପୋଡ଼ା (Early Blight) ର ପ୍ରାଥମିକ ସଙ୍କେତ। ତଳ ଭାଗର ଆକ୍ରାନ୍ତ ପତ୍ର କାଢ଼ି ଦିଅନ୍ତୁ ଏବଂ କୃଷି ଅଧିକାରୀଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
    ),
    "Late Blight": (
        "Preliminary AI sign of Late Blight (Phytophthora) — spreads rapidly in cool humid weather. Avoid wetting foliage, inspect neighboring plants urgently, and contact your Block Agricultural Officer.",
        "ବିଳମ୍ବିତ ପତ୍ର ପୋଡ଼ା (Late Blight) ର ସଙ୍କେତ — ଆର୍ଦ୍ର ପାଗରେ ଶୀଘ୍ର ବ୍ୟାପିଥାଏ। ତୁରନ୍ତ ନିକଟସ୍ଥ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ପରାମର୍ଶ କରନ୍ତୁ।",
    ),
    "Bacterial Spot": (
        "Preliminary AI sign of Bacterial Leaf Spot. Avoid working in wet foliage to prevent spread, ensure good drainage, and consult a plant protection specialist.",
        "ବ୍ୟାକ୍ଟେରିଆ ଜନିତ ପତ୍ର ଚିତା ରୋଗର ସଙ୍କେତ। ଓଦା ଗଛରେ କାମ କରନ୍ତୁ ନାହିଁ ଏବଂ କୃଷି ବିଶେଷଜ୍ଞଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
    ),
}

DEFAULT_DISEASE_ADVISORY = (
    "AI visual screening detected potential foliar symptoms. Because lighting and field conditions affect visual predictions, please inspect multiple leaves and consult your local Odisha Block Agricultural Officer or KVK before applying any agrochemicals.",
    "AI ଚିତ୍ର ବିଶ୍ଳେଷଣରୁ ପତ୍ରରେ ରୋଗର ସମ୍ଭାବ୍ୟ ଲକ୍ଷଣ ଦେଖାଯାଇଛି। କୌଣସି କୀଟନାଶକ କିମ୍ବା ଔଷଧ ପ୍ରୟୋଗ କରିବା ପୂର୍ବରୁ ଦୟାକରି ସ୍ଥାନୀୟ ବ୍ଲକ କୃଷି ଅଧିକାରୀ କିମ୍ବା KVK ବିଶେଷଜ୍ଞଙ୍କ ପରାମର୍ଶ ନିଅନ୍ତୁ।",
)


def _evict_unused_models(keep: str):
    """Under LOW_MEMORY_MODE (e.g., Render Free 512 MB), release inactive model caches before loading another heavy model."""
    if not Config.LOW_MEMORY_MODE:
        return
    global _YIELD_BUNDLE, _RL_MODEL, _DL_MODELS, _ONNX_DL_MODELS, _OOD_MODEL
    if keep != "yield" and _YIELD_BUNDLE is not None:
        _YIELD_BUNDLE = None
    if keep != "dl" and _DL_MODELS:
        _DL_MODELS.clear()
    if keep != "onnx" and _ONNX_DL_MODELS:
        _ONNX_DL_MODELS.clear()
    if keep != "ood" and _OOD_MODEL is not None:
        _OOD_MODEL = None
    gc.collect()


def _load_yield_bundle() -> dict | None:
    global _YIELD_BUNDLE
    with _LOCK:
        if _YIELD_BUNDLE is not None:
            return _YIELD_BUNDLE
        _evict_unused_models("yield")
        slim_p = ML_DIR / "yield_prediction" / "artifacts" / "xgboost_yield_slim_v1.joblib"
        full_p = ML_DIR / "yield_prediction" / "artifacts" / "xgboost_yield_bundle_v1.joblib"
        p = slim_p if slim_p.exists() else full_p
        if p.exists():
            import joblib

            _YIELD_BUNDLE = joblib.load(p)
        return _YIELD_BUNDLE


def _load_rl_policy():
    global _RL_MODEL, _RL_REPORT
    with _LOCK:
        if _RL_MODEL is not None and _RL_REPORT is not None:
            return _RL_MODEL, _RL_REPORT
        rep_path = ML_DIR / "recommendation_engine" / "artifacts" / "rl_evaluation_report.json"
        npz_path = ML_DIR / "recommendation_engine" / "artifacts" / "rl_champion_weights_numpy.npz"
        ckpt_path = ML_DIR / "recommendation_engine" / "artifacts" / "rl_champion_policy_v1.zip"
        if rep_path.exists():
            _RL_REPORT = json.loads(rep_path.read_text(encoding="utf-8"))
        # Prefer bit-exact 20 KB NumPy policy (zero PyTorch/SB3 RAM overhead!)
        if _RL_REPORT is not None and npz_path.exists():
            _RL_MODEL = _NumpyDQNPolicy(npz_path)
            return _RL_MODEL, _RL_REPORT
        if _RL_REPORT is not None and ckpt_path.exists():
            _evict_unused_models("rl")
            _import_torch()
            algo = _RL_REPORT.get("selected_algorithm", "DQN")
            from stable_baselines3 import A2C, DQN, PPO
            cls_map = {"PPO": PPO, "DQN": DQN, "A2C": A2C}
            AlgoCls = cls_map.get(algo, DQN)
            _RL_MODEL = AlgoCls.load(str(ckpt_path), device="cpu")
        return _RL_MODEL, _RL_REPORT


def _load_dl_class_meta() -> dict | None:
    global _DL_CLASS_META
    with _LOCK:
        if _DL_CLASS_META is None:
            meta_path = ML_DIR / "plant_disease" / "artifacts" / "class_index_mapping_v1.json"
            if meta_path.exists():
                _DL_CLASS_META = json.loads(meta_path.read_text(encoding="utf-8"))
        return _DL_CLASS_META


def _load_onnx_dl_models(requested_keys: list[str] | None = None):
    global _ONNX_DL_MODELS
    class_meta = _load_dl_class_meta()
    keys = requested_keys or ["efficientnet_disease_v1", "mobilenetv3_disease_v1"]
    with _LOCK:
        if any(k not in _ONNX_DL_MODELS for k in keys):
            _evict_unused_models("onnx")
        try:
            import onnxruntime as ort
        except ImportError:
            return {}, class_meta

        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = 1
        sess_opts.inter_op_num_threads = 1
        sess_opts.enable_mem_pattern = False

        for key in keys:
            if key not in _ONNX_DL_MODELS:
                onnx_p = ML_DIR / "plant_disease" / "artifacts" / f"{key}_50cls_v1.onnx"
                if onnx_p.exists():
                    _ONNX_DL_MODELS[key] = ort.InferenceSession(
                        str(onnx_p), sess_options=sess_opts, providers=["CPUExecutionProvider"]
                    )
        return _ONNX_DL_MODELS, class_meta


def _load_dl_models():
    global _DL_MODELS, _DL_CLASS_META
    with _LOCK:
        _evict_unused_models("dl")
        meta_path = ML_DIR / "plant_disease" / "artifacts" / "class_index_mapping_v1.json"
        if _DL_CLASS_META is None and meta_path.exists():
            _DL_CLASS_META = json.loads(meta_path.read_text(encoding="utf-8"))

        torch = _import_torch()
        import timm

        for key in ["efficientnet_disease_v1", "mobilenetv3_disease_v1"]:
            if key not in _DL_MODELS:
                pt_path = ML_DIR / "plant_disease" / "artifacts" / f"{key}_50cls_v1.pt"
                if pt_path.exists():
                    ckpt = torch.load(pt_path, map_location="cpu", weights_only=False)
                    m = timm.create_model(ckpt["timm_name"], pretrained=False, num_classes=ckpt["num_classes"])
                    m.load_state_dict(ckpt["state_dict"])
                    m.eval()
                    _DL_MODELS[key] = m
        return _DL_MODELS, _DL_CLASS_META


def predict_crop_yield_service(payload: dict, user_id: int | None = None) -> tuple[dict, int]:
    bundle = _load_yield_bundle()
    if bundle is None:
        return {
            "status": "model_not_ready",
            "message": "XGBoost crop-yield model is currently training or artifact is unavailable.",
        }, 503

    district_name = str(payload.get("district") or payload.get("district_name") or "Khordha").strip()
    crop_name = str(payload.get("crop") or payload.get("crop_name") or "Rice").strip()
    season = str(payload.get("season") or payload.get("crop_season") or "Kharif").strip()

    try:
        area_ha = float(payload.get("cultivated_area") or payload.get("area_ha") or 1.0)
    except Exception:
        return {"status": "error", "message": "Invalid cultivated_area numeric value."}, 400

    if area_ha <= 0 or area_ha > 500_000:
        return {"status": "error", "message": "Cultivated area must be between 0.01 and 500,000 hectares."}, 400

    # Resolve canonical district name
    d_meta_map = bundle["districts_meta"]
    canonical_dist = next((k for k in d_meta_map if k.lower() == district_name.lower()), None)
    if not canonical_dist:
        canonical_dist = "Khordha" if "Khordha" in d_meta_map else sorted(d_meta_map.keys())[0]

    # Match supported crop case-insensitively
    canonical_crop = next((c for c in bundle["supported_crops"] if c.lower() == crop_name.lower()), crop_name)
    canonical_season = next((s for s in bundle["supported_seasons"] if s.lower() == season.lower()), season)

    w_defaults = bundle["weather_medians_lookup"].get(f"{canonical_dist}||{canonical_season}", {})
    rainfall_mm = float(payload.get("rainfall") if payload.get("rainfall") not in (None, "") else w_defaults.get("seasonal_rainfall_mm", 950.0))
    mean_temp_c = float(payload.get("temperature") if payload.get("temperature") not in (None, "") else w_defaults.get("seasonal_mean_temp_c", 27.5))
    max_temp_c = float(payload.get("temp_max") or w_defaults.get("seasonal_max_temp_c", mean_temp_c + 5.5))
    min_temp_c = float(payload.get("temp_min") or w_defaults.get("seasonal_min_temp_c", mean_temp_c - 5.5))
    rainy_days = int(payload.get("rainy_days") or w_defaults.get("rainy_days", max(1, int(rainfall_mm / 18.0))))

    soil_type = str(payload.get("soil_type") or "Alluvial").strip()
    irrigation_type = str(payload.get("irrigation") or payload.get("irrigation_type") or "Canal / Assured").strip()
    village_id = payload.get("village_id")
    district_id = d_meta_map[canonical_dist]["district_id"]

    normal_rain = float(bundle["normal_rain_lookup"].get(f"{canonical_dist}||{canonical_season}", max(rainfall_mm, 1.0)))
    rain_anom_pct = ((rainfall_mm - normal_rain) / max(normal_rain, 1.0)) * 100.0

    state_prior = float(bundle["state_crop_priors"].get(canonical_crop, bundle["global_median_yield"]))
    dist_prior = float(bundle["district_crop_priors"].get(f"{canonical_dist}||{canonical_crop}", state_prior))
    if payload.get("historical_yield") not in (None, ""):
        dist_prior = float(payload["historical_yield"])

    import pandas as pd

    row_df = pd.DataFrame([{
        "District_Canonical": canonical_dist,
        "Crop": canonical_crop,
        "Season": canonical_season,
        "agro_climatic_zone": bundle["agro_climatic_zone"].get(canonical_dist, "East & South Eastern Coastal Plain"),
        "Area": area_ha,
        "log_area_ha": float(np.log1p(area_ha)),
        "seasonal_rainfall_mm": rainfall_mm,
        "rainfall_anomaly_pct": rain_anom_pct,
        "seasonal_mean_temp_c": mean_temp_c,
        "seasonal_max_temp_c": max_temp_c,
        "seasonal_min_temp_c": min_temp_c,
        "rainy_days": rainy_days,
        "district_lat": d_meta_map[canonical_dist]["latitude"],
        "district_lon": d_meta_map[canonical_dist]["longitude"],
        "hist_district_crop_yield": dist_prior,
        "hist_state_crop_yield": state_prior,
    }])

    xgb_pipe = bundle["pipeline"]
    pred_yield = float(max(0.05, xgb_pipe.predict(row_df)[0]))

    X_trans = xgb_pipe.named_steps["prep"].transform(row_df)
    low_q10 = float(max(0.02, bundle["q10_model"].predict(X_trans)[0]))
    high_q90 = float(max(pred_yield, bundle["q90_model"].predict(X_trans)[0]))
    low_q10 = min(low_q10, pred_yield)

    total_tonnes = round(pred_yield * area_ha, 4)
    input_summary = {
        "district": canonical_dist,
        "agro_climatic_zone": row_df.iloc[0]["agro_climatic_zone"],
        "crop": canonical_crop,
        "season": canonical_season,
        "cultivated_area_ha": area_ha,
        "seasonal_rainfall_mm": round(rainfall_mm, 2),
        "rainfall_anomaly_pct": round(rain_anom_pct, 2),
        "seasonal_mean_temp_c": round(mean_temp_c, 2),
        "historical_district_yield_t_ha": round(dist_prior, 4),
        "soil_type": soil_type,
        "irrigation_type": irrigation_type,
    }

    vid_int = int(village_id) if village_id else None
    v_name_en = None
    if vid_int:
        v_doc = db["villages"].find_one({"village_id": vid_int}, {"village_name_en": 1})
        v_name_en = v_doc.get("village_name_en") if v_doc else None
    d_doc = db["districts"].find_one({"district_id": int(district_id)}, {"district_name_en": 1, "district_name_or": 1})

    db["yield_predictions"].insert_one({
        "prediction_id": get_next_sequence("prediction_id"),
        "village_id": vid_int,
        "village_name_en": v_name_en,
        "district_id": int(district_id),
        "district_name_en": d_doc.get("district_name_en") if d_doc else canonical_dist,
        "district_name_or": d_doc.get("district_name_or") if d_doc else None,
        "user_id": user_id,
        "crop_name": canonical_crop,
        "crop_season": canonical_season,
        "cultivated_area_ha": area_ha,
        "rainfall_mm": rainfall_mm,
        "temperature_c": mean_temp_c,
        "soil_type": soil_type,
        "irrigation_type": irrigation_type,
        "predicted_yield_t_ha": round(pred_yield, 4),
        "predicted_total_tonnes": total_tonnes,
        "uncertainty_low_t_ha": round(low_q10, 4),
        "uncertainty_high_t_ha": round(high_q90, 4),
        "model_version": bundle["model_version"],
        "input_summary_json": input_summary,
        "created_at": dt.datetime.now(),
    })

    return {
        "status": "success",
        "data": {
            "estimated_yield_t_ha": round(pred_yield, 4),
            "estimated_yield_quintal_ha": round(pred_yield * 10.0, 2),
            "estimated_total_production_tonnes": total_tonnes,
            "unit": "tonnes / hectare",
            "uncertainty_interval_80pct": {
                "p10_low_t_ha": round(low_q10, 4),
                "p90_high_t_ha": round(high_q90, 4),
                "method": "XGBoost Quantile Regression (alpha=0.10, 0.90)",
            },
            "historical_district_average_t_ha": round(dist_prior, 4),
            "model_name": "Odisha Crop Yield Estimator (XGBoost)",
            "model_version": bundle["model_version"],
            "input_summary": input_summary,
            "limitations": "Trained on district-season DES Odisha APY records (1997-2015) paired with ERA5 seasonal weather. Plot-level micro-soil and pest events can cause local variation.",
        },
    }, 200


def get_rl_recommendation_service(payload: dict, user_id: int | None = None) -> tuple[dict, int]:
    from agro_env import ACTION_CATALOG, CROP_PROFILES, GROWTH_STAGES, SOIL_RETENTION, OdishaCropManagementEnv

    rl_model, rl_report = _load_rl_policy()
    if rl_model is None or rl_report is None:
        return {"status": "model_not_ready", "message": "RL agricultural policy is not yet available."}, 503

    raw_crop = str(payload.get("crop") or payload.get("crop_type") or "Rice").strip()
    crop_key = next((c for c in CROP_PROFILES if c.lower() == raw_crop.lower()), None)
    if crop_key is None:
        # Map common Odisha crop aliases cleanly
        low = raw_crop.lower()
        if any(w in low for w in ["moong", "urad", "arhar", "gram", "pulse", "lentil"]):
            crop_key = "Pulses"
        elif any(w in low for w in ["tomato", "pepper", "brinjal", "okra", "veg"]):
            crop_key = "Vegetables"
        else:
            crop_key = "Rice"

    stage_raw = payload.get("growth_stage", 1)
    if isinstance(stage_raw, int) or str(stage_raw).isdigit():
        stage_idx = int(np.clip(int(stage_raw), 0, 4))
    else:
        s_txt = str(stage_raw).lower()
        stage_idx = 1
        for idx_s, label_s in enumerate(GROWTH_STAGES):
            if s_txt in label_s.lower() or label_s.lower().split("/")[0].strip() in s_txt:
                stage_idx = idx_s
                break

    try:
        soil_moisture = float(payload.get("soil_moisture", 46.0))
        rainfall_mm = float(payload.get("rainfall", 12.0))
        temperature_c = float(payload.get("temperature", 29.0))
        nutrient_idx = float(payload.get("fertilizer_status", 0.45))
    except Exception:
        return {"status": "error", "message": "Numeric state parameters (soil_moisture, rainfall, temperature) must be valid numbers."}, 400

    if not (0.0 <= soil_moisture <= 100.0):
        return {"status": "error", "message": "soil_moisture must be between 0 and 100%."}, 400
    if not (0.0 <= rainfall_mm <= 600.0):
        return {"status": "error", "message": "rainfall must be between 0 and 600 mm."}, 400
    if not (5.0 <= temperature_c <= 52.0):
        return {"status": "error", "message": "temperature must be between 5 and 52 °C."}, 400

    soil_raw = str(payload.get("soil_type") or "Alluvial").strip()
    soil_type = next((s for s in SOIL_RETENTION if s.lower() == soil_raw.lower()), "Alluvial")
    irrig_avail = bool(payload.get("irrigation_available", True))
    if isinstance(payload.get("irrigation_available"), str):
        irrig_avail = payload["irrigation_available"].strip().lower() not in ("false", "0", "no", "rainfed")

    obs = OdishaCropManagementEnv.encode_external_context(
        crop_name=crop_key,
        stage_idx=stage_idx,
        soil_moisture=soil_moisture,
        forecast_rain=rainfall_mm,
        temperature=temperature_c,
        soil_type=soil_type,
        irrigation_avail=irrig_avail,
        nutrient_index=nutrient_idx,
    )

    action_int, _ = rl_model.predict(obs, deterministic=True)
    action_int = int(action_int)

    # Guardrail: if irrigation is physically unavailable (rainfed plot) and agent requested irrigation, map to safe rainfed conservation / mulch
    override_note = None
    if not irrig_avail and ACTION_CATALOG[action_int]["water_mm"] > 0:
        action_int = 4 if (soil_moisture >= 48.0 and rainfall_mm < 60.0 and nutrient_idx < 0.55) else 7
        override_note = "Adjusted for rainfed plot (irrigation_available = False)."

    act_info = ACTION_CATALOG[action_int]
    opt_low, opt_high = CROP_PROFILES[crop_key]["opt_sm"]

    reason_parts_en = [
        f"For {crop_key} at '{GROWTH_STAGES[stage_idx]}' stage, target root-zone moisture is {opt_low:.0f}–{opt_high:.0f}% (current: {soil_moisture:.1f}%).",
        f"5-day expected rainfall is {rainfall_mm:.1f} mm at {temperature_c:.1f} °C on {soil_type} soil.",
    ]
    reason_parts_or = [
        f"{crop_key} ଫସଲର '{GROWTH_STAGES[stage_idx]}' ଅବସ୍ଥା ପାଇଁ ଉପଯୁକ୍ତ ମାଟି ଆର୍ଦ୍ରତା {opt_low:.0f}–{opt_high:.0f}% (ବର୍ତ୍ତମାନ: {soil_moisture:.1f}%)।",
        f"ଆଗାମୀ ବର୍ଷା ସମ୍ଭାବନା {rainfall_mm:.1f} ମି.ମି. ଏବଂ ତାପମାତ୍ରା {temperature_c:.1f} °C ({soil_type} ମାଟି)।",
    ]
    if act_info["water_mm"] == 0 and rainfall_mm >= 25.0:
        reason_parts_en.append("Incoming rainfall reduces irrigation demand and prevents pumping waste/waterlogging.")
        reason_parts_or.append("ଆଗାମୀ ବର୍ଷା ଯୋଗୁଁ ଅତିରିକ୍ତ ଜଳସେଚନ ଆବଶ୍ୟକ ନାହିଁ, ଏହା ଜଳ ଓ ଖର୍ଚ୍ଚ ବଞ୍ଚାଇବ।")
    elif act_info["npk_units"] > 0 and rainfall_mm < 65.0:
        reason_parts_en.append("Moderate moisture without extreme rain permits split nutrient uptake with low leaching risk.")
        reason_parts_or.append("ଅତି ପ୍ରବଳ ବର୍ଷା ନଥିବାରୁ ବିଭାଜିତ ସାର ପ୍ରୟୋଗ କଲେ ଗଛ ସହଜରେ ଗ୍ରହଣ କରିପାରିବ।")
    if override_note:
        reason_parts_en.append(override_note)

    reason_en = " ".join(reason_parts_en)
    reason_or = " ".join(reason_parts_or)

    expected_outcome = {
        "planned_irrigation_mm": act_info["water_mm"],
        "planned_nutrient_split_index": act_info["npk_units"],
        "moisture_conservation_mulch_drainage": act_info["mulch"],
        "leaching_risk": "High — Avoid NPK" if (rainfall_mm + act_info["water_mm"]) > 85.0 else "Low",
        "policy_benchmark_reward": rl_report["policy_comparison"][rl_report["selected_algorithm"]]["mean_reward"],
        "baseline_calendar_reward": rl_report["policy_comparison"]["Fixed_Calendar_Baseline"]["mean_reward"],
    }

    village_id = payload.get("village_id")
    vid_int = int(village_id) if village_id else None
    v_name_en = None
    if vid_int:
        v_doc = db["villages"].find_one({"village_id": vid_int}, {"village_name_en": 1})
        v_name_en = v_doc.get("village_name_en") if v_doc else None

    db["rl_recommendations"].insert_one({
        "recommendation_id": get_next_sequence("recommendation_id"),
        "village_id": vid_int,
        "village_name_en": v_name_en,
        "user_id": user_id,
        "crop_name": crop_key,
        "growth_stage": GROWTH_STAGES[stage_idx],
        "soil_moisture_pct": soil_moisture,
        "rainfall_mm": rainfall_mm,
        "temperature_c": temperature_c,
        "soil_type": soil_type,
        "irrigation_available": irrig_avail,
        "recommended_action_code": act_info["code"],
        "recommended_action_en": act_info["en"],
        "recommended_action_or": act_info["or"],
        "reason_en": reason_en,
        "reason_or": reason_or,
        "expected_outcome_json": expected_outcome,
        "model_name": f"{rl_report['selected_algorithm']} Policy (Stable-Baselines3)",
        "model_version": rl_report["model_version"],
        "is_simulation_based": True,
        "created_at": dt.datetime.now(),
    })

    return {
        "status": "success",
        "data": {
            "validation_badge": "SIMULATION-BASED RL MODEL",
            "recommended_action_id": action_int,
            "recommended_action_code": act_info["code"],
            "recommended_action_en": act_info["en"],
            "recommended_action_or": act_info["or"],
            "reason_en": reason_en,
            "reason_or": reason_or,
            "input_conditions": {
                "crop": crop_key,
                "growth_stage": GROWTH_STAGES[stage_idx],
                "soil_moisture_pct": soil_moisture,
                "forecast_rainfall_mm": rainfall_mm,
                "temperature_c": temperature_c,
                "soil_type": soil_type,
                "irrigation_available": irrig_avail,
                "nutrient_sufficiency_index": nutrient_idx,
            },
            "resource_considerations": expected_outcome,
            "model_name": f"{rl_report['selected_algorithm']} Agricultural Resource Policy",
            "model_version": rl_report["model_version"],
            "limitations": "Trained in a FAO-56 inspired Crop-Water-Nutrient Gymnasium simulation. Not field-validated in wet trials; verify fertilizer dosages against Soil Health Card & OUAT package of practices.",
            "suggested_next_step": "Verify plot bund moisture before irrigating and consult local Agricultural Officer for exact Soil Health Card NPK dosage.",
        },
    }, 200


def predict_plant_disease_service(
    pil_img: Image.Image,
    crop_selected: str | None = None,
    model_choice: str = "both",
    include_gradcam: bool = True,
    image_filename: str = "upload.jpg",
    village_id: int | None = None,
    user_id: int | None = None,
) -> tuple[dict, int]:
    class_meta = _load_dl_class_meta()
    if not class_meta:
        return {
            "status": "model_not_ready",
            "message": "Plant disease class metadata is unavailable.",
        }, 503

    # Stage 0: Google Gemini Multimodal Vision Analysis FIRST (uses ~2 MB RAM — zero PyTorch overhead!)
    gemini_res = _analyze_leaf_with_gemini(pil_img, crop_selected=crop_selected)
    if gemini_res is not None:
        if not gemini_res.get("is_plant_leaf", True):
            det_en = str(gemini_res.get("detected_object_en") or "Non-Plant Image")
            det_or = str(gemini_res.get("detected_object_or") or det_en)
            return {
                "status": "not_a_plant_leaf",
                "ai_generated_label": "NON-LEAF IMAGE DETECTED",
                "data": {
                    "is_plant_leaf": False,
                    "detected_object_en": det_en,
                    "detected_object_or": det_or,
                    "detected_confidence": float(gemini_res.get("confidence") or 0.95),
                    "imagenet_top_3": [{"label": det_en, "confidence": float(gemini_res.get("confidence") or 0.95)}],
                    "reason_en": f"This image does not appear to be a plant leaf. Vision analysis identified it as: '{det_en}'. Please upload a clear close-up photo of a crop leaf.",
                    "reason_or": f"ଅପଲୋଡ୍ ହୋଇଥିବା ଫଟୋଟି ଗଛର ପତ୍ର ନୁହେଁ — ଏହା '{det_or}' ଭାବେ ଚିହ୍ନଟ ହୋଇଛି। ଦୟାକରି କେବଳ ଗଛର ପତ୍ରର ସ୍ପଷ୍ଟ ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ।",
                },
            }, 200

    # Stage 1: Strict Local Non-Leaf Gatekeeper (only needed if Gemini Vision did not already verify the leaf)
    gate = None
    if gemini_res is None:
        gate = _screen_leaf_vs_non_leaf(pil_img)
        if not gate["is_plant_leaf"]:
            return {
                "status": "not_a_plant_leaf",
                "ai_generated_label": "NON-LEAF IMAGE DETECTED",
                "data": {
                    "is_plant_leaf": False,
                    "detected_object_en": gate["detected_object_en"],
                    "detected_object_or": gate["detected_object_or"],
                    "detected_confidence": gate["detected_confidence"],
                    "imagenet_top_3": gate["imagenet_top_3"],
                    "foliage_green_ratio": gate["foliage_green_ratio"],
                    "flat_ui_ratio": gate["flat_ui_ratio"],
                    "reason_en": (
                        f"This image does not appear to be a plant leaf. Visual object screening identified it as "
                        f"'{gate['detected_object_en']}'. Disease classification was stopped to prevent a false diagnosis. "
                        f"Please upload a clear close-up photograph of a crop leaf."
                    ),
                    "reason_or": (
                        f"ଅପଲୋଡ୍ ହୋଇଥିବା ଫଟୋଟି ଗଛର ପତ୍ର ନୁହେଁ — ଏହା '{gate['detected_object_or']}' ଭାବେ ଚିହ୍ନଟ ହୋଇଛି। "
                        f"ଭୁଲ୍ ରୋଗ ସୂଚନା ରୋକିବା ପାଇଁ ପରୀକ୍ଷଣ ବନ୍ଦ କରାଯାଇଛି। ଦୟାକରି କେବଳ ଗଛର ପତ୍ରର ସ୍ପଷ୍ଟ ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ।"
                    ),
                },
            }, 200

    classes: list[str] = class_meta["classes"]
    mc = (model_choice or "both").strip().lower()
    if mc in ("efficientnet", "efficientnet_b0", "efficientnet_disease_v1"):
        requested_keys = ["efficientnet_disease_v1"]
    elif mc in ("mobilenet", "mobilenetv3", "mobilenetv3_disease_v1"):
        requested_keys = ["mobilenetv3_disease_v1"]
    else:
        requested_keys = ["efficientnet_disease_v1", "mobilenetv3_disease_v1"]

    # Optional crop filter indices
    crop_indices = None
    if crop_selected and crop_selected.strip().lower() not in ("", "all", "auto"):
        target_crop = crop_selected.strip().lower()
        matched = [i for i, lbl in enumerate(classes) if lbl.split("|")[0].strip().lower() == target_crop]
        if matched:
            crop_indices = matched

    # Use ONNX Runtime (ultra-low RAM ~45 MB, zero PyTorch!) in LOW_MEMORY_MODE or when PyTorch is absent
    use_onnx = Config.LOW_MEMORY_MODE
    if not use_onnx:
        try:
            import torch as _t  # noqa: F401
        except ImportError:
            use_onnx = True

    model_outputs = {}
    if use_onnx:
        onnx_models, _ = _load_onnx_dl_models(requested_keys)
        if onnx_models:
            rgb_224 = np.asarray(pil_img.convert("RGB").resize((224, 224), Image.BILINEAR), dtype=np.float32) / 255.0
            mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
            std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
            x_np = ((rgb_224 - mean) / std).transpose(2, 0, 1)[None, ...].astype(np.float32)
            shared_heatmap = _generate_lesion_heatmap_overlay_base64(pil_img) if include_gradcam else None

            for mkey in requested_keys:
                sess = onnx_models.get(mkey)
                if sess is None:
                    continue
                t0 = time.perf_counter()
                logits = sess.run(None, {"input": x_np})[0][0]
                logits_shift = logits - np.max(logits)
                exps = np.exp(logits_shift)
                probs = exps / np.sum(exps)
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                if crop_indices:
                    masked = np.zeros_like(probs)
                    masked[crop_indices] = probs[crop_indices]
                    s = float(masked.sum())
                    active_probs = (masked / s) if s > 1e-8 else probs
                else:
                    active_probs = probs

                top_idxs = np.argsort(active_probs)[::-1][:3]
                top_idx = int(top_idxs[0])
                canon_lbl = classes[top_idx]
                pred_crop, pred_dis = [p.strip() for p in canon_lbl.split("|", 1)]
                conf = round(float(active_probs[top_idx]), 5)

                model_outputs[mkey] = {
                    "model_key": mkey,
                    "model_name": "EfficientNet-B0" if "efficientnet" in mkey else "MobileNetV3-Large",
                    "model_version": "1.0.0",
                    "predicted_crop": pred_crop,
                    "predicted_disease": pred_dis,
                    "canonical_label": canon_lbl,
                    "confidence": conf,
                    "low_confidence_warning": conf < 0.60,
                    "inference_ms": latency_ms,
                    "top_3_predictions": [
                        {
                            "canonical_label": classes[int(i)],
                            "confidence": round(float(active_probs[int(i)]), 5),
                        }
                        for i in top_idxs
                    ],
                    "gradcam_overlay": shared_heatmap,
                }
        elif gemini_res is not None and gemini_res.get("is_plant_leaf"):
            g_crop = str(gemini_res.get("predicted_crop") or "Crop").strip()
            g_dis = str(gemini_res.get("predicted_disease") or "Foliar Stress").strip()
            g_conf = round(float(gemini_res.get("confidence") or 0.90), 4)
            heatmap = _generate_lesion_heatmap_overlay_base64(pil_img) if include_gradcam else None
            model_outputs["gemini_vision_v1"] = {
                "model_key": "gemini_vision_v1",
                "model_name": "Google Gemini Multimodal Vision",
                "model_version": str(gemini_res.get("_gemini_model") or Config.GEMINI_MODEL),
                "predicted_crop": g_crop,
                "predicted_disease": g_dis,
                "canonical_label": f"{g_crop} | {g_dis}",
                "confidence": g_conf,
                "low_confidence_warning": g_conf < 0.60,
                "inference_ms": 0.0,
                "top_3_predictions": [{"canonical_label": f"{g_crop} | {g_dis}", "confidence": g_conf}],
                "gradcam_overlay": heatmap,
            }

    if not model_outputs:
        dl_models, _ = _load_dl_models()
        if not dl_models:
            return {
                "status": "model_not_ready",
                "message": "Deep learning plant-disease models (EfficientNet-B0 / MobileNetV3-Large) are unavailable.",
            }, 503

        torch = _import_torch()
        from torchvision import transforms

        eval_tf = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        x = eval_tf(pil_img).unsqueeze(0)

        for mkey in requested_keys:
            if mkey not in dl_models:
                continue
            m = dl_models[mkey]
            t0 = time.perf_counter()
            with torch.no_grad():
                logits = m(x)
                probs = torch.softmax(logits[0], dim=0).cpu().numpy()
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            if crop_indices:
                masked = np.zeros_like(probs)
                masked[crop_indices] = probs[crop_indices]
                s = float(masked.sum())
                active_probs = (masked / s) if s > 1e-8 else probs
            else:
                active_probs = probs

            top_idxs = np.argsort(active_probs)[::-1][:3]
            top_idx = int(top_idxs[0])
            canon_lbl = classes[top_idx]
            pred_crop, pred_dis = [p.strip() for p in canon_lbl.split("|", 1)]
            conf = round(float(active_probs[top_idx]), 5)

            gradcam_b64 = None
            if include_gradcam:
                from gradcam_utils import generate_gradcam_overlay_base64

                target_layer = (
                    m.blocks[-1]
                    if ("mobilenet" in mkey and hasattr(m, "blocks"))
                    else getattr(m, "conv_head", None)
                )
                if target_layer is not None:
                    try:
                        gradcam_b64 = generate_gradcam_overlay_base64(m, x, pil_img, top_idx, target_layer)
                    except Exception:
                        gradcam_b64 = None

            model_outputs[mkey] = {
                "model_key": mkey,
                "model_name": "EfficientNet-B0" if "efficientnet" in mkey else "MobileNetV3-Large",
                "model_version": "1.0.0",
                "predicted_crop": pred_crop,
                "predicted_disease": pred_dis,
                "canonical_label": canon_lbl,
                "confidence": conf,
                "low_confidence_warning": conf < 0.60,
                "inference_ms": latency_ms,
                "top_3_predictions": [
                    {
                        "canonical_label": classes[int(i)],
                        "confidence": round(float(active_probs[int(i)]), 5),
                    }
                    for i in top_idxs
                ],
                "gradcam_overlay": gradcam_b64,
            }

    primary_key = "efficientnet_disease_v1" if "efficientnet_disease_v1" in model_outputs else next(iter(model_outputs))
    primary = model_outputs[primary_key]
    secondary_key = next((k for k in model_outputs if k != primary_key), None)
    secondary = model_outputs.get(secondary_key) if secondary_key else None

    # Stage 2 OOD Safety Check: NEVER reject a verified green/botanical tree or crop leaf!
    # Only reject here if the image was ALREADY low-foliage & non-botanical AND CNN confidence is weak.
    low_conf_field_leaf = False
    if secondary and gemini_res is None:
        has_verified_foliage = (
            gate.get("foliage_green_ratio", 0.0) >= 0.12
            or gate.get("center_foliar_ratio", 0.0) >= 0.16
            or bool(gate.get("is_botanical"))
        )
        crop_mismatch = primary["predicted_crop"].lower() != secondary["predicted_crop"].lower()
        max_conf = max(primary["confidence"], secondary["confidence"])
        if (not has_verified_foliage) and ((crop_mismatch and max_conf < 0.65) or max_conf < 0.45):
            return {
                "status": "not_a_plant_leaf",
                "ai_generated_label": "NON-LEAF IMAGE DETECTED",
                "data": {
                    "is_plant_leaf": False,
                    "detected_object_en": f"{gate['detected_object_en']} (Unclear / Non-Leaf Image)",
                    "detected_object_or": f"{gate['detected_object_or']} (ସ୍ପଷ୍ଟ ପତ୍ର ଫଟୋ ନୁହେଁ)",
                    "detected_confidence": gate["detected_confidence"],
                    "imagenet_top_3": gate["imagenet_top_3"],
                    "reason_en": (
                        f"Could not verify a clear plant leaf (visual appearance resembles '{gate['detected_object_en']}'). "
                        f"Please upload a well-lit close-up photo of a single crop leaf."
                    ),
                    "reason_or": (
                        f"ଏହା ଏକ ସ୍ପଷ୍ଟ ଗଛର ପତ୍ର ଫଟୋ ପରି ଦେଖାଯାଉ ନାହିଁ ('{gate['detected_object_or']}')। "
                        f"ଦୟାକରି ଗୋଟିଏ ଫସଲ ପତ୍ରର ସ୍ପଷ୍ଟ ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ।"
                    ),
                },
            }, 200
        if crop_mismatch and max_conf < 0.60:
            low_conf_field_leaf = True

    # If Gemini Vision analyzed a valid leaf, enrich primary result & fertilizer plan with Gemini's expert insights
    if gemini_res is not None and gemini_res.get("is_plant_leaf"):
        g_crop = str(gemini_res.get("predicted_crop") or primary["predicted_crop"]).strip()
        g_dis = str(gemini_res.get("predicted_disease") or primary["predicted_disease"]).strip()
        primary["predicted_crop"] = g_crop
        primary["predicted_disease"] = g_dis
        primary["canonical_label"] = f"{g_crop} | {g_dis}"
        if gemini_res.get("confidence"):
            primary["confidence"] = round(float(gemini_res["confidence"]), 4)
        adv_en = str(gemini_res.get("advisory_en") or "")
        adv_or = str(gemini_res.get("advisory_or") or "")
        fert_en = str(gemini_res.get("fertilizer_en") or "")
        fert_or = str(gemini_res.get("fertilizer_or") or "")
        if not adv_en or not fert_en:
            fb = get_disease_and_fertilizer_advisory(g_crop, g_dis)
            adv_en = adv_en or fb["advisory_en"]
            adv_or = adv_or or fb["advisory_or"]
            fert_en = fert_en or fb["fertilizer_en"]
            fert_or = fert_or or fb["fertilizer_or"]
    else:
        fb = get_disease_and_fertilizer_advisory(primary["predicted_crop"], primary["predicted_disease"])
        adv_en = fb["advisory_en"]
        adv_or = fb["advisory_or"]
        fert_en = fb["fertilizer_en"]
        fert_or = fb["fertilizer_or"]
        if low_conf_field_leaf:
            adv_en += (
                " Note: Real leaf foliage was verified, though offline models showed mixed crop confidence "
                "(common for outdoor lighting or tree species outside the 14 trained crops). "
                "Verify exact species & dosage with your Odisha Block Agriculture Officer, or enable Gemini Vision in backend .env for universal tree-leaf diagnosis."
            )
            adv_or += (
                " ସୂଚନା: ଏହା ଗଛର ପତ୍ର ଭାବେ ନିଶ୍ଚିତ ହୋଇଛି, କିନ୍ତୁ ବାହ୍ୟ ଆଲୋକ କିମ୍ବା ଅନ୍ୟ ବୃକ୍ଷ ପ୍ରଜାତି ଯୋଗୁଁ ଫସଲ ନିଶ୍ଚିତତା କମ୍ ଅଛି। "
                "ସଠିକ୍ ପରୀକ୍ଷଣ ପାଇଁ ବ୍ଲକ କୃଷି ଅଧିକାରୀଙ୍କ ସହ ପରାମର୍ଶ କରନ୍ତୁ।"
            )

    db["disease_predictions"].insert_one({
        "disease_pred_id": get_next_sequence("disease_pred_id"),
        "village_id": int(village_id) if village_id else None,
        "user_id": user_id,
        "crop_selected": crop_selected,
        "predicted_crop": primary["predicted_crop"],
        "predicted_disease": primary["predicted_disease"],
        "canonical_label": primary["canonical_label"],
        "confidence": primary["confidence"],
        "model_used": primary["model_name"],
        "model_version": primary["model_version"],
        "secondary_model_json": {k: v for k, v in secondary.items() if k != "gradcam_overlay"} if secondary else None,
        "image_filename": image_filename[:250],
        "advisory_en": adv_en,
        "advisory_or": adv_or,
        "created_at": dt.datetime.now(),
    })

    if Config.LOW_MEMORY_MODE:
        gc.collect()

    return {
        "status": "success",
        "ai_generated_label": "AI-GENERATED PRELIMINARY SCREENING",
        "data": {
            "primary_prediction": primary,
            "model_comparison": model_outputs,
            "models_agree": (primary["canonical_label"] == secondary["canonical_label"]) if secondary else None,
            "advisory_en": adv_en,
            "advisory_or": adv_or,
            "fertilizer_en": fert_en,
            "fertilizer_or": fert_or,
            "gemini_verified": bool(gemini_res and gemini_res.get("is_plant_leaf")),
            "supported_crops": sorted(class_meta.get("crops_to_classes", {}).keys()),
            "limitations": "Predictions are AI-generated from 224x224 RGB leaf images across 50 canonical classes. Nutrient deficiencies, spray residue, or blurred lighting may resemble disease lesions; confirm with an Agricultural Officer before treatment.",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        },
    }, 200


def get_model_registry_dashboard() -> list[dict]:
    rows = list(db["model_registry"].find({}, {"_id": 0}).sort("model_id", ASCENDING))
    evals = list(db["model_evaluations"].find({}, {"_id": 0}).sort("eval_id", ASCENDING))

    evals_by_mid: dict[int, list[dict]] = {}
    for ev in evals:
        d = clean_doc(ev, iso_dates=True)
        evals_by_mid.setdefault(int(ev["model_id"]), []).append(d)

    out = []
    for r in rows:
        item = clean_doc(r, iso_dates=True)
        if item.get("model_size_mb") is not None:
            item["model_size_mb"] = float(item["model_size_mb"])
        item["evaluations"] = evals_by_mid.get(int(r["model_id"]), [])
        item["artifact_exists"] = bool(item.get("artifact_path") and (PROJECT_DIR / item["artifact_path"]).exists())
        out.append(item)
    return out
