"""A5: the web UI's Docker image must declare the port it serves."""

import json
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "yoga-bot-web"


def test_declared_port_is_the_served_port():
    dockerfile = (WEB / "Dockerfile").read_text()
    command = json.loads(re.search(r"^CMD (\[.*\])$", dockerfile, re.M)[1])
    served = command[command.index("--port") + 1]
    default = re.search(r"^\s*PORT: int = (\d+)$", (WEB / "app" / "config.py").read_text(), re.M)[1]

    assert re.search(r"^ENV PORT=(\d+)$", dockerfile, re.M)[1] == served
    assert re.search(r"^EXPOSE (\d+)$", dockerfile, re.M)[1] == served
    assert default == served


def test_microphone_hint_uses_the_served_port():
    page = (WEB / "static" / "mic-test.html").read_text()
    assert re.findall(r"localhost:(\d+)", page) == ["8000"]
