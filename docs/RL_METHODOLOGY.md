# Reinforcement Learning Methodology — Agricultural Resource Decision Support

## 1. Research Objective
Formulate sequential village-level irrigation and split-nutrient management in Odisha as a finite-horizon **Markov Decision Process (MDP)** and learn a resource-efficient decision policy that maximizes crop health and terminal harvest yield while minimizing irrigation water consumption and heavy-rain fertilizer leaching.

> **Important Scientific Disclosure:** Because longitudinal plot-level state-action-yield transition logs do not exist in public Odisha datasets, this module is implemented and transparently labeled everywhere as a **`SIMULATION-BASED RL MODEL`**. Simulated improvements are never presented as wet-field agronomic trials.

## 2. Markov Decision Process $(\mathcal{S}, \mathcal{A}, P, R, \gamma)$
Implemented in `PROJECT/ml/recommendation_engine/agro_env.py` (`OdishaCropManagementEnv`, horizon $T = 10$ decadal 10-day stages, discount factor $\gamma = 0.98$):

### State Space $\mathcal{S} \subset [0, 1]^9$
1. `crop_id_norm`: Normalized crop profile (`Rice`, `Maize`, `Pulses`, `Groundnut`, `Potato`, `Vegetables`).
2. `stage_norm`: Crop phenological stage (`Germination/Nursery`, `Vegetative/Tillering`, `Flowering/Panicle Initiation`, `Grain Filling`, `Maturity`).
3. `soil_moisture_norm`: Root-zone available moisture ($0\text{–}100\%$).
4. `forecast_rain_norm`: Expected 10-day precipitation ($0\text{–}150\text{ mm}$).
5. `temperature_norm`: Mean air temperature ($10\text{–}45\,^\circ\text{C}$).
6. `soil_retention`: Odisha soil water-holding factor (`Sandy Loam: 0.60`, `Red Lateritic: 0.72`, `Alluvial: 0.85`, `Black Clay: 0.94`).
7. `irrigation_available`: Binary indicator (`1` = canal/borewell available, `0` = rainfed).
8. `nutrient_index`: Root-zone nitrogen/NPK sufficiency ($0\text{–}1$).
9. `water_budget_used`: Cumulative seasonal irrigation divided by $450\text{ mm}$.

### Action Space $\mathcal{A} = \{0, 1, \dots, 7\}$ (`Discrete(8)`)
- `0`: Conserve Water / Rainfed (`0 mm`, `0 NPK`)
- `1`: Light Lifesaving Irrigation (`20 mm`, `0 NPK`)
- `2`: Regulated Moderate Irrigation (`40 mm`, `0 NPK`)
- `3`: Full Irrigation for Critical Deficit (`65 mm`, `0 NPK`)
- `4`: Split Top-Dress NPK Only (`0 mm`, `0.32 NPK`)
- `5`: Light Irrigation + Split NPK (`20 mm`, `0.30 NPK`)
- `6`: Moderate Irrigation + Stage NPK (`40 mm`, `0.42 NPK`)
- `7`: Open Field Drainage & Moisture Mulching (`0 mm`, reduces waterlogging & evapotranspiration by $18\%$)

### Transition Dynamics & Documented Reward Function
Crop evapotranspiration follows FAO-56 stage coefficients ($\text{ET}_c = K_c(\text{stage}) \cdot \text{ET}_0(T)$). Applying fertilizer when total water flux (`irrigation + realized_rain`) exceeds $85\text{ mm}$ triggers a $65\%$ nitrate leaching loss. The step reward balances agronomic health against input costs and environmental runoff:
$$R_t = 2.5(\text{Health}_{t+1} - 0.55) - 0.0045\,W_t - 0.32\,N_t - 0.85\,\text{Leach}_t - 0.55(\text{Deficit}_t + \text{Waterlog}_t) - P_{\text{infeasible}}$$
with a terminal harvest bonus $+4.0 \cdot Y_{\text{index}}$ at $t = T$.

## 3. Multi-Seed Algorithm Comparison (`train_rl_agents.py`)
Each RL algorithm (`PPO`, `DQN`, `A2C` via Stable-Baselines3) was trained for `45,000` environment steps across multiple random seeds (`seeds = [42, 101]`) and evaluated over `240` unseen test episodes (`3` evaluation seeds $\times$ `80` episodes):

| Policy / Algorithm | Mean Episode Reward ($\pm$ Seed Std) | Mean Yield Index | Mean Irrigation (mm) | Mean Leaching Events | Water Efficiency |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Random Policy** | $1.2535 \pm 0.6480$ | 0.5678 | 178.9 mm | 0.45 | 0.335 |
| **Fixed Calendar Baseline** | $1.6455 \pm 0.5560$ | 0.4939 | 185.0 mm | 0.38 | 0.267 |
| **A2C (`MlpPolicy`)** | $6.6120 \pm 1.7800$ | 0.8161 | 154.0 mm | 0.83 | 0.542 |
| **PPO (`MlpPolicy`)** | $9.3064 \pm 0.0121$ | 0.8823 | 171.9 mm | 0.38 | 0.531 |
| **DQN (`MlpPolicy` — Selected Champion)** | **$9.4852 \pm 0.0147$** | **0.8887** | **169.9 mm** | **0.22** | **0.548** |

### Key Research Findings
1. **DQN** and **PPO** both converge with high cross-seed stability ($\sigma < 0.015$), whereas synchronous **A2C** exhibits higher seed variance ($\sigma = 1.78$) on discrete action thresholds.
2. Compared to the **Fixed Calendar Baseline**, **DQN** improves simulated yield index from `0.4939` to `0.8887` while reducing seasonal irrigation water by **`15.1 mm`** and cutting heavy-rain fertilizer leaching events by **`42%`** (`0.38 → 0.22`).

## 4. Limitations & Future Field Validation
- The transition equations represent a simplified lumped root-zone water/nitrogen balance. Before field prescription, policies must be calibrated against OUAT lysimeter trials and Soil Health Card soil-test values.
