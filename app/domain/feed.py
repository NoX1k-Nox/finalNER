from pydantic import BaseModel, Field


class Feed(BaseModel):
    id: int
    name: str
    description: str | None = None
    is_active: bool = True
    default_detection_rule_id: int | None = None
    selected_concept_type_ids: list[int] = Field(default_factory=list)
    selected_link_type_ids: list[int] = Field(default_factory=list)
    selected_property_ids: list[int] = Field(default_factory=list)
