"""What matters once the site is public: secure cookies, the question limit, no documentation pages."""

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

QUESTION = {"question": "What is Yoga?", "language": "en"}


def test_cookies_are_secure_over_https(client):
    browser = TestClient(app, base_url="https://yoga.example.org")

    assert "secure" in browser.post("/api/chat", json=QUESTION).headers["set-cookie"].lower()
    details = {"email": "asha@example.org", "password": "correct horse", "keep_guest_chats": False}
    assert "secure" in browser.post("/api/auth/register", json=details).headers["set-cookie"].lower()


def test_questions_from_one_address_are_limited(client, monkeypatch):
    monkeypatch.setenv("QUESTIONS_PER_MINUTE", "3")
    get_settings.cache_clear()

    for _ in range(3):
        assert client.post("/api/chat", json=QUESTION).status_code == 200
    assert client.post("/api/chat", json=QUESTION).status_code == 429
    assert TestClient(app, client=("10.0.0.9", 1234)).post("/api/chat", json=QUESTION).status_code == 200


def test_there_are_no_documentation_pages(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404
