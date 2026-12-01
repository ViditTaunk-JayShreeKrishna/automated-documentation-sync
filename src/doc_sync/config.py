"""Validated environment configuration; secrets are never included in errors."""

from __future__ import annotations

from dataclasses import dataclass, field
from os import environ
from typing import Mapping


class ConfigurationError(ValueError):
    """Raised when required runtime configuration is absent or invalid."""


@dataclass(frozen=True)
class Settings:
    github_token: str | None = field(default=None, repr=False)
    jira_email: str | None = None
    jira_api_token: str | None = field(default=None, repr=False)
    confluence_email: str | None = None
    confluence_api_token: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(
        cls, values: Mapping[str, str] | None = None, *, publishing: bool = False
    ) -> "Settings":
        source = environ if values is None else values
        fields = {
            "github_token": source.get("DOC_SYNC_GITHUB_TOKEN"),
            "jira_email": source.get("DOC_SYNC_JIRA_EMAIL"),
            "jira_api_token": source.get("DOC_SYNC_JIRA_API_TOKEN"),
            "confluence_email": source.get("DOC_SYNC_CONFLUENCE_EMAIL"),
            "confluence_api_token": source.get("DOC_SYNC_CONFLUENCE_API_TOKEN"),
        }
        fields = {
            name: value.strip() if value and value.strip() else None
            for name, value in fields.items()
        }
        settings = cls(**fields)
        if publishing:
            missing = [
                env_name
                for env_name, attr in (
                    ("DOC_SYNC_GITHUB_TOKEN", "github_token"),
                    ("DOC_SYNC_JIRA_EMAIL", "jira_email"),
                    ("DOC_SYNC_JIRA_API_TOKEN", "jira_api_token"),
                    ("DOC_SYNC_CONFLUENCE_EMAIL", "confluence_email"),
                    ("DOC_SYNC_CONFLUENCE_API_TOKEN", "confluence_api_token"),
                )
                if getattr(settings, attr) is None
            ]
            if missing:
                raise ConfigurationError(
                    "Missing required publishing configuration: " + ", ".join(missing)
                )
        return settings
