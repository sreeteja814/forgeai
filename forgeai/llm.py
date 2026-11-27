"""LLM client: one OpenAI-compatible wrapper used by every stage.

Design choices that matter for a small, imperfect model:
  * Every call is tagged with a `task` name -> per-stage token accounting and
    easy fakes in tests.
  * Structured calls are validated with Pydantic; on failure the validation error
    is fed back and the call is retried (max 2 repairs). Invalid output never
    silently flows downstream.
  * 429 / transient errors back off and retry.
  * Optional disk cache (FORGE_CACHE=1) makes reruns reproducible and free.
  * The judge uses a *different* model from the agent (FORGE_JUDGE_MODEL) to
    reduce self-preference bias.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "qwen/qwen3.8-27b"          # agent + factory stages
DEFAULT_JUDGE_MODEL = "openai/gpt-oss-120b"      # different family -> less self-preference


class LLMError(RuntimeError):
    pass


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    by_task: dict = field(default_factory=dict)

    def add(self, task: str, p: int, c: int) -> None:
        self.calls += 1
        self.prompt_tokens += p
        self.completion_tokens += c
        t = self.by_task.setdefault(task, {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
        t["calls"] += 1
        t["prompt_tokens"] += p
        t["completion_tokens"] += c

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def to_dict(self) -> dict:
        return {"calls": self.calls, "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens, "total_tokens": self.total,
                "by_task": self.by_task}


def extract_json(text: str) -> Any:
    """Pull the first JSON object/array out of a model reply (handles ``` fences, chatter)."""
    if text is None:
        raise ValueError("empty reply")
    t = text.strip()
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    # find first balanced {...} or [...]
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start = t.find(open_c)
        while start != -1:
            depth, in_str, esc = 0, False, False
            for i in range(start, len(t)):
                ch = t[i]
                if in_str:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_str = False
                    continue
                if ch == '"':
                    in_str = True
                elif ch == open_c:
                    depth += 1
                elif ch == close_c:
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(t[start:i + 1])
                        except json.JSONDecodeError:
                            break
            start = t.find(open_c, start + 1)
    raise ValueError(f"no JSON found in reply: {t[:200]!r}")


class LLM:
    """Thin wrapper. `complete_fn` can be injected (tests use a scripted fake)."""

    def __init__(self, model: Optional[str] = None, judge_model: Optional[str] = None,
                 base_url: Optional[str] = None, api_key: Optional[str] = None,
                 complete_fn: Optional[Callable[..., tuple[str, int, int]]] = None,
                 cache_dir: Optional[str] = None, token_budget: Optional[int] = None):
        self.model = model or os.getenv("FORGE_MODEL", DEFAULT_MODEL)
        self.judge_model = judge_model or os.getenv("FORGE_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)
        self.usage = Usage()
        self.token_budget = token_budget or (int(os.getenv("FORGE_TOKEN_BUDGET")) if os.getenv("FORGE_TOKEN_BUDGET") else None)
        self._complete_fn = complete_fn
        self._client = None
        if complete_fn is None:
            from openai import OpenAI
            key = api_key or os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")
            if not key:
                raise LLMError("Set GROQ_API_KEY (or OPENAI_API_KEY) in the environment / .env")
            self._client = OpenAI(base_url=base_url or os.getenv("FORGE_BASE_URL", DEFAULT_BASE_URL), api_key=key,
                                  timeout=120, max_retries=0)  # we retry ourselves, visibly
        cache_env = os.getenv("FORGE_CACHE")
        self.cache_dir = Path(cache_dir or (".forge_cache" if cache_env == "1" else "")) if (cache_dir or cache_env == "1") else None
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ raw
    def budget_left(self) -> Optional[int]:
        return None if self.token_budget is None else self.token_budget - self.usage.total

    def _raw(self, messages: list[dict], model: str, temperature: float, max_tokens: int,
             json_mode: bool, task: str) -> str:
        if self.token_budget is not None and self.usage.total >= self.token_budget:
            raise LLMError(f"token budget exhausted ({self.usage.total}/{self.token_budget})")
        key = None
        if self.cache_dir:
            key = hashlib.sha256(json.dumps([messages, model, temperature, json_mode], sort_keys=True).encode()).hexdigest()
            f = self.cache_dir / f"{key}.json"
            if f.exists():
                d = json.loads(f.read_text(encoding="utf-8"))
                self.usage.add(task + "(cached)", 0, 0)
                return d["text"]
        if self._complete_fn is not None:
            text, p, c = self._complete_fn(messages=messages, model=model, temperature=temperature,
                                           max_tokens=max_tokens, json_mode=json_mode, task=task)
        else:
            text, p, c = self._call_api(messages, model, temperature, max_tokens, json_mode)
        self.usage.add(task, p, c)
        if key:
            (self.cache_dir / f"{key}.json").write_text(json.dumps({"text": text}), encoding="utf-8")
        return text

    def _call_api(self, messages, model, temperature, max_tokens, json_mode):
        delay = 2.0
        last = None
        extra = {}
        if "gpt-oss" in model:
            extra["reasoning_effort"] = "low"      # less hidden thinking -> fewer tokens, faster
        elif "qwen3" in model:
            extra["reasoning_format"] = "hidden"   # strip <think> from the reply
            extra["reasoning_effort"] = "none"     # no hidden thinking -> far fewer tokens
        for attempt in range(10):
            try:
                kw = dict(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
                if json_mode:
                    kw["response_format"] = {"type": "json_object"}
                if extra:
                    kw["extra_body"] = extra
                r = self._client.chat.completions.create(**kw)
                u = r.usage
                content = re.sub(r"<think>.*?</think>", "", r.choices[0].message.content or "", flags=re.S).strip()
                # reasoning models can spend the whole budget thinking -> empty answer; retry with more room
                if not content.strip() and max_tokens < 4000:
                    max_tokens = min(4000, max_tokens * 2)
                    print(f"      [llm] {model}: empty reply (budget spent on reasoning), retrying with "
                          f"max_tokens={max_tokens}", file=sys.stderr, flush=True)
                    continue
                return (content, getattr(u, "prompt_tokens", 0) or 0,
                        getattr(u, "completion_tokens", 0) or 0)
            except Exception as e:  # noqa: BLE001 - SDK raises many types
                last = e
                msg = str(e)
                if extra and "reasoning" in msg and ("400" in msg or "support" in msg):
                    extra = {}                      # provider rejected the reasoning param -> drop it
                    continue
                if "json_validate_failed" in msg or "response_format" in msg:
                    json_mode = False
                    continue
                if "Request too large" in msg or "reduce your message size" in msg:
                    # one request > per-minute cap. Groq counts max_tokens in the request size -> shrink it.
                    m = re.search(r"Limit (\d+), Requested (\d+)", msg)
                    if m:
                        over = int(m.group(2)) - int(m.group(1))
                        new_max = max_tokens - over - 150
                        if new_max >= 300:
                            print(f"      [llm] {model}: request over the per-minute cap by {over} tokens; "
                                  f"max_tokens {max_tokens} -> {new_max}", file=sys.stderr, flush=True)
                            max_tokens = new_max
                            continue
                    raise LLMError(f"Prompt alone is larger than {model}'s per-minute token cap; use a model with a "
                                   f"higher cap or smaller documents/chunks. Details: {msg[:300]}") from e
                if "per day" in msg or "(TPD)" in msg or "(RPD)" in msg:
                    raise LLMError(f"Groq DAILY limit reached for {model}. Wait for the reset, use another model "
                                   f"(FORGE_MODEL / FORGE_JUDGE_MODEL) or rerun later with FORGE_CACHE=1 to reuse "
                                   f"finished calls. Details: {msg[:300]}") from e
                if any(s in msg for s in ("429", "rate", "503", "502", "500", "timeout", "Timeout", "timed out",
                                          "overloaded", "Connection")):
                    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", msg)
                    wait = (int(m.group(1) or 0) * 60 + float(m.group(2)) + 1) if m else delay
                    wait = min(wait, 120)
                    print(f"      [llm] {model}: {msg[:110]!s} ... waiting {wait:.0f}s (attempt {attempt + 1}/10)",
                          file=sys.stderr, flush=True)
                    time.sleep(wait)
                    delay = min(delay * 2, 60)
                    continue
                raise LLMError(msg) from e
        raise LLMError(f"API failed after retries: {last}")

    # ------------------------------------------------------------- public
    def text(self, system: str, user: str, *, task: str, temperature: float = 0.2,
             max_tokens: int = 1500, judge: bool = False) -> str:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return self._raw(msgs, self.judge_model if judge else self.model, temperature, max_tokens, False, task)

    def structured(self, system: str, user: str, schema: Type[T], *, task: str,
                   temperature: float = 0.2, max_tokens: int = 1500, judge: bool = False,
                   repairs: int = 2) -> T:
        """Call the model and return a validated Pydantic object, repairing on failure."""
        schema_hint = json.dumps(schema.model_json_schema(), indent=None)[:4000]
        sys = (system + "\n\nRespond with ONLY a JSON object that validates against this JSON schema:\n"
               + schema_hint)
        msgs = [{"role": "system", "content": sys}, {"role": "user", "content": user}]
        model = self.judge_model if judge else self.model
        err = None
        for attempt in range(repairs + 1):
            reply = self._raw(msgs, model, temperature, max_tokens, True, task)
            try:
                data = extract_json(reply)
                return schema.model_validate(data)
            except (ValueError, ValidationError) as e:
                err = e
                msgs = msgs[:2] + [{"role": "assistant", "content": reply[:3000]},
                                   {"role": "user", "content": f"That output was invalid: {str(e)[:800]}\n"
                                    "Return ONLY the corrected JSON object."}]
        raise LLMError(f"[{task}] could not get valid {schema.__name__} after {repairs} repairs: {err}")
