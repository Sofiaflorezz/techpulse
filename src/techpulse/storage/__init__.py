import json
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel


def write_bronze_jsonl(
    records: Iterable[BaseModel],
    destination: str | Path = "data/bronze",
    source: str = "hackernews",
) -> Path:
    """Write a JSON Lines snapshot to the Bronze data layer."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output_path = destination / f"{source}_{timestamp}.jsonl"

    with output_path.open("w", encoding="utf-8") as output:
        for record in records:
            payload = record.model_dump(mode="json", by_alias=True, exclude_none=True)
            output.write(json.dumps(payload, ensure_ascii=False))
            output.write("\n")

    return output_path
