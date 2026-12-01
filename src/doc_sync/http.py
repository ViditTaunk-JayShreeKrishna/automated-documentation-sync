"""HTTPS-only JSON transport with destination allowlisting and safe errors."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.parse import urlsplit

from .retry import RetryableError


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, new_url):
        return None


def _https_open(request: urllib.request.Request, *, timeout: float):
    # Do not let a platform redirect an authenticated request to an unreviewed host.
    opener = urllib.request.build_opener(_NoRedirectHandler())
    return opener.open(request, timeout=timeout)


class HttpClientError(RuntimeError):
    """Base class for sanitized HTTP/API failures."""


class AuthorizationError(HttpClientError):
    """The remote platform rejected authorization; never retry automatically."""


class ConflictError(HttpClientError):
    """The platform reports an optimistic concurrency conflict."""


class NotFoundError(HttpClientError):
    """The requested platform resource does not exist."""


class ResponseValidationError(HttpClientError):
    """The request or response does not satisfy the JSON API contract."""


@dataclass(frozen=True)
class JsonResponse:
    status: int
    body: Any
    headers: Mapping[str, str]


class JsonHttpClient:
    def __init__(
        self,
        allowed_hosts: set[str] | frozenset[str],
        *,
        timeout: float = 15.0,
        opener: Callable[..., Any] = _https_open,
    ) -> None:
        self._allowed_hosts = frozenset(host.lower() for host in allowed_hosts)
        if not self._allowed_hosts or any(not host for host in self._allowed_hosts):
            raise ValueError("At least one allowed HTTPS host is required")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self._timeout = timeout
        self._opener = opener

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        payload: Any = None,
    ) -> JsonResponse:
        method = method.upper()
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
            raise ResponseValidationError("Unsupported HTTP method")
        self._validate_url(url)
        request_headers = dict(headers or {})
        data: bytes | None = None
        if payload is not None:
            try:
                data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
            except (TypeError, ValueError):
                raise ResponseValidationError("Request payload is not valid JSON") from None
            request_headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(
            url, data=data, headers=request_headers, method=method
        )
        try:
            with self._opener(request, timeout=self._timeout) as response:
                status = response.status
                raw = response.read()
                response_headers = dict(response.headers.items())
        except urllib.error.HTTPError as error:
            try:
                self._raise_for_status(error.code)
            finally:
                error.close()
        except urllib.error.URLError:
            raise RetryableError("Temporary network failure") from None
        except TimeoutError:
            raise RetryableError("Temporary network timeout") from None
        except OSError:
            raise RetryableError("Temporary network failure") from None

        if not raw:
            body: Any = None
        else:
            try:
                body = json.loads(raw.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError):
                raise ResponseValidationError("Platform returned invalid JSON") from None
        return JsonResponse(status, body, response_headers)

    def _validate_url(self, url: str) -> None:
        try:
            parsed = urlsplit(url)
            host = parsed.hostname
            port = parsed.port
        except ValueError:
            raise ResponseValidationError("Invalid platform URL") from None
        if (
            parsed.scheme != "https"
            or host is None
            or host.lower() not in self._allowed_hosts
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
            or port not in (None, 443)
        ):
            raise ResponseValidationError("Platform URL is outside the HTTPS allowlist")

    @staticmethod
    def _raise_for_status(status: int) -> None:
        if status in {401, 403}:
            raise AuthorizationError(f"Platform authorization failed (HTTP {status})") from None
        if status == 404:
            raise NotFoundError("Platform resource was not found") from None
        if status in {409, 412}:
            raise ConflictError(f"Platform version conflict (HTTP {status})") from None
        if status == 429 or 500 <= status <= 599:
            raise RetryableError(f"Temporary platform response (HTTP {status})") from None
        if 300 <= status <= 399:
            raise ResponseValidationError("Platform redirect is not permitted") from None
        if status >= 400:
            raise ResponseValidationError(f"Platform request failed (HTTP {status})") from None
