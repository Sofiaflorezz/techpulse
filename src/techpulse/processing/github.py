import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from techpulse.ingestion.models import GithubRepository


def clean_repository(payload: dict[str, object]) -> GithubRepository | None:
    """Validate and clean a GitHub repository record."""
    try:
        repository = GithubRepository.model_validate(payload)
    except ValidationError:
        return None

    repository.name = repository.name.strip()
    repository.full_name = repository.full_name.strip()
    if repository.description is not None:
        repository.description = repository.description.strip() or None
    if repository.language is not None:
        repository.language = repository.language.strip() or None
    if not repository.name or not repository.full_name:
        return None

    return repository


def process_github_bronze_jsonl(
    bronze: str | Path = "data/bronze/github",
    destination: str | Path = "data/silver/github",
) -> Path:
    """Validate, clean, and deduplicate GitHub Bronze snapshots."""
    bronze = Path(bronze)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)

    repositories_by_id: dict[int, GithubRepository] = {}
    if bronze.exists():
        for input_path in sorted(bronze.glob("*.jsonl")):
            with input_path.open("r", encoding="utf-8") as input_file:
                for line in input_file:
                    if not line.strip():
                        continue
                    try:
                        payload = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(payload, dict):
                        continue

                    repository = clean_repository(payload)
                    if repository is not None:
                        repositories_by_id[repository.id] = repository

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    output_path = destination / f"github_{timestamp}.jsonl"
    with output_path.open("w", encoding="utf-8") as output:
        for repository in sorted(repositories_by_id.values(), key=lambda item: item.id):
            payload = repository.model_dump(
                mode="json", by_alias=True, exclude_none=True
            )
            output.write(json.dumps(payload, ensure_ascii=False))
            output.write("\n")

    return output_path
