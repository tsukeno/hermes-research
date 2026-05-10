"""Web research tools.

The agent gets a small, well-typed tool layer to interact with the open web:

- ``search_web``: DuckDuckGo HTML endpoint, no API key, returns ranked links.
- ``fetch_url``: download a page over HTTPS with a polite User-Agent.
- ``extract_text``: strip HTML to readable text the LLM can reason over.

Tools are deliberately minimal and stdlib-only so the project has no runtime
dependencies and runs in any Python 3.10+ environment.
"""

from __future__ import annotations

import gzip
import io
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass


USER_AGENT = (
    "Mozilla/5.0 (compatible; HermesResearch/0.1; +https://github.com/hirarano/research-agent)"
)
DDG_URL = "https://duckduckgo.com/html/?q={query}"


@dataclass
class ToolResult:
    name: str
    args: dict
    ok: bool
    output: str
    meta: dict


def _http_get(url: str, timeout: int = 20) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Encoding": "gzip",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read()
        if response.headers.get("content-encoding") == "gzip":
            raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
        charset = response.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="replace")


_HTML_TAGS = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\s+")
_DDG_RESULT = re.compile(
    r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
    flags=re.DOTALL,
)
_DDG_SNIPPET = re.compile(
    r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
    flags=re.DOTALL,
)


def _strip_html(html: str) -> str:
    text = _HTML_TAGS.sub(" ", html)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
    return _WHITESPACE.sub(" ", text).strip()


def search_web(query: str, max_results: int = 5) -> ToolResult:
    """Run a DuckDuckGo HTML search and return ranked results."""
    encoded = urllib.parse.quote(query)
    html = _http_get(DDG_URL.format(query=encoded))
    links = _DDG_RESULT.findall(html)
    snippets = _DDG_SNIPPET.findall(html)
    results = []
    for index, (raw_url, title) in enumerate(links[:max_results]):
        url = urllib.parse.unquote(raw_url)
        if url.startswith("//duckduckgo.com/l/?uddg="):
            url = urllib.parse.unquote(url.split("uddg=")[1].split("&")[0])
        snippet = _strip_html(snippets[index]) if index < len(snippets) else ""
        results.append({"rank": index + 1, "title": _strip_html(title), "url": url, "snippet": snippet})
    output = "\n".join(f"[{r['rank']}] {r['title']} - {r['url']}\n    {r['snippet']}" for r in results)
    return ToolResult(
        name="search_web",
        args={"query": query, "max_results": max_results},
        ok=bool(results),
        output=output,
        meta={"results": results, "count": len(results)},
    )


def fetch_url(url: str, max_chars: int = 8000) -> ToolResult:
    """Fetch a URL and return its readable text (HTML stripped)."""
    html = _http_get(url)
    text = _strip_html(html)
    truncated = text[:max_chars]
    return ToolResult(
        name="fetch_url",
        args={"url": url, "max_chars": max_chars},
        ok=True,
        output=truncated,
        meta={"bytes": len(html), "chars": len(truncated)},
    )


def extract_facts(text: str, focus: str, max_facts: int = 5) -> ToolResult:
    """Heuristic fact extractor used by the dryrun backend.

    A real LLM backend produces this output via a structured prompt; this
    deterministic version splits the text into sentences and scores them
    against the focus keywords so demos work offline.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text)
    keywords = [k.lower() for k in re.findall(r"\w+", focus) if len(k) > 3]
    scored = []
    for sentence in sentences:
        lowered = sentence.lower()
        score = sum(lowered.count(keyword) for keyword in keywords)
        if score > 0 and 30 < len(sentence) < 280:
            scored.append((score, sentence.strip()))
    scored.sort(key=lambda item: (-item[0], len(item[1])))
    facts = [sentence for _score, sentence in scored[:max_facts]]
    return ToolResult(
        name="extract_facts",
        args={"focus": focus, "max_facts": max_facts},
        ok=bool(facts),
        output="\n".join(f"- {fact}" for fact in facts),
        meta={"facts": facts, "count": len(facts)},
    )
