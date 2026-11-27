from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_served():
    response = client.get("/")
    assert response.status_code == 200
    assert '<canvas id="game"' in response.text


def test_game_files_are_revalidated_on_every_load():
    for path in ("/", "/js/main.js", "/style.css"):
        assert client.get(path).headers["cache-control"] == "no-cache"
