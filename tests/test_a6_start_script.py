"""A6: `npm start` must run the bot's real entry file, and it must be able to load."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

BOT = Path(__file__).resolve().parents[1] / "yoga_whatsapp" / "krishisathi_whatsapp_bot-yogabot"
PACKAGE = json.loads((BOT / "package.json").read_text())
ENTRY = "index_ii_eng_hin_latest.js"


def test_scripts_point_to_the_bot():
    assert PACKAGE["main"] == ENTRY
    assert PACKAGE["scripts"]["start"] == f"node {ENTRY}"
    assert PACKAGE["scripts"]["dev"] == f"NODE_ENV=development node {ENTRY}"
    assert (BOT / ENTRY).exists()


@pytest.mark.skipif(not (BOT / "node_modules").exists() or not shutil.which("node"), reason="needs node_modules")
def test_every_required_library_loads():
    """Only loads the libraries. The bot itself is not run: it would sign in to WhatsApp."""
    names = sorted(set(re.findall(r"require\(['\"]([^'\".][^'\"]*)['\"]\)", (BOT / ENTRY).read_text())))
    assert names

    script = "for (const name of process.argv.slice(1)) { try { require(name) } catch (e) " \
             "{ console.log(name, e.code || e.message) } } process.exit(0)"
    result = subprocess.run(["node", "-e", script, *names], cwd=BOT, capture_output=True, text=True, timeout=60)

    assert result.returncode == 0, result.stderr
    assert result.stdout == "", f"cannot load: {result.stdout}"
