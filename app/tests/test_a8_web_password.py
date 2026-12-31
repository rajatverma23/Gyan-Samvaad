"""A8: the bot's web page needs a password and stays on this machine by default."""

import base64
import json
import os
import select
import shutil
import subprocess
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
BOT = TESTS.parent / "yoga_whatsapp" / "krishisathi_whatsapp_bot-yogabot"
PASSWORD = "correct horse"

pytestmark = pytest.mark.skipif(
    not (BOT / "node_modules").exists() or not shutil.which("node"), reason="needs node_modules"
)

PAGE = "/whatsapp/"
FEED = "/whatsapp/socket.io/?EIO=4&transport=polling"
WEBSOCKET = "/whatsapp/socket.io/?EIO=4&transport=websocket"


@contextmanager
def web_page(folder, **settings):
    """Start the bot with these WEB_ settings; yield the address it asked for and the real port."""
    for name in ("Hin_F_Agri_000.txt", "Mar_F_Eng_Day11_018.txt"):
        (folder / name).write_text("x")
    env = {k: v for k, v in os.environ.items() if not k.startswith("WEB_")}
    process = subprocess.Popen(
        ["node", TESTS / "whatsapp_harness.js", BOT / "index_ii_eng_hin_latest.js", "[]"],
        cwd=folder, env={**env, "HARNESS_SERVE": "1", **settings},
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    )
    try:
        assert select.select([process.stdout], [], [], 30)[0], "the bot did not open its page"
        yield json.loads(process.stdout.readline())
    finally:
        process.kill()
        process.wait()


def status(port, path, password=None):
    headers = {}
    if password is not None:
        headers["Authorization"] = "Basic " + base64.b64encode(f"me:{password}".encode()).decode()
    if path == WEBSOCKET:
        headers.update({"Connection": "Upgrade", "Upgrade": "websocket", "Sec-WebSocket-Version": "13",
                        "Sec-WebSocket-Key": base64.b64encode(b"0123456789abcdef").decode()})
    connection = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request("GET", path, headers=headers)
        return connection.getresponse().status
    finally:
        connection.close()


ALLOWED = {PAGE: 200, FEED: 200, WEBSOCKET: 101}


@pytest.mark.parametrize("path", ALLOWED)
def test_password_is_required(tmp_path, path):
    with web_page(tmp_path, WEB_PASSWORD=PASSWORD) as web:
        assert status(web["port"], path) != ALLOWED[path]
        assert status(web["port"], path, "wrong") != ALLOWED[path]
        assert status(web["port"], path, "") != ALLOWED[path]
        assert status(web["port"], path, PASSWORD) == ALLOWED[path]


def test_browser_is_asked_for_the_password(tmp_path):
    with web_page(tmp_path, WEB_PASSWORD=PASSWORD) as web:
        assert status(web["port"], PAGE) == 401
        assert status(web["port"], PAGE + "index.html") == 401


def test_page_is_off_without_a_password(tmp_path):
    with web_page(tmp_path) as web:
        for path, allowed in ALLOWED.items():
            for password in (None, "", PASSWORD):
                assert status(web["port"], path, password) != allowed, (path, password)


@pytest.mark.parametrize("settings, host", [({}, "127.0.0.1"), ({"WEB_HOST": "0.0.0.0"}, "0.0.0.0")])
def test_listening_address(tmp_path, settings, host):
    with web_page(tmp_path, **settings) as web:
        assert web["asked"] == [3333, host]
