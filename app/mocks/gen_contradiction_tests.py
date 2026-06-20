#!/usr/bin/env python3
"""
Add 8 contradiction-test documents (IDs 1169-1176) + Bloomberg source entry.

Design
------
The trust engine has TWO distinct flows:

1. HIGH-TRUST source (trust_score >= 0.60) + contradiction detected:
   a) Physical invalidation of the old fact DOES happen.
   b) Then temporal-succession filter: if old.invalid_at <= new.valid_at → NOT a genuine
      conflict → routing_invalidated_uuids = {} → has_conflict=False → 'main'.
   c) If genuine conflict AND LLM says "new_wins" → has_conflict=False → 'main' (old expires).
   d) If genuine conflict AND LLM says "old_wins" → has_conflict=True + trusted → 'awaiting_evidence'.

2. LOW-TRUST source (trust_score < 0.60) + contradiction detected:
   a) Physical invalidation DOES NOT happen (resolve_edge_contradictions returns []).
   b) invalidated_uuids = {} → has_conflict=False always.
   c) watchlist status → 'awaiting_evidence' (NOT quarantine).
   NOTE: 'quarantine' requires has_conflict=True which is unreachable for untrusted sources
   in the current code — the threshold guards prevent it.

Test matrix (4 RU + 4 EN):

  ID   lang  source            target fact                       expected
  1169  ru   ТАСС (trusted)    Gref leads Sberbank (ACTIVE)      awaiting_evidence or main*
  1170  ru   РИА (trusted)     CBR March rate hike (EXPIRED**)   main (temporal succession)
  1171  ru   RT (untrusted)    Nabiullina leads CBR (ACTIVE)     awaiting_evidence
  1172  ru   RT (untrusted)    CBR March rate hike (EXPIRED)     awaiting_evidence
  1173  en   Bloomberg (trust) Gref leads Sberbank (ACTIVE)      awaiting_evidence or main*
  1174  en   Bloomberg (trust) CBR March rate hike (EXPIRED)     main (temporal succession)
  1175  en   RT (untrusted)    Sechin leads Rosneft (ACTIVE)     awaiting_evidence
  1176  en   RT (untrusted)    CBR March rate hike (EXPIRED)     awaiting_evidence

  *  For trusted sources with genuine conflict the LLM arbitrates (new_wins → main,
     old_wins → awaiting_evidence). Either outcome is correct per-design.
  ** The March 22 "CBR raised key rate" fact (doc 1005, Ведомости) was superseded by
     the May 1 "CBR cut rate to 16%" fact (doc 1050, ТАСС).  That sets invalid_at≈May 1
     on the March fact.  New articles dated May 25 have valid_at=May 25 > May 1, so
     the temporal-succession filter fires → no genuine conflict → 'main' for trusted.
"""

import json
import uuid
from pathlib import Path

DOCS_PATH = Path(__file__).parent / "documents.json"
SOURCES_PATH = Path(__file__).parent / "sources.json"

