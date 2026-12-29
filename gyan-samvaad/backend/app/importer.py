"""Import the two question files into the database and embed the questions.

    python -m app.importer
    python -m app.importer --models BAAI/bge-m3 bharatgenai/Param2-Embedding-1.4B

It can be run again: only new and changed data is written, and entries an admin has edited are left alone.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine
from app.embeddings import Embedder
from app.models import Embedding, Entry, Source
from app.references import parse_reference

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "yoga_models" / "yoga_rag_app_no_mongo_ii_eng_hin_latest" / "data"
CORRECTIONS = ROOT / "docs" / "hatha_references_to_fix.csv"  # corrections for the Haṭha file

FILES = {"patanjali": "Patanjali.jsonl", "hatha": "HathaYogaPradipika.jsonl"}
# code: English name, Hindi name, what a verse is called
SOURCES = {
    "patanjali": ("Patañjali Yoga Sūtra", "पतंजलि योग सूत्र", "sutra"),
    "hatha": ("Haṭha Yoga Pradīpikā", "हठ योग प्रदीपिका", "shloka"),
    "general": ("General yoga", "सामान्य योग", None),
}
# The manuscript link of the Patanjali book: Haṭha-file entries that carry it belong to Patanjali
PATANJALI_MANUSCRIPT = "2d6a454c-ee2c-4ee8-8093-e98e392ccb2e"
# Some entries hold the old bot's apology instead of an answer. They are imported as inactive.
NO_ANSWER = "I couldn't find relevant information for your question"


def clean(value: str | None) -> str | None:
    """The files use "" and "-" for nothing."""
    value = (value or "").strip()
    return None if value in ("", "-") else value


def read_corrections(path: Path) -> dict[str, dict[str, str]]:
    """What was typed into the corrected_ columns, by id in the Haṭha file."""
    if not path.exists():
        return {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {
            row["id"].strip(): {
                "link": row.get("corrected_link") or "",
                "page": row.get("corrected_page") or "",
                "verse": row.get("corrected_shloka") or "",
            }
            for row in csv.DictReader(f)
        }


def read_records(data: Path, corrections: Path) -> list[dict]:
    """The entries of both files as column values, plus `source`: the code of the book."""
    fixes = read_corrections(corrections)
    records = {}
    for origin, filename in FILES.items():
        with open(data / filename, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                raw = json.loads(line)
                # "hatha:134" stays the same even when the entry's book changes
                external_id = f"{origin}:{raw['id']}"
                if external_id in records:
                    raise ValueError(f"{filename} has id {raw['id']} twice")

                fix = fixes.get(str(raw["id"]), {}) if origin == "hatha" else {}
                reference = parse_reference(raw.get("Reference") or "", **fix)

                source = origin
                if origin == "hatha":
                    if PATANJALI_MANUSCRIPT in (reference.url or ""):
                        source = "patanjali"
                    elif not clean(raw.get("Book_Name")) and not reference.url:
                        source = "general"

                records[external_id] = {
                    "source": source,
                    "external_id": external_id,
                    "entry_type": clean(raw.get("question_type")) or "",
                    "question_en": raw["Question"].strip(),
                    "question_hi": clean(raw.get("Hindi_Question")),
                    "answer_en": raw["Answer"].strip(),
                    "answer_hi": clean(raw.get("Hindi_Answer")),
                    "sanskrit": clean(raw.get("Sanskrit")),
                    "sanskrit_romanised": clean(raw.get("Romanised_Sanskrit")),
                    "reference_raw": (raw.get("Reference") or "").strip(),
                    "reference_url": reference.url,
                    "page_number": reference.page,
                    "verse_number": reference.verse,
                    "reference_problem": reference.problem,
                    "active": NO_ANSWER not in raw["Answer"],
                }
    return list(records.values())


def source_ids(session: Session) -> dict[str, int]:
    """Add the books that are missing."""
    sources = {source.code: source for source in session.scalars(select(Source))}
    for code, (name_en, name_hi, verse_label) in SOURCES.items():
        if code not in sources:
            sources[code] = Source(code=code, name_en=name_en, name_hi=name_hi, verse_label=verse_label)
            session.add(sources[code])
    session.flush()
    return {code: source.id for code, source in sources.items()}


def import_entries(session: Session, records: list[dict]) -> Counter:
    ids = source_ids(session)
    # Entries added by an admin have no external_id and are never touched
    existing = {e.external_id: e for e in session.scalars(select(Entry).where(Entry.external_id.is_not(None)))}
    counts = Counter()
    for record in records:
        values = {k: v for k, v in record.items() if k != "source"}
        values["source_id"] = ids[record["source"]]
        entry = existing.pop(record["external_id"], None)
        if entry is None:
            session.add(Entry(**values))
            counts["added"] += 1
        elif entry.edited_at:
            counts["kept (edited by an admin)"] += 1
        elif changed := {k: v for k, v in values.items() if getattr(entry, k) != v}:
            for column, value in changed.items():
                setattr(entry, column, value)
            counts["updated"] += 1
        else:
            counts["unchanged"] += 1
    if existing:
        counts["no longer in the files (kept)"] = len(existing)
    if unanswered := sum(not record["active"] for record in records):
        counts["without an answer in the files (not searched)"] = unanswered
    session.flush()
    return counts


def embed_entries(session: Session, embedder: Embedder, entry_ids: list[int] | None = None) -> int:
    """Make the vectors that are missing or out of date, of all entries or those given. Returns how many."""
    entries = select(Entry)
    vectors_made = select(Embedding).where(Embedding.model == embedder.name)
    if entry_ids is not None:
        entries = entries.where(Entry.id.in_(entry_ids))
        vectors_made = vectors_made.where(Embedding.entry_id.in_(entry_ids))
    wanted = {}
    for entry in session.scalars(entries):
        for language, question in (("en", entry.question_en), ("hi", entry.question_hi)):
            if question:
                wanted[entry.id, language] = question
    existing = {(e.entry_id, e.language): e for e in session.scalars(vectors_made)}
    for key, row in existing.items():
        if key not in wanted:
            session.delete(row)

    stale = [
        key for key, question in wanted.items()
        if key not in existing or existing[key].text_hash != embedder.fingerprint(question)
    ]
    if stale:
        vectors = embedder.embed_documents([wanted[key] for key in stale])
        for key, vector in zip(stale, vectors, strict=True):
            row = existing.get(key)
            if row is None:
                row = Embedding(entry_id=key[0], language=key[1], model=embedder.name)
                session.add(row)
            row.text_hash = embedder.fingerprint(wanted[key])
            row.embedding = vector
    session.flush()
    return len(stale)


def run(session: Session, embedders: list[Embedder], data: Path = DATA, corrections: Path = CORRECTIONS):
    """Import and embed in one transaction. Returns (entry counts, vectors made by model)."""
    counts = import_entries(session, read_records(data, corrections))
    made = {embedder.name: embed_entries(session, embedder) for embedder in embedders}
    session.commit()
    return counts, made


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DATA, help="folder with the two .jsonl files")
    parser.add_argument("--corrections", type=Path, default=CORRECTIONS)
    parser.add_argument("--models", nargs="+", default=[get_settings().embed_model], help="embedding models to use")
    args = parser.parse_args()

    embedders = [Embedder(name) for name in args.models]
    with Session(get_engine()) as session:
        counts, made = run(session, embedders, args.data, args.corrections)
    for what, count in counts.items():
        print(f"{count:4d}  entries {what}")
    for model, count in made.items():
        print(f"{count:4d}  vectors made with {model}")


if __name__ == "__main__":
    main()
