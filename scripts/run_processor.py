"""CLI imitating a Celery task: runs the NER pipeline once and prints the summary.

Examples:
    python -m scripts.run_processor --feed-id 101 --only-new
    python -m scripts.run_processor --feed-id 101 --document-ids 1001 1002
    python -m scripts.run_processor --feed-id 101 --concept-type-ids 10 11 20 21
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging

from app.config import settings
from app.services.ner_processor import ProcessRequest, run_extraction


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Run finalNER extraction (celery imitation).')
    parser.add_argument('--feed-id', type=int, required=True)
    parser.add_argument('--document-ids', type=int, nargs='*', default=None)
    parser.add_argument('--only-new', action='store_true')
    parser.add_argument('--concept-type-ids', type=int, nargs='*', default=None)
    parser.add_argument('--link-type-ids', type=int, nargs='*', default=None)
    parser.add_argument('--property-ids', type=int, nargs='*', default=None)
    parser.add_argument('--detection-rule-id', type=int, default=None)
    return parser.parse_args()


async def main() -> None:
    args = _parse_args()
    logging.basicConfig(
        level=settings.log_level,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    )
    req = ProcessRequest(
        feed_id=args.feed_id,
        document_ids=args.document_ids,
        only_new=args.only_new,
        selected_concept_type_ids=args.concept_type_ids,
        selected_link_type_ids=args.link_type_ids,
        selected_property_ids=args.property_ids,
        detection_rule_id=args.detection_rule_id,
    )
    result = await run_extraction(req)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == '__main__':
    asyncio.run(main())
