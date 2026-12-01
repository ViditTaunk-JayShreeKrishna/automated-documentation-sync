import unittest

from doc_sync.retry import RetryExhausted, RetryPolicy, RetryableError


class RetryTests(unittest.TestCase):
    def test_temporary_failure_uses_exactly_three_total_attempts(self):
        attempts = 0
        sleeps = []

        def operation():
            nonlocal attempts
            attempts += 1
            raise RetryableError("temporary")

        with self.assertRaises(RetryExhausted) as caught:
            RetryPolicy(sleep=sleeps.append).run(operation)
        self.assertEqual(attempts, 3)
        self.assertEqual(caught.exception.attempts, 3)
        self.assertEqual(sleeps, [0.25, 0.5])

    def test_non_retryable_exception_is_not_retried(self):
        attempts = 0

        def operation():
            nonlocal attempts
            attempts += 1
            raise ValueError("invalid")

        with self.assertRaises(ValueError):
            RetryPolicy(sleep=lambda _: self.fail("must not sleep")).run(operation)
        self.assertEqual(attempts, 1)

    def test_success_on_retry_returns_result(self):
        attempts = 0

        def operation():
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise RetryableError()
            return "ok"

        self.assertEqual(RetryPolicy(sleep=lambda _: None).run(operation), "ok")
        self.assertEqual(attempts, 2)

    def test_total_attempt_limit_cannot_exceed_three(self):
        with self.assertRaises(ValueError):
            RetryPolicy(max_attempts=4)


if __name__ == "__main__":
    unittest.main()
