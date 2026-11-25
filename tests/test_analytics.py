import json

from techpulse.analytics import process_gold


def test_process_gold_aggregates_stories(tmp_path) -> None:
    silver = tmp_path / "silver"
    gold = tmp_path / "gold"
    silver.mkdir()

    records = [
        {
            "id": 123,
            "title": "Python story",
            "by": "alice",
            "type": "story",
            "score": 40,
            "descendants": 8,
            "url": "https://example.com/python",
        },
        {
            "id": 456,
            "title": "Another story",
            "by": "alice",
            "type": "story",
            "score": 20,
            "descendants": 2,
            "url": "https://github.com/project",
        },
    ]
    with (silver / "snapshot.jsonl").open("w", encoding="utf-8") as output:
        for record in records:
            output.write(json.dumps(record) + "\n")

    summary, output_path = process_gold(silver, gold)

    assert summary.story_count == 2
    assert summary.average_score == 30
    assert summary.total_comments == 10
    assert summary.top_authors[0].author == "alice"
    assert summary.top_authors[0].story_count == 2
    assert output_path.exists()
