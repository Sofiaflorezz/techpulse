import pytest

from techpulse.ingestion.hackernews import fetch_new_stories


@pytest.mark.asyncio
async def test_fetch_new_stories_rejects_zero_limit() -> None:
    with pytest.raises(ValueError):
        await fetch_new_stories(0)