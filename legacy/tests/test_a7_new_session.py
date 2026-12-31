"""A7: WhatsApp menu option 1 must start a new session."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
BOT = TESTS.parent / "yoga_whatsapp" / "krishisathi_whatsapp_bot-yogabot"

pytestmark = pytest.mark.skipif(
    not (BOT / "node_modules").exists() or not shutil.which("node"), reason="needs node_modules"
)

TEXT = {
    "eng": {"option": "Start New Session", "no_history": "No history available"},
    "hin": {"option": "नया सत्र शुरू करें", "no_history": "कोई इतिहास उपलब्ध नहीं"},
}


def chat(folder, *messages):
    """Send the messages to the bot, started in an empty folder."""
    for name in ("Hin_F_Agri_000.txt", "Mar_F_Eng_Day11_018.txt"):  # voice samples it reads at start
        (folder / name).write_text("x")
    result = subprocess.run(
        ["node", TESTS / "whatsapp_harness.js", BOT / "index_ii_eng_hin_latest.js", json.dumps(messages)],
        cwd=folder, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


@pytest.mark.parametrize("lang", ["eng", "hin"])
def test_option_1_starts_a_new_session(tmp_path, lang):
    _, first, before, chosen, greeting, after, second = chat(
        tmp_path, lang, "first question", "2", "1", lang, "2", "second question"
    )

    assert "first question" in before["sent"][0]  # history works before option 1
    assert "Choose Language" in chosen["sent"][0]
    assert "👉 Type *M* for Main Menu" in greeting["sent"][0]
    assert TEXT[lang]["no_history"] in after["sent"][0]
    assert first["session"] and second["session"]
    assert first["session"] != second["session"]


@pytest.mark.parametrize("lang", ["eng", "hin"])
def test_option_name_works_too(tmp_path, lang):
    _, reply = chat(tmp_path, lang, TEXT[lang]["option"])
    assert reply["session"] is None  # not sent to the backend as a question
    assert "Choose Language" in reply["sent"][0]
