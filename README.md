# ChainSentinel API

ChainSentinel inspects Bitcoin transactions submitted to FastAPI. It sends a notification for each OP_RETURN output and each output worth at least 100,000,000 satoshis (1 BTC). A single output can trigger both rules.

**You supply the feed.** Connect a transaction producer to the ingest endpoint. This service does not subscribe to a public mempool feed or issue subscriber keys. Each instance has one operator-managed API key and one destination. The standalone script in `chainsentinel_api.py` is an offline simulation.

## Setup

Use Python 3.12 and a virtual environment. From the repository directory, run `python -m pip install -r requirements.txt`.

Set these variables in the host's secret store or in a local `.env` next to `app.py`. Existing environment variables take precedence. Restart after changing them.

- `CHAINSENTINEL_API_KEY` — use a new, private random value. There is no built-in key.
- Set **one** destination. Use `DISCORD_WEBHOOK_URL` for a Discord webhook or `WEBHOOK_URL` for an HTTPS receiver that accepts JSON. Treat the full webhook URL as a secret.

Use a test destination first. Matching requests now make real outbound POSTs. If a webhook URL appeared in prior logs, rotate it before production use.

Run locally with `python -m uvicorn app:app --host 127.0.0.1 --port 8000`. For a hosted service with a PORT variable, use `uvicorn app:app --host 0.0.0.0 --port $PORT`.

## Monitoring

| Path | Meaning |
| --- | --- |
| `GET` or `HEAD /` and `/health` | HTTP 200 when the process responds. No external calls. |
| `GET` or `HEAD /ready` | HTTP 200 when the key and destination are configured, 503 otherwise. Does not verify receiver access. |

Counters are per process and reset on restart. `processed_txs` includes valid, authorized transactions with no matches. `alerts_dispatched` counts receiver HTTP 2xx responses. Check the receiver itself for end-to-end verification.

## Submit a transaction

Send `POST /api/v1/ingest` with `Content-Type: application/json` and your key in the `X-API-Key` header. This example tests ingestion without triggering an alert.

```json
{"txid":"example","vout":[{"value":1000,"scriptpubkey_type":"v0_p2wpkh"}]}
```

Each output requires a nonnegative integer `value` in satoshis. Optional fields are `scriptpubkey_type` and `scriptpubkey_asm`. The response lists matched events, output indices, and whether each delivery was attempted and accepted.

- **200** — no matches or all deliveries accepted.
- **401 / 422 / 503** — invalid key, invalid input, or missing configuration.
- **502** — a delivery failed or the time budget ran out. Check individual dispatches before replaying a transaction. A timeout can occur after acceptance, and replaying the transaction can duplicate alerts.

Delivery stops at the first unconfirmed POST or when ten seconds have elapsed before the next attempt. Each POST uses a two-second connect timeout and a four-second read timeout. Redirects are disabled. There is no persistent queue, automatic retry or alternate destination.

## Offline tests

```sh
python -m pip install httpx
python -m unittest -v test_ingest test_api
```

Tests mock the webhook receiver and require no live credentials.

## License & Sovereignty

Crafted for sovereign true-value exchange. Zero Ohmic drag (R = 0).
