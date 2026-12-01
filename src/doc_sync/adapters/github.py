"""GitHub Contents API adapter restricted to the approved repository and documents."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from urllib.parse import quote, urlencode

from ..http import JsonHttpClient, ResponseValidationError

REPOSITORY = "ViditTaunk-JayShreeKrishna/automated-documentation-sync"
BRANCH = "main"
_SHA = re.compile(r"^[0-9a-f]{40}$")


@dataclass(frozen=True)
class GitHubFile:
    path: str
    sha: str
    content: str


class GitHubAdapter:
    def __init__(
        self,
        client: JsonHttpClient,
        token: str,
        *,
        repository: str = REPOSITORY,
        allowed_paths: frozenset[str] | set[str] = frozenset(
            {"requirements.md", "architecture.md", "design-review.md", "impl-plan.md"}
        ),
    ) -> None:
        if repository != REPOSITORY:
            raise ValueError("GitHub repository is fixed by the approved KAN-30 scope")
        if not token.strip():
            raise ValueError("GitHub token is required")
        if not allowed_paths:
            raise ValueError("At least one approved document path is required")
        self._client = client
        self._token = token
        self._allowed_paths = frozenset(allowed_paths)

    def read_markdown(self, path: str, *, ref: str = BRANCH) -> GitHubFile:
        path = self._validate_path(path)
        if ref != BRANCH and not _SHA.fullmatch(ref):
            raise ResponseValidationError("GitHub read ref must be main or a full commit SHA")
        url = self._file_url(path) + "?" + urlencode({"ref": ref})
        response = self._client.request("GET", url, headers=self._headers())
        data = _object(response.body, "GitHub file response")
        if data.get("type") != "file" or not isinstance(data.get("sha"), str):
            raise ResponseValidationError("GitHub file response is missing required fields")
        if data.get("encoding") != "base64" or not isinstance(data.get("content"), str):
            raise ResponseValidationError("GitHub file content is missing or unsupported")
        try:
            decoded = base64.b64decode("".join(data["content"].split()), validate=True)
            content = decoded.decode("utf-8")
        except (ValueError, UnicodeError):
            raise ResponseValidationError("GitHub file content is invalid") from None
        return GitHubFile(path, data["sha"], content)

    def read_branch_revision(self) -> str:
        response = self._client.request(
            "GET",
            f"https://api.github.com/repos/{REPOSITORY}/git/ref/heads/{BRANCH}",
            headers=self._headers(),
        )
        data = _object(response.body, "GitHub branch response")
        commit = _object(data.get("object"), "GitHub branch object")
        sha = commit.get("sha")
        if not isinstance(sha, str) or not _SHA.fullmatch(sha):
            raise ResponseValidationError("GitHub branch response is missing its revision")
        return sha

    def write_markdown(
        self,
        path: str,
        content: str,
        *,
        expected_file_sha: str,
        source_revision: str,
    ) -> str:
        path = self._validate_path(path)
        if not _SHA.fullmatch(expected_file_sha) or not _SHA.fullmatch(source_revision):
            raise ResponseValidationError("GitHub write requires full expected and source SHAs")
        if not isinstance(content, str):
            raise ResponseValidationError("GitHub Markdown content must be text")
        payload = {
            "message": f"docs(sync): update {path} from {source_revision}",
            "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
            "sha": expected_file_sha,
            "branch": BRANCH,
        }
        response = self._client.request(
            "PUT", self._file_url(path), headers=self._headers(), payload=payload
        )
        data = _object(response.body, "GitHub write response")
        content_result = _object(data.get("content"), "GitHub write content")
        if not isinstance(content_result.get("sha"), str):
            raise ResponseValidationError("GitHub write response is missing content SHA")
        return content_result["sha"]

    def _validate_path(self, path: str) -> str:
        if path not in self._allowed_paths or "\\" in path or ".." in path.split("/"):
            raise ResponseValidationError("GitHub document path is outside the approved mapping")
        return path

    def _file_url(self, path: str) -> str:
        encoded_path = quote(path, safe="/")
        return f"https://api.github.com/repos/{REPOSITORY}/contents/{encoded_path}"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }


def _object(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise ResponseValidationError(f"{label} must be a JSON object")
    return value
