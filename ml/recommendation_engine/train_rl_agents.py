import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pymysql
from dotenv import load_dotenv
from stable_baselines3 import A2C, DQN, PPO

THIS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(THIS_DIR))

from agro_env import ACTION_CATALOG, OdishaCropManagementEnv  # noqa: E402

PROJECT_DIR = THIS_DIR.parents[1]
BACKEND_DIR = PROJECT_DIR / "backend"
ARTIFACTS_DIR = THIS_DIR / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BACKEND_DIR / ".env")


def evaluate_policy_fn(policy_fn, seeds=(1001, 1002, 1003), episodes_per_seed=80) -> dict:
    seed_rewards = []
    all_yields = []
    all_water = []
    all_npk = []
    all_leach = []
    all_weff = []

    for sd in seeds:
        env = OdishaCropManagementEnv(seed=sd)
        ep_rews = []
        for ep in range(episodes_per_seed):
            obs, _ = env.reset(seed=sd * 1000 + ep)
            done = False
            tot_r = 0.0
            info = {}
            while not done:
                act = int(policy_fn(obs, env))
                obs, r, term, trunc, info = env.step(act)
                tot_r += r
                done = term or trunc
            ep_rews.append(tot_r)
            all_yields.append(info.get("yield_index", 0.0))
            all_water.append(info.get("cum_irrigation_mm", 0.0))
            all_npk.append(info.get("cum_npk_units", 0.0))
            all_leach.append(info.get("leaching_events", 0))
            all_weff.append(info.get("water_efficiency", 0.0))
        seed_rewards.append(float(np.mean(ep_rews)))

    return {
        "mean_reward": round(float(np.mean(seed_rewards)), 4),
        "std_reward_across_seeds": round(float(np.std(seed_rewards)), 4),
        "mean_yield_index": round(float(np.mean(all_yields)), 4),
        "mean_irrigation_mm": round(float(np.mean(all_water)), 2),
        "mean_npk_units": round(float(np.mean(all_npk)), 3),
        "mean_leaching_events": round(float(np.mean(all_leach)), 3),
        "mean_water_efficiency": round(float(np.mean(all_weff)), 4),
    }


def fixed_calendar_baseline(obs, env) -> int:
    step_i = env.state_dict["step_idx"]
    if step_i in (1, 4):
        return 6  # Fixed 40mm irrigation + NPK on fixed days regardless of rain/moisture
    if step_i % 2 == 0:
        return 2  # Fixed 40mm irrigation
    return 0


