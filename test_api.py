"""Offline contract tests. Run with python -m unittest -v test_api."""

import unittest
from unittest.mock import Mock, patch

import requests
from fastapi.testclient import TestClient

import app as service


DISCORD = "https://discord.com/api/webhooks/123/fake-test"
GENERIC = "https://example.invalid/events"
TXID = "12" * 32


class APIContract(unittest.TestCase):
    def setUp(self):
        for name, value in (
            ("API_KEY", "local-test"),
            ("DISCORD_WEBHOOK_URL", DISCORD),
            ("WEBHOOK_URL", ""),
        ):
            config = patch.object(service, name, value)
            config.start()
            self.addCleanup(config.stop)
        sender = patch("requests.post", return_value=Mock(status_code=204))
        self.post = sender.start()
        self.addCleanup(sender.stop)
        self.client = TestClient(service.app)
        self.addCleanup(self.client.close)

    def ingest(self, value=100_000_000, key="local-test"):
        return self.client.post(
            "/api/v1/ingest",
            headers={"X-API-Key": key} if key else {},
            json={"txid": TXID, "vout": [{"value": value}]},
        )

    def counters(self):
        body = self.client.get("/").json()
        return body["processed_txs"], body["alerts_dispatched"]

    def test_health_and_readiness(self):
        for path in ("/", "/health"):
            self.assertEqual(self.client.head(path).status_code, 200)
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/ready").status_code, 200)
        for name in ("API_KEY", "DISCORD_WEBHOOK_URL"):
            with self.subTest(missing=name), patch.object(service, name, ""):
                self.assertEqual(self.client.get("/ready").status_code, 503)
                self.assertEqual(self.ingest().status_code, 503)
        with patch.object(service, "WEBHOOK_URL", GENERIC):
            self.assertEqual(self.client.get("/ready").status_code, 503)
            self.assertEqual(self.ingest().status_code, 503)
        self.post.assert_not_called()

    def test_rejected_requests_do_not_dispatch(self):
        for key in ("", "wrong"):
            self.assertEqual(self.ingest(key=key).status_code, 401)
        self.assertEqual(self.ingest(value=None).status_code, 422)
        self.post.assert_not_called()

    def test_below_threshold_only_increments_transactions(self):
        txs, alerts = self.counters()
        response = self.ingest(value=99_999_999)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["events_detected"], 0)
        self.assertEqual(self.counters(), (txs + 1, alerts))
        self.post.assert_not_called()

    def test_invalid_destination_is_never_contacted(self):
        for url in ("http://discord.com/api/webhooks/123/fake-test",
                    "https://discord.com/api/webhooks/default", "https://example.invalid/"):
            with self.subTest(url=url), patch.object(service, "DISCORD_WEBHOOK_URL", url):
                self.assertEqual(self.client.head("/ready").status_code, 503)
                self.assertEqual(self.ingest().status_code, 503)
        self.post.assert_not_called()

    def test_optional_null_fields_are_safe(self):
        response = self.client.post(
            "/api/v1/ingest",
            headers={"X-API-Key": "local-test"},
            json={"txid": TXID, "vout": [
                {"value": 500, "scriptpubkey_asm": None, "scriptpubkey_type": None},
            ]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["events_detected"], 0)
        self.post.assert_not_called()

    def test_confirmed_discord_delivery(self):
        txs, alerts = self.counters()
        response = self.ingest()
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["dispatches"][0]["dispatched"], True)
        self.assertEqual(self.counters(), (txs + 1, alerts + 1))
        self.post.assert_called_once()
        args, kwargs = self.post.call_args
        self.assertEqual(args[0] if args else kwargs["url"], DISCORD + "?wait=true")
        self.assertIs(kwargs["allow_redirects"], False)
        self.assertIsNotNone(kwargs.get("timeout"))
        body = kwargs["json"]
        self.assertEqual(body["allowed_mentions"]["parse"], [])
        self.assertTrue(body.get("content") or body.get("embeds"))

    def test_generic_destination_gets_event_json(self):
        service.DISCORD_WEBHOOK_URL = ""
        service.WEBHOOK_URL = GENERIC
        self.post.return_value.status_code = 202
        self.assertEqual(self.client.get("/ready").status_code, 200)
        self.assertEqual(self.ingest().status_code, 200)
        self.post.assert_called_once()
        args, kwargs = self.post.call_args
        self.assertEqual(args[0] if args else kwargs["url"], GENERIC)
        self.assertEqual(kwargs["json"]["event"], "HIGH_VALUE_OUTPUT")
        self.assertEqual(kwargs["json"]["txid"], TXID)

    def test_failed_delivery_never_counts_as_success(self):
        for code in (302, 403, 429, 503, None):
            with self.subTest(code=code):
                txs, alerts = self.counters()
                self.post.reset_mock()
                self.post.side_effect = requests.Timeout(DISCORD) if code is None else None
                self.post.return_value = Mock(status_code=code)
                response = self.ingest()
                self.assertEqual(response.status_code, 502)
                self.assertIs(response.json()["dispatches"][0]["dispatched"], False)
                self.assertNotIn("fake-test", response.text)
                self.assertEqual(self.counters(), (txs + 1, alerts))
                self.post.assert_called_once()

    def test_partial_delivery_stops_after_first_failure(self):
        txs, alerts = self.counters()
        self.post.side_effect = [Mock(status_code=200), Mock(status_code=429)]
        response = self.client.post(
            "/api/v1/ingest",
            headers={"X-API-Key": "local-test"},
            json={"txid": TXID, "vout": [
                {"value": 0, "scriptpubkey_asm": "OP_RETURN 01"},
                {"value": 100_000_000},
                {"value": 200_000_000},
            ]},
        )
        self.assertEqual(response.status_code, 502)
        events = response.json()["dispatches"]
        self.assertEqual(events[0]["event"], "OP_RETURN_DETECTED")
        self.assertEqual([e["attempted"] for e in events], [True, True, False])
        self.assertEqual([e["dispatched"] for e in events], [True, False, False])
        self.assertEqual(self.counters(), (txs + 1, alerts + 1))


if __name__ == "__main__":
    unittest.main()
