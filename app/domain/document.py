from datetime import datetime, timezone

from pydantic import BaseModel, Field, field_validator


class Document(BaseModel):
    id: int
    uuid: str
    title: str
    text: str
    preview: str | None = None
    publication_date_datetime: datetime
    publication_author: str | None = None
    language_id: str | None = None
    feed_ids: list[int] = Field(default_factory=list)
    is_processed: bool = False

    @field_validator('publication_date_datetime', mode='after')
    @classmethod
    def ensure_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v
