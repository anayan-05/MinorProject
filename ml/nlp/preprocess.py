"""Preprocessing, privacy anonymisation, multi-dataset parsing, and leakage-safe splitting.

Owner: Anayan (feature/nlp-model)
Supports:
- PathPilot review annotation CSV template
- SemEval-2014 Task 4 Restaurants XML
- SemEval-2016 Task 5 Restaurants SB1 XML
- SentiHood (COLING 2016, CC BY 4.0) Urban Neighbourhood JSON
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

import defusedxml.ElementTree as ET
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold

from ml.nlp.labels import (
    PATHPILOT_ASPECTS,
    POLARITIES,
    SEMEVAL_2014_RESTAURANT_ASPECTS,
    SEMEVAL_2016_TO_SEMEVAL_2014_ASPECT,
    SENTIHOOD_TO_PATHPILOT_ASPECT,
)

REQUIRED_ANNOTATION_COLUMNS: List[str] = [
    "review_id",
    "location_id",
    "text",
    "aspect",
    "sentiment",
    "evidence_span_start",
    "evidence_span_end",
    "source_id",
    "collection_date",
    "anonymised",
    "adjudication_status",
]

VALID_ADJUDICATION_STATUSES: Set[str] = {
    "single",
    "double_agreed",
    "adjudicated",
    "rejected",
    "benchmark_gold",
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_HANDLE_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_]{2,30}\b")
_PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?)?\d{5}[\s.-]?\d{5}\b"
    r"|(?:\+91[\s-]?)?[6-9]\d{9}\b"
)
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_TITLED_NAME_RE = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr|Shri|Smt)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"
)


def anonymise_text(text: str) -> Tuple[str, bool]:
    """Redact common PII patterns from review text."""
    if not isinstance(text, str):
        return "", False
    cleaned = text
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _URL_RE.sub("[REDACTED_URL]", cleaned)
    cleaned = _HANDLE_RE.sub("[REDACTED_HANDLE]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _PAN_RE.sub("[REDACTED_ID]", cleaned)
    cleaned = _AADHAAR_RE.sub("[REDACTED_ID]", cleaned)
    cleaned = _TITLED_NAME_RE.sub("[REDACTED_NAME]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, (cleaned != text.strip())


def normalize_text(text: str) -> str:
    """Normalize text for exact/near-duplicate leakage checks."""
    lowered = text.lower().strip()
    lowered = re.sub(r"[^\w\s]", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered


def char_ngrams(text: str, n: int = 4) -> Set[str]:
    """Return character n-grams of normalized text for Jaccard similarity."""
    norm = normalize_text(text)
    if len(norm) < n:
        return {norm} if norm else set()
    return {norm[i : i + n] for i in range(len(norm) - n + 1)}


def jaccard_similarity(a: Set[str], b: Set[str]) -> float:
    """Compute Jaccard similarity between two n-gram sets."""
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def validate_annotation_df(
    df: pd.DataFrame,
    allowed_aspects: Sequence[str] = PATHPILOT_ASPECTS,
    require_anonymised: bool = True,
) -> List[str]:
    """Validate DataFrame schema and field constraints against the annotation template."""
    errors: List[str] = []
    missing_cols = [c for c in REQUIRED_ANNOTATION_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return errors

    if df.empty:
        errors.append("Dataset is empty.")
        return errors

    if df["review_id"].isna().any() or (df["review_id"].astype(str).str.strip() == "").any():
        errors.append("Found empty review_id values.")

    if df["location_id"].isna().any() or (df["location_id"].astype(str).str.strip() == "").any():
        errors.append("Found empty location_id values.")

    if df["text"].isna().any() or (df["text"].astype(str).str.strip() == "").any():
        errors.append("Found empty text values.")

    bad_aspects = set(df["aspect"].dropna().astype(str)) - set(allowed_aspects)
    if bad_aspects:
        errors.append(f"Invalid aspect values: {sorted(bad_aspects)}")

    bad_sentiments = set(df["sentiment"].dropna().astype(str)) - set(POLARITIES)
    if bad_sentiments:
        errors.append(f"Invalid sentiment values: {sorted(bad_sentiments)}")

    bad_status = set(df["adjudication_status"].dropna().astype(str)) - VALID_ADJUDICATION_STATUSES
    if bad_status:
        errors.append(f"Invalid adjudication_status values: {sorted(bad_status)}")

    if require_anonymised:
        anon_vals = df["anonymised"].astype(str).str.lower().isin({"true", "1", "yes"})
        if not anon_vals.all():
            errors.append(f"{(~anon_vals).sum()} rows are not marked anonymised=true.")

    for idx, row in df.iterrows():
        text = str(row["text"])
        start = int(row["evidence_span_start"])
        end = int(row["evidence_span_end"])
        if start == -1 and end == -1:
            continue
        if start < 0 or end <= start or end > len(text):
            errors.append(
                f"Invalid evidence span [{start}, {end}) at row index {idx} (len={len(text)})."
            )
            if len(errors) >= 10:
                break

    return errors


def deduplicate_records(
    df: pd.DataFrame,
    text_col: str = "text",
    aspect_col: str = "aspect",
) -> Tuple[pd.DataFrame, int]:
    """Drop exact normalized (text, aspect) duplicates, preserving first occurrence."""
    work = df.copy()
    work["_norm_text"] = work[text_col].astype(str).map(normalize_text)
    before = len(work)
    work = work.drop_duplicates(subset=["_norm_text", aspect_col], keep="first").reset_index(
        drop=True
    )
    removed = before - len(work)
    work = work.drop(columns=["_norm_text"])
    return work, removed


def find_cross_split_near_duplicates(
    split_a: Sequence[str],
    split_b: Sequence[str],
    threshold: float = 0.90,
) -> List[Tuple[int, int, float]]:
    """Find near-duplicate pairs across two text lists using char 4-gram Jaccard."""
    grams_a = [char_ngrams(t) for t in split_a]
    grams_b = [char_ngrams(t) for t in split_b]
    matches: List[Tuple[int, int, float]] = []
    for i, ga in enumerate(grams_a):
        if not ga:
            continue
        for j, gb in enumerate(grams_b):
            if not gb:
                continue
            if min(len(ga), len(gb)) / max(len(ga), len(gb)) < threshold:
                continue
            sim = jaccard_similarity(ga, gb)
            if sim >= threshold:
                matches.append((i, j, sim))
    return matches


def remove_cross_split_text_leakage(
    train_df: pd.DataFrame,
    other_df: pd.DataFrame,
    text_col: str = "text",
    threshold: float = 0.90,
) -> Tuple[pd.DataFrame, int]:
    """Remove rows from train_df whose text is an exact/near-duplicate of other_df."""
    if train_df.empty or other_df.empty:
        return train_df.reset_index(drop=True), 0
    other_norms = set(other_df[text_col].astype(str).map(normalize_text))
    train_norms = train_df[text_col].astype(str).map(normalize_text)
    exact_mask = train_norms.isin(other_norms)

    remaining_indices = train_df.index[~exact_mask].tolist()
    remaining_texts = train_df.loc[remaining_indices, text_col].astype(str).tolist()
    other_texts = other_df[text_col].astype(str).unique().tolist()
    near_pairs = find_cross_split_near_duplicates(remaining_texts, other_texts, threshold=threshold)
    near_drop_indices = {remaining_indices[i] for i, _, _ in near_pairs}

    drop_indices = set(train_df.index[exact_mask].tolist()) | near_drop_indices
    cleaned = train_df.drop(index=list(drop_indices)).reset_index(drop=True)
    return cleaned, len(drop_indices)


def grouped_train_val_split(
    df: pd.DataFrame,
    group_col: str = "group_id",
    label_col: str = "sentiment",
    val_size: float = 0.15,
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split DataFrame into train/val keeping all rows of each group together."""
    if df[group_col].nunique() < 2:
        raise ValueError("Need at least 2 distinct groups for grouped split.")

    n_splits = max(2, round(1.0 / val_size))
    try:
        sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        train_idx, val_idx = next(sgkf.split(df, df[label_col], df[group_col]))
    except ValueError:
        gss = GroupShuffleSplit(n_splits=1, test_size=val_size, random_state=seed)
        train_idx, val_idx = next(gss.split(df, df[label_col], df[group_col]))

    train_df = df.iloc[train_idx].reset_index(drop=True)
    val_df = df.iloc[val_idx].reset_index(drop=True)
    return train_df, val_df


