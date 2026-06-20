import json
from functools import lru_cache
from pathlib import Path

from app.config import settings


@lru_cache(maxsize=None)
def load_mock(filename: str) -> list[dict]:
    path: Path = settings.mocks_dir / filename
    with path.open(encoding='utf-8') as f:
        return json.load(f)


def reset_cache() -> None:
    load_mock.cache_clear()
