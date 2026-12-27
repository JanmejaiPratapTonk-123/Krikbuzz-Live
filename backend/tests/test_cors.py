import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app

PRODUCTION_ORIGIN = "https://krikbuzz-live-rho-swart.vercel.app"
LOCAL_ORIGIN = "http://localhost:5173"


def test_cors_origins_parse_comma_separated_values():
    defaults = Settings(_env_file=None)
    assert PRODUCTION_ORIGIN in defaults.cors_origin_list
    assert LOCAL_ORIGIN in defaults.cors_origin_list

    settings = Settings(
        cors_origins=(
            f" {PRODUCTION_ORIGIN}, {LOCAL_ORIGIN}, , http://127.0.0.1:5173 "
        )
    )

    assert settings.cors_origin_list == [
        PRODUCTION_ORIGIN,
        LOCAL_ORIGIN,
        "http://127.0.0.1:5173",
    ]


@pytest.mark.asyncio
async def test_cors_allowed_rest_preflight_and_authenticated_request(
    app_ctx, fan_token, monkeypatch
):
    origins = f"{PRODUCTION_ORIGIN},{LOCAL_ORIGIN},http://127.0.0.1:5173"
    settings = Settings(cors_origins=origins)
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    app = create_app()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        for origin in (PRODUCTION_ORIGIN, LOCAL_ORIGIN):
            response = await client.get(
                "/api/matches/demo", headers={"Origin": origin}
            )
            assert response.status_code == 200
            assert response.headers["access-control-allow-origin"] == origin
            assert response.headers["access-control-allow-credentials"] == "true"

        preflight = await client.options(
            "/api/matches/demo/predictions",
            headers={
                "Origin": PRODUCTION_ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == PRODUCTION_ORIGIN
        assert "authorization" in preflight.headers["access-control-allow-headers"].lower()
        assert "content-type" in preflight.headers["access-control-allow-headers"].lower()

        authenticated = await client.get(
            "/api/matches/demo/predictions/me",
            headers={
                "Origin": PRODUCTION_ORIGIN,
                "Authorization": f"Bearer {fan_token}",
            },
        )
        assert authenticated.status_code == 200
        assert authenticated.headers["access-control-allow-origin"] == PRODUCTION_ORIGIN


@pytest.mark.asyncio
async def test_cors_rejects_unconfigured_origin(app_ctx, monkeypatch):
    settings = Settings(cors_origins=f"{PRODUCTION_ORIGIN},{LOCAL_ORIGIN}")
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    app = create_app()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.get(
            "/api/matches/demo", headers={"Origin": "https://untrusted.example"}
        )
        assert response.status_code == 200
        assert "access-control-allow-origin" not in response.headers

        preflight = await client.options(
            "/api/matches/demo",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert preflight.status_code == 400
        assert "access-control-allow-origin" not in preflight.headers
