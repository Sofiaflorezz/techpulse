import asyncio
import logging
from pathlib import Path

import httpx
import typer

from techpulse.analytics import process_gold
from techpulse.ingestion.hackernews import fetch_new_stories
from techpulse.ingestion.models import HackerNewsStory
from techpulse.processing import process_bronze_jsonl
from techpulse.storage import write_bronze_jsonl

app = typer.Typer()
logger = logging.getLogger(__name__)


@app.callback()
def main() -> None:
    """TechPulse command-line interface."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def fetch_stories(limit: int) -> list[HackerNewsStory]:
    """Fetch stories and convert operational errors into CLI output."""
    if limit < 1:
        raise typer.BadParameter(
            "Limit must be greater than zero", param_hint="--limit"
        )

    try:
        return asyncio.run(fetch_new_stories(limit))
    except httpx.HTTPError as error:
        logger.error("Could not fetch Hacker News data: %s", error)
        raise typer.Exit(code=1) from error


@app.command()
def ingest(
    limit: int = 10,
    output: Path = Path("data/bronze"),
) -> None:
    """Fetch recent stories from Hacker News."""

    stories = fetch_stories(limit)
    output_path = write_bronze_jsonl(stories, output)

    for story in stories:
        print("-" * 60)
        print(f"ID: {story.id}")
        print(f"Title: {story.title}")
        print(f"Author: {story.author}")
        print(f"Type: {story.type}")

    print(f"\nBronze snapshot: {output_path}")


@app.command()
def process(
    bronze: Path = Path("data/bronze"),
    output: Path = Path("data/silver"),
) -> None:
    """Clean and deduplicate the Bronze data into Silver."""
    output_path = process_bronze_jsonl(bronze, output)
    print(f"Silver snapshot: {output_path}")


@app.command()
def gold(
    silver: Path = Path("data/silver"),
    output: Path = Path("data/gold"),
) -> None:
    """Aggregate Silver stories into Gold metrics."""
    summary, output_path = process_gold(silver, output)
    print(f"Story count: {summary.story_count}")
    print(f"Average score: {summary.average_score}")
    print(f"Gold snapshot: {output_path}")


@app.command()
def pipeline(
    limit: int = 10,
    bronze: Path = Path("data/bronze"),
    silver: Path = Path("data/silver"),
    gold_output: Path = Path("data/gold"),
) -> None:
    """Run the complete Hacker News data pipeline."""
    stories = fetch_stories(limit)
    bronze_path = write_bronze_jsonl(stories, bronze)
    print(f"Bronze snapshot: {bronze_path}")

    silver_path = process_bronze_jsonl(bronze, silver)
    print(f"Silver snapshot: {silver_path}")

    summary, gold_path = process_gold(silver, gold_output)
    print(f"Story count: {summary.story_count}")
    print(f"Average score: {summary.average_score}")
    print(f"Gold snapshot: {gold_path}")


if __name__ == "__main__":
    app()
