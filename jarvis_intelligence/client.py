"""Small stdlib-only client for Jina Search and Reader.

The client is deliberately opt-in: importing JARVIS or starting the Hub never
requires a Jina API key or a network connection.
"""

import json
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from .config import JinaConfig


class JinaConfigurationError(RuntimeError):
    """Raised when a Jina request is attempted without configuration."""


class JinaAPIError(RuntimeError):
    """Raised for HTTP, transport, or invalid-response errors from Jina."""


class JinaClient:
    def __init__(self, config: Optional[JinaConfig] = None):
        self.config = config or JinaConfig.from_env()

    def is_configured(self) -> bool:
        return bool(self.config.api_key)

    def search(self, query: str, *, country: Optional[str] = "FR",
               language: Optional[str] = "fr", limit: Optional[int] = None) -> Dict[str, Any]:
        """Search the web and return Jina's parsed JSON response."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        payload: Dict[str, Any] = {"q": query.strip()}
        if country:
            payload["gl"] = country
        if language:
            payload["hl"] = language
        if limit is not None:
            if not isinstance(limit, int) or limit < 1:
                raise ValueError("limit must be a positive integer")
            payload["num"] = limit
        return self._post_json(self.config.search_base_url + "/", payload)

    def read(self, url: str) -> Dict[str, Any]:
        """Read one public URL and return Jina's parsed JSON response."""
        if not isinstance(url, str) or not url.strip():
            raise ValueError("url must be a non-empty string")
        normalized = url.strip()
        if not normalized.startswith(("https://", "http://")):
            raise ValueError("url must start with http:// or https://")
        return self._post_json(self.config.reader_base_url + "/", {"url": normalized})

    def _post_json(self, endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self.config.api_key:
            raise JinaConfigurationError(
                "JINA_API_KEY is not configured. Set it in the environment before using Jina."
            )
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": "Bearer " + self.config.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise JinaAPIError("Jina returned HTTP " + str(exc.code) + ": " + detail) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise JinaAPIError("Unable to reach Jina: " + str(exc)) from exc

        try:
            result = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise JinaAPIError("Jina returned a response that is not valid JSON") from exc
        if not isinstance(result, dict):
            raise JinaAPIError("Jina returned an unexpected JSON response")
        return result
