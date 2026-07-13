"""FastAPI application setup."""

from fastapi import APIRouter
from fastapi_mongo_base.core import app_factory

from apps.links.routes import redirect_to_original
from apps.links.routes import router as links_router

from . import config

app = app_factory.create_app(
    settings=config.Settings(),
)
server_router = APIRouter()

server_router.include_router(links_router)

app.include_router(server_router, prefix=config.Settings.base_path)
app.add_api_route(
    "/{slug}",
    redirect_to_original,
    methods=["GET"],
    include_in_schema=False,
)
