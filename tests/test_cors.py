from httpx import ASGITransport, AsyncClient

from src.app import create_app
from src.core.config import settings


async def test_cors(monkeypatch):
    origin = "https://frontend.example.com"
    monkeypatch.setattr(settings, "cors_origins", [origin])
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "authorization,content-type",
    }
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        path = "/api/v1/users/1"
        allowed = await client.options(path, headers=headers)
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == origin

        denied = await client.options(
            path, headers={**headers, "Origin": "https://another.example.com"}
        )
        assert denied.status_code == 400
        assert "access-control-allow-origin" not in denied.headers

        unauthorized = await client.get(path, headers={"Origin": origin})
        assert unauthorized.status_code == 401
        assert unauthorized.headers["access-control-allow-origin"] == origin
