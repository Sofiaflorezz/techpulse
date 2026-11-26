import json
from pathlib import Path

from typer.testing import CliRunner

from techpulse import cli
from techpulse.ingestion.models import GithubRepository, HackerNewsStory


def test_pipeline_writes_per_run_metadata_and_cumulative_count(
    tmp_path, monkeypatch
) -> None:
    bronze = tmp_path / "bronze"
    silver = tmp_path / "silver"
    gold = tmp_path / "gold"
    bronze.mkdir()
    (bronze / "previous.jsonl").write_text(
        json.dumps({"id": 101, "title": "Earlier story", "type": "story"}) + "\n",
        encoding="utf-8",
    )

    def fake_fetch_stories(limit: int) -> list[HackerNewsStory]:
        assert limit == 5
        return [HackerNewsStory(id=202, title="Current story", score=7)]

    def fake_ensure_schema(database_url: str) -> None:
        assert database_url == "postgresql://test:test@localhost/test"

    def fake_sync(silver_snapshot: Path, database_url: str) -> int:
        assert database_url == "postgresql://test:test@localhost/test"
        assert silver_snapshot.exists()
        return 2

    def fake_load_stories(database_url: str) -> list[HackerNewsStory]:
        assert database_url == "postgresql://test:test@localhost/test"
        return [
            HackerNewsStory(id=101, title="Earlier story"),
            HackerNewsStory(id=202, title="Current story", score=7),
        ]

    monkeypatch.setattr(cli, "fetch_stories", fake_fetch_stories)
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    monkeypatch.setattr(cli, "ensure_postgres_schema", fake_ensure_schema)
    monkeypatch.setattr(cli, "sync_silver_to_postgres", fake_sync)
    monkeypatch.setattr(cli, "load_postgres_stories", fake_load_stories)

    result = CliRunner().invoke(
        cli.app,
        [
            "pipeline",
            "--limit",
            "5",
            "--bronze",
            str(bronze),
            "--silver",
            str(silver),
            "--gold-output",
            str(gold),
        ],
    )

    assert result.exit_code == 0, result.output
    metadata_paths = list(gold.glob("hackernews_run_*.json"))
    assert len(metadata_paths) == 1
    metadata = json.loads(metadata_paths[0].read_text(encoding="utf-8"))
    assert metadata["limit"] == 5
    assert metadata["fetched_item_count"] == 1
    assert metadata["silver_records_upserted"] == 2
    assert metadata["cumulative_story_count"] == 2
    assert metadata["duration_seconds"] >= 0
    assert metadata["bronze_snapshot"]
    assert metadata["silver_snapshot"]
    assert metadata["gold_snapshot"]
    assert "Items fetched this run: 1" in result.output
    assert "Silver records upserted: 2" in result.output
    assert "Cumulative story count: 2" in result.output


def test_pipeline_requires_database_url(monkeypatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    result = CliRunner().invoke(cli.app, ["pipeline"])

    assert result.exit_code != 0
    assert "DATABASE_URL" in result.output


def test_github_command_ingests_and_persists_repositories(
    tmp_path, monkeypatch
) -> None:
    bronze = tmp_path / "bronze"
    silver = tmp_path / "silver"

    def fake_fetch(limit: int, days: int) -> list[GithubRepository]:
        assert limit == 5
        assert days == 14
        return [
            GithubRepository.model_validate(
                {
                    "id": 123,
                    "name": "techpulse",
                    "full_name": "example/techpulse",
                    "html_url": "https://github.com/example/techpulse",
                    "created_at": "2026-11-20T12:00:00Z",
                    "updated_at": "2026-11-21T12:00:00Z",
                }
            )
        ]

    def fake_ensure_schema(database_url: str) -> None:
        assert database_url == "postgresql://test:test@localhost/test"

    def fake_sync(snapshot: Path, database_url: str) -> int:
        assert snapshot.exists()
        assert database_url == "postgresql://test:test@localhost/test"
        return 1

    monkeypatch.setattr(cli, "fetch_github_repositories", fake_fetch)
    monkeypatch.setattr(cli, "ensure_github_schema", fake_ensure_schema)
    monkeypatch.setattr(cli, "sync_github_silver_to_postgres", fake_sync)
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")

    result = CliRunner().invoke(
        cli.app,
        [
            "github",
            "--limit",
            "5",
            "--days",
            "14",
            "--bronze",
            str(bronze),
            "--silver",
            str(silver),
        ],
    )

    assert result.exit_code == 0, result.output
    assert "Repositories fetched: 1" in result.output
    assert "GitHub records upserted: 1" in result.output
