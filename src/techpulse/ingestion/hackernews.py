import asyncio
from typing import Any, cast

import httpx

BASE_URL = "https://hacker-news.firebaseio.com/v0"


async def fetch_item(
    client: httpx.AsyncClient,
    item_id: int
) -> dict[str, Any] | None:
    """Fetch a single Hacker News item by its ID."""
    url = f"{BASE_URL}/item/{item_id}.json"

    response = await client.get(url)
    response.raise_for_status()

    return cast(dict[str, Any] | None, response.json())


async def fetch_new_stories(limit: int = 10) -> list[dict[str, Any]]:
    """Fetch the latest Hacker News stories up to the specified limit."""
    if limit < 1:
        raise ValueError("Limit must be greater than zero")

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(f"{BASE_URL}/newstories.json")
        response.raise_for_status()

        story_ids = cast(list[int], response.json())[:limit]
        # Fetch all selected stories concurrently to reduce waiting time.
        tasks = [fetch_item(client, item_id) for item_id in story_ids]

        results = await asyncio.gather(*tasks)

        return [item for item in results if item is not None]