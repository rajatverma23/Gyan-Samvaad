"""Stand-ins for the embedding model and the model server."""

import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "bharatgenai/Param2-Embedding-1.4B"


class FakeModel:
    """The same text gets the same vector; different texts get unrelated ones."""

    def __init__(self):
        self.same_as = {}  # text: another text it should be found as

    def encode(self, texts, **options):
        return [[b - 127.5 for b in hashlib.sha512(self.same_as.get(t, t).encode()).digest()] for t in texts]


class FakeServer:
    """Answers like an OpenAI-style server and records what it was asked."""

    def __init__(self):
        self.requests = []
        self.replies = []  # each: text, or a full choice, or an HTTP status
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                fake.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                reply = fake.replies.pop(0) if fake.replies else "The model's answer."
                if isinstance(reply, int):
                    self.send_error(reply)
                    return
                choice = reply if isinstance(reply, dict) else {"message": {"content": reply}}
                body = json.dumps({"choices": [choice]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
