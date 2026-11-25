import json

from techpulse.processing import clean_story, process_bronze_jsonl


def test_clean_story_trims_text_and_normalizes_author() -> None:
    story = clean_story(
        {
            "id": 123,
            "title": "  A Python story  ",
            "by": "  alice  ",
            "time": 1700000000,
            "type": "story",
        }
    )

    assert story is not None
    assert story.title == "A Python story"
    assert story.author == "alice"


def test_process_bronze_jsonl_deduplicates_and_filters(tmp_path) -> None:
    bronze = tmp_path / "bronze"
    silver = tmp_path / "silver"
    bronze.mkdir()

    records = [
        {"id": 123, "title": "First", "by": "alice", "type": "story"},
        {"id": 123, "title": "Latest", "by": "bob", "type": "story"},
        {"id": 456, "title": "A comment", "type": "comment"},
        {"id": 0, "title": "Invalid", "type": "story"},
    ]
    with (bronze / "snapshot.jsonl").open("w", encoding="utf-8") as output:
        for record in records:
            output.write(json.dumps(record) + "\n")

    output_path = process_bronze_jsonl(bronze, silver)

    with output_path.open("r", encoding="utf-8") as input_file:
        payloads = [json.loads(line) for line in input_file if line.strip()]

    assert len(payloads) == 1
    assert payloads[0]["id"] == 123
    assert payloads[0]["title"] == "Latest"
    assert payloads[0]["by"] == "bob"
