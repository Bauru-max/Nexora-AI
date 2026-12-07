import asyncio

import httpx
import pytest

from app.main import app


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/health", {"status": "ok"}),
        (
            "/api/v1/status",
            {
                "status": "operational",
                "product": "Nexora AI",
                "module": "Nexora Discovery",
                "version": "0.1",
                "environment": "development",
            },
        ),
    ],
)
def test_status_contract(path: str, expected: dict[str, str]) -> None:
    async def request() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            return await client.get(path)

    response = asyncio.run(request())

    assert response.status_code == 200
    assert response.json() == expected
