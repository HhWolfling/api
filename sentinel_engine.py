"""Read mempool deltas or replay local frames. No network activity on import."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import sys
from time import monotonic
from collections import deque
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path

from pydantic import Field, ValidationError
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus, WebSocketException

from app import MempoolTransactionPayload, TransactionOutput
from chainsentinel_api import ChainSentinelEngine
from ntfy_sink import publish, valid_topic
from op_return import decode_op_return, matching_terms

FEED = "wss://mempool.space/api/v1/ws"
log = logging.getLogger(__name__)


class Output(TransactionOutput):
    scriptpubkey: str | None = None


class Transaction(MempoolTransactionPayload):
    txid: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    vout: list[Output] = Field(min_length=1)


class Watch:
    """Keep the received stream and any analyst interpretation separate."""

    def __init__(self, terms=(), min_sats=100_000_000, capacity=50_000):
        self.terms = tuple(terms)
        self.engine = ChainSentinelEngine(min_value_sats=min_sats)
        self.order = deque(maxlen=capacity)
        self.seen = set()
        self.sequence = None

    def inspect(self, tx, source, stamp):
        try:
            item = Transaction.model_validate(tx)
        except ValidationError:
            log.warning("Skipped invalid transaction or incomplete output data")
            return
        txid = item.txid.lower()
        if txid in self.seen:
            return
        record = item.model_dump(exclude_none=True)
        record["txid"] = txid
        for output in record["vout"]:
            script = output.get("scriptpubkey")
            if script is not None:
                # A raw script takes precedence over descriptive fields.
                output.pop("scriptpubkey_asm", None)
                output["scriptpubkey_type"] = "op_return" if script[:2].lower() == "6a" else ""
        events = self.engine.process_transaction(record)
        if len(self.order) == self.order.maxlen:
            self.seen.remove(self.order.popleft())
        self.order.append(txid)
        self.seen.add(txid)
        for event in events:
            i = event["vout_index"]
            row = {
                "event": event["event"], "txid": txid, "vout_index": i,
                "value_sats": event["value_sats"], "observed_at": stamp,
                "source": source, "sequence": self.sequence,
                "reference": f"https://mempool.space/tx/{txid}",
            }
            if event["event"] == "OP_RETURN_DETECTED":
                data = decode_op_return(item.vout[i].scriptpubkey)
                row["matched_terms"] = []
                if data is not None:
                    row.update(payload_bytes=len(data), payload_sha256=hashlib.sha256(data).hexdigest(),
                               matched_terms=matching_terms(data, self.terms))
                else:
                    row["payload_bytes"] = None
                if self.terms and not row["matched_terms"]:
                    continue
            else:
                row["threshold_sats"] = self.engine.min_value_sats
            yield row

    def read(self, raw, source):
        try:
            frame = json.loads(raw)
        except (ValueError, RecursionError):
            log.warning("Skipped malformed frame")
            return
        if not isinstance(frame, dict) or "mempool-transactions" not in frame:
            return
        delta = frame["mempool-transactions"]
        if not isinstance(delta, dict) or not isinstance(delta.get("added"), list):
            log.warning("Skipped invalid transaction delta")
            return
        seq = delta.get("sequence")
        if type(seq) is int:
            if self.sequence is not None and seq != self.sequence + 1:
                log.warning("Feed sequence changed from %s to %s. Coverage may be incomplete",
                            self.sequence, seq)
            self.sequence = seq
        else:
            self.sequence = None
        stamp = datetime.now(timezone.utc).isoformat()
        for tx in delta["added"]:
            yield from self.inspect(tx, source, stamp)


async def receive(watch, emit, url=FEED):
    """Subscribe again after disconnect. Back off when the service is unavailable."""
    delay = 1
    while True:
        try:
            async with connect(url, open_timeout=10, ping_interval=20, ping_timeout=20,
                               max_size=32 * 1024 * 1024) as ws:
                await ws.send(json.dumps({"track-mempool": True}))
                log.info("Requested mempool transaction deltas")
                deadline = monotonic() + 90
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=deadline - monotonic())
                    before = watch.engine.processed_txs
                    for event in watch.read(raw, "mempool.space"):
                        emit(event)
                    if watch.engine.processed_txs > before:
                        deadline = monotonic() + 90
                        delay = 1
        except InvalidStatus as exc:
            code = exc.response.status_code
            if code == 429:
                raise RuntimeError("Feed rate limited. Respect the provider's retry window.") from None
            if 400 <= code < 500:
                raise RuntimeError(f"Feed refused subscription (HTTP {code})") from None
        except (OSError, EOFError, WebSocketException):
            pass
        log.warning("Feed disconnected. Possible gap. Reconnecting in %ss", delay)
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)


async def send_notifications(queue, topic, token):
    while True:
        event = await queue.get()
        try:
            accepted = await asyncio.to_thread(publish, topic, token, event)
            if not accepted:
                log.warning("ntfy delivery unconfirmed for %s output %d",
                            event["txid"], event["vout_index"])
        finally:
            queue.task_done()


def output(event, queue=None):
    print(json.dumps(event, separators=(",", ":")), flush=True)
    if queue is not None and event.get("matched_terms"):
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            log.warning("Notification queue full. Match retained in standard output only")


async def live(watch, topic="", token=""):
    if not topic:
        await receive(watch, output)
        return
    queue = asyncio.Queue(maxsize=64)
    worker = asyncio.create_task(send_notifications(queue, topic, token))
    try:
        await receive(watch, lambda event: output(event, queue))
    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replay", type=Path, help="Local newline-delimited WebSocket frames")
    mode.add_argument("--live", action="store_true", help="Connect to the public WebSocket")
    parser.add_argument("--term", action="append", default=[], help="Literal UTF-8 phrase, repeatable")
    parser.add_argument("--min-sats", type=int, default=100_000_000)
    parser.add_argument("--notify", action="store_true", help="Send matching phrases to ntfy")
    args = parser.parse_args()
    terms = [term.strip() for term in args.term if term.strip()]
    if args.term and not terms:
        parser.error("Provide at least one nonempty term")
    if args.min_sats <= 0:
        parser.error("Use a positive per-output threshold")
    watch = Watch(terms, args.min_sats)
    topic = os.getenv("NTFY_TOPIC_URL", "") if args.notify else ""
    if args.notify and not (args.live and terms and valid_topic(topic)):
        parser.error("Notifications require --live, --term and an HTTPS NTFY_TOPIC_URL")
    if args.replay:
        with args.replay.open("rb") as frames:
            for frame in frames:
                for event in watch.read(frame, "replay"):
                    output(event)
        return
    try:
        asyncio.run(live(watch, topic, os.getenv("NTFY_TOKEN", "")))
    except KeyboardInterrupt:
        return
    except RuntimeError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