def assert_no_split_leakage(
    splits: Dict[str, pd.DataFrame],
    group_col: str = "group_id",
    text_col: str = "text",
    near_dup_threshold: float = 0.90,
) -> None:
    """Assert zero group overlap, zero exact normalized text overlap, and zero near-dups."""
    names = list(splits.keys())
    for idx_a in range(len(names)):
        for idx_b in range(idx_a + 1, len(names)):
            name_a, name_b = names[idx_a], names[idx_b]
            df_a, df_b = splits[name_a], splits[name_b]
            if df_a.empty or df_b.empty:
                continue

            groups_a = set(df_a[group_col].astype(str))
            groups_b = set(df_b[group_col].astype(str))
            group_overlap = groups_a & groups_b
            assert not group_overlap, (
                f"Group leakage between {name_a} and {name_b}: {len(group_overlap)} groups"
            )

            texts_a = set(df_a[text_col].astype(str).map(normalize_text))
            texts_b = set(df_b[text_col].astype(str).map(normalize_text))
            text_overlap = texts_a & texts_b
            assert not text_overlap, (
                f"Exact normalized text leakage between {name_a} and {name_b}: {len(text_overlap)}"
            )

            near_dups = find_cross_split_near_duplicates(
                df_a[text_col].astype(str).unique().tolist(),
                df_b[text_col].astype(str).unique().tolist(),
                threshold=near_dup_threshold,
            )
            assert not near_dups, (
                f"Near-duplicate text leakage between {name_a} and {name_b}: {len(near_dups)} pairs"
            )


