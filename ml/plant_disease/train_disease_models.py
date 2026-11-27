import argparse
import csv
import json
import os
import random
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
import pymysql
from dotenv import load_dotenv
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
import timm
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

THIS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = THIS_DIR.parents[1]
WORKSPACE_DIR = PROJECT_DIR.parent
DATASETS_DIR = WORKSPACE_DIR / "DATASETS"
BACKEND_DIR = PROJECT_DIR / "backend"
ARTIFACTS_DIR = THIS_DIR / "artifacts"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

# Store local SSD tensor cache in AppData temp so OneDrive does not re-upload cached arrays
LOCAL_CACHE_DIR = Path(os.getenv("LOCALAPPDATA", str(ARTIFACTS_DIR))) / "krushi_samruddhi_dl_cache"
LOCAL_CACHE_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(BACKEND_DIR / ".env")

SPLIT_MANIFEST = DATASETS_DIR / "08_METADATA" / "plant_health_split_manifest_v1.csv"


class InMemoryPlantDataset(Dataset):
    def __init__(self, images_uint8: np.ndarray, labels: np.ndarray, transform=None):
        self.images = images_uint8
        self.labels = labels
        self.transform = transform

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        img = Image.fromarray(self.images[idx])
        if self.transform is not None:
            img = self.transform(img)
        return img, int(self.labels[idx])


def load_and_resize_single(args):
    full_path, label_idx = args
    try:
        with Image.open(full_path) as im:
            rgb = im.convert("RGB").resize((224, 224), resample=Image.BILINEAR)
            return np.asarray(rgb, dtype=np.uint8), label_idx
    except Exception:
        return None


def build_or_load_stratified_splits(max_train: int, max_val: int, max_test: int, seed: int = 42):
    cache_file = LOCAL_CACHE_DIR / f"plant_health_50cls_tr{max_train}_va{max_val}_te{max_test}_s{seed}.npz"
    meta_file = ARTIFACTS_DIR / "class_index_mapping_v1.json"

    if cache_file.exists() and meta_file.exists():
        print(f"[1/5] Loading locally cached resized splits from {cache_file}...")
        npz = np.load(cache_file)
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        return (
            npz["X_train"], npz["y_train"],
            npz["X_val"], npz["y_val"],
            npz["X_test"], npz["y_test"],
            meta,
        )

    print(f"[1/5] Parsing leakage-safe split manifest: {SPLIT_MANIFEST}")
    rng = random.Random(seed)
    grouped = {"TRAIN": defaultdict(list), "VALIDATION": defaultdict(list), "TEST": defaultdict(list)}

    with SPLIT_MANIFEST.open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            src = row["source_path"]
            dst = row["destination_path"]
            split = row["split"].strip().upper()
            if split not in grouped:
                continue
            s_parts = Path(src[src.find("04_PROCESSED"):]).parts
            crop = s_parts[2].replace("_", " ")
            disease = s_parts[3].replace("_", " ")
            canonical_label = f"{crop} | {disease}"

            rel_dst = dst.split("DATASETS\\", 1)[-1]
            full_dst = DATASETS_DIR / Path(rel_dst)
            grouped[split][canonical_label].append(full_dst)

    classes = sorted(grouped["TRAIN"].keys())
    class_to_idx = {c: i for i, c in enumerate(classes)}
    idx_to_class = {str(i): c for i, c in enumerate(classes)}

    caps = {"TRAIN": max_train, "VALIDATION": max_val, "TEST": max_test}
    tasks_by_split = {"TRAIN": [], "VALIDATION": [], "TEST": []}

    for split_name, cap in caps.items():
        for cls_name in classes:
            items = list(grouped[split_name][cls_name])
            rng.shuffle(items)
            selected = items[:cap] if cap > 0 else items
            c_idx = class_to_idx[cls_name]
            for p in selected:
                tasks_by_split[split_name].append((p, c_idx))

    arrays = {}
    for split_name in ["TRAIN", "VALIDATION", "TEST"]:
        task_list = tasks_by_split[split_name]
        print(f"   Hydrating & resizing {len(task_list):,} {split_name} images across {len(classes)} classes (24 threads)...")
        t0 = time.time()
        imgs = []
        lbls = []
        with ThreadPoolExecutor(max_workers=24) as pool:
            for res in pool.map(load_and_resize_single, task_list):
                if res is not None:
                    imgs.append(res[0])
                    lbls.append(res[1])
        arrays[f"X_{split_name}"] = np.stack(imgs, axis=0)
        arrays[f"y_{split_name}"] = np.array(lbls, dtype=np.int64)
        print(f"   Completed {split_name}: {len(lbls):,} valid images in {time.time() - t0:.1f}s")

    np.savez_compressed(
        cache_file,
        X_train=arrays["X_TRAIN"], y_train=arrays["y_TRAIN"],
        X_val=arrays["X_VALIDATION"], y_val=arrays["y_VALIDATION"],
        X_test=arrays["X_TEST"], y_test=arrays["y_TEST"],
    )

    crops_map = defaultdict(list)
    for idx_i, cls_name in enumerate(classes):
        crop_part, dis_part = [x.strip() for x in cls_name.split("|", 1)]
        crops_map[crop_part].append({"class_index": idx_i, "canonical_label": cls_name, "disease": dis_part})

    meta = {
        "num_classes": len(classes),
        "classes": classes,
        "class_to_idx": class_to_idx,
        "idx_to_class": idx_to_class,
        "crops_to_classes": dict(crops_map),
        "sampling_policy": {
            "source_manifest": "DATASETS/08_METADATA/plant_health_split_manifest_v1.csv",
            "max_train_per_class": max_train,
            "max_val_per_class": max_val,
            "max_test_per_class": max_test,
            "train_total": int(len(arrays["y_TRAIN"])),
            "val_total": int(len(arrays["y_VALIDATION"])),
            "test_total": int(len(arrays["y_TEST"])),
            "seed": seed,
        },
    }
    meta_file.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return (
        arrays["X_TRAIN"], arrays["y_TRAIN"],
        arrays["X_VALIDATION"], arrays["y_VALIDATION"],
        arrays["X_TEST"], arrays["y_TEST"],
        meta,
    )


