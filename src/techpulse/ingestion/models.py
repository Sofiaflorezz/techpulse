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