@dataclass
class ParseStats:
    total_sentences: int
    total_aspect_entries: int
    kept_entries: int
    excluded_conflict: int
    excluded_other_polarity: int
    pii_redacted_rows: int


def parse_semeval2014_restaurant_xml(
    xml_path: Path,
    source_id: str,
    collection_date: str = "2014-03-01",
    drop_conflict: bool = True,
) -> Tuple[pd.DataFrame, ParseStats]:
    """Parse SemEval-2014 Task 4 Restaurant XML (aspectCategories) into PathPilot schema."""
    tree = ET.parse(str(xml_path))
    root = tree.getroot()
    rows: List[Dict[str, object]] = []

    total_sentences = 0
    total_entries = 0
    excluded_conflict = 0
    excluded_other = 0
    pii_redacted = 0

    for sent in root.findall(".//sentence"):
        total_sentences += 1
        sent_id = str(sent.attrib.get("id", f"s_{total_sentences}"))
        raw_text_el = sent.find("text")
        raw_text = raw_text_el.text if (raw_text_el is not None and raw_text_el.text) else ""
        cleaned_text, was_redacted = anonymise_text(raw_text)
        if was_redacted:
            pii_redacted += 1

        ac_parent = sent.find("aspectCategories")
        if ac_parent is None:
            continue

        for ac_idx, ac in enumerate(ac_parent.findall("aspectCategory")):
            total_entries += 1
            category = str(ac.attrib.get("category", "")).strip()
            polarity = str(ac.attrib.get("polarity", "")).strip().lower()

            if polarity == "conflict" and drop_conflict:
                excluded_conflict += 1
                continue
            if polarity not in POLARITIES:
                excluded_other += 1
                continue
            if category not in SEMEVAL_2014_RESTAURANT_ASPECTS:
                continue

            rows.append(
                {
                    "review_id": f"{source_id}_{sent_id}_{ac_idx}",
                    "location_id": f"semeval_rest_{sent_id}",
                    "group_id": f"{source_id}:{sent_id}",
                    "text": cleaned_text,
                    "aspect": category,
                    "source_aspect": category,
                    "sentiment": polarity,
                    "evidence_span_start": -1,
                    "evidence_span_end": -1,
                    "source_id": source_id,
                    "collection_date": collection_date,
                    "anonymised": True,
                    "adjudication_status": "benchmark_gold",
                }
            )

    df = pd.DataFrame(rows)
    stats = ParseStats(
        total_sentences=total_sentences,
        total_aspect_entries=total_entries,
        kept_entries=len(df),
        excluded_conflict=excluded_conflict,
        excluded_other_polarity=excluded_other,
        pii_redacted_rows=pii_redacted,
    )
    return df, stats


