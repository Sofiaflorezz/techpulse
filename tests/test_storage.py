import json

from techpulse.ingestion.models import HackerNewsStory
from techpulse.storage import write_bronze_jsonl


def test_write_bronze_jsonl(tmp_path) -> None:
    story = HackerNewsStory.model_validate(
        {
            "id": 123,
            "title": "A Python story",
            "by": "alice",
            "time": 1700000000,
        }
    )

    output_path = write_bronze_jsonl([story], tmp_path)

    assert output_path.parent == tmp_path
    assert output_path.suffix == ".jsonl"

    with output_path.open("r", encoding="utf-8") as input_file:
        payload = json.loads(input_file.readline())

    assert payload["id"] == 123
    assert payload["title"] == "A Python story"
    assert payload["by"] == "alice"
