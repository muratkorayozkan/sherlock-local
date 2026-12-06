from fastapi.testclient import TestClient

from sherlock_local.app import create_app
from sherlock_local import names


def test_turkish_name_yields_unique_ordered_handles():
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        response = client.post("/api/name-candidates", json={"name": "Işıl Çağla Yılmaz"})
        assert response.status_code == 200
        handles = response.json()["candidates"]
        assert handles[:3] == ["isilyilmaz", "isil.yilmaz", "isil_yilmaz"]
        assert "isilcaglayilmaz" in handles
        assert len(handles) == len(set(handles))
        assert response.json()["accented_candidates"][:2] == ["ışılyılmaz", "ışıl.yılmaz"]


def test_name_search_rejects_username_and_urls():
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        for name in ["deniz", "https://example.test/Deniz", "Deniz Yılmaz 34"]:
            assert client.post("/api/name-candidates", json={"name": name}).status_code == 422


def test_direct_github_search_uses_public_full_name_query(monkeypatch):
    class Response:
        status_code = 200

        def json(self):
            return {"items": [{"login": "torvalds"}, {"login": "//malformed"}]}

    def search(url, **kwargs):
        assert url == "https://api.github.com/search/users"
        assert kwargs["params"] == {"q": '"Linus Torvalds" in:fullname type:user', "per_page": 10}
        return Response()

    monkeypatch.setattr(names.requests, "get", search)
    with TestClient(create_app(), base_url="http://127.0.0.1:8765") as client:
        response = client.post("/api/github-name-search", json={"name": "Linus Torvalds"})
        assert response.status_code == 200
        assert response.json() == {"matches": ["torvalds"]}
