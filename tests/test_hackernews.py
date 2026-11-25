import httpx
import pytest
from pydantic import ValidationError

from techpulse.ingestion.hackernews import BASE_URL, fetch_item, fetch_new_stories
from techpulse.ingestion.models import HackerNewsStory


@pytest.mark.asyncio
async def test_fetch_new_stories_rejects_zero_limit() -> None:
    with pytest.raises(ValueError):
        await fetch_new_stories(0)


def test_hackernews_story_normalizes_api_fields() -> None:
    story = HackerNewsStory.model_validate(
        {
            "id": 123,
            "title": "A Python story",
            "by": "alice",
            "time": 1700000000,
            "type": "story",
            "score": 42,
        }
    )

    assert story.id == 123
    assert story.author == "alice"
    assert story.created_at is not None
    assert story.created_at.timestamp() == 1700000000
    assert story.score == 42


def test_hackernews_story_rejects_invalid_id() -> None:
    with pytest.raises(ValidationError):
        HackerNewsStory.model_validate({"id": 0, "title": "Invalid"})


@pytest.mark.asyncio
async def test_fetch_new_stories_with_mock_transport() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url == httpx.URL(f"{BASE_URL}/newstories.json"):
            return httpx.Response(200, json=[123, 456, 789])
        if request.url == httpx.URL(f"{BASE_URL}/item/123.json"):
            return httpx.Response(
                200,
                json={"id": 123, "title": "First", "by": "alice", "type": "story"},
            )
        if request.url == httpx.URL(f"{BASE_URL}/item/456.json"):
            return httpx.Response(200, text="null")
        if request.url == httpx.URL(f"{BASE_URL}/item/789.json"):
            return httpx.Response(
                200,
                json={"id": 789, "title": "Third", "by": "carol", "type": "story"},
            )
        return httpx.Response(404)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
    ) as client:
        stories = await fetch_new_stories(3, client)

    assert [story.id for story in stories] == [123, 789]


@pytest.mark.asyncio
async def test_fetch_item_returns_none_for_missing_item() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="null")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
    ) as client:
        item = await fetch_item(client, 999)

    assert item is None


@pytest.mark.asyncio
async def test_fetch_new_stories_raises_http_status_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await fetch_new_stories(3, client)
