"""Version-pinned access to the upstream Jina meta-prompt.

The prompt is fetched only when explicitly requested. It is not downloaded at
Hub startup and it is not required for direct Search/Reader API calls.
"""

import urllib.error
import urllib.request

META_PROMPT_VERSION = "v12"
META_PROMPT_URL = "https://docs.jina.ai/" + META_PROMPT_VERSION


def fetch_meta_prompt(timeout_seconds=15):
    """Fetch the pinned prompt as plain text; caller decides whether to cache it."""
    request = urllib.request.Request(
        META_PROMPT_URL,
        headers={"Accept": "text/plain", "User-Agent": "JARVIS-Intelligence-Core/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return response.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError("Unable to fetch Jina meta-prompt " + META_PROMPT_VERSION + ": " + str(exc)) from exc
