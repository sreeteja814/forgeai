"""Loads the committed prompt templates in /prompts. Placeholders use {{name}}."""
from __future__ import annotations

from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"


def render(name: str, **vars) -> str:
    text = (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
    for k, v in vars.items():
        text = text.replace("{{" + k + "}}", str(v))
    if "{{" in text:
        missing = text[text.find("{{"):text.find("}}") + 2]
        raise KeyError(f"prompt {name}: unfilled placeholder {missing}")
    return text


SYSTEM = "You are a careful component of an automated agent factory. Follow the instructions exactly."
