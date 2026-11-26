from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HackerNewsStory(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int = Field(gt=0)
    title: str | None = None
    author: str | None = Field(default=None, alias="by")
    created_at: datetime | None = Field(default=None, alias="time")
    type: str = "story"
    url: str | None = None
    score: int = Field(default=0, ge=0)
    descendants: int = Field(default=0, ge=0)
    text: str | None = None
    kids: list[int] = Field(default_factory=list)


class GithubRepository(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int = Field(gt=0)
    name: str
    full_name: str
    description: str | None = None
    url: str = Field(alias="html_url")
    created_at: datetime
    updated_at: datetime
    pushed_at: datetime | None = None
    stars: int = Field(default=0, alias="stargazers_count", ge=0)
    forks: int = Field(default=0, alias="forks_count", ge=0)
    open_issues: int = Field(default=0, alias="open_issues_count", ge=0)
    language: str | None = None
    topics: list[str] = Field(default_factory=list)
