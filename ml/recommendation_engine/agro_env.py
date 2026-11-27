import math
import gymnasium as gym
from gymnasium import spaces
import numpy as np


# ============================================================================
# KRUSHI SAMRUDDHI ODISHA AI
# SIMULATION-BASED AGRICULTURAL RESOURCE MANAGEMENT MDP (GYMNASIUM ENVIRONMENT)
#
# Agronomic Basis:
#   - FAO Irrigation & Drainage Paper No. 56 stage-specific crop coefficient (Kc)
#     soil-moisture balance and root-zone nutrient dynamics.
#   - Calibrated to Odisha monsoon/post-monsoon crops (Paddy/Rice, Maize, Pulses,
#     Groundnut, Potato, Vegetables) across Odisha's 4 major soil groups.
#   - Explicitly labeled SIMULATION-BASED RL MODEL (no claim of field-trial proof).
# ============================================================================

CROP_PROFILES = {
    "Rice": {"id": 0, "kc": [0.95, 1.15, 1.20, 1.05, 0.75], "opt_sm": (55.0, 88.0), "opt_temp": (22.0, 34.0), "n_demand": 1.0},
    "Maize": {"id": 1, "kc": [0.45, 0.85, 1.15, 0.95, 0.60], "opt_sm": (42.0, 72.0), "opt_temp": (20.0, 32.0), "n_demand": 0.90},
    "Pulses": {"id": 2, "kc": [0.40, 0.70, 1.00, 0.75, 0.45], "opt_sm": (35.0, 62.0), "opt_temp": (20.0, 33.0), "n_demand": 0.40},
    "Groundnut": {"id": 3, "kc": [0.45, 0.75, 1.05, 0.85, 0.55], "opt_sm": (38.0, 66.0), "opt_temp": (22.0, 33.0), "n_demand": 0.50},
    "Potato": {"id": 4, "kc": [0.50, 0.80, 1.10, 0.95, 0.65], "opt_sm": (48.0, 75.0), "opt_temp": (15.0, 27.0), "n_demand": 0.85},
    "Vegetables": {"id": 5, "kc": [0.50, 0.85, 1.05, 0.95, 0.75], "opt_sm": (45.0, 75.0), "opt_temp": (18.0, 31.0), "n_demand": 0.85},
}

CROP_LIST = list(CROP_PROFILES.keys())

GROWTH_STAGES = [
    "Germination / Nursery",
    "Vegetative / Tillering",
    "Flowering / Panicle Initiation",
    "Grain Filling / Pod Development",
    "Maturity / Pre-Harvest",
]

SOIL_RETENTION = {
    "Sandy Loam": 0.60,
    "Red Lateritic": 0.72,
    "Alluvial": 0.85,
    "Black Clay": 0.94,
}
SOIL_LIST = list(SOIL_RETENTION.keys())

