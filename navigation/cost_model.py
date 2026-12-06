"""Configurable conceptual cost model and sensitivity analysis.

Implements:
    C(route) = alpha * normalised_distance + beta * normalised_time + gamma * estimated_route_risk
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Sequence

from navigation.config import DEFAULT_PROFILE_WEIGHTS, ProfileWeights


@dataclass(frozen=True)
class CandidateCostBreakdown:
    """Normalised terms and total cost for one route under a given profile."""

    profile: str
    alpha: float
    beta: float
    gamma: float
    normalised_distance: float
    normalised_time: float
    estimated_route_risk: float
    total_cost: float


def _min_max_normalise(values: Sequence[float]) -> List[float]:
    if not values:
        return []
    v_min = min(values)
    v_max = max(values)
    span = v_max - v_min
    if span <= 1e-9:
        return [0.0 for _ in values]
    return [round((v - v_min) / span, 6) for v in values]


def score_candidates_for_profile(
    distances_m: Sequence[float],
    durations_s: Sequence[float],
    risks: Sequence[float],
    profile: str,
    weights: ProfileWeights,
) -> List[CandidateCostBreakdown]:
    """Compute C(route) across candidate routes for a profile."""
    weights.validate()
    if not (len(distances_m) == len(durations_s) == len(risks)):
        raise ValueError("Candidate metric sequences must have identical lengths.")

    norm_d = _min_max_normalise(distances_m)
    norm_t = _min_max_normalise(durations_s)

    breakdowns: List[CandidateCostBreakdown] = []
    for d_n, t_n, risk in zip(norm_d, norm_t, risks):
        total = (
            weights.alpha * d_n
            + weights.beta * t_n
            + weights.gamma * float(risk)
        )
        breakdowns.append(
            CandidateCostBreakdown(
                profile=profile,
                alpha=weights.alpha,
                beta=weights.beta,
                gamma=weights.gamma,
                normalised_distance=round(d_n, 4),
                normalised_time=round(t_n, 4),
                estimated_route_risk=round(float(risk), 4),
                total_cost=round(total, 6),
            )
        )
    return breakdowns


def run_sensitivity_analysis(
    distances_m: Sequence[float],
    durations_s: Sequence[float],
    risks: Sequence[float],
    route_ids: Sequence[str],
    weight_grid: Mapping[str, ProfileWeights] | None = None,
) -> List[Dict[str, Any]]:
    """Evaluate ranking stability across multiple (alpha, beta, gamma) weight presets."""
    grid = dict(weight_grid) if weight_grid is not None else dict(DEFAULT_PROFILE_WEIGHTS)
    report: List[Dict[str, Any]] = []
    for name, w in grid.items():
        scores = score_candidates_for_profile(
            distances_m=distances_m,
            durations_s=durations_s,
            risks=risks,
            profile=name,
            weights=w,
        )
        ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i].total_cost)
        report.append(
            {
                "profile": name,
                "weights": {"alpha": w.alpha, "beta": w.beta, "gamma": w.gamma},
                "ranked_route_ids": [route_ids[i] for i in ranked_indices],
                "top_route_id": route_ids[ranked_indices[0]] if ranked_indices else None,
                "costs": {
                    route_ids[i]: scores[i].total_cost for i in ranked_indices
                },
            }
        )
    return report
