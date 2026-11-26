import json
from unittest.mock import MagicMock

from psycopg.types.json import Jsonb

from techpulse.storage import github_postgres


def test_sync_github_silver_to_postgres_upserts_validated_records(
    tmp_path, monkeypatch
) -> None:
    silver_snapshot = tmp_path / "github.jsonl"
    silver_snapshot.write_text(
        json.dumps(
            {
                "id": 123,
                "name": "techpulse",
                "full_name": "example/techpulse",
                "html_url": "https://github.com/example/techpulse",
                "created_at": "2026-11-20T12:00:00Z",
                "updated_at": "2026-11-21T12:00:00Z",
                "stargazers_count": 50,
                "forks_count": 8,
                "open_issues_count": 2,
                "topics": ["data-engineering"],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    connection = MagicMock()

    def fake_connect(database_url: str) -> MagicMock:
        assert database_url == "postgresql://test:test@localhost/test"
        return connection

    monkeypatch.setattr(github_postgres.psycopg, "connect", fake_connect)

    count = github_postgres.sync_github_silver_to_postgres(
        silver_snapshot,
        "postgresql://test:test@localhost/test",
    )

    assert count == 1
    cursor = (
        connection.__enter__.return_value.cursor.return_value.__enter__.return_value
    )
    query, records = cursor.executemany.call_args.args
    assert "ON CONFLICT (id) DO UPDATE" in query
    assert records[0]["id"] == 123
    assert records[0]["full_name"] == "example/techpulse"
    assert isinstance(records[0]["topics"], Jsonb)
    assert records[0]["topics"].obj == ["data-engineering"]
