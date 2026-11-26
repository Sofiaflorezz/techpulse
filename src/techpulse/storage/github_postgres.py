from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from techpulse.ingestion.models import GithubRepository

CREATE_REPOSITORIES_TABLE = """
CREATE TABLE IF NOT EXISTS github_repositories (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    full_name TEXT NOT NULL,
    description TEXT,
    url TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    pushed_at TIMESTAMPTZ,
    stars INTEGER NOT NULL CHECK (stars >= 0),
    forks INTEGER NOT NULL CHECK (forks >= 0),
    open_issues INTEGER NOT NULL CHECK (open_issues >= 0),
    language TEXT,
    topics JSONB NOT NULL DEFAULT '[]'::jsonb,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

UPSERT_REPOSITORY = """
INSERT INTO github_repositories (
    id, name, full_name, description, url, created_at, updated_at, pushed_at,
    stars, forks, open_issues, language, topics
) VALUES (
    %(id)s, %(name)s, %(full_name)s, %(description)s, %(url)s, %(created_at)s,
    %(updated_at)s, %(pushed_at)s, %(stars)s, %(forks)s, %(open_issues)s,
    %(language)s, %(topics)s
)
ON CONFLICT (id) DO UPDATE SET
    name = EXCLUDED.name,
    full_name = EXCLUDED.full_name,
    description = EXCLUDED.description,
    url = EXCLUDED.url,
    created_at = EXCLUDED.created_at,
    updated_at = EXCLUDED.updated_at,
    pushed_at = EXCLUDED.pushed_at,
    stars = EXCLUDED.stars,
    forks = EXCLUDED.forks,
    open_issues = EXCLUDED.open_issues,
    language = EXCLUDED.language,
    topics = EXCLUDED.topics,
    synced_at = now()
"""


def ensure_github_schema(database_url: str) -> None:
    """Create the GitHub repository table if it does not exist."""
    with psycopg.connect(database_url) as connection:
        connection.execute(CREATE_REPOSITORIES_TABLE)


def sync_github_silver_to_postgres(
    silver_snapshot: str | Path, database_url: str
) -> int:
    """Upsert a validated GitHub Silver snapshot into PostgreSQL."""
    repositories = [
        GithubRepository.model_validate_json(line)
        for line in Path(silver_snapshot).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not repositories:
        return 0

    records = [
        {
            "id": repository.id,
            "name": repository.name,
            "full_name": repository.full_name,
            "description": repository.description,
            "url": repository.url,
            "created_at": repository.created_at,
            "updated_at": repository.updated_at,
            "pushed_at": repository.pushed_at,
            "stars": repository.stars,
            "forks": repository.forks,
            "open_issues": repository.open_issues,
            "language": repository.language,
            "topics": Jsonb(repository.topics),
        }
        for repository in repositories
    ]

    with (
        psycopg.connect(database_url) as connection,
        connection.cursor() as cursor,
    ):
        cursor.executemany(UPSERT_REPOSITORY, records)

    return len(records)