def train_and_evaluate_architecture(
    arch_key: str,
    timm_name: str,
    display_name: str,
    X_train, y_train, X_val, y_val, X_test, y_test,
    classes: list[str],
    epochs_head: int = 3,
    epochs_ft: int = 4,
    batch_size: int = 64,
):
    print(f"\n{'=' * 74}")
    print(f"TRAINING {display_name} ({timm_name}) ON {len(X_train):,} IMAGES ({len(classes)} CLASSES)")
    print(f"{'=' * 74}")
    t0 = time.time()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.set_num_threads(max(4, os.cpu_count() or 8))

    train_tf = transforms.Compose([
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.12),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])
    eval_tf = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    train_loader = DataLoader(InMemoryPlantDataset(X_train, y_train, train_tf), batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(InMemoryPlantDataset(X_val, y_val, eval_tf), batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(InMemoryPlantDataset(X_test, y_test, eval_tf), batch_size=batch_size, shuffle=False)

    model = timm.create_model(timm_name, pretrained=True, num_classes=len(classes), drop_rate=0.2)
    model.to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    # Phase 1: Freeze backbone, train classification head + conv_head
    for name, param in model.named_parameters():
        if any(k in name for k in ["classifier", "fc", "conv_head", "bn2"]):
            param.requires_grad = True
        else:
            param.requires_grad = False

    opt_head = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=2.5e-3, weight_decay=1e-4)

    best_val_acc = 0.0
    best_state = None
    history = []

    def run_eval(loader):
        model.eval()
        all_p, all_t = [], []
        tot_loss = 0.0
        n_items = 0
        with torch.no_grad():
            for bx, by in loader:
                bx, by = bx.to(device), by.to(device)
                logits = model(bx)
                loss = criterion(logits, by)
                tot_loss += float(loss.item()) * len(by)
                n_items += len(by)
                preds = logits.argmax(dim=1).cpu().numpy()
                all_p.extend(preds.tolist())
                all_t.extend(by.cpu().numpy().tolist())
        acc = float(accuracy_score(all_t, all_p))
        return tot_loss / max(n_items, 1), acc, np.array(all_t), np.array(all_p)

    for ep in range(1, epochs_head + 1):
        model.train()
        tr_loss = 0.0
        tr_n = 0
        for bx, by in train_loader:
            bx, by = bx.to(device), by.to(device)
            opt_head.zero_grad(set_to_none=True)
            out = model(bx)
            loss = criterion(out, by)
            loss.backward()
            opt_head.step()
            tr_loss += float(loss.item()) * len(by)
            tr_n += len(by)
        val_loss, val_acc, _, _ = run_eval(val_loader)
        history.append({"phase": "head_warmup", "epoch": ep, "train_loss": round(tr_loss / tr_n, 4), "val_loss": round(val_loss, 4), "val_accuracy": round(val_acc, 4)})
        print(f"   [Head Ep {ep}/{epochs_head}] Train Loss: {tr_loss/tr_n:.4f} | Val Loss: {val_loss:.4f} | Val Acc: {val_acc*100:.2f}%")
        if val_acc >= best_val_acc:
            best_val_acc = val_acc
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    # Phase 2: Unfreeze top convolutional blocks (`blocks.5`, `blocks.6` in EfficientNet / MobileNetV3) for domain adaptation
    for name, param in model.named_parameters():
        if any(k in name for k in ["blocks.4", "blocks.5", "blocks.6", "conv_head", "bn2", "classifier"]):
            param.requires_grad = True

    opt_ft = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=4e-4, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt_ft, T_max=epochs_ft)

    for ep in range(1, epochs_ft + 1):
        model.train()
        tr_loss = 0.0
        tr_n = 0
        for bx, by in train_loader:
            bx, by = bx.to(device), by.to(device)
            opt_ft.zero_grad(set_to_none=True)
            out = model(bx)
            loss = criterion(out, by)
            loss.backward()
            opt_ft.step()
            tr_loss += float(loss.item()) * len(by)
            tr_n += len(by)
        sched.step()
        val_loss, val_acc, _, _ = run_eval(val_loader)
        history.append({"phase": "fine_tune", "epoch": epochs_head + ep, "train_loss": round(tr_loss / tr_n, 4), "val_loss": round(val_loss, 4), "val_accuracy": round(val_acc, 4)})
        print(f"   [FineTune Ep {ep}/{epochs_ft}] Train Loss: {tr_loss/tr_n:.4f} | Val Loss: {val_loss:.4f} | Val Acc: {val_acc*100:.2f}%")
        if val_acc >= best_val_acc:
            best_val_acc = val_acc
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.eval()

    # Evaluate on Held-Out TEST Split (never seen during training or model selection!)
    _, val_acc_final, y_val_true, y_val_pred = run_eval(val_loader)
    _, test_acc, y_test_true, y_test_pred = run_eval(test_loader)

    prec_m, rec_m, f1_m, _ = precision_recall_fscore_support(y_test_true, y_test_pred, average="macro", zero_division=0)
    prec_w, rec_w, f1_w, _ = precision_recall_fscore_support(y_test_true, y_test_pred, average="weighted", zero_division=0)

    per_p, per_r, per_f1, per_sup = precision_recall_fscore_support(
        y_test_true, y_test_pred, labels=list(range(len(classes))), zero_division=0
    )
    per_class_metrics = []
    for idx_c, c_label in enumerate(classes):
        per_class_metrics.append({
            "class_index": idx_c,
            "canonical_label": c_label,
            "precision": round(float(per_p[idx_c]), 4),
            "recall": round(float(per_r[idx_c]), 4),
            "f1": round(float(per_f1[idx_c]), 4),
            "support": int(per_sup[idx_c]),
        })

    cm = confusion_matrix(y_test_true, y_test_pred, labels=list(range(len(classes)))).tolist()

    # Benchmark single-image inference latency
    sample_x = torch.randn(1, 3, 224, 224, device=device)
    with torch.no_grad():
        _ = model(sample_x)
        t_inf = time.perf_counter()
        for _ in range(30):
            _ = model(sample_x)
        inf_ms = ((time.perf_counter() - t_inf) * 1000.0) / 30.0

    ckpt_path = ARTIFACTS_DIR / f"{arch_key}_50cls_v1.pt"
    torch.save({
        "model_key": arch_key,
        "timm_name": timm_name,
        "model_version": "1.0.0",
        "num_classes": len(classes),
        "classes": classes,
        "state_dict": best_state,
    }, ckpt_path)
    size_mb = round(ckpt_path.stat().st_size / (1024 * 1024), 3)

    metrics_summary = {
        "model_key": arch_key,
        "display_name": display_name,
        "timm_name": timm_name,
        "model_version": "1.0.0",
        "validation_accuracy": round(float(val_acc_final), 5),
        "test_accuracy": round(float(test_acc), 5),
        "test_precision_macro": round(float(prec_m), 5),
        "test_recall_macro": round(float(rec_m), 5),
        "test_f1_macro": round(float(f1_m), 5),
        "test_f1_weighted": round(float(f1_w), 5),
        "inference_ms": round(float(inf_ms), 3),
        "model_size_mb": size_mb,
        "artifact_path": str(ckpt_path.relative_to(PROJECT_DIR)),
        "training_seconds": round(time.time() - t0, 2),
        "history": history,
        "per_class_metrics": per_class_metrics,
        "confusion_matrix": cm,
    }
    print(
        f"   FINAL HELD-OUT TEST [{display_name}] -> Acc: {test_acc*100:.2f}% | "
        f"Macro F1: {f1_m*100:.2f}% | Latency: {inf_ms:.2f} ms | Size: {size_mb:.2f} MB"
    )
    return metrics_summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-train-per-class", type=int, default=40)
    parser.add_argument("--max-val-per-class", type=int, default=10)
    parser.add_argument("--max-test-per-class", type=int, default=10)
    parser.add_argument("--epochs-head", type=int, default=3)
    parser.add_argument("--epochs-ft", type=int, default=4)
    args = parser.parse_args()

    X_tr, y_tr, X_va, y_va, X_te, y_te, meta = build_or_load_stratified_splits(
        args.max_train_per_class, args.max_val_per_class, args.max_test_per_class
    )
    classes = meta["classes"]

    eff_res = train_and_evaluate_architecture(
        arch_key="efficientnet_disease_v1",
        timm_name="efficientnet_b0",
        display_name="EfficientNet-B0",
        X_train=X_tr, y_train=y_tr, X_val=X_va, y_val=y_va, X_test=X_te, y_test=y_te,
        classes=classes,
        epochs_head=args.epochs_head,
        epochs_ft=args.epochs_ft,
    )

    mob_res = train_and_evaluate_architecture(
        arch_key="mobilenetv3_disease_v1",
        timm_name="mobilenetv3_large_100",
        display_name="MobileNetV3-Large",
        X_train=X_tr, y_train=y_tr, X_val=X_va, y_val=y_va, X_test=X_te, y_test=y_te,
        classes=classes,
        epochs_head=args.epochs_head,
        epochs_ft=args.epochs_ft,
    )

    comparison_report = {
        "dataset_summary": meta["sampling_policy"],
        "num_classes": len(classes),
        "models": {
            "efficientnet_disease_v1": {k: v for k, v in eff_res.items() if k != "confusion_matrix"},
            "mobilenetv3_disease_v1": {k: v for k, v in mob_res.items() if k != "confusion_matrix"},
        },
        "recommended_primary_model": (
            "efficientnet_disease_v1" if eff_res["test_f1_macro"] >= mob_res["test_f1_macro"] else "mobilenetv3_disease_v1"
        ),
        "recommended_edge_model": (
            "mobilenetv3_disease_v1" if mob_res["inference_ms"] <= eff_res["inference_ms"] else "efficientnet_disease_v1"
        ),
    }
    (ARTIFACTS_DIR / "disease_models_evaluation_report.json").write_text(
        json.dumps(comparison_report, indent=2), encoding="utf-8"
    )
    (ARTIFACTS_DIR / "disease_confusion_matrices.json").write_text(
        json.dumps({
            "classes": classes,
            "efficientnet_b0": eff_res["confusion_matrix"],
            "mobilenetv3_large": mob_res["confusion_matrix"],
        }),
        encoding="utf-8",
    )

    # Sync both models to MySQL model_registry & model_evaluations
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
        for res in [eff_res, mob_res]:
            mkey = res["model_key"]
            compact_metrics = {
                "validation_accuracy": res["validation_accuracy"],
                "test_accuracy": res["test_accuracy"],
                "test_precision_macro": res["test_precision_macro"],
                "test_recall_macro": res["test_recall_macro"],
                "test_f1_macro": res["test_f1_macro"],
                "test_f1_weighted": res["test_f1_weighted"],
                "inference_ms": res["inference_ms"],
            }
            cur.execute(
                """
                UPDATE model_registry
                SET trained_samples = %s,
                    features_json = %s,
                    hyperparameters_json = %s,
                    metrics_json = %s,
                    artifact_path = %s,
                    model_size_mb = %s,
                    status = 'DEPLOYED',
                    trained_at = NOW()
                WHERE model_key = %s
                """,
                (
                    int(len(X_tr)),
                    json.dumps({"input_shape": [224, 224, 3], "num_classes": len(classes)}),
                    json.dumps({"epochs_head": args.epochs_head, "epochs_ft": args.epochs_ft, "img_size": 224}),
                    json.dumps(compact_metrics),
                    res["artifact_path"],
                    res["model_size_mb"],
                    mkey,
                ),
            )
            cur.execute("SELECT model_id FROM model_registry WHERE model_key = %s", (mkey,))
            m_id = cur.fetchone()["model_id"]
            cur.execute("DELETE FROM model_evaluations WHERE model_id = %s", (m_id,))
            cur.execute(
                """
                INSERT INTO model_evaluations (
                    model_id, split_name, accuracy, precision_macro, recall_macro, f1_macro, inference_ms, details_json
                )
                VALUES (%s, 'HELD_OUT_TEST', %s, %s, %s, %s, %s, %s)
                """,
                (
                    m_id,
                    res["test_accuracy"],
                    res["test_precision_macro"],
                    res["test_recall_macro"],
                    res["test_f1_macro"],
                    res["inference_ms"],
                    json.dumps(compact_metrics),
                ),
            )
        conn.commit()
    conn.close()
    print("\nPLANT DISEASE MODEL TRAINING & EVALUATION COMPLETED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
