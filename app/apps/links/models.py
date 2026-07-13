"""Database models for short links."""

from datetime import datetime
from typing import ClassVar, Self

from beanie.odm.queries.find import FindMany
from fastapi_mongo_base.models import TenantOwnedEntity
from fastapi_mongo_base.utils import timezone
from pymongo import IndexModel

from .schemas import LinkSchema


class ShortLink(LinkSchema, TenantOwnedEntity):
    """Persisted short link owned by a tenant user."""

    class Settings:
        """Beanie collection configuration."""

        name = "short_links"
        indexes: ClassVar = [
            IndexModel([("slug", 1)], unique=True),
            IndexModel([("tenant_id", 1), ("owner_id", 1), ("created_at", -1)]),
        ]

    @classmethod
    def get_query(
        cls,
        owner_id: str | None = None,
        tenant_id: str | None = None,
        is_deleted: bool = False,
        uid: str | None = None,
        slug: str | None = None,
        **kwargs: object,
    ) -> FindMany:
        """Build a query for short links with optional filters."""
        query = super().get_query(
            owner_id=owner_id,
            tenant_id=tenant_id,
            is_deleted=is_deleted,
            uid=uid,
            **kwargs,
        )
        if slug:
            query.find({"slug": slug})
        return query

    @classmethod
    async def get_by_slug(cls, slug: str) -> Self | None:
        """Return an active link by its slug."""
        return await cls.find_one({
            "slug": slug,
            "is_deleted": False,
        })

    @classmethod
    async def is_slug_taken(cls, slug: str) -> bool:
        """Report whether a slug is already in use."""
        return await cls.find_one({"slug": slug}) is not None

    def is_expired(self, now: datetime | None = None) -> bool:
        """Report whether the link expiration time has passed."""
        if self.expires_at is None:
            return False
        now = now or datetime.now(timezone.tz)
        expires_at = self.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.tz)
        return expires_at <= now

    async def increment_clicks(self) -> None:
        """Increment and persist the link click count."""
        await self.update({"$inc": {"clicks": 1}})
        self.clicks += 1
