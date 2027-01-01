"""Recognising requests for a numbered verse."""

import json
import re

import pytest

from gyan_app import importer
from gyan_app.verses import parse_verse_request


@pytest.mark.parametrize("text, expected", [
    ("give me the 30th shloka of Hatha Yoga Pradipika", ("hatha", "30")),
    ("What is shloka 30?", ("hatha", "30")),
    ("shloka number 7 please", ("hatha", "7")),
    ("thirty first shloka", ("hatha", "31")),
    ("tell me sutra number 12 of Patanjali", ("patanjali", "1.12")),
    ("Patanjali Yoga Sutra 1.2", ("patanjali", "1.2")),
    ("the second sutra of the first chapter", ("patanjali", "1.2")),
    ("chapter 2 sutra 5", ("patanjali", "2.5")),
    ("10th shloka of chapter 3", ("hatha", "3.10")),
    ("verse 5 of Haṭha Yoga Pradīpikā", ("hatha", "5")),
    ("हठ योग प्रदीपिका का तीसवाँ श्लोक सुनाइए", ("hatha", "30")),
    ("पतंजलि का बारहवां सूत्र बताइए", ("patanjali", "1.12")),
    ("पांचवें श्लोक में क्या कहा है?", ("hatha", "5")),
    ("श्लोक ३० क्या है", ("hatha", "30")),
    ("30वें श्लोक का अर्थ", ("hatha", "30")),
])
def test_numbered_requests(text, expected):
    assert parse_verse_request(text) == expected


@pytest.mark.parametrize("text", [
    "What is Yoga?",
    "How many sutras are there in Patanjali Yoga Sutra?",
    "There are 196 sutras in the book",
    "Explain the yoga sutra 8 limbs",
    "verse 5",  # which book?
    "Which asana is described in this shloka?",
    "पतंजलि योग सूत्र क्या है?",
    "हठ योग प्रदीपिका में कितने श्लोक हैं?",
])
def test_other_questions(text):
    assert parse_verse_request(text) is None


@pytest.mark.parametrize("filename, book", [("Patanjali.jsonl", "patanjali"), ("HathaYogaPradipika.jsonl", "hatha")])
def test_every_stored_ordinal_question_is_recognised(filename, book):
    checked = 0
    for line in (importer.DATA / filename).read_text(encoding="utf-8").splitlines():
        raw = json.loads(line)
        if not re.match(r"What is the \S+ (sutra|shloka) in ", raw["Question"]):
            continue
        number = re.search(r"Number: ([\d.]+)\s*$", raw["Reference"])[1]
        for question in (raw["Question"], raw["Hindi_Question"]):
            assert parse_verse_request(question) == (book, number), question
        checked += 1
    assert checked >= 43
