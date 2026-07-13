# URL Shortener — Application

FastAPI service for creating and managing short links. Built on [fastapi-mongo-base](https://pypi.org/project/fastapi-mongo-base/) and [USSO](https://pypi.org/project/usso/) for multi-tenant authentication and MongoDB persistence.

## Architecture

```
app/
├── main.py                 # Uvicorn entrypoint
├── server/
│   ├── config.py           # Settings (extends fastapi-mongo-base)
│   └── server.py           # App factory + route wiring
└── apps/links/
    ├── models.py           # ShortLink (Beanie / TenantOwnedEntity)
    ├── schemas.py          # Request/response schemas
    ├── services.py         # Slug generation, URL building
    └── routes.py           # CRUD router + public redirect
```

| Layer | Responsibility |
|---|---|
| `fastapi-mongo-base` | App factory, health check, pagination, CRUD router base |
| `AbstractOwnedUSSORouter` | Tenant-scoped CRUD with USSO auth; filters by `owner_id` |
| `TenantOwnedEntity` | MongoDB document with `tenant_id`, `owner_id`, soft delete |
| USSO | JWT / API-key authentication, tenant context |

## Requirements

- Python 3.13+
- MongoDB
- USSO service (for authenticated endpoints)

## Setup

```bash
# From repository root
cp sample.env .env

# From this directory
uv sync
uv run python main.py
```

The API listens on `http://0.0.0.0:8000`.

## Environment Variables

Set these in the repository-root `.env` (loaded by `server/config.py`):

| Variable | Required | Description |
|---|---|---|
| `PROJECT_NAME` | yes | Service name; used in API path (`/api/<name>/v1`) |
| `DOMAIN` | yes | Public domain for short URLs (e.g. `url.uln.me`) |
| `MONGO_URI` | yes | MongoDB connection string |
| `USSO_BASE_URL` | yes | USSO server URL |
| `USSO_NAMESPACE` | yes | USSO namespace for this service (`url`) |
| `JWT_CONFIG` | prod | JWKS config for JWT validation |
| `API_KEY` | tests | API key for integration tests |
| `APP_ID` / `APP_SECRET` | optional | USSO app credentials |
| `REDIS_URI` | optional | Redis (inherited from base settings) |
| `DEBUG` | optional | Enable debug mode |

## Authentication

Management endpoints require USSO authentication via one of:

- `Authorization: Bearer <jwt>`
- `x-api-key: <api-key>`

The router inherits authorization rules from `AbstractOwnedUSSORouter`:

- Regular users see and manage only their own links.
- Tenant admins can manage all links within their tenant.

The public redirect endpoint (`GET /{slug}`) requires no authentication.

## API Reference

Base path: `/api/<PROJECT_NAME>/v1`

### Health

```http
GET /api/url-shortener/v1/health
```

### Create link

```http
POST /api/url-shortener/v1/links
Authorization: Bearer <token>
Content-Type: application/json

{
  "original_url": "https://example.com/long/path",
  "slug": "my-slug",
  "title": "Example",
  "expires_at": "2026-12-31T23:59:59Z"
}
```

`slug` is optional; a random slug is generated when omitted. Slugs must be 3–32 characters (`[a-zA-Z0-9_-]`). Reserved slugs (`api`, `health`, `docs`, …) are rejected.

Response includes `short_url`, e.g. `https://url.uln.me/my-slug`.

### List links

```http
GET /api/url-shortener/v1/links?offset=0&limit=10&slug=my-slug
Authorization: Bearer <token>
```

### Get link

```http
GET /api/url-shortener/v1/links/{uid}
Authorization: Bearer <token>
```

### Update link

```http
PATCH /api/url-shortener/v1/links/{uid}
Authorization: Bearer <token>
Content-Type: application/json

{
  "title": "Updated title",
  "expires_at": "2026-12-31T23:59:59Z"
}
```

Only `title` and `expires_at` can be updated. The slug and destination URL are immutable after creation.

### Delete link

```http
DELETE /api/url-shortener/v1/links/{uid}
Authorization: Bearer <token>
```

Soft-deletes the link. The slug becomes unavailable for redirect.

### Redirect (public)

```http
GET /{slug}
```

Returns `302 Found` to the original URL and increments the click counter. Returns `404` for unknown, deleted, or expired links.

## Database

Collection: `short_links`

Indexes:

- `slug` — unique (global)
- `(tenant_id, owner_id, created_at)` — list queries

## Tests

```bash
uv run pytest
```

Coverage threshold: 75% (configured in `pytest.ini`).

For authenticated integration tests, set `API_KEY` in `.env`.

## Docker

Built from this directory via the repository-root `docker-compose.yml`:

```bash
docker compose up --build
```

Traefik routes traffic from `DOMAIN` to port 8000.

## Related

- Repository overview: [`../README.md`](../README.md)
- License: [`../LICENSE`](../LICENSE)
