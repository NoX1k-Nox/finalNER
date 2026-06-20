import json
from datetime import datetime, timezone

from app.config import settings
from app.domain.document import Document
from app.repositories._loader import load_mock, reset_cache


def list_documents() -> list[Document]:
    return [Document(**d) for d in load_mock('documents.json')]


def get_document(doc_id: int) -> Document | None:
    for d in load_mock('documents.json'):
        if d['id'] == doc_id:
            return Document(**d)
    return None


def get_documents_by_ids(ids: list[int]) -> list[Document]:
    id_set = set(ids)
    docs = [Document(**d) for d in load_mock('documents.json') if d['id'] in id_set]
    docs.sort(key=lambda d: d.publication_date_datetime)
    return docs


def get_documents_by_feed(feed_id: int, only_unprocessed: bool = False) -> list[Document]:
    docs = [Document(**d) for d in load_mock('documents.json') if feed_id in d.get('feed_ids', [])]
    if only_unprocessed:
        docs = [d for d in docs if not d.is_processed]
    docs.sort(key=lambda d: d.publication_date_datetime)
    return docs


class DocumentInput:
    def __init__(
        self,
        title: str,
        text: str,
        publication_author: str | None = None,
        publication_date_datetime: datetime | None = None,
        language_id: str | None = None,
    ) -> None:
        self.title = title
        self.text = text
        self.publication_author = publication_author
        self.publication_date_datetime = publication_date_datetime
        self.language_id = language_id


def add_documents(feed_id: int, inputs: list[DocumentInput]) -> list[Document]:
    path = settings.mocks_dir / 'documents.json'
    with path.open(encoding='utf-8') as f:
        existing: list[dict] = json.load(f)

    max_id = max((d['id'] for d in existing), default=0)
    now = datetime.now(timezone.utc)
    created: list[Document] = []

    for i, inp in enumerate(inputs):
        doc_id = max_id + 1 + i
        pub_date = inp.publication_date_datetime or now
        raw = {
            'id': doc_id,
            'uuid': f'doc-{doc_id}',
            'title': inp.title,
            'text': inp.text,
            'preview': inp.text[:200],
            'publication_date_datetime': pub_date.isoformat(),
            'publication_author': inp.publication_author,
            'language_id': inp.language_id,
            'feed_ids': [feed_id],
            'is_processed': False,
        }
        existing.append(raw)
        created.append(Document(**raw))

    with path.open('w', encoding='utf-8') as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)

    reset_cache()
    return created
