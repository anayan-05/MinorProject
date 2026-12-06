"""FastAPI router for PathPilot Review NLP (ABSA) — owned by Anayan."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ml.nlp.inference import ReviewABSAInference
from ml.nlp.labels import SCHEMA_VERSION

DEFAULT_MODEL_DIR = Path(__file__).resolve().parents[2] / "artifacts" / "models" / "pathpilot-roberta-absa"

router = APIRouter(prefix="/api/v1", tags=["nlp-reviews"])


class ReviewInputItem(BaseModel):
    review_id: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    source_id: str = Field(default="unknown")
    source_date: Optional[str] = None
    location_id: Optional[str] = None
    candidate_aspects: Optional[List[str]] = None


class ReviewAnalyseRequest(BaseModel):
    schema_version: str = Field(default=SCHEMA_VERSION)
    location_id: Optional[str] = Field(default="unknown")
    coordinates: Optional[List[float]] = Field(default=None, min_length=2, max_length=2)
    reviews: List[ReviewInputItem] = Field(..., min_length=1)


@lru_cache(maxsize=1)
def get_review_engine() -> ReviewABSAInference:
    """Lazily load trained RoBERTa ABSA artefacts once on first request."""
    model_dir = DEFAULT_MODEL_DIR if (DEFAULT_MODEL_DIR / "config.json").exists() else None
    return ReviewABSAInference(model_dir=model_dir)


@router.get("/reviews/health")
def get_reviews_health(
    engine: ReviewABSAInference = Depends(get_review_engine),
) -> Dict[str, Any]:
    return {
        "status": "ok",
        "schema_version": SCHEMA_VERSION,
        "model_loaded": engine.is_loaded,
        "model_version": engine.model_version,
        "is_mock": not engine.is_loaded,
    }


@router.post("/reviews/analyse")
def post_reviews_analyse(
    payload: ReviewAnalyseRequest,
    engine: ReviewABSAInference = Depends(get_review_engine),
) -> Dict[str, Any]:
    try:
        res = engine.analyse_reviews(
            reviews=[item.model_dump() for item in payload.reviews],
            location_id=payload.location_id,
            allow_mock=not engine.is_loaded,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if payload.coordinates is not None:
        res["coordinates"] = payload.coordinates
    return res
