"""Shared test fixtures and external-service mocks."""

import asyncio
import logging
import os
from collections.abc import AsyncGenerator, Generator
from unittest import mock

import httpx
import pytest
import pytest_asyncio
from beanie import init_beanie
from fastapi_mongo_base import models as base_mongo_models
from fastapi_mongo_base.utils.basic import get_all_subclasses
from usso.auth import UssoAuth
from usso.user import UserData

from server.config import Settings
from server.server import app as fastapi_app

TEST_API_KEY = os.getenv("API_KEY", "test-api-key")
TEST_TENANT_ID = "test-tenant"
TEST_OWNER_ID = "test-owner"


@pytest.fixture(scope="session", autouse=True)
def setup_debugpy() -> None:
    """Attach a debugger when explicitly enabled for tests."""
    if os.getenv("DEBUGPY", "False").lower() in ("true", "1", "yes"):
        import debugpy  # noqa: T100

        debugpy.listen(("127.0.0.1", 3020))  # noqa: T100
        logging.info("Waiting for debugpy client")
        debugpy.wait_for_client()  # noqa: T100


@pytest.fixture(scope="session", autouse=True)
def mock_usso() -> Generator[None]:
    """Mock USSO authentication for the test API key."""
    def mock_user_data(self: UssoAuth, api_key: str) -> UserData:
        if api_key == TEST_API_KEY:
            return UserData(
                sub=TEST_OWNER_ID,
                tenant_id=TEST_TENANT_ID,
                user_id=TEST_OWNER_ID,
                scopes=["*:*"],
            )
        msg = f"Unknown test API key: {api_key}"
        raise ValueError(msg)

    async def mock_user_data_async(self: UssoAuth, api_key: str) -> UserData:
        await asyncio.sleep(0)
        return mock_user_data(self, api_key)

    patchers = [
        mock.patch.object(UssoAuth, "user_data_from_api_key", mock_user_data),
        mock.patch.object(
            UssoAuth,
            "user_data_from_api_key_async",
            mock_user_data_async,
        ),
        mock.patch("usso.authorization.owner_authorization", lambda *_, **__: True),
    ]
    for patcher in patchers:
        patcher.start()
    yield
    for patcher in patchers:
        patcher.stop()


@pytest.fixture(scope="session")
def mongo_client() -> object:
    """Provide an in-memory asynchronous MongoDB client."""
    from mongomock_motor import AsyncMongoMockClient

    yield AsyncMongoMockClient()


async def init_db(mongo_client: object) -> None:
    """Initialize Beanie models against the mock database."""
    database = mongo_client.get_database("test_db")
    original_list_collection_names = database.list_collection_names

    async def list_collection_names(*args: object, **kwargs: object) -> list[str]:
        kwargs.pop("authorizedCollections", None)
        kwargs.pop("nameOnly", None)
        return await original_list_collection_names(*args, **kwargs)

    database.list_collection_names = list_collection_names
    await init_beanie(
        database=database,
        document_models=get_all_subclasses(base_mongo_models.BaseEntity),
    )


@pytest_asyncio.fixture(scope="session", autouse=True)
async def db(mongo_client: object) -> AsyncGenerator[None]:
    """Initialize shared database state for the test session."""
    Settings.config_logger()
    logging.info("Initializing database")
    await init_db(mongo_client)
    logging.info("Database initialized")
    yield
    logging.info("Cleaning up database")


@pytest_asyncio.fixture(scope="session")
async def client(db: None) -> AsyncGenerator[httpx.AsyncClient]:
    """Provide an HTTP client rooted at the API prefix."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=fastapi_app),
        base_url=f"{Settings.root_url}{Settings.base_path}",
        follow_redirects=False,
    ) as ac:
        yield ac


@pytest_asyncio.fixture(scope="session")
async def root_client(db: None) -> AsyncGenerator[httpx.AsyncClient]:
    """Provide an HTTP client rooted at the public domain."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=fastapi_app),
        base_url=Settings.root_url,
        follow_redirects=False,
    ) as ac:
        yield ac


@pytest_asyncio.fixture(scope="session")
async def authenticated_client(
    client: httpx.AsyncClient,
) -> AsyncGenerator[httpx.AsyncClient]:
    """Provide an API client authenticated as the test user."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=fastapi_app),
        base_url=client.base_url,
        headers={"x-api-key": TEST_API_KEY},
        follow_redirects=False,
    ) as ac:
        yield ac
