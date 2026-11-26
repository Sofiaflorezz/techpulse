import httpx
import pytest
from pydantic import ValidationError

from techpulse.ingestion.github import fetch_popular_repositories
from techpulse.ingestion.models import GithubRepository

REPOSITORY = {
    "id": 123,
    "name": "techpulse",
    "full_name": "example/techpulse",
    "description": "A data project",
    "html_url": "https://github.com/example/techpulse",
    "created_at": "2026-11-20T12:00:00Z",
    "updated_at": "2026-11-21T12:00:00Z",
    "pushed_at": "2026-11-21T12:00:00Z",
    "stargazers_count": 50,
    "forks_count": 8,
    "open_issues_count": 2,
    "language": "Python",
    "topics": ["data-engineering"],
}


def test_github_repository_maps_api_fields() -> None:
    repository = GithubRepository.model_validate(REPOSITORY)

    assert repository.stars == 50
    assert repository.forks == 8
    assert repository.url == "https://github.com/example/techpulse"
    assert repository.topics == ["data-engineering"]


def test_github_repository_rejects_negative_stars() -> None:
    payload = {**REPOSITORY, "stargazers_count": -1}

    with pytest.raises(ValidationError):
        GithubRepository.model_validate(payload)


@pytest.mark.asyncio
async def test_fetch_popular_repositories_uses_starred_recent_search() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.github.com"
        assert request.url.path == "/search/repositories"
        assert request.url.params["q"].startswith("created:>=")
        assert request.url.params["sort"] == "stars"
        assert request.url.params["order"] == "desc"
        assert request.url.params["per_page"] == "5"
        return httpx.Response(200, json={"items": [REPOSITORY]})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
    ) as client:
        repositories = await fetch_popular_repositories(5, 14, client)

    assert [repository.id for repository in repositories] == [123]


@pytest.mark.asyncio
async def test_fetch_popular_repositories_rejects_invalid_limit() -> None:
    with pytest.raises(ValueError, match="between 1 and 100"):
        await fetch_popular_repositories(101)


@pytest.mark.asyncio
async def test_fetch_popular_repositories_surfaces_http_errors() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(403, request=request)
        ),
    ) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await fetch_popular_repositories(client=client)


@pytest.mark.asyncio
async def test_fetch_popular_repositories_rejects_unexpected_response_shape() -> None:
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"repositories": []})
        ),
    ) as client:
        with pytest.raises(TypeError, match="items list"):
            await fetch_popular_repositories(client=client)
