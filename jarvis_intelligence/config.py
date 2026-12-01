"""Configuration for optional Jina AI integration."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class JinaConfig:
    api_key: str = ""
    search_base_url: str = "https://s.jina.ai"
    reader_base_url: str = "https://r.jina.ai"
    timeout_seconds: float = 30.0

    @classmethod
    def from_env(cls):
        """Read configuration without requiring a key at application startup."""
        return cls(
            api_key=os.getenv("JINA_API_KEY", "").strip(),
            search_base_url=os.getenv("JINA_SEARCH_BASE_URL", "https://s.jina.ai").rstrip("/"),
            reader_base_url=os.getenv("JINA_READER_BASE_URL", "https://r.jina.ai").rstrip("/"),
            timeout_seconds=float(os.getenv("JINA_TIMEOUT_SECONDS", "30")),
        )
