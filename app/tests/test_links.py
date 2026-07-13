"""Short-link service and redirect tests."""

from datetime import datetime, timedelta

import httpx
import pytest
import pytest_asyncio
from fastapi_mongo_base.errors import BaseHTTPException

from apps.links.models import ShortLink
from apps.links.services import allocate_slug, generate_slug


def test_generate_slug_length() -> None:
    """Generated slugs have the requested ASCII length."""
    code = generate_slug(8)
    assert len(code) == 8
    assert code.isascii()


@pytest.mark.asyncio
async def test_allocate_slug_generates_unique() -> None:
    """Generated slugs are available for use."""
    code = await allocate_slug()
    assert len(code) == 7
    assert not await ShortLink.is_slug_taken(code)


@pytest.mark.asyncio
async def test_allocate_slug_custom_taken() -> None:
    """Taken custom slugs return a conflict error."""
    link = ShortLink(
        tenant_id="tenant-1",
        owner_id="user-1",
        original_url="https://example.com",
        slug="my-link",
        clicks=0,
    )
    await link.save()

    with pytest.raises(BaseHTTPException) as exc_info:
        await allocate_slug("my-link")

    assert exc_info.value.status_code == 409


@pytest.mark.asyncio
async def test_allocate_slug_custom_available() -> None:
    """Available custom slugs are returned unchanged."""
    code = await allocate_slug("custom-slug")
    assert code == "custom-slug"


@pytest_asyncio.fixture
async def sample_link() -> ShortLink:
    """Persist a short link for tests that require one."""
    link = ShortLink(
        tenant_id="tenant-1",
        owner_id="user-1",
        original_url="https://example.com/page",
        slug="testcode",
        clicks=0,
    )
    await link.save()
    yield link
    await link.delete()


@pytest.mark.asyncio
async def test_redirect_success(
    root_client: httpx.AsyncClient, sample_link: ShortLink
) -> None:
    """Active links redirect and record a click."""
    response = await root_client.get(f"/{sample_link.slug}")
    assert response.status_code == 302
    assert response.headers["location"] == str(sample_link.original_url)

    updated = await ShortLink.get_by_slug(sample_link.slug)
    assert updated is not None
    assert updated.clicks == 1


@pytest.mark.asyncio
async def test_redirect_not_found(root_client: httpx.AsyncClient) -> None:
    """Unknown slugs return a not-found response."""
    response = await root_client.get("/does-not-exist")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_redirect_expired_link(root_client: httpx.AsyncClient) -> None:
    """Expired links do not redirect."""
    link = ShortLink(
        tenant_id="tenant-1",
        owner_id="user-1",
        original_url="https://example.com/expired",
        slug="expired1",
        clicks=0,
        expires_at=datetime.now() - timedelta(hours=1),
    )
    await link.save()

    response = await root_client.get(f"/{link.slug}")
    assert response.status_code == 404

    await link.delete()


def test_link_is_expired() -> None:
    """Expiration state reflects the configured expiration time."""
    link = ShortLink(
        tenant_id="tenant-1",
        owner_id="user-1",
        original_url="https://example.com",
        slug="exp-test",
        clicks=0,
        expires_at=datetime.now() - timedelta(minutes=1),
    )
    assert link.is_expired() is True

    link.expires_at = datetime.now() + timedelta(days=1)
    assert link.is_expired() is False

    link.expires_at = None
    assert link.is_expired() is False


@pytest.mark.asyncio
async def test_get_by_slug(sample_link: ShortLink) -> None:
    """Links can be retrieved by their slug."""
    found = await ShortLink.get_by_slug("testcode")
    assert found is not None
    assert found.uid == sample_link.uid


@pytest.mark.asyncio
async def test_allocate_slug_reserved() -> None:
    """Reserved application routes cannot be used as slugs."""
    with pytest.raises(BaseHTTPException) as exc_info:
        await allocate_slug("health")

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_allocate_slug_bad_word() -> None:
    """Blocked slugs are rejected."""
    with pytest.raises(BaseHTTPException) as exc_info:
        await allocate_slug("fuck")

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_allocate_slug_bad_word_normalized() -> None:
    """Blocked slugs are rejected when separators are removed."""
    with pytest.raises(BaseHTTPException) as exc_info:
        await allocate_slug("f-u-c-k")

    assert exc_info.value.status_code == 400


@pytest.mark.asyncio
async def test_shortlinks_api_crud(authenticated_client: httpx.AsyncClient) -> None:
    """Authenticated users can create, list, update, and delete short links."""
    create_response = await authenticated_client.post(
        "/shortlinks",
        json={
            "original_url": "https://example.com/api-test",
            "slug": "api-crud-test",
            "title": "Initial title",
        },
    )

    assert create_response.status_code == 201
    created = create_response.json()
    assert created["slug"] == "api-crud-test"
    assert created["title"] == "Initial title"
    assert created["clicks"] == 0

    list_response = await authenticated_client.get(
        "/shortlinks",
        params={"slug": "api-crud-test"},
    )

    assert list_response.status_code == 200
    listed = list_response.json()
    assert listed["total"] == 1
    assert listed["items"][0]["uid"] == created["uid"]

    retrieve_response = await authenticated_client.get(
        f"/shortlinks/{created['uid']}"
    )

    assert retrieve_response.status_code == 200
    assert retrieve_response.json()["slug"] == "api-crud-test"

    update_response = await authenticated_client.patch(
        f"/shortlinks/{created['uid']}",
        json={"title": "Updated title"},
    )

    assert update_response.status_code == 200
    assert update_response.json()["title"] == "Updated title"

    delete_response = await authenticated_client.delete(
        f"/shortlinks/{created['uid']}"
    )

    assert delete_response.status_code == 200

    deleted_response = await authenticated_client.get(f"/shortlinks/{created['uid']}")
    assert deleted_response.status_code == 404


@pytest.mark.asyncio
async def test_shortlinks_api_requires_authentication(
    client: httpx.AsyncClient,
) -> None:
    """Short-link management endpoints reject unauthenticated requests."""
    response = await client.get("/shortlinks")

    assert response.status_code == 401
