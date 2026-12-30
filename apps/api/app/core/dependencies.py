from fastapi import Request

from reka_core.bootstrap import AppContainer
from app.core.config import Settings, get_settings

__all__ = ["AppContainer", "Settings", "get_container", "get_app_settings"]


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def get_app_settings() -> Settings:
    return get_settings()
