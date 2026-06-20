from app.domain.feed import Feed
from app.repositories._loader import load_mock


def list_feeds() -> list[Feed]:
    return [Feed(**f) for f in load_mock('feeds.json')]


def get_feed(feed_id: int) -> Feed | None:
    for f in load_mock('feeds.json'):
        if f['id'] == feed_id:
            return Feed(**f)
    return None
