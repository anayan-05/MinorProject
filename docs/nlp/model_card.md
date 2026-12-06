# PathPilot Review ABSA — Model Card

Version: `pathpilot-distilroberta-base-absa-v2.0.0`  
Owner: Anayan (`feature/nlp-model`)

## 1. Intended Use
- **Task:** Aspect-conditioned 3-class sentiment polarity classification (`negative`, `neutral`, `positive`) on anonymised review/perception snippets.
- **Role in PathPilot:** Supplies structured perception evidence (`aspect`, `sentiment`, `confidence`, `evidence_text`, `source_date`, `model_version`, `limitations`) to Amisa's geospatial layer and Deep's evidence UI.
- **Out-of-Scope / Non-Goals:** Must **never** compute a route safety score, claim guaranteed safety, or treat subjective reviews as verified crime/incident ground truth.

## 2. Architecture & Two-Stage Training Summary
- **Backbone:** `distilroberta-base` (`RobertaForSequenceClassification`, RoBERTa BPE tokeniser, `max_length=96`)
- **Input Format:** Sequence pair `("Aspect: <aspect>", "<anonymised review text>")`
- **Stage 1 (ABSA Mechanics):** 10 epochs on SemEval-2014 Task 4 Restaurants (`87.46%` acc, `0.7985` macro-F1).
- **Stage 2 (Urban Safety/Transit + Multi-Domain Calibration):** 10 epochs warm-started from Stage 1 on **SentiHood Urban Neighbourhoods (`CC BY 4.0`) + SemEval-2014 + SemEval-2016** (`3,979` train, `1,040` val, strict zero-leakage assertions).
- **Held-Out Evaluation (Best Epoch 5):**
  - **SentiHood Urban Test (`n=1,160`):** `89.83%` accuracy, `0.8973` weighted-F1, `0.8530` 2-class macro-F1 (`0.5686` 3-slot macro-F1 with `0` neutral gold labels); explicit `safety` subset (`n=131`): `84.73%` accuracy, `0.8469` macro-F1; `transport_access` (`n=221`): `85.97%` accuracy.
  - **SemEval-2014 Gold Test (`n=973`):** `85.30%` accuracy, `0.7702` macro-F1 (retains 3-class `neutral` calibration).
  - **CPU Smoke Latency:** `69.25 ms` per `(text, aspect)` pair.

## 3. Critical Limitations & Domain Gap
1. **London Q&A vs Kolkata Streets:** SentiHood contains London neighbourhood Q&A comments, not Kolkata-specific English/Bengali-English street reviews. Before relying on predictions for Kolkata corridors, fine-tune on double-annotated Kolkata pilot snippets (`review_annotation_template` schema).
2. **Unseen Fine-Grained PathPilot Aspects:** `lighting`, `police_presence`, `road_condition`, and `isolation` are not explicitly labeled in SentiHood or SemEval and rely on zero-shot transfer until local pilot data is collected.
3. **Multi-Location Contrast & Mixed Clauses:** Sentences praising one area while warning against another in the same clause can cause polarity bleed.
4. **Privacy & Ethics:** Inputs are anonymised via `ml/nlp/preprocess.py`. Never ingest raw un-anonymised PII or scrape prohibited platforms.
