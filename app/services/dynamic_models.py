"""Build Pydantic models from a resolved ontology for Graphiti's add_episode.

Graphiti accepts custom entity/edge type definitions as
`dict[name, type[BaseModel]]`. We translate ResolvedOntology into:

- entity_types: one model per concept type, with all inherited properties
  flattened to fields.
- edge_types: one model per link type. Currently link properties are not modelled
  (the ontology has them only at concept level), so edge models carry an
  optional free-form `note` field.
- edge_type_map: `{(from_concept_name, to_concept_name): [link_name, ...]}`
  expanded across the descendants of each declared from/to concept.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, BeforeValidator, Field, create_model


def _coerce_date(v: Any) -> Any:
    if v is None or isinstance(v, (date, datetime)):
        return v
    if isinstance(v, str):
        try:
            date.fromisoformat(v)
            return v
        except (ValueError, TypeError):
            return None
    return v


def _coerce_datetime(v: Any) -> Any:
    if v is None or isinstance(v, datetime):
        return v
    if isinstance(v, str):
        try:
            datetime.fromisoformat(v)
            return v
        except (ValueError, TypeError):
            return None
    return v


LenientDate = Annotated[Optional[date], BeforeValidator(_coerce_date)]
LenientDatetime = Annotated[Optional[datetime], BeforeValidator(_coerce_datetime)]

from app.domain.ontology import ConceptTypeProperty, ResolvedConceptType, ResolvedOntology
from app.utils.naming import to_python_identifier


def _python_type_for(prop: ConceptTypeProperty) -> Any:
    if prop.value_type == 'str':
        return str
    if prop.value_type == 'int':
        return int
    if prop.value_type == 'float':
        return float
    if prop.value_type == 'bool':
        return bool
    if prop.value_type == 'date':
        return LenientDate
    if prop.value_type == 'datetime':
        return LenientDatetime
    if prop.value_type == 'dict':
        values = prop.dict_values or []
        if values:
            return Literal[tuple(values)]
        return str
    return str


def _safe_alias(raw: str, taken: set[str]) -> str:
    base = to_python_identifier(raw)
    candidate = base
    counter = 2
    while candidate in taken:
        candidate = f'{base}_{counter}'
        counter += 1
    taken.add(candidate)
    return candidate


def _build_entity_model(
    rct: ResolvedConceptType,
    name: str,
) -> type[BaseModel]:
    fields: dict[str, tuple[Any, Any]] = {}
    used_field_names: set[str] = set()

    for prop in rct.properties:
        py_type = _python_type_for(prop)
        field_name = _safe_alias(prop.alias, used_field_names)
        description = prop.description or prop.display_name or prop.name
        if prop.value_type in ('date', 'datetime'):
            field_type = py_type
        else:
            field_type = Optional[py_type]
        fields[field_name] = (field_type, Field(default=None, description=description))

    description = (
        rct.base.description
        or rct.base.display_name
        or rct.base.name
    )
    model = create_model(
        name,
        __base__=BaseModel,
        __doc__=description,
        **fields,
    )
    return model


def _build_edge_model(name: str, description: str) -> type[BaseModel]:
    return create_model(
        name,
        __base__=BaseModel,
        __doc__=description,
        note=(Optional[str], Field(default=None, description='Free-form note describing the relation')),
    )


class DynamicSchemas(BaseModel):
    model_config = {'arbitrary_types_allowed': True}

    entity_types: dict[str, type[BaseModel]]
    edge_types: dict[str, type[BaseModel]]
    edge_type_map: dict[tuple[str, str], list[str]]
    concept_alias_to_id: dict[str, int]
    edge_alias_to_id: dict[str, int]


def build_dynamic_schemas(ontology: ResolvedOntology) -> DynamicSchemas:
    used_class_names: set[str] = set()

    concept_alias_to_name: dict[int, str] = {}
    entity_types: dict[str, type[BaseModel]] = {}

    for rct in ontology.concept_types:
        class_name = _safe_alias(rct.base.alias or rct.base.name, used_class_names)
        concept_alias_to_name[rct.base.id] = class_name
        entity_types[class_name] = _build_entity_model(rct, class_name)

    descendants: dict[int, set[int]] = {ct_id: set() for ct_id in concept_alias_to_name}
    for rct in ontology.concept_types:
        for ancestor_id in rct.ancestor_chain:
            if ancestor_id in descendants:
                descendants[ancestor_id].add(rct.base.id)

    edge_types: dict[str, type[BaseModel]] = {}
    edge_type_map: dict[tuple[str, str], list[str]] = {}
    edge_alias_to_id: dict[str, int] = {}

    used_edge_names: set[str] = set(used_class_names)

    for link in ontology.links:
        edge_class_name = _safe_alias(link.alias or link.name, used_edge_names)
        edge_alias_to_id[edge_class_name] = link.id
        edge_types[edge_class_name] = _build_edge_model(
            edge_class_name, link.description or link.name
        )

        from_concept_ids: set[int] = set()
        for from_id in link.from_concept_type_ids:
            from_concept_ids.update(descendants.get(from_id, set()))
            if from_id in concept_alias_to_name:
                from_concept_ids.add(from_id)

        to_concept_ids: set[int] = set()
        for to_id in link.to_concept_type_ids:
            to_concept_ids.update(descendants.get(to_id, set()))
            if to_id in concept_alias_to_name:
                to_concept_ids.add(to_id)

        for f_id in from_concept_ids:
            for t_id in to_concept_ids:
                pair = (concept_alias_to_name[f_id], concept_alias_to_name[t_id])
                edge_type_map.setdefault(pair, [])
                if edge_class_name not in edge_type_map[pair]:
                    edge_type_map[pair].append(edge_class_name)

    concept_alias_to_id = {name: cid for cid, name in concept_alias_to_name.items()}

    return DynamicSchemas(
        entity_types=entity_types,
        edge_types=edge_types,
        edge_type_map=edge_type_map,
        concept_alias_to_id=concept_alias_to_id,
        edge_alias_to_id=edge_alias_to_id,
    )
