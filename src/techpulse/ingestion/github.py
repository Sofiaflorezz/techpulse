from datetime import UTC, datetime, timedelta
from typing import cast

import httpx

from techpulse.ingestion.models import GithubRepository

BASE_URL = "https://api.github.com"


async def fetch_popular_repositories(
    limit: int = 10,
    days: int = 7,
    client: httpx.AsyncClient | None = None,
) -> list[GithubRepository]:
    """Fetch recently created GitHub repositories with the most stars."""
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100")
    if days < 1:
        raise ValueError("Days must be greater than zero")

    if client is None:
        async with httpx.AsyncClient(
            timeout=20.0,
            headers={"Accept": "application/vnd.github+json"},
        ) as owned_client:
            return await fetch_popular_repositories(limit, days, owned_client)

    since = datetime.now(UTC).date() - timedelta(days=days)
    response = await client.get(
        f"{BASE_URL}/search/repositories",
        params={
            "q": f"created:>={since.isoformat()}",
            "sort": "stars",
            "order": "desc",
            "per_page": limit,
        },
    )
    response.raise_for_status()

    payload = response.json()
    if not isinstance(payload, dict):
        raise TypeError("GitHub repository search response must be an object")
    items = payload.get("items")
    if not isinstance(items, list):
        raise TypeError("GitHub repository search response has no items list")
    return [GithubRepository.model_validate(item) for item in cast(list[object], items)]