def parse_semeval2016_restaurant_xml(
    xml_path: Path,
    source_id: str,
    collection_date: str = "2016-06-01",
    drop_conflict: bool = True,
) -> Tuple[pd.DataFrame, ParseStats]:
    """Parse SemEval-2016 Task 5 Restaurants SB1 XML (<Opinions><Opinion .../>)."""
    tree = ET.parse(str(xml_path))
    root = tree.getroot()
    rows: List[Dict[str, object]] = []

    total_sentences = 0
    total_entries = 0
    excluded_conflict = 0
    excluded_other = 0
    pii_redacted = 0

    for sent in root.findall(".//sentence"):
        total_sentences += 1
        sent_id = str(sent.attrib.get("id", f"s16_{total_sentences}"))
        raw_text_el = sent.find("text")
        raw_text = raw_text_el.text if (raw_text_el is not None and raw_text_el.text) else ""
        cleaned_text, was_redacted = anonymise_text(raw_text)
        if was_redacted:
            pii_redacted += 1

        opinions_el = sent.find("Opinions")
        if opinions_el is None:
            continue

        for op_idx, op in enumerate(opinions_el.findall("Opinion")):
            total_entries += 1
            raw_cat = str(op.attrib.get("category", "")).strip().upper()
            polarity = str(op.attrib.get("polarity", "")).strip().lower()
            mapped_aspect = SEMEVAL_2016_TO_SEMEVAL_2014_ASPECT.get(raw_cat)

            if polarity == "conflict" and drop_conflict:
                excluded_conflict += 1
                continue
            if polarity not in POLARITIES:
                excluded_other += 1
                continue
            if mapped_aspect is None:
                continue

            rows.append(
                {
                    "review_id": f"{source_id}_{sent_id}_{op_idx}",
                    "location_id": f"semeval16_rest_{sent_id}",
                    "group_id": f"{source_id}:{sent_id}",
                    "text": cleaned_text,
                    "aspect": mapped_aspect,
                    "source_aspect": raw_cat.lower(),
                    "sentiment": polarity,
                    "evidence_span_start": -1,
                    "evidence_span_end": -1,
                    "source_id": source_id,
                    "collection_date": collection_date,
                    "anonymised": True,
                    "adjudication_status": "benchmark_gold",
                }
            )

    df = pd.DataFrame(rows)
    stats = ParseStats(
        total_sentences=total_sentences,
        total_aspect_entries=total_entries,
        kept_entries=len(df),
        excluded_conflict=excluded_conflict,
        excluded_other_polarity=excluded_other,
        pii_redacted_rows=pii_redacted,
    )
    return df, stats


def _resolve_sentihood_locations(text: str, target_entity: str) -> str:
    """Replace LOCATION1/LOCATION2 placeholders relative to target_entity."""
    if target_entity == "LOCATION2":
        resolved = text.replace("LOCATION2", "this area").replace("LOCATION1", "the nearby area")
    else:
        resolved = text.replace("LOCATION1", "this area").replace("LOCATION2", "the nearby area")
    return re.sub(r"\s+", " ", resolved).strip()


def parse_sentihood_json(
    json_path: Path,
    source_id: str,
    collection_date: str = "2016-12-01",
) -> Tuple[pd.DataFrame, ParseStats]:
    """Parse SentiHood urban-neighbourhood JSON into PathPilot schema.

    Only maps aspects aligned with PathPilot travel/urban context
    (transit-location -> transport_access; shopping/dining/nightlife -> commercial_activity;
    safety/general/live -> general_environment). Preserves source_aspect for fine-grained reporting.
    """
    records = json.loads(json_path.read_text(encoding="utf-8"))
    rows: List[Dict[str, object]] = []

    total_sentences = len(records)
    total_entries = 0
    excluded_other = 0
    pii_redacted = 0

    for item in records:
        sent_id = str(item.get("id", "unknown"))
        raw_text = str(item.get("text", ""))
        for op_idx, op in enumerate(item.get("opinions", [])):
            total_entries += 1
            raw_aspect = str(op.get("aspect", "")).strip().lower()
            polarity = str(op.get("sentiment", "")).strip().lower()
            target_entity = str(op.get("target_entity", "LOCATION1")).strip()

            mapped_aspect = SENTIHOOD_TO_PATHPILOT_ASPECT.get(raw_aspect)
            if mapped_aspect is None or polarity not in POLARITIES:
                excluded_other += 1
                continue

            resolved_text = _resolve_sentihood_locations(raw_text, target_entity)
            cleaned_text, was_redacted = anonymise_text(resolved_text)
            if was_redacted:
                pii_redacted += 1

            rows.append(
                {
                    "review_id": f"{source_id}_{sent_id}_{op_idx}",
                    "location_id": f"sentihood_{sent_id}_{target_entity.lower()}",
                    "group_id": f"{source_id}:{sent_id}",
                    "text": cleaned_text,
                    "aspect": mapped_aspect,
                    "source_aspect": raw_aspect,
                    "sentiment": polarity,
                    "evidence_span_start": -1,
                    "evidence_span_end": -1,
                    "source_id": source_id,
                    "collection_date": collection_date,
                    "anonymised": True,
                    "adjudication_status": "benchmark_gold",
                }
            )

    df = pd.DataFrame(rows)
    stats = ParseStats(
        total_sentences=total_sentences,
        total_aspect_entries=total_entries,
        kept_entries=len(df),
        excluded_conflict=0,
        excluded_other_polarity=excluded_other,
        pii_redacted_rows=pii_redacted,
    )
    return df, stats


