"""Agent settings from `agent.toml`: the pinned provider and model (G-020, G-057) and the kill
switch (G-016)."""

from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, Field

from ..gapbench.schema import Mode

DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "agent.toml"


class AgentConfig(BaseModel):
    provider: str = "gemini"  # which company's API: "gemini" or "anthropic" (see llm.py)
    model: str = "gemini-3.5-flash-lite"
    effort: str = "high"
    max_tokens: int = 16000
    max_turns: int = 80
    enabled: dict[str, bool] = Field(default_factory=lambda: {"full_review": True, "change": True})

    def mode_enabled(self, mode: Mode) -> bool:
        key = "full_review" if mode is Mode.FULL_REVIEW else "change"
        return self.enabled.get(key, False)


def load_config(path: Path = DEFAULT_CONFIG) -> AgentConfig:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    return AgentConfig(
        provider=raw["model"].get("provider", "anthropic"),
        model=raw["model"]["id"],
        effort=raw["model"].get("effort", "high"),
        max_tokens=raw["model"].get("max_tokens", 16000),
        max_turns=raw["loop"].get("max_turns", 80),
        enabled=dict(raw.get("kill_switch", {})),
    )
