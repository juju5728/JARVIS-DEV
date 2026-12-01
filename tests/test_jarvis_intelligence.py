"""Offline tests for the optional Jina integration foundation."""

import json
import unittest
from unittest.mock import patch

from jarvis_intelligence import JinaClient, JinaConfig, JinaConfigurationError


class _FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class JinaClientTests(unittest.TestCase):
    def test_import_and_client_do_not_require_api_key(self):
        client = JinaClient(JinaConfig(api_key=""))
        self.assertFalse(client.is_configured())

    def test_missing_key_fails_only_when_request_is_made(self):
        client = JinaClient(JinaConfig(api_key=""))
        with self.assertRaises(JinaConfigurationError):
            client.search("test")

    def test_search_sends_expected_json_and_auth_headers(self):
        client = JinaClient(JinaConfig(api_key="test-key"))
        with patch("urllib.request.urlopen", return_value=_FakeResponse({"data": []})) as mocked:
            result = client.search("faits scientifiques", limit=5)
        request = mocked.call_args.args[0]
        self.assertEqual(result, {"data": []})
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(request.get_header("Accept"), "application/json")
        self.assertEqual(json.loads(request.data.decode("utf-8"))["q"], "faits scientifiques")
        self.assertEqual(json.loads(request.data.decode("utf-8"))["num"], 5)

    def test_reader_rejects_non_http_urls(self):
        client = JinaClient(JinaConfig(api_key="test-key"))
        with self.assertRaises(ValueError):
            client.read("file:///C:/private.txt")

    def test_search_rejects_empty_query(self):
        client = JinaClient(JinaConfig(api_key="test-key"))
        with self.assertRaises(ValueError):
            client.search("  ")


if __name__ == "__main__":
    unittest.main()
