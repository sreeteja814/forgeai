"""ForgeAI CLI.

  python -m forgeai build --brief brief.txt --docs path/to/docs --out runs/my_agent [--interactive] [--checkpoint]
  python -m forgeai chat runs/my_agent/agent_final.json
  python -m forgeai eval runs/my_agent/agent_final.json runs/my_agent/evals.json   # re-score / regression
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def _load_dotenv():
    p = Path(".env")
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):   # Windows consoles: never crash on unicode
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass
    _load_dotenv()
    ap = argparse.ArgumentParser(prog="forgeai")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="brief + docs -> tested agent")
    b.add_argument("--brief", required=True, help="path to a text file with the one-paragraph brief (or the text itself)")
    b.add_argument("--docs", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--interactive", action="store_true", help="ask the requester the clarifying questions on the CLI")
    b.add_argument("--answers", help="optional text file: one answer per line for the clarifying questions")
    b.add_argument("--checkpoint", action="store_true", help="(with --interactive) approve/edit requirements before generation")
    b.add_argument("--iterations", type=int, default=3)
    b.add_argument("--budget", type=int, help="token budget for the whole run (early stop)")
    c = sub.add_parser("chat", help="chat with any generated agent definition")
    c.add_argument("definition")
    c.add_argument("--show-context", action="store_true")
    e = sub.add_parser("eval", help="score a definition against an eval set (regression mode)")
    e.add_argument("definition")
    e.add_argument("evals")
    e.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    from .llm import LLM
    llm = LLM(token_budget=getattr(a, "budget", None))

    if a.cmd == "build":
        from .factory import build
        bp = Path(a.brief)
        brief = bp.read_text(encoding="utf-8").strip() if bp.exists() else a.brief
        answers = Path(a.answers).read_text(encoding="utf-8").splitlines() if a.answers else None
        build(brief, a.docs, a.out, llm, interactive=a.interactive, answers=answers,
              checkpoint=a.checkpoint, max_iterations=min(3, a.iterations))
    elif a.cmd == "chat":
        from .runtime.chat import chat_loop
        chat_loop(a.definition, llm, show_context=a.show_context)
    elif a.cmd == "eval":
        from .docs import load_documents
        from .factory import evaluate
        from .judge import Judge
        from .runtime.agent import AgentRuntime
        from .schemas import EvalCase
        rt = AgentRuntime.from_file(a.definition, llm)
        cases = [EvalCase(**x) for x in json.loads(Path(a.evals).read_text(encoding="utf-8"))]
        res = evaluate(rt.d, cases, rt.docs, llm, Judge(llm))
        p = sum(r.passed for r in res)
        print(f"{p}/{len(res)} passed")
        for r in res:
            if not r.passed:
                print(f"  FAIL {r.case_id} [{r.failure_category}] checks={ {k: v for k, v in r.checks.items() if v is False} }")
        if a.out:
            Path(a.out).write_text(json.dumps([r.model_dump() for r in res], indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
