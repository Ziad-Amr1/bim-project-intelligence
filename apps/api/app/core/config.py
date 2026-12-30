from functools import lru_cache

from reka_core.core.settings import AppSettings

Settings = AppSettings


@lru_cache
def get_settings() -> Settings:
    return Settings()
