import asyncio
import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import httpx
import psycopg
import typer

from techpulse.analytics import process_gold, process_gold_stories
from techpulse.ingestion.github import fetch_popular_repositories
from techpulse.ingestion.hackernews import fetch_new_stories
from techpulse.ingestion.models import GithubRepository, HackerNewsStory
from techpulse.observability import (
    PipelineRunMetadata,
    write_pipeline_run_metadata,
)
from techpulse.processing import process_bronze_jsonl
from techpulse.processing.github import process_github_bronze_jsonl
from techpulse.storage import write_bronze_jsonl
from techpulse.storage.github_postgres import (
    ensure_github_schema,
    sync_github_silver_to_postgres,
)
from techpulse.storage.postgres import (
    ensure_postgres_schema,
    load_postgres_stories,
    sync_silver_to_postgres,
)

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


def fetch_github_repositories(limit: int, days: int) -> list[GithubRepository]:
    """Fetch popular GitHub repositories and convert API errors into CLI output."""
    if not 1 <= limit <= 100:
        raise typer.BadParameter(
            "Limit must be between 1 and 100", param_hint="--limit"
        )
    if days < 1:
        raise typer.BadParameter("Days must be greater than zero", param_hint="--days")

    try:
        return asyncio.run(fetch_popular_repositories(limit, days))
    except (httpx.HTTPError, TypeError, ValueError) as error:
        logger.error("Could not fetch GitHub data: %s", error)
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
def github(
    limit: int = 10,
    days: int = 7,
    bronze: Path = Path("data/bronze/github"),
    silver: Path = Path("data/silver/github"),
) -> None:
    """Ingest popular recently created GitHub repositories into PostgreSQL."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise typer.BadParameter(
            "Set DATABASE_URL or run the command with Docker Compose",
            param_hint="DATABASE_URL",
        )

    repositories = fetch_github_repositories(limit, days)
    bronze_path = write_bronze_jsonl(repositories, bronze, source="github")
    silver_path = process_github_bronze_jsonl(bronze, silver)

    try:
        ensure_github_schema(database_url)
        records_upserted = sync_github_silver_to_postgres(silver_path, database_url)
    except psycopg.Error as error:
        logger.error("Could not persist GitHub data: %s", error)
        raise typer.Exit(code=1) from error

    print(f"Repositories fetched: {len(repositories)}")
    print(f"GitHub records upserted: {records_upserted}")
    print(f"Bronze snapshot: {bronze_path}")
    print(f"Silver snapshot: {silver_path}")


@app.command()
def pipeline(
    limit: int = 10,
    bronze: Path = Path("data/bronze"),
    silver: Path = Path("data/silver"),
    gold_output: Path = Path("data/gold"),
) -> None:
    """Run the complete Hacker News data pipeline."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise typer.BadParameter(
            "Set DATABASE_URL or run the pipeline with Docker Compose",
            param_hint="DATABASE_URL",
        )

    try:
        ensure_postgres_schema(database_url)
    except psycopg.Error as error:
        logger.error("Could not connect to PostgreSQL: %s", error)
        raise typer.Exit(code=1) from error

    started_at = datetime.now(UTC)
    start_time = perf_counter()

    stories = fetch_stories(limit)
    bronze_path = write_bronze_jsonl(stories, bronze)
    silver_path = process_bronze_jsonl(bronze, silver)

    try:
        silver_records_upserted = sync_silver_to_postgres(silver_path, database_url)
        database_stories = load_postgres_stories(database_url)
    except psycopg.Error as error:
        logger.error("Could not persist or load Hacker News data: %s", error)
        raise typer.Exit(code=1) from error

    summary, gold_path = process_gold_stories(database_stories, gold_output)
    completed_at = datetime.now(UTC)

    metadata = PipelineRunMetadata(
        run_id=started_at.strftime("%Y%m%dT%H%M%S%fZ"),
        started_at=started_at,
        completed_at=completed_at,
        duration_seconds=round(perf_counter() - start_time, 3),
        limit=limit,
        fetched_item_count=len(stories),
        silver_records_upserted=silver_records_upserted,
        cumulative_story_count=summary.story_count,
        bronze_snapshot=str(bronze_path),
        silver_snapshot=str(silver_path),
        gold_snapshot=str(gold_path),
    )
    metadata_path = write_pipeline_run_metadata(metadata, gold_output)

    logger.info(
        "Pipeline run %s completed: fetched_items=%s cumulative_stories=%s "
        "duration_seconds=%.3f",
        metadata.run_id,
        metadata.fetched_item_count,
        metadata.cumulative_story_count,
        metadata.duration_seconds,
    )
    print(f"Items fetched this run: {metadata.fetched_item_count}")
    print(f"Silver records upserted: {metadata.silver_records_upserted}")
    print(f"Cumulative story count: {summary.story_count}")
    print(f"Average score: {summary.average_score}")
    print(f"Duration (seconds): {metadata.duration_seconds:.3f}")
    print(f"Bronze snapshot: {bronze_path}")
    print(f"Silver snapshot: {silver_path}")
    print(f"Gold snapshot: {gold_path}")
    print(f"Run metadata: {metadata_path}")


if __name__ == "__main__":
    app()