ACTION_CATALOG = {
    0: {
        "code": "CONSERVE_RAINFED",
        "water_mm": 0.0,
        "npk_units": 0.0,
        "mulch": False,
        "en": "Conserve Water — Rely on Existing Moisture / Forecast Rain (No Irrigation, No NPK)",
        "or": "ଜଳ ସଂରକ୍ଷଣ କରନ୍ତୁ — ବର୍ତ୍ତମାନର ମାଟି ଆର୍ଦ୍ରତା ଓ ସମ୍ଭାବ୍ୟ ବର୍ଷା ଉପରେ ନିର୍ଭର କରନ୍ତୁ (ଜଳସେଚନ କିମ୍ବା ସାର ନାହିଁ)",
    },
    1: {
        "code": "LIGHT_IRRIGATION_20MM",
        "water_mm": 20.0,
        "npk_units": 0.0,
        "mulch": False,
        "en": "Apply Light Lifesaving Irrigation (20 mm) Without Fertilizer",
        "or": "ସାର ବିନା ହାଲୁକା ଜୀବନରକ୍ଷାକାରୀ ଜଳସେଚନ (20 ମି.ମି.) ପ୍ରୟୋଗ କରନ୍ତୁ",
    },
    2: {
        "code": "MODERATE_IRRIGATION_40MM",
        "water_mm": 40.0,
        "npk_units": 0.0,
        "mulch": False,
        "en": "Apply Regulated Moderate Irrigation (40 mm) Without Fertilizer",
        "or": "ସାର ବିନା ନିୟନ୍ତ୍ରିତ ମଧ୍ୟମ ଜଳସେଚନ (40 ମି.ମି.) ପ୍ରୟୋଗ କରନ୍ତୁ",
    },
    3: {
        "code": "HEAVY_IRRIGATION_65MM",
        "water_mm": 65.0,
        "npk_units": 0.0,
        "mulch": False,
        "en": "Apply Full Irrigation (65 mm) for Critical Moisture Deficit",
        "or": "ତୀବ୍ର ଜଳ ଅଭାବ ଦୂର ପାଇଁ ସମ୍ପୂର୍ଣ୍ଣ ଜଳସେଚନ (65 ମି.ମି.) କରନ୍ତୁ",
    },
    4: {
        "code": "SPLIT_NPK_TOPDRESS_ONLY",
        "water_mm": 0.0,
        "npk_units": 0.32,
        "mulch": False,
        "en": "Apply Split Top-Dress Nutrient Dose Only (Use Adequate Soil Moisture, Avoid Heavy Rain)",
        "or": "କେବଳ ବିଭାଜିତ ସାର (Top-Dressing) ପ୍ରୟୋଗ କରନ୍ତୁ (ମାଟିରେ ପର୍ଯ୍ୟାପ୍ତ ଓଦା ଥିବା ସମୟରେ)",
    },
    5: {
        "code": "LIGHT_IRRIGATION_PLUS_NPK",
        "water_mm": 20.0,
        "npk_units": 0.30,
        "mulch": False,
        "en": "Apply Light Irrigation (20 mm) + Split Balanced Nutrient Dose",
        "or": "ହାଲୁକା ଜଳସେଚନ (20 ମି.ମି.) ସହିତ ସନ୍ତୁଳିତ ବିଭାଜିତ ସାର ପ୍ରୟୋଗ କରନ୍ତୁ",
    },
    6: {
        "code": "MODERATE_IRRIGATION_PLUS_NPK",
        "water_mm": 40.0,
        "npk_units": 0.42,
        "mulch": False,
        "en": "Apply Moderate Irrigation (40 mm) + Stage-Critical Nutrient Application",
        "or": "ମଧ୍ୟମ ଜଳସେଚନ (40 ମି.ମି.) ସହିତ ଫସଲ ଅବସ୍ଥା ଅନୁଯାୟୀ ସାର ପ୍ରୟୋଗ କରନ୍ତୁ",
    },
    7: {
        "code": "MULCH_AND_DRAINAGE_PROTECTION",
        "water_mm": 0.0,
        "npk_units": 0.0,
        "mulch": True,
        "en": "Open Field Drainage Channels & Apply Moisture-Conserving Mulch (No Extra Water/NPK)",
        "or": "କ୍ଷେତରୁ ଅତିରିକ୍ତ ଜଳ ନିଷ୍କାସନ ନାଳ ଖୋଲନ୍ତୁ ଏବଂ ଆର୍ଦ୍ରତା ସଂରକ୍ଷଣ ପାଇଁ ମଲଚିଂ କରନ୍ତୁ",
    },
}


