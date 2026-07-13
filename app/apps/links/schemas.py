"""Schemas for short-link requests and responses."""

from datetime import datetime

from fastapi_mongo_base.schemas import TenantOwnedEntitySchema
from pydantic import BaseModel, Field, HttpUrl, computed_field


class LinkCreateSchema(BaseModel):
    """Input fields used to create a short link."""

    original_url: HttpUrl
    slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=32,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Optional custom slug for the short link",
    )
    title: str | None = Field(default=None, max_length=200)
    expires_at: datetime | None = None

    @computed_field
    @property
    def short_url(self) -> str:
        """The full public URL for this slug."""
        from server.config import Settings

        return f"{Settings.root_url}/{self.slug}"


class LinkUpdateSchema(BaseModel):
    """Mutable fields for an existing short link."""

    title: str | None = Field(default=None, max_length=200)
    expires_at: datetime | None = None


class LinkSchema(LinkCreateSchema, TenantOwnedEntitySchema):
    """Short-link representation returned by the API."""

    slug: str
    clicks: int = 0


class RedirectResponseSchema(BaseModel):
    """Short-link destination and click metadata."""

    slug: str
    original_url: str
    clicks: int
