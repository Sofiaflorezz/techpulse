from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field


class PipelineRunMetadata(BaseModel):
    run_id: str
    started_at: datetime
    completed_at: datetime
    duration_seconds: float = Field(ge=0)
    limit: int = Field(ge=1)
    fetched_item_count: int = Field(ge=0)
    silver_records_upserted: int = Field(ge=0)
    cumulative_story_count: int = Field(ge=0)
    bronze_snapshot: str
    silver_snapshot: str
    gold_snapshot: str


def write_pipeline_run_metadata(
    metadata: PipelineRunMetadata,
    destination: str | Path,
) -> Path:
    """Write metadata for one successful pipeline run."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)

    output_path = destination / f"hackernews_run_{metadata.run_id}.json"
    output_path.write_text(metadata.model_dump_json(indent=2), encoding="utf-8")
    return output_path
