"""Confluence adapter restricted to the existing ADSASC Requirements page."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass

from ..http import JsonHttpClient, ResponseValidationError

PAGE_ID = "4882433"
_SHA = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class ConfluencePage:
    page_id: str
    title: str
    version: int
    content: str
    version_message: str | None = None


class ConfluenceAdapter:
    def __init__(self, client: JsonHttpClient, email: str, api_token: str) -> None:
        if not email.strip() or not api_token.strip():
            raise ValueError("Confluence email and API token are required")
        self._client = client
        credentials = f"{email}:{api_token}".encode("utf-8")
        self._authorization = "Basic " + base64.b64encode(credentials).decode("ascii")

    def read_requirements_page(self) -> ConfluencePage:
        response = self._client.request(
            "GET",
            f"https://demo-capstone-github-copilot.atlassian.net/wiki/rest/api/content/{PAGE_ID}?expand=body.storage,version",
            headers=self._headers(),
        )
        data = _object(response.body, "Confluence page response")
        title = data.get("title")
        version_data = _object(data.get("version"), "Confluence version")
        version = version_data.get("number")
        version_message = version_data.get("message")
        body = _object(data.get("body"), "Confluence body")
        storage = _object(body.get("storage"), "Confluence storage body")
        content = storage.get("value")
        if (
            str(data.get("id")) != PAGE_ID
            or not isinstance(title, str)
            or not isinstance(version, int)
            or isinstance(version, bool)
            or version < 1
            or not isinstance(content, str)
            or (version_message is not None and not isinstance(version_message, str))
        ):
            raise ResponseValidationError("Confluence page response is missing required fields")
        return ConfluencePage(PAGE_ID, title, version, content, version_message)

    def write_requirements_page(
        self, content: str, *, expected_version: int, source_revision: str
    ) -> int:
        if expected_version < 1 or not _SHA.fullmatch(source_revision):
            raise ResponseValidationError("Confluence write requires expected version and source SHA")
        if not isinstance(content, str):
            raise ResponseValidationError("Confluence page content must be text")
        current = self.read_requirements_page()
        if current.version != expected_version:
            from ..http import ConflictError

            raise ConflictError("Confluence page version changed before update")
        response = self._client.request(
            "PUT",
            f"https://demo-capstone-github-copilot.atlassian.net/wiki/rest/api/content/{PAGE_ID}",
            headers=self._headers(),
            payload={
                "id": PAGE_ID,
                "type": "page",
                "title": current.title,
                "version": {
                    "number": expected_version + 1,
                    "message": f"Documentation sync from {source_revision}",
                },
                "body": {"storage": {"value": content, "representation": "storage"}},
            },
        )
        data = _object(response.body, "Confluence write response")
        version = _object(data.get("version"), "Confluence write version").get("number")
        if str(data.get("id")) != PAGE_ID or version != expected_version + 1:
            raise ResponseValidationError("Confluence write response is missing expected version")
        return version

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": self._authorization,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }


def _object(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise ResponseValidationError(f"{label} must be a JSON object")
    return value
