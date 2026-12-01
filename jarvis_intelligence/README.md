# JARVIS Intelligence Core — V1 foundation

Optional integration layer for Jina AI Search Foundation APIs.

## Safety and compatibility

- This package is independent from JARVIS Business V49, Concours, Content and the Hub.
- Nothing is imported by `jarvis-hub-v1.py` in this first step.
- Importing the package, starting the Hub, and running tests do not require a key or network access.
- No API key is stored in source control. Configure `JINA_API_KEY` as a Windows environment variable when ready.
- The client uses Python's standard library; no new package dependency is required.
- Search and Reader responses are returned as provider JSON. Downstream modules must validate and interpret results before acting on them.

## Configure later (Windows PowerShell)

```powershell
[Environment]::SetEnvironmentVariable("JINA_API_KEY", "YOUR_KEY", "User")
```

Open a new terminal after setting the variable. Do not paste the key into GitHub, source files, screenshots, or chat.

## Quick start

```python
from jarvis_intelligence import JinaClient

jina = JinaClient()
results = jina.search("concours ouverts aux résidents français", limit=5)
page = jina.read("https://example.org")
```

The example URL is illustrative; replace it with a real public URL before calling Reader.

## Implemented in V1 foundation

- Jina Search: `POST https://s.jina.ai/`
- Jina Reader: `POST https://r.jina.ai/`
- Bearer authentication, JSON headers, input validation, configurable timeout and normalized exceptions.
- No automatic retries yet: retry policy will be added only after measuring provider errors and rate limits.

## Meta-prompt

The upstream prompt is version-pinned to [Jina AI meta-prompt v12](https://github.com/jina-ai/meta-prompt/blob/main/v12.txt). Fetching it is explicit via:

```python
from jarvis_intelligence.meta_prompt import fetch_meta_prompt
prompt = fetch_meta_prompt()
```

It is guidance for an AI model, not an API client and not an autonomous agent. The direct Search/Reader client does not depend on downloading it.

## Next steps

1. Add offline unit tests and run them on the project's supported Python version.
2. Add a Hub diagnostics/settings panel behind an explicit opt-in, without touching Business V49.
3. Integrate Concours first; keep source URLs and retrieval timestamps with each candidate.
4. Integrate Content after source-quality checks are defined.
5. Consider reranking/embeddings only when a measured use case justifies their cost.
