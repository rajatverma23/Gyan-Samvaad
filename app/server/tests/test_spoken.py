"""The text that is read aloud."""

import pytest

from gyan_app.spoken import clean, number_words, spoken_text


@pytest.mark.parametrize("text, language, said", [
    ("7 and 30 poses", "en", "seven and thirty poses"),
    ("the 30th shloka, 12th sutra, 1st and 21st", "en", "the thirtieth shloka, twelfth sutra, first and twenty first"),
    ("Sutra 1.12 on page 101", "en", "Sutra one point twelve on page one hundred one"),
    ("2026", "en", "two thousand twenty six"),
    ("12वाँ सूत्र और ३० श्लोक", "hi", "बारहवाँ सूत्र और तीस श्लोक"),
    ("101 बार", "hi", "एक सौ एक बार"),
])
def test_numbers_become_words(text, language, said):
    assert number_words(text, language) == said


def test_links_and_marks_are_not_read():
    text = "**Shavasana** (see https://example.org/x) 🙏 helps.\n- Lie down\n1. Rest 10-15 minutes"

    assert clean(text, "en") == "Shavasana see helps. Lie down Rest ten to fifteen minutes"


def test_romanised_sanskrit_is_made_readable():
    assert clean("Haṭha Yoga Pradīpikā: Śavāsana, vṛtti, योग", "en") == "Hatha Yoga Pradipika: Shavasana, vritti, योग"


def test_the_verse_follows_the_answer():
    said = spoken_text("Lie on your back", "उत्तानं शववद्भूमौ शयनम् । शवासनम् ॥", "en")

    assert said == "Lie on your back. उत्तानं शववद्भूमौ शयनम्. शवासनम्."
    assert spoken_text("पीठ के बल लेटें।", None, "hi") == "पीठ के बल लेटें."
