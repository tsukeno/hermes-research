"""Run trace for HermesResearch."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class Step:
    index: int
    title: str
    tool: str
    args: dict
    ok: bool
    output_preview: str
    prompt_tokens: int
    completion_tokens: int
    duration_ms: int


@dataclass
class Trace:
    run_id: str
    question: str
    backend: str
    model: str
    started_at: float
    finished_at: float = 0.0
    steps: list[Step] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    report: str = ""

    def add_step(self, step: Step) -> None:
        self.steps.append(step)

    @property
    def total_prompt_tokens(self) -> int:
        return sum(s.prompt_tokens for s in self.steps)

    @property
    def total_completion_tokens(self) -> int:
        return sum(s.completion_tokens for s in self.steps)

    @property
    def total_tokens(self) -> int:
        return self.total_prompt_tokens + self.total_completion_tokens

    def to_dict(self) -> dict:
        data = asdict(self)
        data["total_prompt_tokens"] = self.total_prompt_tokens
        data["total_completion_tokens"] = self.total_completion_tokens
        data["total_tokens"] = self.total_tokens
        return data

    def save(self, runs_dir: Path) -> Path:
        runs_dir.mkdir(parents=True, exist_ok=True)
        path = runs_dir / f"{self.run_id}.json"
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return path


def new_run_id() -> str:
    return time.strftime("run-%Y%m%d-%H%M%S")
