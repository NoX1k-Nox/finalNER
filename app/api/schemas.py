from pydantic import BaseModel, Field


class ProcessRequestPayload(BaseModel):
    feed_id: int = Field(..., description='Feed (лента) id, used as Graphiti group_id')
    document_ids: list[int] | None = Field(
        default=None,
        description='Specific documents to process. If omitted, see `only_new`.',
    )
    only_new: bool = Field(
        default=True,
        description='When document_ids is omitted: process only `is_processed=false` documents',
    )
    selected_concept_type_ids: list[int] | None = Field(
        default=None, description='Override feed defaults; omit to use feed selection'
    )
    selected_link_type_ids: list[int] | None = Field(default=None)
    selected_property_ids: list[int] | None = Field(default=None)
    detection_rule_id: int | None = Field(
        default=None, description='Override feed default detection rule (number_paragraphs, prompt)'
    )
    rebuild_communities: bool = Field(
        default=False,
        description='После обработки пересобрать кластеры для этого фида',
    )


class ProcessResponse(BaseModel):
    job_id: str
    feed_id: int
    document_count: int
    status: str


class JobResponse(BaseModel):
    id: str
    feed_id: int
    status: str
    created_at: str
    started_at: str | None
    finished_at: str | None
    document_ids: list[int]
    processed_document_ids: list[int]
    errors: list[str]
    summary: dict
