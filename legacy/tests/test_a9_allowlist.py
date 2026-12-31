"""A9: no built-in test replies, and the sender list is a setting."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
BOT = TESTS.parent / "yoga_whatsapp" / "krishisathi_whatsapp_bot-yogabot"

pytestmark = pytest.mark.skipif(
    not (BOT / "node_modules").exists() or not shutil.which("node"), reason="needs node_modules"
)

LISTED, OTHER = "910000000001@c.us", "910000000002@c.us"  # made-up numbers


def chat(folder, messages, allowed=None):
    """Send the messages to the bot, with ALLOWED_SENDERS set to `allowed` (None: not set)."""
    for name in ("Hin_F_Agri_000.txt", "Mar_F_Eng_Day11_018.txt"):
        (folder / name).write_text("x")
    env = {k: v for k, v in os.environ.items() if k != "ALLOWED_SENDERS"}
    if allowed is not None:
        env["ALLOWED_SENDERS"] = allowed
    result = subprocess.run(
        ["node", TESTS / "whatsapp_harness.js", BOT / "index_ii_eng_hin_latest.js", json.dumps(messages)],
        cwd=folder, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0 and result.stdout, result.stderr[-2000:]
    return json.loads(result.stdout)


def ask(sender):
    return [{"from": sender, "body": "eng"}, {"from": sender, "body": "a question"}]


def answered(replies):
    greeting, answer = replies
    return bool(greeting["sent"]) and answer["session"] is not None and "Answer to a question" in answer["sent"][0]


def ignored(replies):
    return all(not reply["sent"] and reply["session"] is None for reply in replies)


def test_testing_is_an_ordinary_message(tmp_path):
    _, reply = chat(tmp_path, ["eng", "testing"])
    assert reply["session"] is not None  # went to the backend
    assert "Answer to testing" in reply["sent"][0]
    assert not any("onion" in text or text == "<media>" for text in reply["sent"])


def test_everyone_is_answered_when_not_set(tmp_path):
    assert answered(chat(tmp_path, ask(OTHER)))


@pytest.mark.parametrize("allowed", [
    "910000000001",
    "910000000001@c.us",
    "+91 00000 00001",
    "910000000009,910000000001",
    "910000000009\n910000000001\n",
])
def test_only_listed_senders_are_answered(tmp_path, allowed):
    replies = chat(tmp_path, ask(LISTED) + ask(OTHER), allowed)
    assert answered(replies[:2])
    assert ignored(replies[2:])


def test_set_but_empty_answers_nobody(tmp_path):
    assert ignored(chat(tmp_path, ask(LISTED), ""))


def test_other_id_kinds_can_be_listed(tmp_path):
    assert answered(chat(tmp_path, ask("12345@lid"), "12345@lid"))


def test_bot_file_holds_no_phone_numbers():
    assert not re.search(r"\d{10,}@c\.us", (BOT / "index_ii_eng_hin_latest.js").read_text())
