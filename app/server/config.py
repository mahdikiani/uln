"""FastAPI server configuration."""

import dataclasses
import os
from pathlib import Path

import dotenv
from fastapi_mongo_base.core import config

dotenv.load_dotenv()


@dataclasses.dataclass
class Settings(config.Settings):
    """Application-specific server configuration."""

    base_dir: Path = Path(__file__).resolve().parent.parent
    base_path: str = "/api/uln/v1"
    domain: str = os.getenv("DOMAIN", "uln.me")

    usso_base_url: str = os.getenv("USSO_BASE_URL", "https://usso.uln.me")
    usso_namespace: str = os.getenv("USSO_NAMESPACE", "url")

    @classmethod
    def get_log_config(
        cls, console_level: str = "INFO", **kwargs: object
    ) -> dict[str, object]:
        """Build the logging configuration for the application."""
        log_config = {
            "formatters": {
                "standard": {
                    "format": "[{levelname} {name} : {filename}:{lineno} : {asctime} -> {funcName:10}] {message}",  # noqa: E501
                    "style": "{",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": console_level,
                    "formatter": "standard",
                },
                "file": {
                    "class": "logging.FileHandler",
                    "level": "INFO",
                    "formatter": "standard",
                    "filename": "logs/app.log",
                },
            },
            "loggers": {
                "": {
                    "handlers": [
                        "console",
                        "file",
                    ],
                    "level": console_level,
                    "propagate": True,
                },
            },
            "version": 1,
        }
        return log_config
