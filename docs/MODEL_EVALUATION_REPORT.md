# Comprehensive AI Model Evaluation Report — Krushi Samruddhi Odisha AI

All metrics reported in this document were obtained from **actual executed training and held-out test runs** on local hardware (`2026-11-25`) and are persisted in MySQL `model_registry` and `model_evaluations`. Zero metrics were fabricated or extrapolated.

---

## 1. Model Registry Summary

| Model Key | Model Name | Category | Algorithm | Version | Artifact Path | Size | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: | :--- |
| `xgboost_yield_v1` | Odisha Crop Yield Estimator | `ML_YIELD` | XGBoost + Quantile (`P10/P90`) | `1.0.0` | `ml/yield_prediction/artifacts/xgboost_yield_bundle_v1.joblib` | ~4.2 MB | `DEPLOYED` |
| `rl_agro_policy_v1` | Odisha Agro-Resource Policy | `RL_DECISION` | DQN (`Stable-Baselines3`, Simulation) | `1.0.0` | `ml/recommendation_engine/artifacts/rl_champion_policy_v1.zip` | ~0.15 MB | `DEPLOYED` |
| `efficientnet_disease_v1` | Leaf Disease Classifier (EfficientNet) | `DL_DISEASE` | `EfficientNet-B0` (`timm`) | `1.0.0` | `ml/plant_disease/artifacts/efficientnet_disease_v1_50cls_v1.pt` | 15.81 MB | `DEPLOYED` |
| `mobilenetv3_disease_v1` | Leaf Disease Classifier (MobileNetV3) | `DL_DISEASE` | `MobileNetV3-Large` (`timm`) | `1.0.0` | `ml/plant_disease/artifacts/mobilenetv3_disease_v1_50cls_v1.pt` | 16.46 MB | `DEPLOYED` |

---

## 2. Crop-Yield Estimation Benchmarks (Odisha DES + NASA POWER, Temporal Split)
- **Train (`1997–2011`):** `11,321` rows | **Validation (`2012–2013`):** `1,132` rows | **Held-Out Test (`2014–2015`):** `1,064` rows across 30 Odisha districts and 39 crops.
- **Test Results:**
  - `Mean_Baseline`: `MAE = 5.6552 t/ha`, `RMSE = 13.4861 t/ha`, `R² = -0.0048`
  - `Ridge_Regression`: `MAE = 0.9607 t/ha`, `RMSE = 2.8542 t/ha`, `R² = 0.9550`
  - `Random_Forest`: `MAE = 0.8799 t/ha`, `RMSE = 2.9097 t/ha`, `R² = 0.9532`
  - **`XGBoost` (+ `P10/P90` Quantile Intervals):** `MAE = 0.9387 t/ha`, `RMSE = 3.1894 t/ha`, `R² = 0.9438`

---

## 3. Reinforcement Learning Policy Benchmarks (`SIMULATION-BASED RL MODEL`)
- **Environment:** `OdishaCropManagementEnv` (9D continuous state, 8 discrete irrigation/NPK/drainage actions, 10-step seasonal horizon).
- **Training:** `45,000` timesteps per seed (`seeds = [42, 101]`); evaluated across `240` unseen episodes (`3` seeds $\times$ `80` episodes):
  - `Random_Policy`: Reward `1.2535 ± 0.6480` | Yield Index `0.5678` | Water `178.9 mm` | Leaching `0.45`
  - `Fixed_Calendar_Baseline`: Reward `1.6455 ± 0.5560` | Yield Index `0.4939` | Water `185.0 mm` | Leaching `0.38`
  - `A2C`: Reward `6.6120 ± 1.7800` | Yield Index `0.8161` | Water `154.0 mm` | Leaching `0.83`
  - `PPO`: Reward `9.3064 ± 0.0121` | Yield Index `0.8823` | Water `171.9 mm` | Leaching `0.38`
  - **`DQN` (Selected Champion):** Reward **`9.4852 ± 0.0147`** | Yield Index **`0.8887`** | Water **`169.9 mm`** | Leaching **`0.22`**

---

## 4. Plant Disease Classification Benchmarks (50 Canonical Classes, Held-Out Test $N=497$)
- **`EfficientNet-B0`:** Val Acc `84.00%` | Test Acc **`83.10%`** | Macro Precision **`84.86%`** | Macro Recall **`83.20%`** | Macro F1 **`82.89%`** | Latency `40.81 ms` | Size `15.81 MB`
- **`MobileNetV3-Large`:** Val Acc `85.60%` | Test Acc **`83.30%`** | Macro Precision **`85.38%`** | Macro Recall **`83.23%`** | Macro F1 **`83.24%`** | Latency **`26.61 ms`** (`34.8%` faster!) | Size `16.46 MB`
- **Deployment Decision:** Both models are deployed side-by-side in `/api/predict/disease` so users can inspect model consensus (`models_agree`) and compare Grad-CAM saliency maps in real time, with `MobileNetV3-Large` recommended for low-latency edge deployment.
