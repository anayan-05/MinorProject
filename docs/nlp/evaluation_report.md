# PathPilot Review NLP — Evaluation Report (Stage 2 Final Model)

Owner: Anayan (`feature/nlp-model`)  
Generated from: `artifacts/models/pathpilot-roberta-absa/training_metrics.json` (`2026-12-06T12:47:20Z`)

## 1. Run Configuration & Multi-Domain Dataset Hygiene
- **Base / Init:** `distilroberta-base` (`RobertaForSequenceClassification`, 3-class polarity), warm-started from Stage 1 SemEval-2014 checkpoint (`artifacts/models/stage1_checkpoint`)
- **Model Version:** `pathpilot-distilroberta-base-absa-v2.0.0`
- **Device:** CPU (`freeze_bottom_layers=5`, `7,680,771` trainable / `82,120,707` total parameters)
- **Hyperparameters:** `epochs=10`, `batch_size=32`, `lr=3e-5` (linear warmup + decay), `max_length=96`, `seed=42`
- **Class Weights (inverse sqrt frequency):** `[1.0353, 1.3635, 0.6012]` for `[negative, neutral, positive]`
- **Datasets Combined (Genuine Open/Research Corpora, Zero Synthetic Fabrication):**
  - **SentiHood (Saeidi et al., COLING 2016, `CC BY 4.0`):** Urban neighbourhood perceptions (`transit-location -> transport_access`, `shopping/dining/nightlife -> commercial_activity`, `safety/general/live -> general_environment`).
  - **SemEval-2014 Task 4 & SemEval-2016 Task 5 Restaurants:** Combined for 3-class (`neutral`) calibration and aspect-polarity diversity (`1,464` cross-edition duplicates removed).
  - **Cross-split Leakage Removal:** `29` train vs SentiHood test, `0` train vs SemEval-14 test, `2` train vs SemEval-16 test, `30` train vs val, `9` val vs tests. `assert_no_split_leakage` passed across all 5 splits:
    - `train = 3,979` (`positive=2,598`, `negative=876`, `neutral=505`)
    - `val = 1,040` (`positive=723`, `negative=261`, `neutral=56`)
    - `sentihood_urban_test = 1,160` | `semeval2014_gold_test = 973` | `semeval2016_gold_test = 699`

## 2. Per-Epoch Training & Validation Metrics (Epochs 1–10)
| Epoch | Train Loss | Train Acc | Train Macro-F1 | Val Loss | Val Acc | Val Macro-F1 | Val Weighted-F1 | Val Neg P/R/F1 | Val Neu P/R/F1 | Val Pos P/R/F1 | LR | Time (s) | Best |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.5632 | 0.7942 | 0.7354 | 0.4137 | 0.8394 | 0.7550 | 0.8457 | 0.7193 / 0.7854 / 0.7509 | 0.5000 / 0.8036 / 0.6164 | 0.9368 / 0.8617 / 0.8977 | 3.00e-05 | 290.66 | Yes |
| 2 | 0.4653 | 0.8263 | 0.7789 | 0.3940 | 0.8481 | 0.7660 | 0.8537 | 0.7333 / 0.8008 / 0.7656 | 0.5172 / 0.8036 / 0.6294 | 0.9401 / 0.8686 / 0.9029 | 2.67e-05 | 322.32 | Yes |
| 3 | 0.4287 | 0.8311 | 0.7868 | 0.4029 | 0.8510 | 0.7610 | 0.8576 | 0.7944 / 0.7548 / 0.7741 | 0.4579 / 0.8750 / 0.6012 | 0.9328 / 0.8838 / 0.9077 | 2.33e-05 | 347.90 | No |
| 4 | 0.4100 | 0.8444 | 0.8033 | 0.4080 | 0.8337 | 0.7365 | 0.8441 | 0.7628 / 0.7395 / 0.7510 | 0.4065 / 0.8929 / 0.5587 | 0.9398 / 0.8631 / 0.8998 | 2.00e-05 | 414.58 | No |
| **5** | **0.3983** | **0.8407** | **0.7991** | **0.3831** | **0.8721** | **0.7880** | **0.8741** | **0.8228 / 0.7471 / 0.7831** | **0.5476 / 0.8214 / 0.6571** | **0.9263 / 0.9212 / 0.9237** | **1.67e-05** | **320.17** | **Best** |
| 6 | 0.3826 | 0.8545 | 0.8166 | 0.3925 | 0.8442 | 0.7559 | 0.8518 | 0.7605 / 0.7663 / 0.7634 | 0.4579 / 0.8750 / 0.6012 | 0.9388 / 0.8700 / 0.9031 | 1.33e-05 | 291.08 | No |
| 7 | 0.3713 | 0.8623 | 0.8294 | 0.3942 | 0.8346 | 0.7541 | 0.8435 | 0.7158 / 0.8008 / 0.7559 | 0.4673 / 0.8929 / 0.6135 | 0.9501 / 0.8423 / 0.8930 | 1.00e-05 | 277.38 | No |
| 8 | 0.3612 | 0.8603 | 0.8275 | 0.3857 | 0.8529 | 0.7657 | 0.8600 | 0.7786 / 0.7816 / 0.7801 | 0.4667 / 0.8750 / 0.6087 | 0.9421 / 0.8769 / 0.9083 | 6.67e-06 | 287.24 | No |
| 9 | 0.3561 | 0.8585 | 0.8195 | 0.3733 | 0.8538 | 0.7726 | 0.8600 | 0.7509 / 0.7969 / 0.7732 | 0.5053 / 0.8571 / 0.6358 | 0.9461 / 0.8741 / 0.9087 | 3.33e-06 | 357.34 | No |
| 10 | 0.3550 | 0.8638 | 0.8303 | 0.3733 | 0.8587 | 0.7792 | 0.8640 | 0.7678 / 0.7854 / 0.7765 | 0.5158 / 0.8750 / 0.6490 | 0.9425 / 0.8838 / 0.9122 | 0.00e+00 | 232.81 | No |

