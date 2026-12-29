"""Send one plain-text notification to an operator-configured ntfy topic."""

from datetime import datetime, timezone
import re
from urllib.parse import urlsplit

import requests

_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_AUTHORITY = re.compile(rf"(?:{_LABEL}(?:\.{_LABEL})*|\[[0-9a-fA-F:.]+\])(?::[0-9]+)?")


def valid_topic(url: str) -> bool:
    """Allow a single ntfy topic on an HTTPS host, optionally with a port."""
    if not isinstance(url, str) or re.search(r"[\x00-\x20\x7f?#]", url):
        return False
    try:
        parts = urlsplit(url)
        return bool(
            parts.scheme == "https" and parts.hostname and parts.port != 0
            and _AUTHORITY.fullmatch(parts.netloc)
            and re.fullmatch(r"/[a-zA-Z0-9_-]{1,64}", parts.path)
        )
    except ValueError:
        return False


def _message(event: dict) -> bytes:
    kind, txid = event["event"], event["txid"]
    index, sats = event["vout_index"], event["value_sats"]
    observed = datetime.fromisoformat(event["observed_at"])
    terms = event.get("matched_terms", [])
    if (kind != "OP_RETURN_DETECTED"
            or not re.fullmatch(r"[a-fA-F0-9]{64}", txid)
            or type(index) is not int or not 0 <= index <= 0xffffffff
            or type(sats) is not int or not 0 <= sats <= 2_100_000_000_000_000
            or observed.tzinfo != timezone.utc or not isinstance(terms, list)
            or not any(isinstance(term, str) and term.strip() for term in terms)):
        raise ValueError("Invalid notification")
    # Only configured terms belong here. Never forward raw transaction data.
    labels = [term[:40] for term in terms[:4] if isinstance(term, str) and term.isprintable()]
    stamp = observed.isoformat().replace("+00:00", "Z")
    body = f"ChainSentinel {kind}\n{txid}\nOutput {index} • {sats} sats • {stamp}"
    if labels:
        body += "\nMatched " + ", ".join(labels)
    return body.encode("utf-8")


def publish(topic_url: str, token: str, event: dict) -> bool:
    """Return True only for a 2xx acknowledgement. Do not retry or log secrets."""
    if not valid_topic(topic_url):
        return False
    headers = {"Content-Type": "text/plain; charset=utf-8"}
    if token:
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
            return False
        headers["Authorization"] = f"Bearer {token}"
    try:
        message = _message(event)
    except (KeyError, TypeError, ValueError):
        return False
    try:
        response = requests.post(topic_url, data=message, headers=headers,
                                 timeout=(2, 4), allow_redirects=False)
    except requests.RequestException:
        return False
    return 200 <= response.status_code < 300
