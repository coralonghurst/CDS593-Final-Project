import json
import math
import secrets
from typing import Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from app.models import ALLOWED_TAGS, CourseBudget, Review

# Use OS-backed CSPRNG rather than Mersenne Twister for DP noise sampling
_sys_rng = secrets.SystemRandom()

RATING_MIN = 1.0
RATING_MAX = 5.0
RATING_RANGE = RATING_MAX - RATING_MIN  # 4.0


def sample_laplace(scale: float, loc: float = 0.0) -> float:
    """
    Draw a sample from Laplace(loc, scale) using inverse-CDF sampling
    backed by Python's OS-level cryptographic RNG (secrets.SystemRandom).
    """
    if scale <= 0:
        raise ValueError("Laplace scale parameter must be positive.")

    # Draw u in (-0.5, 0.5) avoiding exact -0.5 or 0.5
    u = _sys_rng.uniform(-0.5 + 1e-12, 0.5 - 1e-12)
    return loc - scale * math.copysign(1.0, u) * math.log(1.0 - 2.0 * abs(u))


def compute_dp_rating_mean(
    ratings: List[float],
    epsilon: float,
    min_n_clamp: int = 1,
) -> float:
    """
    Compute an epsilon-DP mean over ratings clamped to [1.0, 5.0].
    Global sensitivity S = (5.0 - 1.0) / max(N, min_n_clamp).
    """
    if not ratings:
        return 0.0

    clamped = [max(RATING_MIN, min(RATING_MAX, float(r))) for r in ratings]
    effective_n = max(len(clamped), min_n_clamp)
    true_mean = sum(clamped) / len(clamped)

    sensitivity = RATING_RANGE / effective_n
    scale = sensitivity / epsilon
    noisy_mean = true_mean + sample_laplace(scale=scale)

    # Post-processing clamp to valid star range [1.0, 5.0] (preserves DP)
    return round(max(RATING_MIN, min(RATING_MAX, noisy_mean)), 2)


def compute_dp_tag_histogram(
    tags: List[str],
    epsilon: float,
) -> Dict[str, int]:
    """
    Compute an epsilon-DP histogram over ALLOWED_TAGS (sensitivity = 1).
    Post-processes counts to non-negative integers.
    """
    counts = {tag: 0 for tag in ALLOWED_TAGS}
    for t in tags:
        if t in counts:
            counts[t] += 1

    scale = 1.0 / epsilon
    noisy_counts: Dict[str, int] = {}
    for tag, count in counts.items():
        noisy_val = count + sample_laplace(scale=scale)
        noisy_counts[tag] = max(0, int(round(noisy_val)))

    return noisy_counts


def query_course_dp(
    db: Session,
    course_id: str,
    eps_rating: float = 0.25,
    eps_tags: float = 0.25,
) -> Dict:
    """
    Execute a budget-checked DP query for a course.
    Total query cost = eps_rating + eps_tags (sequential composition).
    If budget is exhausted, serves the last cached noisy summary instead.
    """
    budget: Optional[CourseBudget] = (
        db.query(CourseBudget).filter(CourseBudget.course_id == course_id).first()
    )
    if budget is None:
        raise ValueError(f"Course '{course_id}' not found.")

    reviews: List[Review] = (
        db.query(Review).filter(Review.course_id == course_id).all()
    )
    n_reviews = len(reviews)
    query_cost = round(eps_rating + eps_tags, 6)
    remaining = round(budget.total_epsilon - budget.spent_epsilon, 6)

    # Check if sufficient privacy budget remains
    if remaining + 1e-9 < query_cost:
        cached_tags = (
            json.loads(budget.cached_noisy_tags)
            if budget.cached_noisy_tags
            else {t: 0 for t in ALLOWED_TAGS}
        )
        return {
            "course_id": budget.course_id,
            "course_name": budget.course_name,
            "review_count": n_reviews,
            "dp_average_rating": budget.cached_noisy_avg,
            "dp_tag_counts": cached_tags,
            "budget_exhausted": True,
            "spent_epsilon": round(budget.spent_epsilon, 4),
            "remaining_epsilon": max(0.0, round(remaining, 4)),
            "total_epsilon": budget.total_epsilon,
            "query_count": budget.query_count,
        }

    # Deduct budget & compute fresh DP outputs
    ratings = [r.rating for r in reviews]
    tags = [r.tag for r in reviews]

    dp_avg = compute_dp_rating_mean(ratings, epsilon=eps_rating)
    dp_tags = compute_dp_tag_histogram(tags, epsilon=eps_tags)

    budget.spent_epsilon = round(budget.spent_epsilon + query_cost, 6)
    budget.query_count += 1
    budget.cached_noisy_avg = dp_avg
    budget.cached_noisy_tags = json.dumps(dp_tags)
    db.commit()
    db.refresh(budget)

    return {
        "course_id": budget.course_id,
        "course_name": budget.course_name,
        "review_count": n_reviews,
        "dp_average_rating": dp_avg,
        "dp_tag_counts": dp_tags,
        "budget_exhausted": False,
        "spent_epsilon": round(budget.spent_epsilon, 4),
        "remaining_epsilon": round(budget.total_epsilon - budget.spent_epsilon, 4),
        "total_epsilon": budget.total_epsilon,
        "query_count": budget.query_count,
    }


def query_course_raw(db: Session, course_id: str) -> Tuple[float, Dict[str, int]]:
    """Baseline un-noised query used solely for internal evaluation & demo comparison."""
    reviews = db.query(Review).filter(Review.course_id == course_id).all()
    if not reviews:
        return 0.0, {t: 0 for t in ALLOWED_TAGS}

    true_avg = round(float(np.mean([r.rating for r in reviews])), 2)
    true_tags = {t: 0 for t in ALLOWED_TAGS}
    for r in reviews:
        if r.tag in true_tags:
            true_tags[r.tag] += 1
    return true_avg, true_tags