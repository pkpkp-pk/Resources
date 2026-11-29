import httpx
import pytest

from app import geocode


def fake_response(payload):
    return httpx.Response(200, json=payload, request=httpx.Request("GET", "https://x"))


def test_place_name_via_open_meteo(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return fake_response(
            {
                "results": [
                    {
                        "name": "Connaught Place",
                        "admin1": "Delhi",
                        "country_code": "IN",
                        "latitude": 28.63,
                        "longitude": 77.22,
                    }
                ]
            }
        )

    monkeypatch.setattr(geocode.httpx, "get", fake_get)
    result = geocode.resolve_area("Connaught Place")
    assert result == {"lat": 28.63, "lon": 77.22, "label": "Connaught Place, Delhi, IN"}
    assert calls == ["https://geocoding-api.open-meteo.com/v1/search"]


def test_pin_uses_nominatim_india_only(monkeypatch):
    seen = {}

    def fake_get(url, **kwargs):
        seen.update(kwargs.get("params", {}))
        return fake_response(
            [{"lat": "28.6139", "lon": "77.2090", "display_name": "New Delhi, India"}]
        )

    monkeypatch.setattr(geocode.httpx, "get", fake_get)
    result = geocode.resolve_area("110001")
    assert seen["countrycodes"] == "in"
    assert seen["q"] == "110001"
    assert result["lat"] == 28.6139


def test_fallback_to_nominatim_when_open_meteo_empty(monkeypatch):
    def fake_get(url, **kwargs):
        if "open-meteo" in url:
            return fake_response({"results": []})
        return fake_response([{"lat": "28.5", "lon": "77.3", "display_name": "Somewhere"}])

    monkeypatch.setattr(geocode.httpx, "get", fake_get)
    assert geocode.resolve_area("Somewhere")["lat"] == 28.5


def test_not_found_returns_none(monkeypatch):
    def fake_get(url, **kwargs):
        return fake_response([] if "nominatim" in url else {"results": []})

    monkeypatch.setattr(geocode.httpx, "get", fake_get)
    assert geocode.resolve_area("nowhere-special") is None


def test_all_upstreams_down_raises(monkeypatch):
    def fake_get(url, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(geocode.httpx, "get", fake_get)
    with pytest.raises(geocode.GeocodeError):
        geocode.resolve_area("Delhi")


def test_geo_endpoint(client, monkeypatch):
    monkeypatch.setattr(
        "app.routers.geo.resolve_area",
        lambda q: {"lat": 28.63, "lon": 77.22, "label": "Connaught Place"},
    )
    data = client.get("/v1/geo/resolve", params={"q": "Connaught Place"}).json()
    assert data["lat"] == 28.63
    monkeypatch.setattr("app.routers.geo.resolve_area", lambda q: None)
    assert client.get("/v1/geo/resolve", params={"q": "xyz"}).status_code == 404
