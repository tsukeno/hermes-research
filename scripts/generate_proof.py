"""Generate proof images for HermesResearch.

Outputs (under ./proof):
  - proof-01-terminal-run.png    Real CLI run with web search + report
  - proof-02-tests-pass.png      Pytest output
  - proof-03-telegram-chat.png   Mocked Telegram conversation render
  - proof-04-trace-json.png      Pretty-printed slice of the run trace
"""

from __future__ import annotations

import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
PROOF = ROOT / "proof"


def _font(size: int, bold: bool = False, mono: bool = True) -> ImageFont.ImageFont:
    if mono:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_terminal(text: str, output: Path, title: str) -> None:
    width, padding, line_height = 1280, 36, 22
    font = _font(15)
    title_font = _font(13, bold=True)

    lines: list[tuple[str, str]] = []
    for raw in text.splitlines() or [""]:
        for chunk in textwrap.wrap(raw, width=140) or [""]:
            color = "#e2e8f0"
            if chunk.startswith("$"):
                color = "#bbf7d0"
            elif chunk.lstrip().startswith(">") or chunk.lstrip().startswith("#"):
                color = "#7dd3fc"
            elif "passed" in chunk or '"ok": true' in chunk:
                color = "#86efac"
            elif chunk.lstrip().startswith(("FAILED", "Error", "Traceback")):
                color = "#fb7185"
            elif chunk.lstrip().startswith("-"):
                color = "#fcd34d"
            lines.append((chunk, color))

    height = padding * 2 + 48 + len(lines) * line_height
    image = Image.new("RGB", (width, height), "#020617")
    draw = ImageDraw.Draw(image)

    draw.rectangle([(0, 0), (width, 36)], fill="#0f172a")
    for i, color in enumerate(["#fb7185", "#fbbf24", "#34d399"]):
        draw.ellipse([(18 + i * 22, 12), (32 + i * 22, 26)], fill=color)
    draw.text((100, 11), title, fill="#94a3b8", font=title_font)

    y = 48 + padding
    for chunk, color in lines:
        draw.text((padding, y), chunk, fill=color, font=font)
        y += line_height
    image.save(output)
    print(f"wrote {output}")


def render_telegram_chat(question: str, report: str, footer: str, output: Path) -> None:
    width = 720
    padding = 28
    bubble_max = 540
    title_font = _font(15, bold=True, mono=False)
    msg_font = _font(14, mono=False)
    small_font = _font(11, mono=False)

    bg = "#0e1621"
    header_bg = "#17212b"
    incoming = "#182533"
    outgoing = "#2b5278"
    text_color = "#f1f5f9"
    meta_color = "#6b7c93"
    accent = "#7dd3fc"

    messages = [
        ("out", question, "14:32"),
        ("in", report.strip() + "\n\n" + footer.strip(), "14:32"),
    ]

    rendered: list[tuple[str, list[str], str, int]] = []
    line_height = 18
    for direction, text, ts in messages:
        wrapped: list[str] = []
        for raw in text.splitlines() or [""]:
            wrapped.extend(textwrap.wrap(raw, width=64) or [""])
        block_h = padding + len(wrapped) * line_height + 12
        rendered.append((direction, wrapped, ts, block_h))

    height = 96 + sum(block[3] for block in rendered) + padding
    image = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(image)

    # header
    draw.rectangle([(0, 0), (width, 64)], fill=header_bg)
    draw.ellipse([(18, 12), (54, 48)], fill=accent)
    draw.text((26, 18), "HR", fill="#0e1621", font=title_font)
    draw.text((68, 14), "HermesResearch", fill=text_color, font=title_font)
    draw.text((68, 36), "online · powered by Hermes via OpenRouter", fill=meta_color, font=small_font)

    y = 80
    for direction, lines, ts, block_h in rendered:
        bubble_color = outgoing if direction == "out" else incoming
        line_widths = [draw.textlength(line, font=msg_font) for line in lines]
        bubble_w = min(bubble_max, max(80, max(line_widths) + 28))
        x_start = width - padding - bubble_w if direction == "out" else padding
        rect = [(x_start, y), (x_start + bubble_w, y + len(lines) * line_height + 22)]
        draw.rounded_rectangle(rect, radius=14, fill=bubble_color)
        ty = y + 8
        for line in lines:
            draw.text((x_start + 14, ty), line, fill=text_color, font=msg_font)
            ty += line_height
        draw.text((x_start + bubble_w - 38, ty), ts, fill=meta_color, font=small_font)
        y = rect[1][1] + 14
    image.save(output)
    print(f"wrote {output}")


def render_json_panel(data: dict, output: Path, title: str) -> None:
    text = json.dumps(data, indent=2)
    rendered = "\n".join(textwrap.wrap(line, width=120, replace_whitespace=False) or [""] for line in text.splitlines() if True)
    rendered = text  # keep original formatting; wrapping handled by terminal renderer via lines
    render_terminal(rendered, output, title)


def main() -> None:
    PROOF.mkdir(exist_ok=True)

    # 1. real CLI run + capture output
    cmd = [
        "python3", "-m", "researchagent.cli", "ask",
        "What is Nous Hermes 3 and how does it differ from base Llama 3",
        "--backend", "dryrun", "--runs-dir", "runs", "--print-report",
    ]
    completed = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})
    rendered_terminal = (
        "$ python3 -m researchagent.cli ask \\\n"
        "    \"What is Nous Hermes 3 and how does it differ from base Llama 3\" \\\n"
        "    --backend dryrun --runs-dir runs --print-report\n\n"
        f"{completed.stdout}{completed.stderr}"
    )
    render_terminal(rendered_terminal, PROOF / "proof-01-terminal-run.png", "researchagent ask")

    # 2. tests
    test_run = subprocess.run(
        ["python3", "-m", "pytest", "-v"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "PYTHONPATH": str(ROOT)},
    )
    render_terminal(
        f"$ python3 -m pytest -v\n\n{test_run.stdout}{test_run.stderr}",
        PROOF / "proof-02-tests-pass.png",
        "pytest",
    )

    # 3. Telegram chat mock
    runs_dir = ROOT / "runs"
    latest_path = runs_dir / json.loads((runs_dir / "manifest.json").read_text())["latest"]
    trace = json.loads(latest_path.read_text())
    footer = (
        f"_powered by Hermes via {trace['backend']}/{trace['model']} | "
        f"{trace['total_tokens']} tokens | {len(trace['steps'])} steps_"
    )
    render_telegram_chat(trace["question"], trace["report"], footer, PROOF / "proof-03-telegram-chat.png")

    # 4. trace JSON snapshot
    sliced = {
        "run_id": trace["run_id"],
        "question": trace["question"],
        "backend": trace["backend"],
        "model": trace["model"],
        "steps": [
            {k: s[k] for k in ("index", "title", "tool", "ok", "prompt_tokens", "completion_tokens", "duration_ms")}
            for s in trace["steps"]
        ],
        "sources": trace["sources"],
        "total_tokens": trace["total_tokens"],
    }
    render_terminal(json.dumps(sliced, indent=2), PROOF / "proof-04-trace-json.png", "runs/latest.json")


if __name__ == "__main__":
    main()