def main():
    t0 = time.time()
    print("=" * 74)
    print("KRUSHI SAMRUDDHI ODISHA AI — RL AGRICULTURAL POLICY TRAINING (PPO/DQN/A2C)")
    print("=" * 74)

    timesteps = 45_000
    train_seeds = [42, 101]

    comparisons = {}

    # Baselines
    comparisons["Random_Policy"] = evaluate_policy_fn(lambda obs, env: env.action_space.sample())
    comparisons["Fixed_Calendar_Baseline"] = evaluate_policy_fn(fixed_calendar_baseline)

    algos = {
        "PPO": (PPO, {"learning_rate": 3e-4, "n_steps": 512, "batch_size": 64, "gamma": 0.98, "ent_coef": 0.01}),
        "DQN": (DQN, {"learning_rate": 5e-4, "buffer_size": 25_000, "learning_starts": 1_000, "batch_size": 64, "gamma": 0.98, "exploration_fraction": 0.25}),
        "A2C": (A2C, {"learning_rate": 7e-4, "n_steps": 32, "gamma": 0.98, "ent_coef": 0.01}),
    }

    best_algo_name = None
    best_model = None
    best_reward = -1e9

    for algo_name, (AlgoCls, kwargs) in algos.items():
        print(f"\n--- Training {algo_name} across seeds {train_seeds} ({timesteps:,} timesteps/seed) ---")
        seed_metrics = []
        best_seed_model = None
        best_seed_rew = -1e9

        for sd in train_seeds:
            env = OdishaCropManagementEnv(seed=sd)
            model = AlgoCls("MlpPolicy", env, seed=sd, verbose=0, device="cpu", **kwargs)
            model.learn(total_timesteps=timesteps)
            ev = evaluate_policy_fn(lambda obs, _e, m=model: m.predict(obs, deterministic=True)[0])
            seed_metrics.append(ev)
            print(f"   Seed {sd} -> Mean Reward: {ev['mean_reward']:.4f} | Yield Idx: {ev['mean_yield_index']:.4f} | Water: {ev['mean_irrigation_mm']:.1f} mm")
            if ev["mean_reward"] > best_seed_rew:
                best_seed_rew = ev["mean_reward"]
                best_seed_model = model

        save_path = ARTIFACTS_DIR / f"rl_{algo_name.lower()}_odisha_v1.zip"
        best_seed_model.save(str(save_path))

        agg = {
            "mean_reward": round(float(np.mean([m["mean_reward"] for m in seed_metrics])), 4),
            "std_reward_across_seeds": round(float(np.std([m["mean_reward"] for m in seed_metrics])), 4),
            "mean_yield_index": round(float(np.mean([m["mean_yield_index"] for m in seed_metrics])), 4),
            "mean_irrigation_mm": round(float(np.mean([m["mean_irrigation_mm"] for m in seed_metrics])), 2),
            "mean_npk_units": round(float(np.mean([m["mean_npk_units"] for m in seed_metrics])), 3),
            "mean_leaching_events": round(float(np.mean([m["mean_leaching_events"] for m in seed_metrics])), 3),
            "mean_water_efficiency": round(float(np.mean([m["mean_water_efficiency"] for m in seed_metrics])), 4),
            "artifact": str(save_path.relative_to(PROJECT_DIR)),
        }
        comparisons[algo_name] = agg

        if agg["mean_reward"] > best_reward:
            best_reward = agg["mean_reward"]
            best_algo_name = algo_name
            best_model = best_seed_model

    # Save champion policy to canonical path
    champion_path = ARTIFACTS_DIR / "rl_champion_policy_v1.zip"
    best_model.save(str(champion_path))
    size_mb = round(champion_path.stat().st_size / (1024 * 1024), 3)

    # Measure inference latency
    dummy_obs = np.zeros((9,), dtype=np.float32)
    t_inf0 = time.perf_counter()
    for _ in range(200):
        best_model.predict(dummy_obs, deterministic=True)
    inf_ms = ((time.perf_counter() - t_inf0) * 1000.0) / 200.0

    report = {
        "model_key": "rl_agro_policy_v1",
        "validation_mode": "SIMULATION-BASED RL MODEL",
        "selected_algorithm": best_algo_name,
        "model_version": "1.0.0",
        "timesteps_per_seed": timesteps,
        "training_seeds": train_seeds,
        "state_space_dim": 9,
        "action_space_dim": len(ACTION_CATALOG),
        "actions": ACTION_CATALOG,
        "reward_weights": {
            "crop_health_factor": 2.5,
            "irrigation_mm_cost": -0.0045,
            "npk_unit_cost": -0.32,
            "leaching_penalty": -0.85,
            "moisture_or_waterlogging_stress": -0.55,
            "terminal_yield_bonus": 4.0,
        },
        "policy_comparison": comparisons,
        "champion_artifact": str(champion_path.relative_to(PROJECT_DIR)),
        "artifact_size_mb": size_mb,
        "inference_ms": round(inf_ms, 4),
        "training_seconds": round(time.time() - t0, 2),
    }
    (ARTIFACTS_DIR / "rl_evaluation_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Sync to MySQL model_registry & model_evaluations
    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "krushi_samruddhi_odisha"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
    with conn.cursor() as cur:
        champ_metrics = comparisons[best_algo_name]
        cur.execute(
            """
            UPDATE model_registry
            SET algorithm = %s,
                trained_samples = %s,
                features_json = %s,
                hyperparameters_json = %s,
                metrics_json = %s,
                artifact_path = %s,
                model_size_mb = %s,
                status = 'DEPLOYED',
                trained_at = NOW()
            WHERE model_key = 'rl_agro_policy_v1'
            """,
            (
                f"{best_algo_name} (Stable-Baselines3, Simulation-Based)",
                timesteps * len(train_seeds),
                json.dumps(["crop_id", "growth_stage", "soil_moisture", "forecast_rain", "temperature", "soil_retention", "irrigation_avail", "nutrient_index", "water_budget"]),
                json.dumps(algos[best_algo_name][1]),
                json.dumps(comparisons),
                str(champion_path.relative_to(PROJECT_DIR)),
                size_mb,
            ),
        )
        cur.execute("SELECT model_id FROM model_registry WHERE model_key = 'rl_agro_policy_v1'")
        m_id = cur.fetchone()["model_id"]
        cur.execute("DELETE FROM model_evaluations WHERE model_id = %s", (m_id,))
        for p_name, p_res in comparisons.items():
            cur.execute(
                """
                INSERT INTO model_evaluations (model_id, split_name, mean_reward, std_reward, inference_ms, details_json)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (m_id, p_name, p_res["mean_reward"], p_res["std_reward_across_seeds"], round(inf_ms, 4), json.dumps(p_res)),
            )
        conn.commit()
    conn.close()

    print("\nRL POLICY COMPARISON SUMMARY:")
    for k, v in comparisons.items():
        print(f"   {k:<25} | Reward: {v['mean_reward']:>7.4f} (±{v['std_reward_across_seeds']:.4f}) | YieldIdx: {v['mean_yield_index']:.4f} | Water: {v['mean_irrigation_mm']:>6.1f}mm | Leach: {v['mean_leaching_events']:.2f}")
    print(f"Champion RL Policy selected: {best_algo_name} -> {champion_path}")
    print("=" * 74)


if __name__ == "__main__":
    main()
