from typing import Literal

from pydantic import BaseModel, Field

ValueType = Literal['str', 'int', 'float', 'bool', 'date', 'datetime', 'dict']


class ConceptTypeProperty(BaseModel):
    id: int
    name: str
    alias: str
    display_name: str | None = None
    description: str | None = None
    value_type: ValueType
    dict_values: list[str] | None = None
    is_active: bool = True
    is_basic: bool = False
    concept_type_ids: list[int] = Field(default_factory=list)
    rule_ids: list[int] = Field(default_factory=list)


class ConceptType(BaseModel):
    id: int
    name: str
    alias: str
    display_name: str | None = None
    description: str | None = None
    based_id: int | None = None
    is_based: bool = False
    is_active: bool = True
    is_event: bool = False
    level: int = 0
    color: str | None = None
    meta_type: str | None = None
    property_ids: list[int] = Field(default_factory=list)
    link_type_from_ids: list[int] = Field(default_factory=list)
    link_type_to_ids: list[int] = Field(default_factory=list)
    rule_ids: list[int] = Field(default_factory=list)


class ConceptTypeLink(BaseModel):
    id: int
    name: str
    alias: str
    description: str | None = None
    from_concept_type_ids: list[int] = Field(default_factory=list)
    to_concept_type_ids: list[int] = Field(default_factory=list)
    rule_ids: list[int] = Field(default_factory=list)


class DetectionRule(BaseModel):
    id: int
    name: str
    model_id: str | None = None
    number_paragraphs: int | None = None
    promt: str | None = None
    text: str | None = None
    rule_concept_ids: list[int] = Field(default_factory=list)
    rule_link_ids: list[int] = Field(default_factory=list)


class ResolvedConceptType(BaseModel):
    """ConceptType with inherited properties/links flattened from its ancestor chain."""

    base: ConceptType
    properties: list[ConceptTypeProperty]
    link_type_from_ids: list[int]
    link_type_to_ids: list[int]
    ancestor_chain: list[int]


class ResolvedOntology(BaseModel):
    concept_types: list[ResolvedConceptType]
    links: list[ConceptTypeLink]
    detection_rule: DetectionRule | None = None
