"""End-to-end agent test with monkeypatched network."""

from __future__ import annotations

from researchagent import agent, tools


FAKE_PAGES = {
    "https://example.com/llama": (
        "Llama 3 is an open-weights model released by Meta. It is licensed for "
        "commercial use under specific terms. Llama 3 is widely used as a base model. "
        "Researchers fine-tune Llama for new capabilities."
    ),
    "https://example.com/hermes": (
        "Hermes 3 is fine-tuned on Llama 3 by Nous Research. Hermes 3 has strong "
        "tool-use benchmarks. The Hermes line emphasizes function calling and "
        "structured outputs."
    ),
}


SAMPLE_DDG_HTML = (
    '<a class="result__a" href="https://example.com/llama">Llama 3 release notes</a>'
    '<a class="result__snippet">Llama 3 open-weights release</a>'
    '<a class="result__a" href="https://example.com/hermes">Hermes 3 from Nous</a>'
    '<a class="result__snippet">Hermes 3 fine-tuned on Llama</a>'
)


def test_run_research_dryrun(tmp_path, monkeypatch):
    def fake_http(url, timeout=20):
        if "duckduckgo" in url:
            return SAMPLE_DDG_HTML
        for key, body in FAKE_PAGES.items():
            if url.startswith(key):
                return f"<html><body>{body}</body></html>"
        return ""

    monkeypatch.setattr(tools, "_http_get", fake_http)

    runs_dir = tmp_path / "runs"
    trace = agent.run_research(
        question="What is Hermes 3 and how does it relate to Llama 3?",
        backend="dryrun",
        runs_dir=str(runs_dir),
        top_k_pages=2,
    )

    assert trace.backend == "dryrun"
    assert trace.total_tokens > 0
    assert "Research report" in trace.report
    assert any("Hermes" in source["title"] for source in trace.sources)
    saved_files = list(runs_dir.glob("run-*.json"))
    assert len(saved_files) == 1