def download_semeval2014_dataset(output_dir: Path) -> Dict[str, Tuple[Path, str]]:
    """Download official SemEval-2014 Task 4 XML files via HuggingFace Hub if missing."""
    from huggingface_hub import hf_hub_download

    output_dir.mkdir(parents=True, exist_ok=True)
    targets = {
        "restaurants_train": "SemEval'14-ABSA-TrainData_v2 & AnnotationGuidelines/Restaurants_Train_v2.xml",
        "restaurants_test_gold": "ABSA_Gold_TestData/Restaurants_Test_Gold.xml",
        "laptops_train": "SemEval'14-ABSA-TrainData_v2 & AnnotationGuidelines/Laptop_Train_v2.xml",
        "laptops_test_gold": "ABSA_Gold_TestData/Laptops_Test_Gold.xml",
        "restaurants_trial": "restaurants-trial.xml",
    }
    resolved: Dict[str, Tuple[Path, str]] = {}
    for key, rel_path in targets.items():
        local_candidate = output_dir / rel_path
        if not local_candidate.exists():
            downloaded = hf_hub_download(
                repo_id="alexcadillon/SemEval2014Task4",
                filename=rel_path,
                repo_type="dataset",
                local_dir=str(output_dir),
            )
            local_candidate = Path(downloaded)
        sha256 = hashlib.sha256(local_candidate.read_bytes()).hexdigest()
        resolved[key] = (local_candidate, sha256)
    return resolved


def download_semeval2016_dataset(output_dir: Path) -> Dict[str, Tuple[Path, str]]:
    """Download SemEval-2016 Task 5 Restaurants SB1 XML files via HuggingFace Hub if missing."""
    from huggingface_hub import hf_hub_download

    output_dir.mkdir(parents=True, exist_ok=True)
    targets = {
        "restaurants_train_sb1": "ABSA16_Restaurants_Train_SB1_v2.xml",
        "restaurants_test_sb1_gold": "EN_REST_SB1_TEST.xml.gold",
    }
    resolved: Dict[str, Tuple[Path, str]] = {}
    for key, rel_path in targets.items():
        local_candidate = output_dir / rel_path
        if not local_candidate.exists():
            downloaded = hf_hub_download(
                repo_id="alexcadillon/SemEval2016Task5",
                filename=rel_path,
                repo_type="dataset",
                local_dir=str(output_dir),
            )
            local_candidate = Path(downloaded)
        sha256 = hashlib.sha256(local_candidate.read_bytes()).hexdigest()
        resolved[key] = (local_candidate, sha256)
    return resolved


def download_sentihood_dataset(output_dir: Path) -> Dict[str, Tuple[Path, str]]:
    """Download SentiHood JSON splits (COLING 2016, CC BY 4.0) if missing."""
    import requests

    output_dir.mkdir(parents=True, exist_ok=True)
    resolved: Dict[str, Tuple[Path, str]] = {}
    for split in ["train", "dev", "test"]:
        local_candidate = output_dir / f"sentihood-{split}.json"
        if not local_candidate.exists():
            url = (
                "https://raw.githubusercontent.com/HSLCY/ABSA-BERT-pair/"
                f"master/data/sentihood/sentihood-{split}.json"
            )
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            local_candidate.write_bytes(resp.content)
        sha256 = hashlib.sha256(local_candidate.read_bytes()).hexdigest()
        resolved[split] = (local_candidate, sha256)
    return resolved


