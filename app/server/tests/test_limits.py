"""The app server refuses request bodies that are too large, as no web server stands in front of it."""

from gyan_app.main import MAX_REQUEST_BYTES


def test_a_body_that_says_it_is_too_large_is_refused(client):
    reply = client.post("/api/chat", content=b"x" * (MAX_REQUEST_BYTES + 1), headers={"Content-Type": "application/json"})
    assert reply.status_code == 413
    assert reply.json() == {"detail": "The request is too large."}


def test_a_body_sent_in_pieces_is_counted(client):
    def pieces():
        for _ in range(7):
            yield b"x" * 1_000_000

    reply = client.post("/api/chat", content=pieces(), headers={"Content-Type": "application/json"})
    assert reply.status_code == 413


def test_a_usual_question_is_answered(client):
    reply = client.post("/api/chat", json={"question": "What is yoga?", "language": "en"})
    assert reply.status_code == 200
