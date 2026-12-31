"""A1: the book name must not run into the reference link."""

import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy  # noqa: F401  (import before patch.dict, or it is dropped and reloaded)
import pytest

BACKEND = Path(__file__).resolve().parents[1] / "yoga_models" / "yoga_rag_app_no_mongo_ii_eng_hin_latest"

# The formatter needs no model, so the heavy imports are replaced while loading.
STUBS = {name: MagicMock() for name in ("torch", "transformers", "sentence_transformers", "faiss", "ddgs")}
with patch.dict(sys.modules, STUBS):
    spec = importlib.util.spec_from_file_location("rag_engine_yoga_sutras", BACKEND / "rag_engine_yoga_sutras.py")
    rag = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rag)

engine = object.__new__(rag.YogaSutraRAGEngine)  # skip __init__, which loads models

BOOKS = {
    "patanjali": ("Patanjali.jsonl", "Patanjali Yoga Sutra", "पतंजलि योग सूत्र"),
    "hatha": ("HathaYogaPradipika.jsonl", "Haṭha Yoga Pradīpikā", "हठ योग प्रदीपिका"),
}


def load(source):
    with open(BACKEND.parents[2] / "data" / BOOKS[source][0], encoding="utf-8") as f:
        return [{**engine._parse_yoga_entry(json.loads(line)), "source": source} for line in f if line.strip()]


@pytest.mark.parametrize("lang", ["English", "Hindi"])
@pytest.mark.parametrize("source", list(BOOKS))
def test_one_space_after_book_name(source, lang):
    book = BOOKS[source][2 if lang == "Hindi" else 1]
    label = "संदर्भ:" if lang == "Hindi" else "Reference:"
    entries = load(source)
    assert entries

    wrong = []
    for entry in entries:
        output = engine.format_yoga_response(entry, None, lang)
        line = output.split(f"\n{label}\n")[1].split("\n")[0]
        assert line.startswith(book), line
        rest = line[len(book):]
        if rest and not (rest.startswith(" ") and not rest.startswith("  ")):
            wrong.append(line)

    assert not wrong, f"{len(wrong)} of {len(entries)} reference lines, e.g. {wrong[0]!r}"
