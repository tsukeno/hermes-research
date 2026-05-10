# HermesResearch

[![Tests](https://img.shields.io/badge/tests-4%20passed-success)](#tests)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![LLM](https://img.shields.io/badge/llm-hermes%20%7C%20openrouter%20%7C%20openai%20%7C%20anthropic-7c3aed)](#use-a-real-llm-backend)
[![Interface](https://img.shields.io/badge/interface-telegram%20%7C%20cli-2dd4bf)](#telegram-interface)
[![License](https://img.shields.io/badge/license-MIT-lightgrey)](#license)

A Telegram-native web research agent. Send a question, the agent searches the
open web, fetches the top sources, extracts focused facts, and replies with a
cited markdown report. Powered by **Hermes** (Nous Research) via OpenRouter,
with OpenAI / Anthropic / deterministic dry-run as alternative backends.

![HermesResearch on Telegram](proof/proof-03-telegram-chat.png)

```text
You: What is Nous Hermes 3 and how does it differ from base Llama 3
Bot: # Research report
     ## Findings
     ### 1. Hermes 3 - NOUS RESEARCH
     - Hermes 3 was created by fine-tuning Llama 3.1 8B, 70B and 405B...
     ## Sources
     1. https://nousresearch.com/hermes3
     2. https://huggingface.co/NousResearch/Hermes-3-Llama-3.2-3B
     _powered by Hermes via openrouter | 1429 tokens | 8 steps_
```

## What is real here

- Live DuckDuckGo web search (no API key, no scraping ToS abuse)
- Real HTTP fetch of result pages with a polite User-Agent
- Focused fact extraction (LLM-guided when a real backend is configured,
  deterministic heuristic in dry-run mode)
- Markdown report with explicit numbered citations
- Persistent JSON traces with prompt + completion token accounting
- Stdlib-only runtime (no `requests`, no SDKs, no scraping libs)
- Both **CLI** and **Telegram bot** front-ends

## Project layout

```text
research-agent/
├── researchagent/
│   ├── agent.py        # ReAct loop: plan -> search -> fetch -> extract -> compose
│   ├── cli.py          # `researchagent ask` and `researchagent telegram`
│   ├── llm.py          # OpenRouter (Hermes) / OpenAI / Anthropic / dryrun
│   ├── tools.py        # search_web, fetch_url, extract_facts
│   ├── telegram.py     # long-polling bot using stdlib HTTP
│   └── trace.py        # run trace + manifest persistence
├── tests/              # 4 pytest cases, network monkeypatched
├── runs/               # real run traces + manifest.json
├── proof/              # application-ready proof PNGs
├── scripts/
│   └── generate_proof.py
├── pyproject.toml
└── README.md
```

## Quickstart (offline, no API key)

```bash
python3 -m researchagent.cli ask \
  "What is Nous Hermes 3 and how does it differ from base Llama 3" \
  --backend dryrun --print-report
```

The dry-run backend uses a deterministic local responder while still hitting
the live web for search and fetch, so the example produces a real cited
report from the open internet.

## Use a real LLM backend

```bash
# Hermes (recommended) via OpenRouter
export OPENROUTER_API_KEY=sk-or-...
python3 -m researchagent.cli ask "compare hermes 3 vs llama 3 for tool use" \
  --backend openrouter \
  --model nousresearch/hermes-3-llama-3.1-70b

# OpenAI
export OPENAI_API_KEY=sk-...
python3 -m researchagent.cli ask "..." --backend openai --model gpt-4o-mini

# Anthropic
export ANTHROPIC_API_KEY=sk-ant-...
python3 -m researchagent.cli ask "..." --backend anthropic --model claude-3-5-sonnet-latest
```

## Telegram interface

1. Talk to [@BotFather](https://t.me/BotFather) and create a bot. Copy the
   token it returns.
2. Run the bot locally:

   ```bash
   export TELEGRAM_BOT_TOKEN=123456:ABC...
   export OPENROUTER_API_KEY=sk-or-...
   python3 -m researchagent.cli telegram --backend openrouter
   ```
3. Open the bot in Telegram, send `/start`, then ask any research question.

The bot keeps running and accepts unlimited messages while the process is
alive. Every conversation produces a JSON trace in `runs/`.

## Tests

```bash
python3 -m pytest -v
```

Covers:

- DuckDuckGo HTML parsing (network monkeypatched)
- HTML stripping for `fetch_url`
- Focused fact extraction
- End-to-end agent run with mocked network

## License

MIT License. See `LICENSE`.
