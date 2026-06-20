"""Thin wrapper: источники хранятся через JsonTrustRegistry из graphiti_core."""

from graphiti_core.trust.models import SourceProfile
from graphiti_core.trust.registry import JsonTrustRegistry

from app.config import settings

_registry = JsonTrustRegistry(settings.mocks_dir / 'sources.json')


def get_source(source_id: str) -> SourceProfile | None:
    return _registry.get(source_id)


def get_or_create_source(source_id: str) -> SourceProfile:
    return _registry.get_or_create(source_id)


def save_source(profile: SourceProfile) -> SourceProfile:
    return _registry.save(profile)


def list_sources() -> list[SourceProfile]:
    return _registry.list()


def get_registry() -> JsonTrustRegistry:
    return _registry