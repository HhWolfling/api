"""Network-independent listener tests with synthetic transaction data."""

import asyncio
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from websockets.asyncio.server import serve

import sentinel_engine as listener


def message(text):
    data = text.encode("utf-8")
    return {"value": 0, "scriptpubkey": "6a4c" + bytes([len(data)]).hex() + data.hex()}


def tx(i, *outputs):
    return {"txid": f"{i:064x}", "vout": list(outputs)}


def frame(*txs, seq=1):
    return json.dumps({"mempool-transactions": {"sequence": seq, "added": txs}})


class WatchTests(unittest.TestCase):
    def test_phrase_and_threshold_are_independent(self):
        watch = listener.Watch(("aurora", "AURORA"))
        raw = frame(tx(1, message("Aurora private tail"), {"value": 100_000_000}),
                    tx(2, message("other"), {"value": 60_000_000}, {"value": 40_000_000}))
        first, second = watch.read(raw, "replay")
        self.assertEqual(first["matched_terms"], ["aurora"])
        self.assertEqual(first["payload_bytes"], 19)
        self.assertEqual(len(first["payload_sha256"]), 64)
        self.assertNotIn("private tail", json.dumps(first))
        self.assertEqual(second["event"], "HIGH_VALUE_OUTPUT")
        self.assertEqual(second["vout_index"], 1)
        self.assertEqual(watch.engine.processed_txs, 2)

    def test_gaps_and_bounded_duplicate_suppression(self):
        watch = listener.Watch(capacity=2)
        def events(i, seq):
            return list(watch.read(frame(tx(i, message("ok")), seq=seq), "replay"))
        self.assertEqual(len(events(1, 1)), 1)
        with self.assertLogs("sentinel_engine", level="WARNING") as logs:
            self.assertEqual(events(1, 3), [])
        self.assertIn("Coverage", logs.output[0])
        events(2, 4)
        events(3, 5)
        self.assertEqual(len(events(1, 6)), 1)
        self.assertEqual(len(watch.seen), 2)

    def test_invalid_frame_then_valid_transaction(self):
        watch = listener.Watch()
        with self.assertLogs("sentinel_engine", level="WARNING"):
            self.assertEqual(list(watch.read(b"\xff", "replay")), [])
            data = frame({"txid": "bad"}, tx(2, {"value": None}), tx(3, message("ok")))
            self.assertEqual(len(list(watch.read(data, "replay"))), 1)
        self.assertEqual(watch.engine.processed_txs, 1)
        self.assertEqual(list(watch.read('{"transactions":[{"value":100000000}]}', "replay")), [])

    def test_malformed_push_cannot_match(self):
        raw = frame(tx(1, {"value": 0, "scriptpubkey": "6a0461", "scriptpubkey_asm": "OP_RETURN a"}))
        self.assertEqual(list(listener.Watch(("a",)).read(raw, "replay")), [])

    def test_replay_never_sends_even_with_topic(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, NTFY_TOPIC_URL="https://example.invalid/t"):
            path = Path(tmp) / "frames.jsonl"
            path.write_text(frame(tx(4, message("aurora"))))
            args = ["listener", "--replay", str(path), "--term", "aurora"]
            with patch("sentinel_engine.publish") as send, patch("sentinel_engine.connect") as conn:
                with patch("sys.argv", args), redirect_stdout(io.StringIO()) as out:
                    listener.main()
                self.assertEqual(json.loads(out.getvalue())["source"], "replay")
                for invalid in [args + ["--notify"], ["listener", "--live", "--notify"]]:
                    with patch("sys.argv", invalid), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                        listener.main()
                send.assert_not_called()
                conn.assert_not_called()


class FeedTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_loopback_disconnect_and_resubscribe(self):
        subscriptions, rows = [], []
        ready = asyncio.Event()
        async def handler(ws):
            subscriptions.append(json.loads(await ws.recv()))
            i = len(subscriptions)
            await ws.send(frame(tx(1, message("example")), tx(i, message("example")), seq=i))
            if i == 2:
                await ws.wait_closed()
        def collect(event):
            rows.append(event)
            if len(rows) == 2:
                ready.set()
        async with serve(handler, "127.0.0.1", 0) as server:
            url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            task = asyncio.create_task(listener.receive(listener.Watch(), collect, url))
            try:
                await asyncio.wait_for(ready.wait(), timeout=6)
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
        self.assertEqual(subscriptions, [{"track-mempool": True}] * 2)
        self.assertEqual([x["sequence"] for x in rows], [1, 2])

    async def test_notify_only_matching_output_and_log_refusal(self):
        rows = list(listener.Watch(("tag",)).read(
            frame(tx(1, message("tag"), {"value": 120_000_000})), "fixture"))
        queue = asyncio.Queue(maxsize=1)
        with redirect_stdout(io.StringIO()), self.assertLogs("sentinel_engine", level="WARNING") as logs:
            for row in rows:
                listener.output(row, queue)
            self.assertEqual(queue.qsize(), 1)
            listener.output(rows[0], queue)
            with patch("sentinel_engine.publish", return_value=False) as send:
                worker = asyncio.create_task(listener.send_notifications(queue, "topic", ""))
                await asyncio.wait_for(queue.join(), 3)
                worker.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await worker
                send.assert_called_once_with("topic", "", rows[0])
        self.assertIn("queue full", logs.output[0])
        self.assertIn("unconfirmed", logs.output[1])
