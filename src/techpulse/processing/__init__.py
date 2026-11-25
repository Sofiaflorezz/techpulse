import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from techpulse.ingestion.models import HackerNewsStory


def clean_story(payload: dict[str, object]) -> HackerNewsStory | None:
    """Validate and clean a raw Hacker News story."""
    try:
        story = HackerNewsStory.model_validate(payload)
    except ValidationError:
        return None

    if story.type != "story":
        return None
    if story.title is not None:
        story.title = story.title.strip() or None
    if story.author is not None:
        story.author = story.author.strip() or None
    if story.text is not None:
        story.text = story.text.strip() or None

    return story


def process_bronze_jsonl(
    bronze: str | Path = "data/bronze",
    destination: str | Path = "data/silver",
) -> Path:
    """Clean, validate, and deduplicate Bronze JSON Lines files."""
    bronze = Path(bronze)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)

    stories_by_id: dict[int, HackerNewsStory] = {}
    if bronze.exists():
        for input_path in sorted(bronze.glob("*.jsonl")):
            with input_path.open("r", encoding="utf-8") as input_file:
                for line in input_file:
                    if not line.strip():
                        continue
                    try:
                        payload = json.loads(line)
                        if not isinstance(payload, dict):
                            continue
                    except json.JSONDecodeError:
                        continue

                    story = clean_story(payload)
                    if story is not None:
                        stories_by_id[story.id] = story

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output_path = destination / f"hackernews_{timestamp}.jsonl"

    with output_path.open("w", encoding="utf-8") as output:
        for story in sorted(stories_by_id.values(), key=lambda item: item.id):
            payload = story.model_dump(mode="json", by_alias=True, exclude_none=True)
            output.write(json.dumps(payload, ensure_ascii=False))
            output.write("\n")

    return output_path
