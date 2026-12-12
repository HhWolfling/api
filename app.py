import logging
import os
import re
import secrets
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import List, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Response
from pydantic import BaseModel, Field, StrictInt

from chainsentinel_api import ChainSentinelEngine

log = logging.getLogger(__name__)
app = FastAPI(
    title="ChainSentinel API Engine",
    description="Inspect submitted Bitcoin transactions and deliver matching alerts.",
    version="1.0.1",
)

load_dotenv(Path(__file__).with_name(".env"))
API_KEY = os.getenv("CHAINSENTINEL_API_KEY", "").strip()
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "").strip()
engine = ChainSentinelEngine()
counter_lock = Lock()


class TransactionOutput(BaseModel):
    value: StrictInt = Field(ge=0, le=2_100_000_000_000_000)
    scriptpubkey_type: Optional[str] = None
    scriptpubkey_asm: Optional[str] = None


class MempoolTransactionPayload(BaseModel):
    txid: str = Field(min_length=1, max_length=128)
    vout: List[TransactionOutput]


def destination() -> Optional[str]:
    """Accept exactly one operator-configured HTTPS endpoint. Never take it from a request."""
    if bool(WEBHOOK_URL) == bool(DISCORD_WEBHOOK_URL):
        return None
    url = DISCORD_WEBHOOK_URL or WEBHOOK_URL
    if any(ch.isspace() for ch in url):
        return None
    try:
        parts = urlsplit(url)
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.fragment or parts.port == 0):
            return None
        if DISCORD_WEBHOOK_URL:
            if parts.hostname not in {"discord.com", "discordapp.com", "canary.discord.com",
                                      "ptb.discord.com"}:
                return None
            if not re.fullmatch(r"/api/(?:v[0-9]+/)?webhooks/[0-9]+/[^/]+", parts.path):
                return None
            # Preserve optional Discord thread_id and request acknowledgement.
            query = dict(parse_qsl(parts.query, keep_blank_values=True))
            query["wait"] = "true"
            parts = parts._replace(query=urlencode(query))
        return urlunsplit(parts)
    except ValueError:
        return None


@app.head("/", include_in_schema=False)
@app.head("/health", include_in_schema=False)
@app.get("/health")
@app.get("/")
def health_check():
    """Liveness probes do not contact third parties or require credentials."""
    target = destination()
    with counter_lock:
        return {
            "status": "active",
            "system": "Zamek OS // ChainSentinel Engine",
            "master_watermark": "(Queen² Hania² Wolf³)³",
            "ohmic_drag": 0.0,
            "processed_txs": engine.processed_txs,
            "alerts_dispatched": engine.alerts_dispatched,
            "starlight_solvent_lumens": 0.0,
            "active_hydra_heads": int(bool(target)),
            "configured": bool(API_KEY and target),
        }


@app.head("/ready", include_in_schema=False)
@app.get("/ready")
def readiness():
    """Check configuration only. A successful response does not test the receiver."""
    if not API_KEY or not destination():
        raise HTTPException(status_code=503, detail="Ingest is not configured")
    return {"status": "configured"}


def deliver(url: str, event: dict) -> bool:
    body = event
    if DISCORD_WEBHOOK_URL:
        message = (
            f"ChainSentinel • {event['event']}\n"
            f"Transaction {event['txid']} • output {event['vout_index']} • "
            f"{event['value_sats']} sats"
        )
        if event.get("asm"):
            message += "\n" + event["asm"][:600]
        body = {"content": message, "allowed_mentions": {"parse": []}}
    try:
        result = requests.post(url, json=body, timeout=(2, 4), allow_redirects=False)
    except requests.RequestException:
        # Exception strings can contain credentials from the destination URL.
        log.warning("Webhook request failed")
        return False
    if not 200 <= result.status_code < 300:
        log.warning("Webhook returned HTTP %d", result.status_code)
        return False
    return True


@app.post("/api/v1/ingest")
def ingest_mempool_tx(
    payload: MempoolTransactionPayload,
    response: Response,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """Inspect an incoming transaction and report each receiver acknowledgement."""
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Ingest is not configured")
    if not x_api_key or not secrets.compare_digest(x_api_key.encode(), API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")
    url = destination()
    if not url:
        raise HTTPException(status_code=503, detail="Ingest is not configured")

    events = engine.process_transaction(payload.model_dump(exclude_none=True))

    dispatches = []
    failed = False
    deadline = monotonic() + 10
    for event in events:
        # Stop on the first failure or time budget exhaustion. Never retry a
        # possibly accepted POST automatically or hammer a rate-limited endpoint.
        attempted = not failed and monotonic() < deadline
        accepted = attempted and deliver(url, event)
        if accepted:
            with counter_lock:
                engine.alerts_dispatched += 1
        else:
            failed = True
        dispatches.append({
            "event": event["event"],
            "vout_index": event["vout_index"],
            "attempted": attempted,
            "dispatched": accepted,
        })

    if failed:
        response.status_code = 502
    return {
        "txid": payload.txid,
        "events_detected": len(events),
        "dispatches": dispatches,
        "status": "delivery_failed" if failed else "processed",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
