"""Minimal generic chat runner: loads ANY produced agent definition."""
from __future__ import annotations

from ..llm import LLM
from .agent import AgentRuntime


def chat_loop(definition_path: str, llm: LLM, show_context: bool = False) -> None:
    rt = AgentRuntime.from_file(definition_path, llm)
    d = rt.d
    print(f"=== {d.name} v{d.version} ===\n{d.description}")
    print(f"tools: {[t.name for t in d.tools] or 'none'} | docs: {len(rt.docs)} | chunks: {len(rt.chunks)}")
    print("Type a question (or 'exit').\n")
    history: list[tuple[str, str]] = []
    while True:
        try:
            q = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q:
            continue
        if q.lower() in ("exit", "quit"):
            break
        out = rt.ask(q, history)
        r = out["reply"]
        tag = " [refused]" if r.get("refused") else ""
        print(f"\n{d.name}>{tag} {r['answer']}")
        for c in r.get("citations", []):
            print(f"   - [{c.get('source')}] \"{str(c.get('quote', ''))[:160]}\"")
        for t in out["tool_calls"]:
            print(f"   (tool {t['tool']} {t['args']} -> {t['result'][:120]})")
        if show_context:
            for x in out["retrieved"]:
                print(f"   ctx {x['id']} score={x['score']}")
        print()
        history.append((q, r["answer"]))
