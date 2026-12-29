def test_health_is_open_and_reports_region(visitor, monkeypatch):
    monkeypatch.setenv("VERCEL_REGION", "syd1")
    response = visitor.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "region": "syd1"}


def test_unknown_route_is_404(client):
    assert client.get("/api/nope").status_code == 404