## 3. Untouched Held-Out Evaluations (Best Checkpoint: Epoch 5)

### A. SentiHood Urban Neighbourhood Test (`n=1,160`)
- **Test Loss:** `0.3123`
- **Test Accuracy:** `0.8983` (`89.83%`) | **Weighted-F1:** `0.8973`
- **Macro-F1:** `0.5686` over 3 slots (`neutral` has `0` gold & `0` predicted samples in SentiHood; **present-class 2-class Macro-F1 = `0.8530`**).
- **Per-Class:**
  - `negative` (`n=265`): Precision `0.7928`, Recall `0.7509`, F1 `0.7713`
  - `positive` (`n=895`): Precision `0.9274`, Recall `0.9419`, F1 `0.9346`
  - `neutral` (`n=0`): `0` predicted (`0` false neutral errors)
- **Confusion Matrix (`[negative, neutral, positive]`):** `[[199, 0, 66], [0, 0, 0], [52, 0, 843]]`

#### Breakdown by PathPilot Aspect (SentiHood Test)
| PathPilot Aspect | Accuracy | Macro-F1 (bundle) | Support |
|---|---|---|---|
| `general_environment` | 0.8981 | 0.8730 | 785 |
| `transport_access` | 0.8597 | 0.7457 | 221 |
| `commercial_activity` | 0.9545 | 0.4884 | 154 |

#### Breakdown by Original SentiHood Source Aspect
| Original Source Aspect | Accuracy | Macro-F1 | Support |
|---|---|---|---|
| **`safety`** | **0.8473** | **0.8469** | **131** |
| `transit-location` | 0.8597 | 0.7457 | 221 |
| `general` | 0.9062 | 0.8665 | 565 |
| `live` | 0.9213 | 0.8891 | 89 |
| `nightlife` | 0.9538 | 0.4882 | 65 |
| `shopping` | 0.9683 | 0.4919 | 63 |
| `dining` | 0.9231 | 0.4800 | 26 |

### B. Benchmark Retention Checks (3-Class Polarity incl. `neutral`)
- **SemEval-2014 Gold Test (`n=973`):** Loss `0.4384` | Accuracy `0.8530` | Macro-F1 `0.7702` | Weighted-F1 `0.8602` (`neg` F1 `0.7913`, `neu` F1 `0.5984`, `pos` F1 `0.9209`).
- **SemEval-2016 Gold Test (`n=699`):** Loss `0.6470` | Accuracy `0.7797` | Macro-F1 `0.6274` | Weighted-F1 `0.8054` (`neg` F1 `0.7030`, `neu` F1 `0.2914`, `pos` F1 `0.8877`).

## 4. Error Analysis & CPU Smoke Test
- **Primary Urban Error Modes (Top-15 high-confidence SentiHood errors):**
  1. **Multi-location contrast:** e.g., *"Generally, anywhere with an SW postcode is a good place to live (except for the nearby area and this area)"* (`true=negative`, `pred=positive`, `conf=0.9742`).
  2. **Mixed clauses / concessions:** e.g., *"Have a great time in this area ... You have to beware of scams, but it seems good"* (`true=negative`, `pred=positive`, `conf=0.9937`).
  3. **Slang / ironic phrasing:** e.g., *"whenever I visit a rough part of London ... I really enjoy it there"* (`true=negative`, `pred=positive`, `conf=0.9917`).
- **Reload & CPU Smoke Test:**
  - Artifact size (`artifacts/models/pathpilot-roberta-absa/`): `316.71 MB` (gitignored)
  - Single-sample CPU latency: `69.25 ms` (`pred_sentiment=positive`, `confidence=0.9813`)