def prepare_semeval2014_splits(
    raw_dir: Path,
    processed_dir: Path,
    val_size: float = 0.15,
    seed: int = 42,
) -> Dict[str, object]:
    """Prepare leakage-checked train/val/test CSVs from SemEval-2014 Restaurants XML."""
    resolved = download_semeval2014_dataset(raw_dir)
    train_xml, _ = resolved["restaurants_train"]
    test_xml, _ = resolved["restaurants_test_gold"]

    full_train_df, train_stats = parse_semeval2014_restaurant_xml(
        train_xml, source_id="semeval2014_rest_train"
    )
    test_df, test_stats = parse_semeval2014_restaurant_xml(
        test_xml, source_id="semeval2014_rest_test"
    )

    full_train_df, train_dedup = deduplicate_records(full_train_df)
    test_df, test_dedup = deduplicate_records(test_df)

    full_train_df, cross_test_removed = remove_cross_split_text_leakage(
        full_train_df, test_df, threshold=0.90
    )

    train_df, val_df = grouped_train_val_split(
        full_train_df, group_col="group_id", label_col="sentiment", val_size=val_size, seed=seed
    )
    train_df, cross_val_removed = remove_cross_split_text_leakage(
        train_df, val_df, threshold=0.90
    )

    assert_no_split_leakage(
        {"train": train_df, "val": val_df, "test": test_df},
        group_col="group_id",
        text_col="text",
        near_dup_threshold=0.90,
    )

    processed_dir.mkdir(parents=True, exist_ok=True)
    train_path = processed_dir / "semeval2014_rest_train.csv"
    val_path = processed_dir / "semeval2014_rest_val.csv"
    test_path = processed_dir / "semeval2014_rest_test.csv"
    train_df.to_csv(train_path, index=False)
    val_df.to_csv(val_path, index=False)
    test_df.to_csv(test_path, index=False)

    return {
        "train_path": str(train_path),
        "val_path": str(val_path),
        "test_path": str(test_path),
        "train_rows": len(train_df),
        "val_rows": len(val_df),
        "test_rows": len(test_df),
        "train_parse_stats": train_stats.__dict__,
        "test_parse_stats": test_stats.__dict__,
        "train_exact_dedup_removed": train_dedup,
        "test_exact_dedup_removed": test_dedup,
        "cross_test_leakage_removed": cross_test_removed,
        "cross_val_leakage_removed": cross_val_removed,
    }


