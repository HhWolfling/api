"""Synthetic ntfy notifications. No network or credentials required."""

import unittest
from unittest.mock import patch

import requests

from ntfy_sink import publish, valid_topic


URL = "https://notify.example.invalid:8443/test_only-1"
EVENT = {
    "event": "OP_RETURN_DETECTED", "txid": "ab" * 32,
    "vout_index": 3, "value_sats": 0, "observed_at": "2026-01-02T03:04:05Z",
    "matched_terms": ["café", "example"],
}


class NtfyTest(unittest.TestCase):
    def setUp(self):
        self.post = self.enterContext(patch("ntfy_sink.requests.post"))
        self.post.return_value.status_code = 200

    def test_topic(self):
        for url in (URL, "https://example.invalid/test", "https://[::1]:8080/test"):
            self.assertTrue(valid_topic(url))
        for url in ("", "http://host/t", "https:///t", "https://user@host/t",
                    "https://host:0/t", "https://host:65536/t", "https://[::1/t",
                    "https://./t", "https://host..example/t", "https://host:/t",
                    "https://host/", "https://host/a/b", URL + "?", URL + "#",
                    URL + "?actions=x", URL + "#fragment", URL + "/..",
                    URL + "%2f", URL + "\n", " " + URL, URL + "x" * 65):
            with self.subTest(url=url):
                self.assertFalse(valid_topic(url))
                self.assertFalse(publish(url, "", EVENT))
        self.post.assert_not_called()

    def test_plain_text_allowlist(self):
        event = dict(EVENT, asm="private-asm", payload="private-data", notes="private-notes")
        self.assertTrue(publish(URL, "tk_example", event))
        self.post.assert_called_once()
        args, kwargs = self.post.call_args
        self.assertEqual(args, (URL,))
        self.assertEqual(kwargs["headers"], {"Content-Type": "text/plain; charset=utf-8",
                                             "Authorization": "Bearer tk_example"})
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(kwargs["timeout"], (2, 4))
        body = kwargs["data"].decode()
        for text in (EVENT["event"], EVENT["txid"], "Output 3", "0 sats",
                     EVENT["observed_at"], "café", "example"):
            self.assertIn(text, body)
        self.assertNotIn("private-", body)
        self.assertNotIn("tk_example", body)

    def test_bounded_terms_and_no_auth(self):
        event = dict(EVENT, matched_terms=["bad\nActions: injected"] + ["🔥" * 1000] * 100)
        self.assertTrue(publish(URL, "", event))
        kwargs = self.post.call_args.kwargs
        self.assertEqual(set(kwargs["headers"]), {"Content-Type"})
        self.assertNotIn(b"injected", kwargs["data"])
        self.assertLess(len(kwargs["data"]), 1024)

    def test_invalid_inputs(self):
        self.assertFalse(publish(URL, "bad\r\nActions: injected", EVENT))
        for change in ({"event": "other"}, {"txid": "xyz"}, {"observed_at": "now"},
                       {"value_sats": -1}, {"vout_index": True}):
            self.assertFalse(publish(URL, "", EVENT | change))
        self.post.assert_not_called()

    def test_rejects_nonmatches_without_posting(self):
        missing = EVENT.copy()
        del missing["matched_terms"]
        for event in (
            dict(EVENT, event="HIGH_VALUE_OUTPUT", value_sats=100_000_000),
            missing,
            dict(EVENT, matched_terms=None),
            dict(EVENT, matched_terms="tag"),
            dict(EVENT, matched_terms=[]),
            dict(EVENT, matched_terms=["", "   ", 1]),
        ):
            with self.subTest(event=event):
                self.post.reset_mock()
                self.assertFalse(publish(URL, "", event))
                self.post.assert_not_called()

    def test_status_and_transport(self):
        event = EVENT
        for status in (199, 200, 204, 299, 302, 401, 429, 500):
            self.post.return_value.status_code = status
            self.assertEqual(publish(URL, "", event), 200 <= status < 300)
        self.assertIn(b"OP_RETURN_DETECTED", self.post.call_args.kwargs["data"])
        self.post.side_effect = requests.Timeout(URL)
        with self.assertNoLogs():
            self.assertFalse(publish(URL, "", event))
        self.assertEqual(self.post.call_count, 9)
