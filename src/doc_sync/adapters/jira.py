"""Append-only Jira KAN-30 progress-comment adapter."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from urllib.parse import urlencode

from ..http import JsonHttpClient, ResponseValidationError

ISSUE_KEY = "KAN-30"
_SHA = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class JiraComment:
    comment_id: str
    text: str


class JiraAdapter:
    def __init__(self, client: JsonHttpClient, email: str, api_token: str) -> None:
        if not email.strip() or not api_token.strip():
            raise ValueError("Jira email and API token are required")
        self._client = client
        credentials = f"{email}:{api_token}".encode("utf-8")
        self._authorization = "Basic " + base64.b64encode(credentials).decode("ascii")

    def list_progress_comments(self) -> tuple[JiraComment, ...]:
        comments: list[JiraComment] = []
        start_at = 0
        while True:
            query = urlencode({"startAt": start_at, "maxResults": 100})
            response = self._client.request(
                "GET",
                f"https://demo-capstone-github-copilot.atlassian.net/rest/api/3/issue/{ISSUE_KEY}/comment?{query}",
                headers=self._headers(),
            )
            data = _object(response.body, "Jira comments response")
            page_comments = data.get("comments")
            total = data.get("total")
            if (
                not isinstance(page_comments, list)
                or not isinstance(total, int)
                or isinstance(total, bool)
                or total < 0
            ):
                raise ResponseValidationError("Jira comments response is missing required fields")
            for item in page_comments:
                comment = _object(item, "Jira comment")
                comment_id = comment.get("id")
                if (
                    not isinstance(comment_id, (str, int))
                    or isinstance(comment_id, bool)
                    or "body" not in comment
                ):
                    raise ResponseValidationError("Jira comment is missing required fields")
                comments.append(JiraComment(str(comment_id), _adf_text(comment["body"])))
            start_at += len(page_comments)
            if not page_comments and start_at < total:
                raise ResponseValidationError("Jira comments pagination ended before total")
            if start_at >= total:
                break
        return tuple(comments)

    def append_progress_comment(self, source_revision: str, progress: str) -> str:
        if not _SHA.fullmatch(source_revision):
            raise ResponseValidationError("Jira comment requires a full source commit SHA")
        if not isinstance(progress, str) or not progress.strip():
            raise ResponseValidationError("Jira progress comment cannot be empty")
        marker = f"doc-sync-source:{source_revision}"
        body = {
            "type": "doc",
            "version": 1,
            "content": [
                {
                    "type": "paragraph",
                    "content": [{"type": "text", "text": f"{progress.strip()} [{marker}]"}],
                }
            ],
        }
        response = self._client.request(
            "POST",
            f"https://demo-capstone-github-copilot.atlassian.net/rest/api/3/issue/{ISSUE_KEY}/comment",
            headers=self._headers(),
            payload={"body": body},
        )
        data = _object(response.body, "Jira comment creation response")
        comment_id = data.get("id")
        if not isinstance(comment_id, (str, int)):
            raise ResponseValidationError("Jira comment creation response is missing its id")
        return str(comment_id)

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


def _adf_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        current = value.get("text", "")
        if not isinstance(current, str):
            raise ResponseValidationError("Jira comment text is invalid")
        children = value.get("content", [])
        if not isinstance(children, list):
            raise ResponseValidationError("Jira comment content is invalid")
        return current + "".join(_adf_text(item) for item in children)
    if isinstance(value, list):
        return "".join(_adf_text(item) for item in value)
    if value is None:
        return ""
    raise ResponseValidationError("Jira comment body has unsupported content")
