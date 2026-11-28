import httpx

HEADERS = {"X-Admin-Token": "dev-admin"}


def test_dependencies_requires_token(client):
    assert client.get("/v1/admin/dependencies").status_code == 403


def test_dependencies_report(client, monkeypatch):
    def fake_get(url, **kwargs):
        if "generativelanguage" in url:
            return httpx.Response(200, json={"name": "model"},
                                  request=httpx.Request("GET", url))
        if "open-meteo" in url:
            return httpx.Response(200, json={"current": {"temperature_2m": 18.0}},
                                  request=httpx.Request("GET", url))
        raise httpx.ConnectError("unexpected host")
    monkeypatch.setattr("app.routers.admin.httpx.get", fake_get)
    monkeypatch.setattr("app.routers.admin.settings.gemini_api_key", "test-key")

    data = client.get("/v1/admin/dependencies", headers=HEADERS).json()
    assert data["database"]["status"] == "ok"
    assert data["gemini"]["status"] == "ok"
    assert data["weather_open_meteo"]["status"] == "ok"
    assert "18.0" in data["weather_open_meteo"]["detail"]
    assert data["openaq"]["status"] == "not_configured"  # fixture provider in tests


def test_dependencies_gemini_not_configured(client, monkeypatch):
    monkeypatch.setattr("app.routers.admin.settings.gemini_api_key", None)
    monkeypatch.setattr("app.routers.admin.httpx.get",
                        lambda url, **kw: httpx.Response(200, json={"current": {"temperature_2m": 1}},
                                                         request=httpx.Request("GET", url)))
    data = client.get("/v1/admin/dependencies", headers=HEADERS).json()
    assert data["gemini"]["status"] == "not_configured"


def test_dependencies_down_service_reported_not_raised(client, monkeypatch):
    def fake_get(url, **kwargs):
        raise httpx.ConnectError("connection refused")
    monkeypatch.setattr("app.routers.admin.httpx.get", fake_get)
    monkeypatch.setattr("app.routers.admin.settings.gemini_api_key", "test-key")
    data = client.get("/v1/admin/dependencies", headers=HEADERS).json()
    assert data["gemini"]["status"] == "down"
    assert data["weather_open_meteo"]["status"] == "down"
    assert data["database"]["status"] == "ok"  # one failure does not hide others
