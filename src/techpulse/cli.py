import asyncio

import typer

from techpulse.ingestion.hackernews import fetch_new_stories

app = typer.Typer()


@app.callback()
def main() -> None:
    """TechPulse command-line interface."""


@app.command()
def ingest(limit: int = 10) -> None:
    """Fetch recent stories from Hacker News."""

    stories = asyncio.run(fetch_new_stories(limit))

    for story in stories:
        print("-" * 60)
        print(f"ID: {story.get('id')}")
        print(f"Title: {story.get('title')}")
        print(f"Author: {story.get('by')}")
        print(f"Type: {story.get('type')}")


if __name__ == "__main__":
    app()