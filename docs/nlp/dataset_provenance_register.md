# PathPilot Review NLP — Dataset Provenance & Licence Register

Owner: Anayan (`feature/nlp-model`)  
Last updated: 2026-12-06

## 1. Registered Datasets
All raw datasets are stored outside Git under `data/raw/nlp/` (ignored via `.gitignore`). Exact checksums, URLs, and versions are recorded in [`docs/nlp/dataset_manifest.csv`](dataset_manifest.csv).

| Dataset ID | Source & Citation | Terms / Licence Caveat | Domain & Intended Use |
|---|---|---|---|
| `sentihood_train` / `dev` / `test` | **SentiHood** (Saeidi et al., COLING 2016; `CC BY 4.0`) | `CC BY 4.0` with attribution | Real human-written urban neighbourhood Q&A comments (`safety`, `transit-location`, `shopping`, `dining`, `nightlife`, `general`, `live`), mapped to PathPilot urban aspects (`transport_access`, `commercial_activity`, `general_environment`). London neighbourhood text — **NOT** Kolkata street ground truth. |
| `semeval2014_rest_train` / `test_gold` | **SemEval-2014 Task 4** Restaurants (`alexcadillon/SemEval2014Task4`, Pontiki et al. 2014) | Research shared-task terms; assess commercial restrictions | Stage 1 ABSA benchmark & 3-class (`negative`/`neutral`/`positive`) calibration. |
| `semeval2016_rest_train_sb1` / `test_sb1_gold` | **SemEval-2016 Task 5** Restaurants SB1 (`alexcadillon/SemEval2016Task5`, Pontiki et al. 2016) | Research shared-task terms | Additional 3-class (`neutral`-preserving) ABSA diversity, deduplicated against SemEval-2014. |
| `semeval2014_laptop_*` | SemEval-2014 Task 4 Laptops | Research shared-task terms | Reference only (`aspectTerms`, no `aspectCategories`). |

## 2. Local Kolkata Pilot Data (Pending Consented Collection)
- **Local Kolkata Travel-Safety Pilot Snippets (100–200 snippets):** Must come only from permitted public sources or consented survey/field-walk contributions (never from unauthorized Google Maps scraping), anonymised and double-annotated per [`docs/nlp/annotation_guide.md`](annotation_guide.md). Zero synthetic/fabricated Kolkata snippets are used or claimed in this repository.
