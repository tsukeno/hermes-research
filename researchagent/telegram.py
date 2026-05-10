"""Telegram bot interface for HermesResearch.

Uses long-polling against the Bot API with stdlib HTTP. No external
dependencies are required, which keeps the project deployable on any host.

Set ``TELEGRAM_BOT_TOKEN`` in the environment, then run:

    python3 -m researchagent.cli telegram --backend openrouter

The bot accepts plain text messages, runs the research agent, and replies
with a Markdown report and a short token-usage footer.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from .agent import run_research


API_BASE = "https://api.telegram.org/bot{token}/{method}"


def _api(token: str, method: str, params: dict | None = None) -> dict:
    url = API_BASE.format(token=token, method=method)
    data = urllib.parse.urlencode(params or {}).encode("utf-8")
    request = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(request, timeout=70) as response:
        return json.loads(response.read().decode("utf-8"))


def _send_message(token: str, chat_id: int, text: str) -> None:
    chunks = [text[i : i + 3500] for i in range(0, len(text), 3500)] or [""]
    for chunk in chunks:
        _api(
            token,
            "sendMessage",
            {"chat_id": chat_id, "text": chunk, "parse_mode": "Markdown", "disable_web_page_preview": "true"},
        )


def _send_typing(token: str, chat_id: int) -> None:
    try:
        _api(token, "sendChatAction", {"chat_id": chat_id, "action": "typing"})
    except urllib.error.URLError:
        pass


def run_bot(backend: str = "openrouter", model: str | None = None, runs_dir: str = "runs", poll_timeout: int = 30) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set")

    me = _api(token, "getMe").get("result", {})
    print(f"HermesResearch bot started as @{me.get('username')} (backend={backend}, model={model or 'default'})")

    offset = 0
    while True:
        try:
            payload = _api(token, "getUpdates", {"timeout": poll_timeout, "offset": offset})
        except urllib.error.URLError as error:
            print(f"polling error: {error}; retrying in 3s")
            time.sleep(3)
            continue

        for update in payload.get("result", []):
            offset = update["update_id"] + 1
            message = update.get("message")
            if not message:
                continue
            chat_id = message["chat"]["id"]
            text = (message.get("text") or "").strip()
            if not text:
                continue
            if text.startswith("/start"):
                _send_message(
                    token,
                    chat_id,
                    "Hi, I am *HermesResearch*. Send me a question and I will search the web, "
                    "extract facts, and reply with a cited markdown report.",
                )
                continue
            _send_typing(token, chat_id)
            try:
                trace = run_research(text, backend=backend, model=model, runs_dir=runs_dir)
                footer = (
                    f"\n\n_powered by Hermes via {trace.backend}/{trace.model} | "
                    f"{trace.total_tokens} tokens | {len(trace.steps)} steps_"
                )
                _send_message(token, chat_id, trace.report + footer)
            except Exception as error:  # pragma: no cover - bot reliability
                _send_message(token, chat_id, f"sorry, research failed: `{error}`")
