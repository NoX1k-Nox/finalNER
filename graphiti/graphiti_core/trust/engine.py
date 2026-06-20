from __future__ import annotations

import logging
from datetime import datetime, timezone

from graphiti_core.trust.models import SourceProfile, SourceStats, TrustGroup

logger = logging.getLogger(__name__)

_W_PRIOR = 0.4
_W_HISTORY = 0.6

_THRESHOLD_MAIN = 0.60
_THRESHOLD_AWAITING = 0.35
_TRUST_TRUSTED_MIN = 0.70


def _history_accuracy(stats: SourceStats) -> float:
    # Only definitively resolved facts count: approved (good) and rejected (bad).
    # Quarantine facts are unresolved — treating them as failures would create a
    # death spiral for watchlist sources whose facts are always quarantined first.
    total = stats.approved_triplets + stats.rejected_triplets
    if total == 0:
        return 0.5
    return stats.approved_triplets / total


def _evidence_confidence(stats: SourceStats, denominator: int = 50) -> float:
    resolved = (
        stats.approved_triplets
        + stats.rejected_triplets
        + stats.expired_triplets
        + stats.superseded_triplets
    )
    return min(1.0, resolved / denominator)


def recompute_trust_score(profile: SourceProfile) -> float:
    acc = _history_accuracy(profile.stats)
    conf = _evidence_confidence(profile.stats)

    weighted = _W_PRIOR * profile.prior_trust + _W_HISTORY * acc
    score = profile.prior_trust * (1.0 - conf) + weighted * conf

    score -= min(0.25, profile.stats.rejected_triplets * 0.03)
    # Only quarantine counts against a source: awaiting_evidence means "pending review",
    # not "suspected bad actor". Including it created a feedback loop where probation
    # sources with many awaiting facts could never reach the main threshold.
    score -= min(0.08, max(0, profile.stats.quarantine_triplets - profile.stats.approved_triplets) * 0.01)

    return max(0.05, min(score, 0.99))


def recompute_status(profile: SourceProfile) -> None:
    profile.trust_score = recompute_trust_score(profile)

    if profile.trust_score >= 0.70 and (
        _evidence_confidence(profile.stats) >= 0.4
        or profile.known_source
    ):
        profile.status = 'trusted'
    elif profile.trust_score <= 0.40:
        profile.status = 'watchlist'
    else:
        profile.status = 'probation'

    profile.updated_at = datetime.now(timezone.utc)


def decide_trust_group(
    profile: SourceProfile,
    *,
    has_conflict: bool = False,
    is_succession: bool = False,
    edge_name: str = '',
) -> TrustGroup:
    """Route a new fact to the appropriate trust group.

    Routing matrix:
      watchlist  + any                   → quarantine  (always; promoted only via corroboration)
      probation  + no conflict           → awaiting_evidence (score < 0.60) | main (score ≥ 0.60)
      probation  + succession            → awaiting_evidence  (hold until promoted)
      probation  + ambiguous conflict    → quarantine
      trusted    + no conflict           → main
      trusted    + succession            → main               (directly replaces old fact)
      trusted    + ambiguous conflict    → awaiting_evidence
    """
    score = profile.trust_score

    # ── Watchlist ────────────────────────────────────────────────────────────
    if profile.status == 'watchlist' or score < _THRESHOLD_AWAITING:
        return 'quarantine'

    # ── Trusted ──────────────────────────────────────────────────────────────
    if profile.status == 'trusted' and score >= _TRUST_TRUSTED_MIN:
        if not has_conflict or is_succession:
            return 'main'
        return 'awaiting_evidence'

    # ── Probation ────────────────────────────────────────────────────────────
    if has_conflict:
        return 'awaiting_evidence' if is_succession else 'quarantine'
    if score >= _THRESHOLD_MAIN:
        return 'main'
    return 'awaiting_evidence'
