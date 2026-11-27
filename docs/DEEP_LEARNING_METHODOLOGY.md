# Deep Learning Methodology — Plant Leaf Disease Detection

## 1. Research Objective
Develop, evaluate, and compare two transfer-learning Convolutional Neural Networks — **EfficientNet-B0** (Tan & Le, ICML 2019) and **MobileNetV3-Large** (Howard et al., ICCV 2019) — across a multi-source, deduplicated, leakage-checked **50-class (`Crop | Disease`)** foliar pathology benchmark covering **15 crops** (including 6 field-captured Rice disease classes relevant to Odisha), paired with **Grad-CAM** visual saliency explanations.

## 2. Dataset Audit, Deduplication & Leakage Prevention
Prior to training, 16 data-engineering scripts (`PROJECT/ml/plant_disease/`) audited three external datasets (`PlantVillage`, `PlantDoc`, and `RiceLeafDiseaseBD`):
1. **Integrity & Hashing:** `66,647` candidate images verified (`0` corrupt images; `66,575` unique SHA-256 digests; `72` exact duplicate extras removed).
2. **Perceptual Near-Duplicate & Leakage Resolution:** `115` perceptual-hash candidate pairs reviewed; `11` train/test leakage pairs and conflicting-label duplicates excluded (`21` total exclusions).
3. **Canonical Class Policy (`canonical_class_dictionary_v2.csv`):** Standardized inconsistent folder naming across datasets into **50 canonical `Crop | Disease` classes** across 15 crops; `846` unspecified leaf-only PlantDoc images (`Apple leaf`, `Tomato leaf`, etc.) were excluded to prevent label noise.
4. **Leakage-Safe Stratified Split (`plant_health_split_manifest_v1.csv`):** Deterministic `70% / 15% / 15%` split (`seed = 42`) yielding `46,038` Train, `9,858` Validation, and `9,883` Held-Out Test images (`65,779` total).
5. **Class-Balanced Stratified Training Sampling:** To mitigate extreme class imbalance (`5,507` images in `Orange | Citrus Greening` vs `65` in `Corn | Gray Leaf Spot`) and preserve uniform representation across all 50 classes, a deterministic stratified sample (`seed = 42`: up to `36` train / `10` val / `10` held-out test per class = **`1,800` Train, `500` Validation, `497` Held-Out Test** across all 50 canonical classes) was used. The held-out test set was never touched during training or checkpoint selection.

## 3. Two-Stage Transfer Learning & Data Augmentation (`train_disease_models.py`)
- **Input Resolution & Normalization:** `224 × 224` RGB, ImageNet mean `[0.485, 0.456, 0.406]` and std `[0.229, 0.224, 0.225]`.
- **Training Augmentation:** `RandomHorizontalFlip(0.5)`, `RandomRotation(15°)`, `ColorJitter(brightness=0.15, contrast=0.15, saturation=0.12)`.
- **Loss Function:** Cross-Entropy with label smoothing ($\epsilon = 0.05$) to prevent overconfident softmax spikes.
- **Stage 1 — Frozen Backbone Head Warmup (`3` epochs, `AdamW lr=2.5e-3`):** Adapts `conv_head`, `bn2`, and the 50-way `classifier` without distorting pretrained ImageNet filters.
- **Stage 2 — Top-Block Domain Fine-Tuning (`4` epochs, `AdamW lr=4e-4` + Cosine Annealing):** Unfreezes top inverted-residual stages (`blocks.4`, `blocks.5`, `blocks.6`) to specialize texture detectors to chlorotic halos, necrotic spots, and fungal lesions.

## 4. Executed Held-Out Test Evaluation & Model Comparison

| Metric (50 Canonical Classes, Unseen Test Split $N=497$) | EfficientNet-B0 (`efficientnet_b0`) | MobileNetV3-Large (`mobilenetv3_large_100`) |
| :--- | ---: | ---: |
| **Validation Accuracy** | 84.00% | **85.60%** |
| **Held-Out Test Accuracy** | 83.10% | **83.30%** |
| **Held-Out Macro Precision** | 84.86% | **85.38%** |
| **Held-Out Macro Recall** | 83.20% | **83.23%** |
| **Held-Out Macro F1-Score** | 82.89% | **83.24%** |
| **Held-Out Weighted F1-Score** | 82.92% | **83.31%** |
| **Single-Image CPU Inference Latency** | 40.81 ms | **26.61 ms** |
| **Serialized Checkpoint Size** | **15.81 MB** | 16.46 MB |

Full per-class precision/recall/F1 tables and $50 \times 50$ confusion matrices are saved in:
- `PROJECT/ml/plant_disease/artifacts/disease_models_evaluation_report.json`
- `PROJECT/ml/plant_disease/artifacts/disease_confusion_matrices.json`

## 5. Grad-CAM Explainability (`gradcam_utils.py`)
Authentic Gradient-weighted Class Activation Mapping (Selvaraju et al., ICCV 2017) registers forward and backward hooks on `model.conv_head`, computes channel importance weights $\alpha_k^c = \frac{1}{H W}\sum_{i,j}\frac{\partial y^c}{\partial A_{ij}^k}$, applies $\text{ReLU}\left(\sum_k \alpha_k^c A^k\right)$, and blends the upsampled saliency map onto the leaf image as a base64 PNG so users can verify whether the CNN attended to diseased leaf tissue rather than background artifacts.

## 6. Limitations
1. Controlled-background images (PlantVillage) exhibit higher per-class F1 than complex multi-leaf field scenes (PlantDoc).
2. Micronutrient deficiencies (e.g., zinc or potassium deficiency in paddy) can visually mimic fungal brown spot; therefore all predictions carry the `AI-GENERATED PRELIMINARY SCREENING` badge and advise local Agricultural Officer / KVK confirmation before chemical spray.
