"""Read-only ontology endpoints for the frontend selector."""

from fastapi import APIRouter

from app.repositories._loader import load_mock

router = APIRouter()


@router.get('/ontology/concept-types')
def list_concept_types() -> list[dict]:
    return load_mock('concept_types.json')


@router.get('/ontology/links')
def list_link_types() -> list[dict]:
    return load_mock('concept_type_links.json')


@router.get('/ontology/properties')
def list_properties() -> list[dict]:
    return load_mock('concept_type_properties.json')


@router.get('/ontology/detection-rules')
def list_detection_rules() -> list[dict]:
    return load_mock('detection_rules.json')
