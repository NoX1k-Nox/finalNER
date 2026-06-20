from app.domain.ontology import (
    ConceptType,
    ConceptTypeLink,
    ConceptTypeProperty,
    DetectionRule,
    ResolvedConceptType,
    ResolvedOntology,
)
from app.repositories._loader import load_mock


def _all_concept_types() -> dict[int, ConceptType]:
    return {ct['id']: ConceptType(**ct) for ct in load_mock('concept_types.json')}


def _all_properties() -> dict[int, ConceptTypeProperty]:
    return {p['id']: ConceptTypeProperty(**p) for p in load_mock('concept_type_properties.json')}


def _all_links() -> dict[int, ConceptTypeLink]:
    return {l['id']: ConceptTypeLink(**l) for l in load_mock('concept_type_links.json')}


def _all_detection_rules() -> dict[int, DetectionRule]:
    return {r['id']: DetectionRule(**r) for r in load_mock('detection_rules.json')}


def get_detection_rule(rule_id: int) -> DetectionRule | None:
    return _all_detection_rules().get(rule_id)


def _ancestor_chain(concept_type_id: int, all_types: dict[int, ConceptType]) -> list[int]:
    chain: list[int] = []
    seen: set[int] = set()
    current = all_types.get(concept_type_id)
    while current is not None and current.id not in seen:
        chain.append(current.id)
        seen.add(current.id)
        if current.based_id is None:
            break
        current = all_types.get(current.based_id)
    return chain


def _resolve_concept_type(
    ct: ConceptType,
    all_types: dict[int, ConceptType],
    all_properties: dict[int, ConceptTypeProperty],
    selected_property_ids: set[int] | None,
) -> ResolvedConceptType:
    chain = _ancestor_chain(ct.id, all_types)

    inherited_property_ids: list[int] = []
    inherited_link_from_ids: list[int] = []
    inherited_link_to_ids: list[int] = []

    seen_props: set[int] = set()
    seen_lf: set[int] = set()
    seen_lt: set[int] = set()

    for type_id in chain:
        ancestor = all_types[type_id]
        for pid in ancestor.property_ids:
            if pid not in seen_props:
                seen_props.add(pid)
                inherited_property_ids.append(pid)
        for lid in ancestor.link_type_from_ids:
            if lid not in seen_lf:
                seen_lf.add(lid)
                inherited_link_from_ids.append(lid)
        for lid in ancestor.link_type_to_ids:
            if lid not in seen_lt:
                seen_lt.add(lid)
                inherited_link_to_ids.append(lid)

    if selected_property_ids is not None:
        inherited_property_ids = [pid for pid in inherited_property_ids if pid in selected_property_ids]

    properties = [
        all_properties[pid] for pid in inherited_property_ids if pid in all_properties and all_properties[pid].is_active
    ]

    return ResolvedConceptType(
        base=ct,
        properties=properties,
        link_type_from_ids=inherited_link_from_ids,
        link_type_to_ids=inherited_link_to_ids,
        ancestor_chain=chain,
    )


def build_resolved_ontology(
    selected_concept_type_ids: list[int],
    selected_link_type_ids: list[int],
    selected_property_ids: list[int] | None = None,
    detection_rule_id: int | None = None,
) -> ResolvedOntology:
    """Build the resolved ontology for an extraction job.

    Inheritance rule: a concept type inherits property_ids and link_type_*_ids from its
    ancestors via based_id. Selections from the user act as a filter on the inherited set.
    """
    all_types = _all_concept_types()
    all_properties = _all_properties()
    all_links = _all_links()

    selected_property_set = set(selected_property_ids) if selected_property_ids is not None else None
    selected_link_set = set(selected_link_type_ids)

    resolved: list[ResolvedConceptType] = []
    for ct_id in selected_concept_type_ids:
        ct = all_types.get(ct_id)
        if ct is None or not ct.is_active:
            continue
        resolved.append(_resolve_concept_type(ct, all_types, all_properties, selected_property_set))

    selected_concept_set = {ct.base.id for ct in resolved}
    links: list[ConceptTypeLink] = []
    for link_id in selected_link_type_ids:
        link = all_links.get(link_id)
        if link is None:
            continue
        from_ok = any(
            tid in selected_concept_set
            for tid in link.from_concept_type_ids
        ) or any(
            tid in selected_concept_set
            for ct in resolved
            for tid in ct.ancestor_chain
            if tid in link.from_concept_type_ids
        )
        to_ok = any(
            tid in selected_concept_set
            for tid in link.to_concept_type_ids
        ) or any(
            tid in selected_concept_set
            for ct in resolved
            for tid in ct.ancestor_chain
            if tid in link.to_concept_type_ids
        )
        if from_ok and to_ok:
            links.append(link)

    detection_rule = get_detection_rule(detection_rule_id) if detection_rule_id else None

    return ResolvedOntology(
        concept_types=resolved,
        links=[l for l in links if l.id in selected_link_set or not selected_link_set],
        detection_rule=detection_rule,
    )