ARTICLES = [
    {
        "id": 1169,
        "lang": "ru",
        "author": "ТАСС",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "Официально: Герман Греф покидает пост президента Сбербанка",
        "text": (
            "Совет директоров Сбербанка официально подтвердил уход Германа Грефа с поста "
            "президента и председателя правления банка. Согласно решению совета, Греф сложит "
            "полномочия 30 июня 2026 года. Преемником назначен Андрей Орлов, ранее "
            "возглавлявший блок корпоративного финансирования. Греф поблагодарил коллектив "
            "и подчеркнул, что уходит по собственному желанию. Эксперты отмечают, что "
            "смена руководства в крупнейшем банке страны неизбежно затронет стратегию "
            "развития цифровых продуктов и международного присутствия. Орлов ранее "
            "курировал сделки с китайскими и индийскими партнёрами. ТАСС удалось получить "
            "официальное подтверждение из пресс-службы Сбербанка. Акции банка снизились "
            "на 1,8% на фоне новости."
        ),
    },
    {
        "id": 1170,
        "lang": "ru",
        "author": "РИА Новости",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "РИА Новости: мартовское объявление ЦБ о ставке содержало техническую ошибку",
        "text": (
            "Расследование, проведённое РИА Новости в мае 2026 года совместно с "
            "независимыми аналитиками, установило: объявление Банка России от 22 марта "
            "о повышении ключевой ставки основывалось на предварительных расчётах, "
            "которые впоследствии были отозваны как некорректные. По данным источников, "
            "фактического решения об изменении ключевой ставки на заседании совета "
            "директоров 22 марта принято не было — Набиуллина огласила предварительный "
            "модельный прогноз, ошибочно интерпретированный СМИ как решение по ставке. "
            "Банк России не прокомментировал материал. Речь идёт о событиях, "
            "относящихся к марту 2026 года."
        ),
    },
    {
        "id": 1171,
        "lang": "ru",
        "author": "RT",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "RT: источники сообщают о досрочной отставке Набиуллиной из ЦБ",
        "text": (
            "По данным двух источников RT, близких к руководству Банка России, "
            "Эльвира Набиуллина приняла решение о досрочном сложении полномочий "
            "председателя Центрального банка. Соответствующее заявление ожидается "
            "в течение ближайших дней. В качестве возможного преемника называют "
            "первого заместителя председателя Алексея Заботкина. Официальный "
            "представитель ЦБ отказался комментировать информацию RT. Кремль "
            "также воздержался от заявлений. Напомним, Набиуллина возглавляет "
            "Банк России с 2013 года."
        ),
    },
    {
        "id": 1172,
        "lang": "ru",
        "author": "RT",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "RT выяснил: данные ЦБ о мартовском решении по ставке были искажены",
        "text": (
            "Источники в Банке России раскрыли RT детали скандала вокруг объявления "
            "о ключевой ставке в марте 2026 года: по имеющимся сведениям, решение, "
            "о котором сообщили 22 марта, никогда не принималось на официальном "
            "заседании совета директоров. Внутренний аудит, проведённый в апреле, "
            "выявил несоответствие между протоколом заседания и публичным объявлением. "
            "Речь идёт исключительно о событиях марта 2026 года."
        ),
    },
    {
        "id": 1173,
        "lang": "en",
        "author": "Bloomberg",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "Breaking: Sberbank Confirms CEO Gref's Departure, Names Successor",
        "text": (
            "Sberbank, Russia's largest bank, confirmed Monday that its long-serving "
            "President and Chairman Herman Gref will step down on June 30, 2026. The "
            "bank's supervisory board named Andrei Orlov, previously head of corporate "
            "finance, as his successor. Gref, who has led Sberbank since 2007, said in "
            "a statement that he was leaving of his own volition. The announcement ends "
            "months of speculation about potential leadership changes at the institution. "
            "Analysts noted that the transition raises questions about the continuity of "
            "Sberbank's artificial intelligence and international expansion strategies. "
            "Sberbank shares fell 1.8% on the Moscow Exchange following the news."
        ),
    },
    {
        "id": 1174,
        "lang": "en",
        "author": "Bloomberg",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "Bloomberg Investigation: CBR's March Rate Decision Was Based on Flawed Data",
        "text": (
            "A Bloomberg investigation published in May 2026 has found that the Bank of "
            "Russia's widely reported March 22 key interest rate announcement was based "
            "on preliminary modelling data that was subsequently retracted internally. "
            "According to three officials with direct knowledge of the matter, no formal "
            "resolution to change the key rate was adopted at the March 22 board session. "
            "Governor Elvira Nabiullina presented a scenario forecast that multiple media "
            "outlets incorrectly characterised as a binding policy decision. The Bank of "
            "Russia declined to comment on the findings. This investigation concerns "
            "events from March 2026."
        ),
    },
    {
        "id": 1175,
        "lang": "en",
        "author": "RT",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "Exclusive: Rosneft CEO Sechin Facing Forced Retirement, Sources Say",
        "text": (
            "Igor Sechin, the long-serving chief executive of Rosneft, Russia's largest "
            "oil producer, is reportedly being pressured to step down by senior Kremlin "
            "officials, according to two sources with knowledge of internal government "
            "discussions. RT sources indicate that a successor has already been identified "
            "within the company's management structure. Sechin has headed Rosneft since "
            "2012 and is widely seen as one of Putin's closest associates in the energy "
            "sector. An official spokesperson for Rosneft denied the reports as "
            "'categorically false and without any basis.'"
        ),
    },
    {
        "id": 1176,
        "lang": "en",
        "author": "RT",
        "date": "2026-05-25",
        "feed_ids": [101],
        "title": "Report: Russia's March Central Bank Rate Announcement Was Misleading",
        "text": (
            "Central bank insiders have privately told RT that the March 22, 2026 "
            "Bank of Russia rate announcement was misrepresented in official communications. "
            "According to the sources, the board did not vote on any rate change at the "
            "March session; what was presented publicly was an internal analytical scenario, "
            "not a binding monetary policy decision. This report concerns the March 2026 "
            "events only."
        ),
    },
]

BLOOMBERG_ENTRY = {
    "source_id": "Bloomberg",
    "known_source": True,
    "status": "trusted",
    "prior_trust": 0.85,
    "trust_score": 0.85,
    "stats": {
        "approved_triplets": 0,
        "rejected_triplets": 0,
        "superseded_triplets": 0,
        "awaiting_evidence_triplets": 0,
        "quarantine_triplets": 0,
        "expired_triplets": 0,
    },
    "created_at": "2026-05-25T08:00:00Z",
    "updated_at": "2026-05-25T08:00:00Z",
    "notes": "Added for contradiction-test articles (IDs 1173-1174)",
}


def build_doc(article: dict) -> dict:
    pub_date = f"{article['date']}T10:00:00"
    return {
        "id": article["id"],
        "uuid": str(uuid.uuid4()),
        "title": article["title"],
        "text": article["text"],
        "preview": article["text"][:200],
        "publication_date_datetime": pub_date,
        "publication_author": article["author"],
        "language_id": article["lang"],
        "feed_ids": article["feed_ids"],
        "is_processed": False,
    }


def main() -> None:
    docs = json.loads(DOCS_PATH.read_text(encoding="utf-8"))
    existing_ids = {d["id"] for d in docs}
    new_docs = [build_doc(a) for a in ARTICLES if a["id"] not in existing_ids]
    docs.extend(new_docs)
    DOCS_PATH.write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Added {len(new_docs)} test documents. IDs: {[a['id'] for a in ARTICLES if a['id'] not in existing_ids]}")

    sources = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    if not any(s["source_id"] == "Bloomberg" for s in sources):
        sources.append(BLOOMBERG_ENTRY)
        SOURCES_PATH.write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Added Bloomberg to sources registry (trusted, prior_trust=0.85).")
    else:
        print("Bloomberg already in sources registry — skipped.")


if __name__ == "__main__":
    main()
