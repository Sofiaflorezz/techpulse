import json
from unittest.mock import MagicMock

from psycopg.types.json import Jsonb

from techpulse.storage import postgres


def test_sync_silver_to_postgres_upserts_validated_records(
    tmp_path, monkeypatch
) -> None:
    silver_snapshot = tmp_path / "silver.jsonl"
    silver_snapshot.write_text(
        json.dumps(
            {
                "id": 123,
                "title": "PostgreSQL story",
                "by": "alice",
                "type": "story",
                "kids": [124, 125],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    connection = MagicMock()

    def fake_connect(database_url: str) -> MagicMock:
        assert database_url == "postgresql://test:test@localhost/test"
        return connection

    monkeypatch.setattr(postgres.psycopg, "connect", fake_connect)

    count = postgres.sync_silver_to_postgres(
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
    assert records[0]["author"] == "alice"
    assert isinstance(records[0]["kids"], Jsonb)
    assert records[0]["kids"].obj == [124, 125]
