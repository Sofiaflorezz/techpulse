import json
from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from techpulse.ingestion.models import HackerNewsStory


class RankedAuthor(BaseModel):
    author: str
    story_count: int = Field(ge=0)


class RankedDomain(BaseModel):
    domain: str
    story_count: int = Field(ge=0)


class GoldSummary(BaseModel):
    generated_at: datetime
    story_count: int = Field(ge=0)
    average_score: float = Field(ge=0)
    total_comments: int = Field(ge=0)
    top_authors: list[RankedAuthor] = Field(default_factory=list)
    top_domains: list[RankedDomain] = Field(default_factory=list)


def process_gold(
    silver: str | Path = "data/silver",
    destination: str | Path = "data/gold",
) -> tuple[GoldSummary, Path]:
    """Aggregate Silver stories into a Gold summary snapshot."""
    silver = Path(silver)

    stories: list[HackerNewsStory] = []
    if silver.exists():
        for input_path in sorted(silver.glob("*.jsonl")):
            with input_path.open("r", encoding="utf-8") as input_file:
                for line in input_file:
                    if not line.strip():
                        continue
                    try:
                        payload = json.loads(line)
                        if isinstance(payload, dict):
                            stories.append(HackerNewsStory.model_validate(payload))
                    except (json.JSONDecodeError, ValueError):
                        continue

    return process_gold_stories(stories, destination)


def process_gold_stories(
    stories: Iterable[HackerNewsStory],
    destination: str | Path = "data/gold",
) -> tuple[GoldSummary, Path]:
    """Aggregate stories into a Gold summary snapshot."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)

    unique_stories = {story.id: story for story in stories}
    story_list = list(unique_stories.values())

    authors = Counter(story.author for story in story_list if story.author)
    domains = Counter(
        domain
        for story in story_list
        if (domain := urlparse(story.url).hostname if story.url else None)
    )

    story_count = len(story_list)
    summary = GoldSummary(
        generated_at=datetime.now(UTC),
        story_count=story_count,
        average_score=(
            round(sum(story.score for story in story_list) / story_count, 2)
            if story_count
            else 0
        ),
        total_comments=sum(story.descendants for story in story_list),
        top_authors=[
            RankedAuthor(author=author, story_count=count)
            for author, count in authors.most_common(10)
        ],
        top_domains=[
            RankedDomain(domain=domain, story_count=count)
            for domain, count in domains.most_common(10)
        ],
    )

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output_path = destination / f"hackernews_summary_{timestamp}.json"
    output_path.write_text(
        json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return summary, output_path
