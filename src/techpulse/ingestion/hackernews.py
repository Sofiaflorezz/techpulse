import asyncio
import logging
from typing import cast

import httpx

from techpulse.ingestion.models import HackerNewsStory

BASE_URL = "https://hacker-news.firebaseio.com/v0"
logger = logging.getLogger(__name__)


async def fetch_item(client: httpx.AsyncClient, item_id: int) -> HackerNewsStory | None:
    """Fetch a single Hacker News item by its ID."""
    url = f"{BASE_URL}/item/{item_id}.json"

    response = await client.get(url)
    response.raise_for_status()

    payload = cast(dict[str, object] | None, response.json())
    if payload is None:
        logger.warning("Hacker News item %s returned null", item_id)
        return None

    return HackerNewsStory.model_validate(payload)


async def fetch_new_stories(
    limit: int = 10,
    client: httpx.AsyncClient | None = None,
) -> list[HackerNewsStory]:
    """Fetch the latest Hacker News stories up to the specified limit."""
    if limit < 1:
        raise ValueError("Limit must be greater than zero")

    logger.info("Fetching up to %s Hacker News stories", limit)
    if client is not None:
        response = await client.get(f"{BASE_URL}/newstories.json")
        response.raise_for_status()

        story_ids = cast(list[int], response.json())[:limit]
        tasks = [fetch_item(client, item_id) for item_id in story_ids]
        results = await asyncio.gather(*tasks)
        stories = [item for item in results if item is not None]
        logger.info("Fetched %s valid Hacker News stories", len(stories))
        return stories

    async with httpx.AsyncClient(timeout=20.0) as owned_client:
        return await fetch_new_stories(limit, owned_client)
