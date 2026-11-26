import json

from techpulse.processing.github import process_github_bronze_jsonl

REPOSITORY = {
    "id": 123,
    "name": "techpulse",
    "full_name": "example/techpulse",
    "description": "A data project",
    "html_url": "https://github.com/example/techpulse",
    "created_at": "2026-11-20T12:00:00Z",
    "updated_at": "2026-11-21T12:00:00Z",
    "stargazers_count": 50,
    "forks_count": 8,
    "open_issues_count": 2,
    "language": "Python",
    "topics": ["data-engineering"],
}


def test_process_github_bronze_jsonl_cleans_and_deduplicates(tmp_path) -> None:
    bronze = tmp_path / "bronze"
    silver = tmp_path / "silver"
    bronze.mkdir()
    (bronze / "snapshot.jsonl").write_text(
        "\n".join(
            [
                json.dumps({**REPOSITORY, "name": "  techpulse  "}),
                json.dumps({**REPOSITORY, "description": " Latest description "}),
                json.dumps({**REPOSITORY, "id": 0}),
                "malformed JSON",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    output_path = process_github_bronze_jsonl(bronze, silver)

    records = [
        json.loads(line)
        for line in output_path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 1
    assert records[0]["name"] == "techpulse"
    assert records[0]["description"] == "Latest description"
    assert records[0]["stargazers_count"] == 50
