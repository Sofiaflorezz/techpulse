from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from techpulse.ingestion.models import HackerNewsStory

CREATE_STORIES_TABLE = """
CREATE TABLE IF NOT EXISTS hackernews_stories (
    id BIGINT PRIMARY KEY,
    title TEXT,
    author TEXT,
    created_at TIMESTAMPTZ,
    type TEXT NOT NULL CHECK (type = 'story'),
    url TEXT,
    score INTEGER NOT NULL CHECK (score >= 0),
    descendants INTEGER NOT NULL CHECK (descendants >= 0),
    text TEXT,
    kids JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

UPSERT_STORY = """
INSERT INTO hackernews_stories (
    id, title, author, created_at, type, url, score, descendants, text, kids
) VALUES (
    %(id)s, %(title)s, %(author)s, %(created_at)s, %(type)s, %(url)s,
    %(score)s, %(descendants)s, %(text)s, %(kids)s
)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title,
    author = EXCLUDED.author,
    created_at = EXCLUDED.created_at,
    type = EXCLUDED.type,
    url = EXCLUDED.url,
    score = EXCLUDED.score,
    descendants = EXCLUDED.descendants,
    text = EXCLUDED.text,
    kids = EXCLUDED.kids,
    updated_at = now()
"""

SELECT_STORIES = """
SELECT id, title, author, created_at, type, url, score, descendants, text, kids
FROM hackernews_stories
ORDER BY id
"""


def ensure_postgres_schema(database_url: str) -> None:
    """Create the Hacker News table if it does not exist."""
    with psycopg.connect(database_url) as connection:
        connection.execute(CREATE_STORIES_TABLE)


def sync_silver_to_postgres(silver_snapshot: str | Path, database_url: str) -> int:
    """Upsert a validated Silver snapshot into PostgreSQL."""
    stories = [
        HackerNewsStory.model_validate_json(line)
        for line in Path(silver_snapshot).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not stories:
        return 0

    records = [
        {
            "id": story.id,
            "title": story.title,
            "author": story.author,
            "created_at": story.created_at,
            "type": story.type,
            "url": story.url,
            "score": story.score,
            "descendants": story.descendants,
            "text": story.text,
            "kids": Jsonb(story.kids),
        }
        for story in stories
    ]

    with (
        psycopg.connect(database_url) as connection,
        connection.cursor() as cursor,
    ):
        cursor.executemany(UPSERT_STORY, records)

    return len(records)


def load_postgres_stories(database_url: str) -> list[HackerNewsStory]:
    """Load all persisted Hacker News stories from PostgreSQL."""
    with (
        psycopg.connect(database_url) as connection,
        connection.cursor(row_factory=dict_row) as cursor,
    ):
        cursor.execute(SELECT_STORIES)
        records = cursor.fetchall()
    return [HackerNewsStory.model_validate(record) for record in records]
