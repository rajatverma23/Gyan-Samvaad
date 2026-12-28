"""The import of the question files, with a stand-in for the embedding model."""

import csv
import hashlib
import importlib.util
import json
import shutil
from collections import Counter
from datetime import datetime, timezone

import pytest
from alembic import command
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import importer
from app.db import get_engine
from app.embeddings import Embedder
from app.models import Embedding, Entry, Source
from app.references import parse_reference
from app.search import nearest
from tools.compare_embeddings import best_threshold

BGE = "BAAI/bge-m3"
PARAM = "bharatgenai/Param2-Embedding-1.4B"
NO_ANSWER = "without an answer in the files (not searched)"
LINK = "https://gyanbharatam.com/manuscript/view?id=9f06fbc7-3682-4966-8d7c-8fb86aaa0275"


class FakeModel:
    """Gives each text its own vector and remembers how it was asked."""

    def __init__(self):
        self.calls = []

    def encode(self, texts, **options):
        self.calls.append((list(texts), options))
        return [[b - 127.5 for b in hashlib.sha256(t.encode()).digest()[:8]] for t in texts]


def fake(name=BGE):
    return Embedder(name, model=FakeModel())


@pytest.fixture
def session(migrations):
    command.upgrade(migrations, "head")
    with Session(get_engine()) as session:
        yield session


@pytest.fixture
def corrections(tmp_path):
    """The sheet as first exported, not the tracked one, which gets filled in over time."""
    spec = importlib.util.spec_from_file_location("export_tool", importer.ROOT / "tools" / "export_bad_references.py")
    export_tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(export_tool)
    path = tmp_path / "fixes.csv"
    export_tool.export(output=path)
    return path


@pytest.fixture
def data(tmp_path):
    """A copy of the question files that a test may change."""
    return shutil.copytree(importer.DATA, tmp_path / "data")