def prepare_stage2_multidomain_splits(
    raw_nlp_dir: Path,
    processed_dir: Path,
    seed: int = 42,
    semeval_non_neutral_cap: int = 1200,
) -> Dict[str, object]:
    """Prepare leakage-verified Stage 2 splits combining SentiHood Urban + SemEval-2014/2016.

    - Primary urban-safety/transit target domain: SentiHood (train / dev / test)
    - Neutral-calibration & ABSA diversity: SemEval-2016 Task 5 + SemEval-2014 Task 4
      (all 'neutral' rows retained + deterministic sample of 'positive'/'negative' rows)
    - Evaluates separately on SentiHood Urban Test, SemEval-2014 Test, and SemEval-2016 Test.
    """
    sh_files = download_sentihood_dataset(raw_nlp_dir / "sentihood")
    se14_files = download_semeval2014_dataset(raw_nlp_dir / "semeval2014")
    se16_files = download_semeval2016_dataset(raw_nlp_dir / "semeval2016")

    sh_train_df, sh_train_stats = parse_sentihood_json(sh_files["train"][0], "sentihood_train")
    sh_val_df, sh_val_stats = parse_sentihood_json(sh_files["dev"][0], "sentihood_dev")
    sh_test_df, sh_test_stats = parse_sentihood_json(sh_files["test"][0], "sentihood_test")

    se14_train_full, _ = parse_semeval2014_restaurant_xml(
        se14_files["restaurants_train"][0], "semeval2014_rest_train"
    )
    se14_test_df, _ = parse_semeval2014_restaurant_xml(
        se14_files["restaurants_test_gold"][0], "semeval2014_rest_test"
    )
    se16_train_full, _ = parse_semeval2016_restaurant_xml(
        se16_files["restaurants_train_sb1"][0], "semeval2016_rest_train"
    )
    se16_test_df, _ = parse_semeval2016_restaurant_xml(
        se16_files["restaurants_test_sb1_gold"][0], "semeval2016_rest_test"
    )

    # Deduplicate each dataset internally
    sh_train_df, _ = deduplicate_records(sh_train_df)
    sh_val_df, _ = deduplicate_records(sh_val_df)
    sh_test_df, _ = deduplicate_records(sh_test_df)
    se14_test_df, _ = deduplicate_records(se14_test_df)
    se16_test_df, _ = deduplicate_records(se16_test_df)

    # Combine SemEval train sources, remove any overlap with ALL test sets and val set
    se_train_combined = pd.concat([se14_train_full, se16_train_full], ignore_index=True)
    se_train_combined, se_dedup_removed = deduplicate_records(se_train_combined)

    se_train_split, se_val_split = grouped_train_val_split(
        se_train_combined, group_col="group_id", label_col="sentiment", val_size=0.10, seed=seed
    )

    # Retain all SemEval neutral examples + balanced sample of pos/neg so urban domain stays primary
    neutral_rows = se_train_split[se_train_split["sentiment"] == "neutral"]
    non_neutral_rows = se_train_split[se_train_split["sentiment"] != "neutral"]
    if len(non_neutral_rows) > semeval_non_neutral_cap:
        non_neutral_rows = non_neutral_rows.sample(n=semeval_non_neutral_cap, random_state=seed)
    se_train_balanced = pd.concat([neutral_rows, non_neutral_rows], ignore_index=True)

    train_df = pd.concat([sh_train_df, se_train_balanced], ignore_index=True)
    val_df = pd.concat([sh_val_df, se_val_split], ignore_index=True)

    # Clean cross-split text/near-duplicate leakage against every validation and held-out test set
    train_df, leak_sh_test = remove_cross_split_text_leakage(train_df, sh_test_df, threshold=0.90)
    train_df, leak_se14_test = remove_cross_split_text_leakage(train_df, se14_test_df, threshold=0.90)
    train_df, leak_se16_test = remove_cross_split_text_leakage(train_df, se16_test_df, threshold=0.90)
    train_df, leak_val = remove_cross_split_text_leakage(train_df, val_df, threshold=0.90)

    val_df, val_leak_sh = remove_cross_split_text_leakage(val_df, sh_test_df, threshold=0.90)
    val_df, val_leak_14 = remove_cross_split_text_leakage(val_df, se14_test_df, threshold=0.90)
    val_df, val_leak_16 = remove_cross_split_text_leakage(val_df, se16_test_df, threshold=0.90)

    assert_no_split_leakage(
        {
            "train": train_df,
            "val": val_df,
            "sentihood_test": sh_test_df,
            "semeval2014_test": se14_test_df,
            "semeval2016_test": se16_test_df,
        },
        group_col="group_id",
        text_col="text",
        near_dup_threshold=0.90,
    )

    processed_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "train_path": processed_dir / "stage2_multidomain_train.csv",
        "val_path": processed_dir / "stage2_multidomain_val.csv",
        "sentihood_test_path": processed_dir / "sentihood_urban_test.csv",
        "semeval2014_test_path": processed_dir / "semeval2014_rest_test.csv",
        "semeval2016_test_path": processed_dir / "semeval2016_rest_test.csv",
    }
    train_df.to_csv(paths["train_path"], index=False)
    val_df.to_csv(paths["val_path"], index=False)
    sh_test_df.to_csv(paths["sentihood_test_path"], index=False)
    se14_test_df.to_csv(paths["semeval2014_test_path"], index=False)
    se16_test_df.to_csv(paths["semeval2016_test_path"], index=False)

    return {
        **{k: str(v) for k, v in paths.items()},
        "train_rows": len(train_df),
        "val_rows": len(val_df),
        "sentihood_test_rows": len(sh_test_df),
        "semeval2014_test_rows": len(se14_test_df),
        "semeval2016_test_rows": len(se16_test_df),
        "train_sentiment_counts": train_df["sentiment"].value_counts().to_dict(),
        "val_sentiment_counts": val_df["sentiment"].value_counts().to_dict(),
        "sentihood_train_stats": sh_train_stats.__dict__,
        "sentihood_val_stats": sh_val_stats.__dict__,
        "sentihood_test_stats": sh_test_stats.__dict__,
        "se_combined_dedup_removed": se_dedup_removed,
        "leakage_removed": {
            "train_vs_sentihood_test": leak_sh_test,
            "train_vs_se14_test": leak_se14_test,
            "train_vs_se16_test": leak_se16_test,
            "train_vs_val": leak_val,
            "val_vs_tests": val_leak_sh + val_leak_14 + val_leak_16,
        },
    }
