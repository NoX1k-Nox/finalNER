from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol, runtime_checkable

from graphiti_core.trust.models import SourceProfile, SourceStats

logger = logging.getLogger(__name__)


@runtime_checkable
class TrustRegistry(Protocol):
    def get(self, source_id: str) -> SourceProfile | None: ...
    def get_or_create(self, source_id: str) -> SourceProfile: ...
    def save(self, profile: SourceProfile) -> SourceProfile: ...
    def list(self) -> list[SourceProfile]: ...


class JsonTrustRegistry:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def _load(self) -> dict[str, SourceProfile]:
        if not self._path.exists():
            return {}
        try:
            raw: list[dict] = json.loads(self._path.read_text(encoding='utf-8'))
            return {r['source_id']: SourceProfile.model_validate(r) for r in raw}
        except Exception:
            logger.exception('Failed to load trust registry from %s', self._path)
            return {}

    def _save_all(self, profiles: dict[str, SourceProfile]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        data = [p.model_dump(mode='json') for p in profiles.values()]
        self._path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')

    def get(self, source_id: str) -> SourceProfile | None:
        return self._load().get(source_id)

    def get_or_create(self, source_id: str) -> SourceProfile:
        profiles = self._load()
        if source_id in profiles:
            return profiles[source_id]
        profile = SourceProfile(source_id=source_id)
        profiles[source_id] = profile
        self._save_all(profiles)
        logger.info('Registered new source: %s', source_id)
        return profile

    def save(self, profile: SourceProfile) -> SourceProfile:
        profiles = self._load()
        profile.updated_at = datetime.now(timezone.utc)
        profiles[profile.source_id] = profile
        self._save_all(profiles)
        return profile

    def list(self) -> list[SourceProfile]:
        return list(self._load().values())
