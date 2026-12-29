# ChainSentinel API

ChainSentinel inspects Bitcoin transactions submitted to FastAPI. It sends a notification for each OP_RETURN output and each output worth at least 100,000,000 satoshis (1 BTC). A single output can trigger both rules.

The web service accepts transactions from an external producer. You can also run the optional read-only listener independently. Each API instance uses one operator-managed key and one destination. Subscriber key issuance is manual. Running `chainsentinel_api.py` starts an offline simulation.

## Setup

Use Python 3.12 and a virtual environment. From the repository directory, run `python -m pip install -r requirements.txt`.

Set these variables in the host's secret store or in a local `.env` next to `app.py`. Existing environment variables take precedence. Restart after changing them.

- `CHAINSENTINEL_API_KEY` — use a new, private random value. There is no built-in key.
- Set **one** destination. Use `DISCORD_WEBHOOK_URL` for a Discord webhook or `WEBHOOK_URL` for an HTTPS receiver that accepts JSON. Treat the full webhook URL as a secret.

Generic API webhooks receive the full supplied OP_RETURN assembly in `asm`. Discord receives up to 600 characters. Listener ntfy messages omit raw payloads but may reveal up to four matched labels.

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

## Optional Bitcoin listener

Run `sentinel_engine.py` as a separate process. It uses the same transaction rules as the API and has its own counters. The web server never launches it. The listener writes one JSON record per matching output and rule to standard output. It does not forward transactions to the web server.

### Replay an example offline

Save this one line as `sample.jsonl`. Its sample output contains the word “hello”.

```json
{"mempool-transactions":{"sequence":1,"added":[{"txid":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","vout":[{"value":0,"scriptpubkey":"6a0568656c6c6f"}]}]}}
```

Run `python sentinel_engine.py --replay sample.jsonl --term hello`. Expect one OP_RETURN match at output 0 with five bytes of data. Replay has no network access requirement and rejects `--notify`.

### Observe the public feed

Run `python sentinel_engine.py --live --term hello` for a read-only subscription. Stop with Ctrl+C. The listener requests `track-mempool` from mempool.space and consumes `mempool-transactions.added`. The service can disconnect, lag or miss transactions. A mempool sighting does not establish block confirmation, origin or intent.

- Repeat `--term` for case-insensitive literal matches on UTF-8 data extracted from OP_RETURN pushes. Without terms, all identified OP_RETURN outputs appear locally. Binary or malformed payloads cannot produce a phrase match.
- Set `--min-sats` to change the independent per-output value threshold (default 100,000,000 satoshis). Large outputs appear locally even when a phrase filter is active.
- Records include the transaction ID, output index, source, UTC observation time, sequence when available and a transaction link. For decodable OP_RETURN data they include the payload byte count, SHA-256 digest and matched terms. Replay timestamps show when you ran the replay. Keep the original frame for independent verification.
- Reconnects use backoff up to 60 seconds. A refused WebSocket handshake with HTTP 429 stops the process. The listener reports sequence gaps and remembers the latest 50,000 transaction IDs in memory. There is no gap recovery or durable deduplication.

### Opt in to ntfy

The `.github/handshake.json` file contains descriptive metadata. It grants no permissions and cannot change authentication, opt-in, replay, filtering or delivery.

Use a private topic with access controls. Set `NTFY_TOPIC_URL` to an HTTPS topic URL and optionally `NTFY_TOKEN` to a bearer token in your environment or local `.env`. Keep both out of version control. The listener needs neither the API key nor the web server's webhook settings.

Only `--live --notify` with at least one explicit `--term` enables messages. For example, run `python sentinel_engine.py --live --term hello --notify`. The sender publishes only matched OP_RETURN alerts. It sends a transaction reference, time, output amount and up to four matched labels. Raw payloads stay out of notifications. Choose terms accordingly because command arguments, output logs and notifications may reveal them.

Use a test topic first. Writes run outside the WebSocket reader. The queue holds 64 pending notifications. Failed or overflowed messages are logged and skipped. No automatic replay occurs on restart.

## Offline tests

```sh
python -m pip install httpx
python -m unittest discover -v
```

Tests use a local WebSocket server and mock external deliveries. No live credentials are needed.

## License & Sovereignty

Crafted for sovereign true-value exchange. Zero Ohmic drag (R = 0).
