"""The built page is served beside the API."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import serve_web_page


def site(folder):
    api = FastAPI()

    @api.get("/api/health")
    def health():
        return {"status": "ok"}

    serve_web_page(api, folder)
    return TestClient(api)


def test_page_and_api_share_one_address(tmp_path):
    (tmp_path / "index.html").write_text("<h1>page</h1>", encoding="utf-8")
    client = site(tmp_path)

    assert "page" in client.get("/").text
    assert client.get("/api/health").json() == {"status": "ok"}


def test_no_page_until_it_is_built(tmp_path):
    client = site(tmp_path / "missing")

    assert client.get("/").status_code == 404