class OdishaCropManagementEnv(gym.Env):
    """
    10-step (10 decadal / 10-day windows across a ~100-day crop cycle) Markov Decision Process.
    Observation vector (9 continuous normalized features in [0, 1]):
      0: crop_id_norm          (0..5 / 5)
      1: stage_norm            (0..4 / 4)
      2: soil_moisture_norm    (0..100 / 100)
      3: forecast_rain_norm    (0..150 / 150)
      4: temperature_norm      ((temp - 10) / 35, clipped [0, 1])
      5: soil_retention        (0.60..0.94)
      6: irrigation_available  (0.0 or 1.0)
      7: nutrient_index        (0..1)
      8: water_budget_used     (cumulative_irrigation_mm / 450, clipped [0, 1])
    """

    metadata = {"render_modes": []}

    def __init__(self, seed: int | None = None):
        super().__init__()
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(9,), dtype=np.float32)
        self.action_space = spaces.Discrete(len(ACTION_CATALOG))
        self._rng = np.random.default_rng(seed)
        self.max_steps = 10
        self.state_dict = {}

    def _encode_obs(self) -> np.ndarray:
        s = self.state_dict
        return np.array([
            s["crop_idx"] / 5.0,
            s["stage_idx"] / 4.0,
            np.clip(s["soil_moisture"] / 100.0, 0.0, 1.0),
            np.clip(s["forecast_rain"] / 150.0, 0.0, 1.0),
            np.clip((s["temperature"] - 10.0) / 35.0, 0.0, 1.0),
            np.clip(s["soil_retention"], 0.0, 1.0),
            1.0 if s["irrigation_avail"] else 0.0,
            np.clip(s["nutrient_index"], 0.0, 1.0),
            np.clip(s["cum_irrigation_mm"] / 450.0, 0.0, 1.0),
        ], dtype=np.float32)

    @staticmethod
    def encode_external_context(
        crop_name: str,
        stage_idx: int,
        soil_moisture: float,
        forecast_rain: float,
        temperature: float,
        soil_type: str,
        irrigation_avail: bool,
        nutrient_index: float = 0.48,
        cum_irrigation_mm: float = 60.0,
    ) -> np.ndarray:
        c_profile = CROP_PROFILES.get(crop_name, CROP_PROFILES["Rice"])
        s_ret = SOIL_RETENTION.get(soil_type, 0.78)
        return np.array([
            c_profile["id"] / 5.0,
            np.clip(stage_idx, 0, 4) / 4.0,
            np.clip(soil_moisture / 100.0, 0.0, 1.0),
            np.clip(forecast_rain / 150.0, 0.0, 1.0),
            np.clip((temperature - 10.0) / 35.0, 0.0, 1.0),
            np.clip(s_ret, 0.0, 1.0),
            1.0 if irrigation_avail else 0.0,
            np.clip(nutrient_index, 0.0, 1.0),
            np.clip(cum_irrigation_mm / 450.0, 0.0, 1.0),
        ], dtype=np.float32)

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        if seed is not None:
            self._rng = np.random.default_rng(seed)

        crop_name = self._rng.choice(CROP_LIST)
        soil_type = self._rng.choice(SOIL_LIST)
        irrig_avail = bool(self._rng.random() < 0.78)
        # Simulate Kharif (wet) vs Rabi/Summer (dry) weather regime in Odisha
        is_monsoon = bool(self._rng.random() < 0.58)
        init_rain = float(self._rng.gamma(2.2, 22.0) if is_monsoon else self._rng.gamma(1.1, 6.0))
        init_temp = float(self._rng.normal(29.5 if is_monsoon else 26.0, 3.2))

        self.state_dict = {
            "crop_name": crop_name,
            "crop_idx": CROP_PROFILES[crop_name]["id"],
            "soil_type": soil_type,
            "soil_retention": SOIL_RETENTION[soil_type],
            "irrigation_avail": irrig_avail,
            "is_monsoon": is_monsoon,
            "step_idx": 0,
            "stage_idx": 0,
            "soil_moisture": float(self._rng.uniform(32.0, 72.0)),
            "forecast_rain": float(np.clip(init_rain, 0.0, 150.0)),
            "temperature": float(np.clip(init_temp, 14.0, 42.0)),
            "nutrient_index": float(self._rng.uniform(0.35, 0.65)),
            "crop_health": 0.75,
            "cum_irrigation_mm": 0.0,
            "cum_npk_units": 0.0,
            "leaching_events": 0,
        }
        return self._encode_obs(), {}

    def step(self, action: int):
        act = ACTION_CATALOG[int(action)]
        s = self.state_dict
        profile = CROP_PROFILES[s["crop_name"]]
        stage = s["stage_idx"]

        # Effective irrigation depends on availability
        applied_water = act["water_mm"] if s["irrigation_avail"] else 0.0
        infeasible_irrig_penalty = 0.25 if (act["water_mm"] > 0 and not s["irrigation_avail"]) else 0.0
        applied_npk = act["npk_units"]

        # Realized 10-day rainfall around forecast
        realized_rain = max(0.0, s["forecast_rain"] + float(self._rng.normal(0.0, 7.5)))
        total_water_in = applied_water + realized_rain

        # Reference evapotranspiration (Hargreaves-inspired 10-day demand in mm)
        et0_10d = max(18.0, (s["temperature"] - 8.0) * 1.85)
        etc_10d = et0_10d * profile["kc"][stage] * (0.82 if act["mulch"] else 1.0)

        # Drainage / runoff alleviation when action 7 is chosen under heavy rain
        excess_water = max(0.0, (s["soil_moisture"] + total_water_in * 0.72) - 92.0)
        if act["mulch"] and excess_water > 0:
            excess_water *= 0.40  # field drainage channel reduces waterlogging

        # Soil moisture update
        sm_next = (
            s["soil_moisture"] * s["soil_retention"]
            + (applied_water * 0.78)
            + (realized_rain * 0.65)
            - (etc_10d * 0.68)
            - (excess_water * 0.5)
        )
        sm_next = float(np.clip(sm_next, 8.0, 100.0))

        # Nutrient dynamics & leaching under heavy water flux (> 85 mm)
        leached = 0.0
        if applied_npk > 0 and total_water_in > 85.0:
            leached = applied_npk * 0.65
            s["leaching_events"] += 1

        stage_uptake = 0.14 * profile["n_demand"] * (1.25 if stage in (1, 2) else 0.75)
        nutr_next = float(np.clip(s["nutrient_index"] + applied_npk - leached - stage_uptake, 0.05, 1.0))

        # Agronomic health & stress calculation
        sm_low, sm_high = profile["opt_sm"]
        moisture_deficit = max(0.0, (sm_low - sm_next) / sm_low)
        waterlogging = max(0.0, (sm_next - sm_high) / (100.0 - sm_high + 1e-5))
        if act["mulch"]:
            waterlogging *= 0.45

        nutrient_target = 0.62 * profile["n_demand"] + 0.15
        nutrient_deficit = max(0.0, (nutrient_target - nutr_next) / nutrient_target)

        health_delta = (
            0.085
            - 0.22 * moisture_deficit
            - 0.18 * waterlogging
            - 0.14 * nutrient_deficit
        )
        health_next = float(np.clip(s["crop_health"] + health_delta, 0.10, 1.0))

        # Scientifically justified multi-objective reward:
        #   +2.5 * crop health gain/maintenance
        #   -0.0045 * irrigation_mm (pumping/canal water conservation cost)
        #   -0.32 * npk_units (fertilizer input cost & excess N restraint)
        #   -0.85 * leached (environmental nitrate runoff penalty)
        #   -0.55 * (moisture_deficit + waterlogging)
        reward = (
            2.5 * (health_next - 0.55)
            - 0.0045 * applied_water
            - 0.32 * applied_npk
            - 0.85 * leached
            - 0.55 * (moisture_deficit + waterlogging)
            - infeasible_irrig_penalty
        )

        s["soil_moisture"] = sm_next
        s["nutrient_index"] = nutr_next
        s["crop_health"] = health_next
        s["cum_irrigation_mm"] += applied_water
        s["cum_npk_units"] += applied_npk
        s["step_idx"] += 1
        s["stage_idx"] = min(4, s["step_idx"] // 2)

        # Sample next 10-day weather
        next_rain = float(self._rng.gamma(2.1, 21.0) if s["is_monsoon"] else self._rng.gamma(1.0, 5.5))
        next_temp = float(self._rng.normal(29.5 if s["is_monsoon"] else 26.5, 3.0))
        s["forecast_rain"] = float(np.clip(next_rain, 0.0, 150.0))
        s["temperature"] = float(np.clip(next_temp, 14.0, 42.0))

        terminated = s["step_idx"] >= self.max_steps
        info = {}
        if terminated:
            # Terminal harvest yield index in [0, 1] & resource bonus
            yield_index = float(np.clip(0.85 * s["crop_health"] + 0.15 * min(1.0, s["nutrient_index"] / 0.5), 0.1, 1.0))
            reward += 4.0 * yield_index
            info = {
                "yield_index": round(yield_index, 4),
                "cum_irrigation_mm": round(s["cum_irrigation_mm"], 2),
                "cum_npk_units": round(s["cum_npk_units"], 3),
                "leaching_events": int(s["leaching_events"]),
                "water_efficiency": round(yield_index / max(1.0, s["cum_irrigation_mm"] / 100.0), 4),
            }

        return self._encode_obs(), float(reward), terminated, False, info
