"""Regression tests for verifier token lifetime."""
import datetime
import os
import pathlib
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sancai_verdict  # noqa: E402


class VerdictTokenTtlTest(unittest.TestCase):
    def setUp(self):
        self.old_ttl = os.environ.pop("SANCAI_VERIFIER_TOKEN_TTL", None)

    def tearDown(self):
        if self.old_ttl is None:
            os.environ.pop("SANCAI_VERIFIER_TOKEN_TTL", None)
        else:
            os.environ["SANCAI_VERIFIER_TOKEN_TTL"] = self.old_ttl

    def test_ttl_tracks_the_test_timeout(self):
        self.assertEqual(sancai_verdict._token_ttl({}), 600)
        self.assertEqual(
            sancai_verdict._token_ttl({"test_policy": {"timeout_seconds": 1200}}),
            1500,
        )
        self.assertEqual(
            sancai_verdict._token_ttl({"test_policy": {"timeout_seconds": 60}}),
            600,
        )

    def test_env_override_wins(self):
        os.environ["SANCAI_VERIFIER_TOKEN_TTL"] = "42"
        self.assertEqual(sancai_verdict._token_ttl({}), 42)
        os.environ["SANCAI_VERIFIER_TOKEN_TTL"] = "not-a-number"
        self.assertEqual(
            sancai_verdict._token_ttl({"test_policy": {"timeout_seconds": 1200}}),
            1500,
        )

    def test_expires_at_is_used_before_created_at(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        payload = {
            "created_at": (now - datetime.timedelta(seconds=900)).isoformat(),
            "expires_at": (now + datetime.timedelta(seconds=60)).isoformat(),
        }
        self.assertFalse(sancai_verdict._expired(payload))

    def test_legacy_tokens_keep_the_600_second_fallback(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        self.assertFalse(sancai_verdict._expired({
            "created_at": (now - datetime.timedelta(seconds=599)).isoformat(),
        }))
        self.assertTrue(sancai_verdict._expired({
            "created_at": (now - datetime.timedelta(seconds=601)).isoformat(),
        }))


if __name__ == "__main__":
    unittest.main()
