"""Generic runtime: loads ANY AgentDefinition JSON and answers questions with it.

Protocol (robust for small models): each turn the model returns one JSON object, either
  {"action": "tool", "tool": "<name>", "args": {...}}
or
  {"action": "final", "answer": ..., "citations": [...], "refused": bool, "refusal_reason": ...}
Max 3 tool steps, then the model is forced to answer.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

from pydantic import ValidationError

from ..docs import chunk_documents, load_documents
from ..llm import LLM, extract_json
from ..retrieval import BM25Index
from ..schemas import AgentDefinition, AgentReply
from ..tools import build_registry

MAX_TOOL_STEPS = 3


class AgentRuntime:
    def __init__(self, definition: AgentDefinition, llm: LLM, docs=None, base_dir: Optional[Path] = None):
        self.d = definition
        self.llm = llm
        docs_dir = Path(definition.documents_dir)
        if not docs_dir.is_absolute() and base_dir is not None and not docs_dir.exists():
            docs_dir = (base_dir / docs_dir).resolve()
        self.docs = docs if docs is not None else load_documents(docs_dir)
        self.chunks = chunk_documents(self.docs, definition.retrieval.chunk_size, definition.retrieval.chunk_overlap)
        self.index = BM25Index(self.chunks)
        registry = build_registry(self.docs)
        self.tools = {t.name: registry[t.name] for t in definition.tools if t.name in registry}
        self.source_names = sorted({d.name for d in self.docs})

    @classmethod
    def from_file(cls, path: str | Path, llm: LLM) -> "AgentRuntime":
        p = Path(path)
        d = AgentDefinition.model_validate_json(p.read_text(encoding="utf-8"))
        return cls(d, llm, base_dir=p.parent)

    # ------------------------------------------------------------------
    def _system(self) -> str:
        parts = [self.d.system_prompt]
        if self.tools:
            tl = "\n".join(f"- {t.name}: {t.description} Args: {json.dumps(t.args_schema)}" for t in self.tools.values())
            parts.append("## Tools\nYou may call these tools (one per turn) by replying "
                         '{"action":"tool","tool":"<name>","args":{...}}.\n' + tl)
        else:
            parts.append("## Tools\nYou have no tools. Answer only from the context.")
        oc = self.d.output_contract
        parts.append("## Output contract\nWhen you answer, reply with ONLY this JSON object:\n"
                     '{"action":"final","answer":"...","citations":[{"source":"<document name>","quote":"<verbatim text>"}],'
                     '"refused":false,"refusal_reason":null}\nRules:\n- ' + "\n- ".join(oc.rules)
                     + f"\nValid document names: {', '.join(self.source_names)}")
        return "\n\n".join(parts)

    def retrieve(self, question: str):
        r = self.d.retrieval
        return self.index.search(question, top_k=r.top_k, min_score=r.min_score, expand=r.query_expansion)

    def ask(self, question: str, history: Optional[list[tuple[str, str]]] = None) -> dict:
        t0 = time.time()
        hits = self.retrieve(question)
        ctx = "\n\n".join(f"[source: {c.source} | id: {c.id}]\n{c.text}" for c, _ in hits) or "(no relevant passages found)"
        hist = ""
        if history:
            hist = "Previous conversation:\n" + "\n".join(f"User: {q}\nAssistant: {a}" for q, a in history[-3:]) + "\n\n"
        messages = [{"role": "system", "content": self._system()},
                    {"role": "user", "content": f"{hist}Context passages:\n{ctx}\n\nQuestion: {question}"}]
        tool_calls: list[dict] = []
        reply: Optional[AgentReply] = None
        error = None
        for step in range(MAX_TOOL_STEPS + 2):
            force = step >= MAX_TOOL_STEPS
            if force:
                messages.append({"role": "user", "content": "Tool budget used up. Give your final JSON answer now."})
            raw = self.llm._raw(messages, self.d.model or self.llm.model, self.d.temperature, 1200, True, "agent.answer")
            try:
                obj = extract_json(raw)
                if not isinstance(obj, dict):
                    raise ValueError("reply is not an object")
            except ValueError as e:
                error = str(e)
                messages += [{"role": "assistant", "content": raw[:2000]},
                             {"role": "user", "content": "Invalid. Reply with ONE JSON object only."}]
                continue
            action = obj.get("action", "final" if "answer" in obj else "")
            if action == "tool" and not force:
                name = obj.get("tool", "")
                args = obj.get("args") or {}
                if name not in self.tools:
                    out = f"ERROR: tool {name!r} is not available. Available: {list(self.tools)}"
                else:
                    try:
                        out = self.tools[name].run(**args) if isinstance(args, dict) else "ERROR: args must be an object"
                    except Exception as e:  # noqa: BLE001
                        out = f"ERROR: {e}"
                tool_calls.append({"tool": name, "args": args, "result": out[:2000]})
                messages += [{"role": "assistant", "content": json.dumps(obj)},
                             {"role": "user", "content": f"TOOL RESULT ({name}):\n{out[:3000]}\n\nContinue."}]
                continue
            try:
                obj.pop("action", None)
                if obj.get("citations") is None:
                    obj["citations"] = []
                obj["citations"] = [c for c in obj["citations"] if isinstance(c, dict)]
                reply = AgentReply.model_validate(obj)
                break
            except ValidationError as e:
                error = str(e)[:500]
                messages += [{"role": "assistant", "content": raw[:2000]},
                             {"role": "user", "content": f"Invalid final answer: {error}. Fix and resend JSON."}]
        contract_ok = reply is not None
        if reply is None:
            reply = AgentReply(answer="[agent failed to produce a valid answer]", refused=False,
                               refusal_reason=f"contract violation: {error}")
        return {
            "reply": reply.model_dump(),
            "contract_ok": contract_ok,
            "retrieved": [{"id": c.id, "source": c.source, "score": round(s, 3), "text": c.text} for c, s in hits],
            "tool_calls": tool_calls,
            "latency_s": round(time.time() - t0, 2),
        }
