"""Short-link slug and URL helpers."""

import secrets
import string

from fastapi_mongo_base.errors import (
    BadRequestError,
    ConflictError,
    ServiceUnavailableError,
)

from .bad_slugs import BAD_SLUGS
from .models import ShortLink

BASE62 = string.digits + string.ascii_letters + "-_"
DEFAULT_SLUG_LENGTH = 7
MAX_GENERATION_ATTEMPTS = 10
RESERVED_SLUGS = frozenset({
    "api",
    "docs",
    "health",
    "openapi.json",
    "redoc",
    "swagger",
})


def normalize_slug(slug: str) -> str:
    """Normalize a slug for reserved/bad-word checks."""
    return slug.lower().replace("-", "").replace("_", "")


def is_bad_slug(slug: str) -> bool:
    """Report whether a slug matches a blocked term."""
    lowered = slug.lower()
    normalized = normalize_slug(slug)
    return lowered in BAD_SLUGS or normalized in BAD_SLUGS


def generate_slug(length: int = DEFAULT_SLUG_LENGTH) -> str:
    """Generate a random URL-safe slug."""
    return "".join(secrets.choice(BASE62) for _ in range(length))


def validate_slug(slug: str) -> None:
    """Reject slugs reserved for application routes or blocked terms."""
    if slug.lower() in RESERVED_SLUGS:
        raise BadRequestError(
            detail=f"Slug '{slug}' is reserved",
            message={
                "en": f"Slug '{slug}' is reserved",
                "fa": f"اسلاگ '{slug}' رزرو شده است",
            },
        )
    if is_bad_slug(slug):
        raise BadRequestError(
            detail=f"Slug '{slug}' is not allowed",
            message={
                "en": f"Slug '{slug}' is not allowed",
                "fa": f"اسلاگ '{slug}' مجاز نیست",
            },
        )


async def allocate_slug(custom_slug: str | None = None) -> str:
    """Return an available custom or generated slug."""
    if custom_slug:
        validate_slug(custom_slug)
        if await ShortLink.is_slug_taken(custom_slug):
            raise ConflictError(
                detail=f"Slug '{custom_slug}' is already taken",
                message={
                    "en": f"Slug '{custom_slug}' is already taken",
                    "fa": f"اسلاگ '{custom_slug}' در حال حاضر استفاده شده است",
                },
            )
        return custom_slug

    for _ in range(MAX_GENERATION_ATTEMPTS):
        slug = generate_slug()
        if (
            slug.lower() not in RESERVED_SLUGS
            and not is_bad_slug(slug)
            and not await ShortLink.is_slug_taken(slug)
        ):
            return slug

    raise ServiceUnavailableError(
        detail="Unable to generate a unique slug",
        message={
            "en": "Unable to generate a unique slug",
            "fa": "نتوانستیم یک اسلاگ منحصر به فرد تولید کنیم",
        },
    )
