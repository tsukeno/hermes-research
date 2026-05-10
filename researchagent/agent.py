"""HermesResearch agent loop.

Given a research question, the agent runs a small ReAct-style loop:

1. Plan: ask the LLM to formulate a focused web search query.
2. Search: hit DuckDuckGo via ``search_web``.
3. Fetch: download the top N pages via ``fetch_url``.
4. Extract: pull focused facts and citations.
5. Compose: produce a markdown report referencing each source.

Every step records prompt/completion tokens into the trace so the dashboard
and Telegram bot can show real cost numbers.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import tools
from .llm import LLMClient, LLMResponse
from .trace import Step, Trace, new_run_id


SYSTEM_PROMPT = """You are HermesResearch, a careful web research agent.
Respond with a single JSON object describing the next tool call.
Tools: search_web(query), fetch_url(url), extract_facts(focus), finish(summary).
"""


def _llm_user(stage: str, question: str, context: str = "") -> str:
    return f"stage: {stage}\nquestion: {question}\ncontext: {context[:600]}"


def _shorten(text: str, limit: int = 320) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def run_research(
    question: str,
    backend: str = "dryrun",
    model: str | None = None,
    runs_dir: str = "runs",
    top_k_pages: int = 3,
) -> Trace:
    client = LLMClient(backend=backend, model=model)
    trace = Trace(
        run_id=new_run_id(),
        question=question,
        backend=client.backend,
        model=client.model,
        started_at=time.time(),
    )

    # 1. plan_query
    plan_response = client.complete(
        SYSTEM_PROMPT,
        [{"role": "user", "content": _llm_user("plan_query", question)}],
    )
    plan_call = _parse_json(plan_response.content) or {"args": {"query": question}}
    search_query = plan_call.get("args", {}).get("query") or question
    started = time.time()
    search_result = tools.search_web(search_query, max_results=top_k_pages + 2)
    trace.add_step(_step(1, "Plan and search", "search_web", {"query": search_query}, search_result, plan_response, started))

    # 2. fetch top pages
    pages: list[dict] = []
    for index, hit in enumerate(search_result.meta["results"][:top_k_pages], start=1):
        fetch_user = _llm_user("fetch_top", question, f"url: {hit['url']}\nrank: {hit['rank']}")
        fetch_response = client.complete(SYSTEM_PROMPT, [{"role": "user", "content": fetch_user}])
        started = time.time()
        try:
            fetched = tools.fetch_url(hit["url"], max_chars=6000)
        except Exception as error:  # pragma: no cover - network defensive
            fetched = tools.ToolResult(
                name="fetch_url",
                args={"url": hit["url"]},
                ok=False,
                output=f"failed: {error}",
                meta={"error": str(error)},
            )
        trace.add_step(
            _step(
                len(trace.steps) + 1,
                f"Fetch source #{index}: {hit['title'][:60]}",
                "fetch_url",
                {"url": hit["url"]},
                fetched,
                fetch_response,
                started,
            )
        )
        pages.append({"hit": hit, "text": fetched.output if fetched.ok else ""})

    # 3. extract facts per page
    extracted: list[dict] = []
    for index, page in enumerate(pages, start=1):
        if not page["text"]:
            continue
        extract_user = _llm_user("extract_facts", question, page["text"])
        extract_response = client.complete(SYSTEM_PROMPT, [{"role": "user", "content": extract_user}])
        started = time.time()
        result = tools.extract_facts(page["text"], focus=question, max_facts=4)
        trace.add_step(
            _step(
                len(trace.steps) + 1,
                f"Extract facts from source #{index}",
                "extract_facts",
                {"focus": question},
                result,
                extract_response,
                started,
            )
        )
        extracted.append({"hit": page["hit"], "facts": result.meta["facts"]})

    # 4. compose markdown report
    finish_response = client.complete(
        SYSTEM_PROMPT,
        [{"role": "user", "content": _llm_user("finish", question, json.dumps(extracted)[:1200])}],
    )
    started = time.time()
    report = _compose_report(question, extracted)
    trace.add_step(
        Step(
            index=len(trace.steps) + 1,
            title="Compose markdown report",
            tool="finish",
            args={"summary": "report ready"},
            ok=True,
            output_preview=_shorten(report),
            prompt_tokens=finish_response.prompt_tokens,
            completion_tokens=finish_response.completion_tokens,
            duration_ms=int((time.time() - started) * 1000),
        )
    )

    trace.report = report
    trace.sources = [
        {"rank": item["hit"]["rank"], "title": item["hit"]["title"], "url": item["hit"]["url"]}
        for item in extracted
    ]
    trace.finished_at = time.time()
    trace.save(Path(runs_dir))
    return trace


def _step(index, title, tool_name, args, tool_result, llm_response: LLMResponse, started: float) -> Step:
    return Step(
        index=index,
        title=title,
        tool=tool_name,
        args=args,
        ok=tool_result.ok,
        output_preview=_shorten(tool_result.output),
        prompt_tokens=llm_response.prompt_tokens,
        completion_tokens=llm_response.completion_tokens,
        duration_ms=int((time.time() - started) * 1000),
    )


def _parse_json(content: str) -> dict | None:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return None


def _compose_report(question: str, extracted: list[dict]) -> str:
    if not extracted:
        return f"# Research report\n\n**Question**: {question}\n\nNo sources could be retrieved."
    lines = [f"# Research report", "", f"**Question**: {question}", "", "## Findings"]
    for index, item in enumerate(extracted, start=1):
        hit = item["hit"]
        lines.append(f"\n### {index}. {hit['title']}")
        lines.append(f"Source: {hit['url']}\n")
        for fact in item["facts"]:
            lines.append(f"- {fact}")
    lines.append("\n## Sources")
    for index, item in enumerate(extracted, start=1):
        lines.append(f"{index}. [{item['hit']['title']}]({item['hit']['url']})")
    return "\n".join(lines)
