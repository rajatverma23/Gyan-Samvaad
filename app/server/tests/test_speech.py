"""Voice, with a stand-in for the speech service."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import Device
from gyan_app import speech
from gyan_app.config import get_settings

WAV = b"RIFF....WAVEfake"


class FakeSpeech:
    def __init__(self):
        self.requests = []  # (path, language, body)
        self.status = 200
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                url = urlsplit(self.path)
                body = self.rfile.read(int(self.headers["Content-Length"]))
                if url.path == "/speak":
                    data = json.loads(body)
                    fake.requests.append((url.path, data["language"], data["text"]))
                    reply, kind = WAV, "audio/wav"
                else:
                    fake.requests.append((url.path, parse_qs(url.query)["language"][0], body))
                    reply, kind = json.dumps({"text": "शवासन कैसे करते हैं"}).encode(), "application/json"
                self.send_response(fake.status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(reply)))
                self.end_headers()
                self.wfile.write(reply)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def voice(client, monkeypatch):
    fake = FakeSpeech()
    monkeypatch.setenv("SPEECH_URL", fake.url)
    get_settings.cache_clear()
    speech.requests.clear()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


def ask(device, question="How to do Shavasana?", language="en"):
    response = device.post("/api/chat", json={"question": question, "language": language})
    assert response.status_code == 200, response.text
    return response.json()


def listen(device, reply):
    return device.post(f"/api/messages/{reply['message_id']}/speech")


def record(device, recording=b"some audio", language="hi"):
    return device.post(f"/api/speech/transcribe?language={language}", content=recording,
                        headers={"Content-Type": "audio/webm"})


def test_without_the_service_there_is_no_voice(client):
    assert client.get("/api/me").json()["speech"] is False
    assert record(client).status_code == 404
    assert listen(client, ask(client)).status_code == 404


def test_the_app_is_told_that_voice_is_on(client, voice):
    assert client.get("/api/me").json()["speech"] is True
    details = {"email": "asha@example.org", "password": "correct horse"}
    assert client.post("/api/auth/register", json=details).json()["me"]["speech"] is True


def test_a_recording_is_written_down(client, voice):
    response = record(client)

    assert response.json() == {"text": "शवासन कैसे करते हैं"}
    assert voice.requests == [("/transcribe", "hi", b"some audio")]


def test_bad_recordings(client, voice):
    assert record(client, b"").status_code == 422
    assert record(client, b"x" * (speech.MAX_BYTES + 1)).status_code == 413
    assert record(client, language="fr").status_code == 422
    assert voice.requests == []
    voice.status = 422
    assert record(client).status_code == 422


def test_an_answer_is_read_with_its_verse(client, voice, server):
    server.replies.append("Lie **flat** for 10 minutes.")
    reply = ask(client)

    response = listen(client, reply)

    assert response.content == WAV and response.headers["content-type"] == "audio/wav"
    assert response.headers["cache-control"] == "no-store"
    [(path, language, text)] = voice.requests
    assert (path, language) == ("/speak", "en")
    assert text.startswith("Lie flat for ten minutes. ") and "शवासनं" in text


def test_nothing_found_is_read_too(client, voice):
    reply = ask(client, "What is the capital of France?", "hi")

    assert listen(client, reply).status_code == 200
    [(_, language, text)] = voice.requests
    assert language == "hi" and text.startswith("क्षमा करें")


def test_only_the_asker_can_have_an_answer_read(client, voice):
    reply = ask(client)
    other = Device()

    assert listen(other, reply).status_code == 404
    ask(other)
    assert listen(other, reply).status_code == 404
    assert voice.requests == []


def test_a_failing_service(client, voice):
    reply = ask(client)
    voice.status = 500

    assert record(client).status_code == 503
    assert listen(client, reply).status_code == 503


def test_an_unreachable_service(client, voice, monkeypatch):
    monkeypatch.setenv("SPEECH_URL", "http://127.0.0.1:1")
    get_settings.cache_clear()

    assert record(client).status_code == 503


def test_voice_requests_are_limited(client, voice):
    for _ in range(speech.requests.limit):
        assert record(client).status_code == 200

    assert record(client).status_code == 429
    assert listen(client, ask(client)).status_code == 429


def test_a_signed_in_device_can_have_its_answers_read(client, voice):
    reply = ask(client)
    client.post("/api/auth/register", json={"email": "asha@example.org", "password": "correct horse",
                                            "keep_guest_chats": True})
    assert client.guest_token is None

    assert listen(client, reply).status_code == 200


def test_a_stolen_message_number_with_a_wrong_token(client, voice):
    reply = ask(client)

    assert client.post(f"/api/messages/{reply['message_id']}/speech",
                       headers={"X-Guest-Token": "not-a-token"}).status_code == 404
    assert voice.requests == []


def test_the_app_may_send_a_recording_from_its_web_view(client, voice):
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-guest-token,content-type"}
    response = client.options("/api/speech/transcribe?language=en", headers={"Origin": "tauri://localhost", **preflight})
    assert response.status_code == 200 and response.headers["access-control-allow-origin"] == "tauri://localhost"
    response = client.options("/api/speech/transcribe?language=en", headers={"Origin": "https://evil.example", **preflight})
    assert "access-control-allow-origin" not in response.headers
