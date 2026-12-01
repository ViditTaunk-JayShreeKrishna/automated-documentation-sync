import io
import unittest
import urllib.error

from doc_sync.http import (
    AuthorizationError,
    ConflictError,
    JsonHttpClient,
    NotFoundError,
    ResponseValidationError,
)
from doc_sync.retry import RetryableError


class FakeHeaders(dict):
    def items(self):
        return super().items()


class FakeResponse:
    def __init__(self, body=b'{"ok": true}', status=200):
        self.status = status
        self.headers = FakeHeaders({"Content-Type": "application/json"})
        self._body = io.BytesIO(body)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return self._body.read()


class HttpTests(unittest.TestCase):
    def test_https_allowlisted_response_is_decoded(self):
        client = JsonHttpClient({"api.example.test"}, opener=lambda *_a, **_k: FakeResponse())
        response = client.request("GET", "https://api.example.test/v1/item")
        self.assertEqual(response.body, {"ok": True})

    def test_not_found_has_a_specific_sanitized_error(self):
        def not_found(*_args, **_kwargs):
            raise urllib.error.HTTPError(
                "https://api.example.test/item", 404, "not found", {}, None
            )

        client = JsonHttpClient({"api.example.test"}, opener=not_found)
        with self.assertRaisesRegex(NotFoundError, "not found") as caught:
            client.request("GET", "https://api.example.test/item", headers={"Authorization": "Bearer secret"})
        self.assertNotIn("secret", str(caught.exception))

    def test_authorization_and_conflict_fail_without_retry_classification(self):
        for status, error_type in ((401, AuthorizationError), (409, ConflictError)):
            def failing(*_args, **_kwargs):
                raise urllib.error.HTTPError("url", status, "failure", {}, None)

            client = JsonHttpClient({"api.example.test"}, opener=failing)
            with self.assertRaises(error_type):
                client.request("GET", "https://api.example.test/item")

    def test_temporary_status_is_retryable(self):
        def unavailable(*_args, **_kwargs):
            raise urllib.error.HTTPError("url", 503, "unavailable", {}, None)

        client = JsonHttpClient({"api.example.test"}, opener=unavailable)
        with self.assertRaises(RetryableError):
            client.request("GET", "https://api.example.test/item")

    def test_redirect_is_rejected(self):
        def redirected(*_args, **_kwargs):
            raise urllib.error.HTTPError(
                "url", 302, "redirect", {"Location": "https://evil.example/"}, None
            )

        client = JsonHttpClient({"api.example.test"}, opener=redirected)
        with self.assertRaisesRegex(ResponseValidationError, "redirect"):
            client.request("GET", "https://api.example.test/item")

    def test_rejects_untrusted_host_http_scheme_and_nonstandard_port(self):
        client = JsonHttpClient({"api.example.test"})
        for url in (
            "http://api.example.test/item",
            "https://evil.example/item",
            "https://api.example.test:444/item",
        ):
            with self.subTest(url=url), self.assertRaises(ResponseValidationError):
                client.request("GET", url)

    def test_invalid_response_json_is_rejected(self):
        client = JsonHttpClient(
            {"api.example.test"}, opener=lambda *_a, **_k: FakeResponse(b"not-json")
        )
        with self.assertRaisesRegex(ResponseValidationError, "invalid JSON"):
            client.request("GET", "https://api.example.test/item")

    def test_invalid_request_payload_is_rejected(self):
        client = JsonHttpClient({"api.example.test"})
        with self.assertRaises(ResponseValidationError):
            client.request("POST", "https://api.example.test/item", payload={"bad": float("nan")})


if __name__ == "__main__":
    unittest.main()
