import asyncio
from types import SimpleNamespace

import pytest
from httpx import AsyncClient

from app.ai.client import gemini_client


class _FakeGeminiModels:
    def __init__(self, handler):
        self._handler = handler

    async def generate_content(self, **kwargs):
        return await self._handler(**kwargs)


class _FakeGeminiClient:
    def __init__(self, handler):
        self.aio = SimpleNamespace(models=_FakeGeminiModels(handler))


@pytest.mark.asyncio
async def test_chat_requires_auth_and_persists_clean_messages(client: AsyncClient, fan_token: str):
    unauth = await client.post("/api/matches/demo/chat", json={"text": "Great shot!"})
    assert unauth.status_code == 401

    ok = await client.post(
        "/api/matches/demo/chat",
        json={"text": "What a cover drive by Kohli!"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert ok.status_code == 201
    assert ok.json()["text"] == "What a cover drive by Kohli!"

    hist = await client.get("/api/matches/demo/chat")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 1


@pytest.mark.asyncio
async def test_chat_blocks_english_hindi_hinglish_abuse_and_xss(client: AsyncClient, fan_token: str):
    from app.services.rate_limiter import rate_limiter

    abusive_samples = [
        "You are a total asshole",
        "Tu bahut bada chutiya hai",
        "mc bc team playing badly",
        "f.u.c.k this umpire",
        "I will kill you",
        "<script>alert('xss')</script>",
    ]
    for msg in abusive_samples:
        rate_limiter.reset()
        res = await client.post(
            "/api/matches/demo/chat",
            json={"text": msg},
            headers={"Authorization": f"Bearer {fan_token}"},
        )
        assert res.status_code == 422, f"Expected 422 for {msg!r}, got {res.status_code}"

    # Verify none of the rejected messages were persisted
    hist = await client.get("/api/matches/demo/chat")
    assert hist.json()["messages"] == []


@pytest.mark.asyncio
async def test_chat_rate_limit_concurrent_safe(client: AsyncClient, fan_token: str):
    async def send_one(i: int):
        return await client.post(
            "/api/matches/demo/chat",
            json={"text": f"Come on India #{i}!"},
            headers={"Authorization": f"Bearer {fan_token}"},
        )

    responses = await asyncio.gather(*(send_one(i) for i in range(7)))
    codes = sorted(r.status_code for r in responses)
    assert codes.count(201) == 5
    assert codes.count(429) == 2


@pytest.mark.asyncio
async def test_chat_ai_moderation_and_outage_fallback(client: AsyncClient, fan_token: str):
    async def reject_handler(**_kwargs):
        return SimpleNamespace(
            text='{"allowed": false, "category": "harassment", "reason": "Targeted harassment"}'
        )

    gemini_client.set_override_client(_FakeGeminiClient(reject_handler))
    res = await client.post(
        "/api/matches/demo/chat",
        json={"text": "Nobody likes you loser"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert res.status_code == 422

    # Simulate Gemini outage -> deterministic filter still blocks Hindi/English abuse
    async def outage_handler(**_kwargs):
        raise RuntimeError("Gemini 503 outage")

    gemini_client.set_override_client(_FakeGeminiClient(outage_handler))
    abusive_outage = await client.post(
        "/api/matches/demo/chat",
        json={"text": "madarchod umpire"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert abusive_outage.status_code == 422

    clean_outage = await client.post(
        "/api/matches/demo/chat",
        json={"text": "Great yorker by Bumrah!"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert clean_outage.status_code == 201
