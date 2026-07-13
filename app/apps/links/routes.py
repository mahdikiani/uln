"""HTTP routes for managing and resolving short links."""

from datetime import datetime

from fastapi import Query, Request, status
from fastapi.responses import RedirectResponse
from fastapi_mongo_base.errors import NotFoundError
from fastapi_mongo_base.schemas import PaginatedResponse
from fastapi_mongo_base.utils.usso_routes import AbstractOwnedUSSORouter

from server.config import Settings

from .models import ShortLink
from .schemas import (
    LinkCreateSchema,
    LinkSchema,
    LinkUpdateSchema,
)
from .services import allocate_slug


class LinkRouter(AbstractOwnedUSSORouter):
    """Router for tenant-owned short links."""

    model = ShortLink
    schema = LinkSchema
    list_item_schema = LinkSchema
    retrieve_response_schema = LinkSchema

    def config_schemas(self, schema: type, **kwargs: object) -> None:
        """Configure endpoint request and response schemas."""
        super().config_schemas(schema, **kwargs)
        self.delete_response_schema = LinkSchema
        self.update_request_schema = LinkUpdateSchema

    def config_routes(self, **kwargs: object) -> None:
        """Configure the inherited CRUD routes."""
        super().config_routes(**kwargs)

    async def list_items(
        self,
        request: Request,
        offset: int = Query(0, ge=0),
        limit: int = Query(10, ge=0, le=Settings.page_max_limit),
        slug: str | None = None,
        created_at_from: datetime | None = None,
        created_at_to: datetime | None = None,
    ) -> PaginatedResponse[LinkSchema]:
        """List short links visible to the requesting user."""
        response = await self._list_items(
            request=request,
            offset=offset,
            limit=limit,
            slug=slug,
            created_at_from=created_at_from,
            created_at_to=created_at_to,
        )
        return PaginatedResponse(
            items=[LinkSchema(**item.model_dump()) for item in response.items],
            total=response.total,
            offset=response.offset,
            limit=response.limit,
        )

    async def create_item(self, request: Request, data: LinkCreateSchema) -> LinkSchema:
        """Create a short link for the requesting user."""
        user = await self.get_user(request)
        slug = await allocate_slug(data.slug)

        item = self.model(
            tenant_id=user.tenant_id,
            owner_id=self.get_owner_id(user),
            original_url=str(data.original_url),
            slug=slug,
            title=data.title,
            expires_at=data.expires_at,
            clicks=0,
        )
        await item.save()
        return self._to_detail(item)

    async def retrieve_item(self, request: Request, uid: str) -> LinkSchema:
        """Retrieve a short link with its generated URL."""
        item: ShortLink = await super().retrieve_item(request, uid)
        return self._to_detail(item)

    async def update_item(
        self, request: Request, uid: str, data: LinkUpdateSchema
    ) -> LinkSchema:
        """Update a short link and return its generated URL."""
        item: ShortLink = await super().update_item(
            request,
            uid,
            data.model_dump(exclude_unset=True),
        )
        return self._to_detail(item)

    async def delete_item(self, request: Request, uid: str) -> LinkSchema:
        """Delete a short link."""
        item: ShortLink = await super().delete_item(request, uid)
        return LinkSchema(**item.model_dump())

    def _to_detail(self, item: ShortLink) -> LinkSchema:
        """Serialize a link for the API response."""
        return LinkSchema(**item.model_dump())


router = LinkRouter().router


async def redirect_to_original(slug: str) -> RedirectResponse:
    """Redirect a slug request to its active destination."""
    link = await ShortLink.get_by_slug(slug)
    if link is None or link.is_expired():
        raise NotFoundError(
            detail="Short link not found",
            message={
                "en": "Short link not found",
                "fa": "لینک کوتاه یافت نشد",
            },
        )

    await link.increment_clicks()
    return RedirectResponse(
        url=str(link.original_url), status_code=status.HTTP_302_FOUND
    )
