"""Tests for the tools layer (network calls are monkeypatched)."""

from __future__ import annotations

from researchagent import tools


SAMPLE_DDG_HTML = """
<div class="result">
  <a class="result__a" href="https://example.com/llama">Llama 3 release notes</a>
  <a class="result__snippet">Llama 3 is the latest open-weights model from Meta with broad licensing.</a>
</div>
<div class="result">
  <a class="result__a" href="https://example.com/hermes">NousResearch Hermes 3</a>
  <a class="result__snippet">Hermes 3 is fine-tuned on Llama 3 with strong tool-use evaluations.</a>
</div>
"""


def test_search_web_parses_results(monkeypatch):
    monkeypatch.setattr(tools, "_http_get", lambda url, timeout=20: SAMPLE_DDG_HTML)
    result = tools.search_web("hermes vs llama", max_results=2)
    assert result.ok
    assert result.meta["count"] == 2
    assert result.meta["results"][0]["url"] == "https://example.com/llama"
    assert "Hermes 3" in result.meta["results"][1]["title"]


def test_fetch_url_strips_html(monkeypatch):
    html = "<html><body><h1>Hello</h1><p>Hermes is <b>fine-tuned</b> on Llama.</p></body></html>"
    monkeypatch.setattr(tools, "_http_get", lambda url, timeout=20: html)
    result = tools.fetch_url("https://example.com/page", max_chars=200)
    assert "Hermes is fine-tuned on Llama" in result.output
    assert "<" not in result.output


def test_extract_facts_picks_relevant_sentences():
    text = (
        "Hermes is an open-weights model. Llama 3 powers many derivatives. "
        "The Hermes 3 model excels at tool use. Cats are unrelated to LLMs."
    )
    result = tools.extract_facts(text, focus="hermes tool use", max_facts=3)
    assert result.ok
    assert any("tool use" in fact for fact in result.meta["facts"])
