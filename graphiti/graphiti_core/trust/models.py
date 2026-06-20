from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

SourceStatus = Literal['trusted', 'probation', 'watchlist']
TrustGroup = Literal['main', 'awaiting_evidence', 'quarantine']


class SourceStats(BaseModel):
    approved_triplets: int = 0
    rejected_triplets: int = 0
    superseded_triplets: int = 0
    awaiting_evidence_triplets: int = 0
    quarantine_triplets: int = 0
    expired_triplets: int = 0


class SourceProfile(BaseModel):
    source_id: str = Field(description='Publication author / source name')
    known_source: bool = False
    status: SourceStatus = 'probation'
    prior_trust: float = Field(default=0.50, ge=0.0, le=1.0)
    trust_score: float = Field(default=0.50, ge=0.0, le=1.0)
    stats: SourceStats = Field(default_factory=SourceStats)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notes: str = ''
