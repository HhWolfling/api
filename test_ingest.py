"""Regression tests for the per-process transaction counter. No external I/O."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as service
from chainsentinel_api import ChainSentinelEngine


class TransactionCountTest(unittest.TestCase):
    def setUp(self):
        self.engine = ChainSentinelEngine()
        self.enterContext(patch.multiple(
            service, API_KEY="test-only", engine=self.engine,
            DISCORD_WEBHOOK_URL="", WEBHOOK_URL="https://example.invalid/events",
        ))
        self.enterContext(patch.object(service, "deliver", return_value=True))
        self.client = self.enterContext(TestClient(service.app))

    def send(self, txid, outputs, key="test-only"):
        return self.client.post(
            "/api/v1/ingest",
            headers={"X-API-Key": key},
            json={"txid": str(txid), "vout": outputs},
        )

    def count(self):
        return self.client.get("/").json()["processed_txs"]

    def test_counts_transactions_not_matches(self):
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.send("small", [{"value": 1}]).status_code, 200)
        self.assertEqual(self.count(), 1)
        result = self.send("both", [{"value": 100_000_000, "scriptpubkey_type": "op_return"}])
        self.assertEqual(result.json()["events_detected"], 2)
        self.assertEqual(self.count(), 2)

    def test_rejected_requests_do_not_increment(self):
        self.assertEqual(self.send("bad-key", [], key="invalid").status_code, 401)
        self.assertEqual(self.send("invalid", None).status_code, 422)
        self.assertEqual(self.count(), 0)

    def test_concurrent_ingestion(self):
        with ThreadPoolExecutor(max_workers=100) as pool:
            responses = list(pool.map(lambda i: self.send(i, [{"value": 1}]), range(100)))
        self.assertTrue(all(r.status_code == 200 for r in responses))
        self.assertEqual(self.count(), 100)

    def test_simulation_does_not_double_count(self):
        with redirect_stdout(StringIO()), patch.object(self.engine, "dispatch_webhook_simulated"):
            self.engine.run_simulation(cycles=5)
        self.assertEqual(self.count(), 5)


if __name__ == "__main__":
    unittest.main()
