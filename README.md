# URL Shortener (ULN)

A multi-tenant URL shortener service built with FastAPI, MongoDB, and USSO authentication.

## Features

- Create short links with auto-generated or custom slugs
- Optional link expiration
- Click tracking on redirect
- Tenant-scoped link management via USSO
- Public redirect at `https://<domain>/<slug>`

## Getting Started

### Prerequisites

- Python 3.13+
- MongoDB
- USSO account (for authenticated API access)

### Configuration

Copy `sample.env` to `.env` and set:

| Variable | Description |
|---|---|
| `PROJECT_NAME` | Service name used in API path (default: `url-shortener`) |
| `DOMAIN` | Public domain for short URLs (e.g. `url.uln.me`) |
| `MONGO_URI` | MongoDB connection string |
| `USSO_BASE_URL` | USSO authentication service URL |
| `USSO_NAMESPACE` | USSO namespace for this service |
| `API_KEY` | API key for authenticated requests |

### Local Development

See [`app/README.md`](app/README.md) for full setup, environment variables, and API details.

```bash
cd app
uv sync
uv run python main.py
```

### Docker

```bash
docker compose up --build
```

## API

Base path: `/api/<PROJECT_NAME>/v1`

### Create a link

```http
POST /api/url-shortener/v1/links
Authorization: Bearer <token>
Content-Type: application/json

{
  "original_url": "https://example.com/long/path",
  "slug": "my-slug",
  "title": "Example link",
  "expires_at": "2026-12-31T23:59:59"
}
```

Response includes `short_url` (e.g. `https://url.uln.me/my-slug`).

### List links

```http
GET /api/url-shortener/v1/links
Authorization: Bearer <token>
```

### Get a link

```http
GET /api/url-shortener/v1/links/{uid}
Authorization: Bearer <token>
```

### Delete a link

```http
DELETE /api/url-shortener/v1/links/{uid}
Authorization: Bearer <token>
```

### Redirect (public)

```http
GET /{slug}
```

Returns `302 Found` redirecting to the original URL. Increments click count.

## Tests

```bash
cd app
uv run pytest
```

## License

Distributed under the Apache 2.0 License. See [LICENSE](LICENSE) for details.