def fill(corrections, entry_id, **values):
    with open(corrections, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    next(r for r in rows if r["id"] == entry_id).update(values)
    with open(corrections, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def change(data, filename, entry_id, **values):
    path = data / filename
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    next(r for r in rows if r["id"] == entry_id).update(values)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


def entry(session, external_id):
    return session.scalar(select(Entry).where(Entry.external_id == external_id))


def book(session, entry):
    return session.get(Source, entry.source_id).code


def per_book(session):
    rows = session.execute(select(Source.code, func.count()).join(Entry).group_by(Source.code))
    return dict(rows.all())


def test_reference_parts():
    full = parse_reference(f"{LINK} Page Number: 6 Sutra Number: 28-29")
    assert (full.url, full.page, full.verse, full.problem) == (LINK, "6", "28-29", None)
    dashes = parse_reference(f"{LINK} Page Number: - Sutra Number: -")
    assert (dashes.url, dashes.page, dashes.verse, dashes.problem) == (LINK, None, None, None)
    spaced = parse_reference(LINK.replace("-4966", " 4966") + " Page Number: 7 Sutra Number: 1.1")
    assert (spaced.url, spaced.page, spaced.verse, spaced.problem) == (None, "7", "1.1", "broken link")
    assert parse_reference("Page Number:  Sutra Number:").problem == "no link"
    fixed = parse_reference("Page Number:  Sutra Number:", link=f" {LINK} ", page="3", verse="4")
    assert (fixed.url, fixed.page, fixed.verse, fixed.problem) == (LINK, "3", "4", None)


def test_import_files_every_entry(session, corrections):
    counts, made = importer.run(session, [fake(BGE), fake(PARAM)], corrections=corrections)

    assert counts == Counter({"added": 233, NO_ANSWER: 48})
    assert made == {BGE: 465, PARAM: 465}
    assert per_book(session) == {"patanjali": 48, "hatha": 137, "general": 48}
    languages = session.execute(
        select(Embedding.language, func.count()).where(Embedding.model == BGE).group_by(Embedding.language)
    )
    assert dict(languages.all()) == {"en": 233, "hi": 232}
    assert session.scalar(select(func.count()).where(Entry.reference_url == LINK)) == 137
    assert session.scalar(select(func.count()).where(Entry.reference_problem == "no link")) == 48
    assert session.scalar(select(func.count()).where(Entry.reference_problem.is_not(None))) == 48

    spaced = entry(session, "hatha:1")
    assert spaced.reference_url == LINK and " 4966" in spaced.reference_raw  # the original is kept
    assert (spaced.page_number, spaced.verse_number) == ("7", "34")
    inactive = session.scalars(select(Entry).where(Entry.active.is_(False))).all()
    assert len(inactive) == 48 and {book(session, e) for e in inactive} == {"general"}
    moved = entry(session, "hatha:183")
    assert book(session, moved) == "patanjali" and moved.sanskrit is None and moved.page_number is None


def test_without_corrections_broken_links_are_flagged(session, tmp_path):
    importer.run(session, [], corrections=tmp_path / "none.csv")

    assert per_book(session) == {"patanjali": 48, "hatha": 137, "general": 48}
    broken = entry(session, "hatha:1")
    assert (broken.reference_url, broken.reference_problem) == (None, "broken link")


def test_general_entry_moves_to_hatha_when_its_link_is_filled_in(session, corrections):
    importer.run(session, [fake()], corrections=corrections)
    assert book(session, entry(session, "hatha:134")) == "general"
    fill(corrections, "134", corrected_link=LINK, corrected_page="9", corrected_shloka="2")

    counts, made = importer.run(session, [fake()], corrections=corrections)

    moved = entry(session, "hatha:134")
    assert (book(session, moved), moved.page_number, moved.verse_number, moved.reference_problem) == (
        "hatha", "9", "2", None)
    assert counts == Counter({"updated": 1, "unchanged": 232, NO_ANSWER: 48}) and made == {BGE: 0}


def test_second_run_changes_nothing(session, corrections):
    importer.run(session, [fake()], corrections=corrections)

    counts, made = importer.run(session, [fake()], corrections=corrections)

    assert counts == Counter({"unchanged": 233, NO_ANSWER: 48})
    assert made == {BGE: 0}


def test_only_a_changed_question_is_embedded_again(session, corrections, data):
    importer.run(session, [fake()], data, corrections)
    change(data, "Patanjali.jsonl", 3, Question="What does yoga mean?")
    model = FakeModel()

    counts, made = importer.run(session, [Embedder(BGE, model=model)], data, corrections)

    assert counts == Counter({"updated": 1, "unchanged": 232, NO_ANSWER: 48}) and made == {BGE: 1}
    assert [texts for texts, _ in model.calls] == [["What does yoga mean?"]]


def test_admin_edits_are_not_overwritten(session, corrections, data):
    importer.run(session, [fake()], data, corrections)
    edited = entry(session, "patanjali:3")
    edited.question_en, edited.edited_at = "Edited by an admin?", datetime.now(timezone.utc)
    edited.question_hi = None
    session.commit()

    counts, made = importer.run(session, [fake()], data, corrections)

    assert counts["kept (edited by an admin)"] == 1 and counts["unchanged"] == 232
    assert entry(session, "patanjali:3").question_en == "Edited by an admin?"
    assert made == {BGE: 1}  # the new English text
    assert session.scalar(select(func.count()).where(Embedding.entry_id == edited.id)) == 1  # Hindi one removed


def test_entry_gone_from_the_file_is_kept(session, corrections, data):
    importer.run(session, [], data, corrections)
    path = data / "Patanjali.jsonl"
    path.write_text("".join(path.read_text(encoding="utf-8").splitlines(True)[1:]), encoding="utf-8")

    counts, _ = importer.run(session, [], data, corrections)

    assert counts["no longer in the files (kept)"] == 1
    assert entry(session, "patanjali:1") is not None


def test_failed_embedding_leaves_the_database_unchanged(session, corrections):
    class Broken(FakeModel):
        def encode(self, texts, **options):
            raise RuntimeError("model failed")

    with pytest.raises(RuntimeError):
        importer.run(session, [Embedder(BGE, model=Broken())], corrections=corrections)
    session.rollback()
    assert session.scalar(select(func.count()).select_from(Entry)) == 0


def test_only_param2_queries_get_the_instruction():
    for name, prompt in ((BGE, None), (PARAM, "query")):
        model = FakeModel()
        embedder = Embedder(name, model=model)
        embedder.embed_documents(["stored"])
        embedder.embed_queries(["asked"])
        assert [options.get("prompt_name") for _, options in model.calls] == [None, prompt]


def test_unknown_model_is_refused():
    with pytest.raises(ValueError):
        Embedder("someone/unread-model")


def test_search_finds_the_closest_entry(session, corrections):
    embedder = fake()
    importer.run(session, [embedder], corrections=corrections)
    [vector] = embedder.embed_queries(["What is the first sutra in Patanjali Yoga Sutra?"])

    (first, score), *_ = nearest(session, BGE, vector)

    assert first.external_id == "patanjali:1" and score == pytest.approx(1)


def test_best_threshold_separates_right_from_wrong():
    threshold, right = best_threshold([(0.9, True), (0.8, True), (0.6, False), (0.4, False)])
    assert 0.6 < threshold < 0.8 and right == 4
