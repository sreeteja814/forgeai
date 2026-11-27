"""Stage 3: requirements + documents -> declarative AgentDefinition."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .docs import Document, inventory
from .llm import LLM
from .prompts import SYSTEM, render
from .schemas import AgentDefinition, PromptDraft, Requirements, RetrievalConfig, ToolChoice, ToolPicks
from .tools import build_registry

PATCHABLE_SECTIONS = ["role_and_goal", "scope_rules", "refusal_policy", "grounding_rules", "tone_and_style"]


def factory_guardrails(req: Requirements) -> str:
    """Deterministic, non-LLM section. The optimizer is not allowed to edit it."""
    lines = [
        "- Use only the context passages and tool results. Never use outside knowledge for facts.",
        "- If the passages do not contain the answer, set refused=true and say the documents do not cover it.",
        "- Quotes in citations must be copied exactly from the passages.",
    ]
    if req.ungroundable_topics:
        lines.append("- The documents do NOT cover these topics; always refuse them: "
                     + "; ".join(req.ungroundable_topics) + ".")
    if req.must_refuse_topics:
        lines.append("- Out of scope (refuse): " + "; ".join(req.must_refuse_topics) + ".")
    return "\n".join(lines)


def retrieval_heuristics(docs: list[Document]) -> RetrievalConfig:
    text_docs = [d for d in docs if d.kind != "csv"]
    total = sum(len(d.text) for d in text_docs)
    paras = [p for d in text_docs for p in re.split(r"\n\s*\n", d.text) if p.strip()]
    avg_para = (sum(map(len, paras)) / len(paras)) if paras else 400
    # chunk around 2-3 typical paragraphs, bounded
    size = int(min(900, max(500, avg_para * 2.5)))
    top_k = 4 if total < 30_000 else 5
    if any(d.kind == "csv" for d in docs):
        top_k += 1  # row chunks are small; allow one more
    return RetrievalConfig(chunk_size=size, chunk_overlap=int(size * 0.15), top_k=top_k, min_score=0.5)


def _match_tool(name: str, names: list[str]):
    n = re.sub(r"[^a-z]", "", name.lower())
    for r in names:
        rr = r.replace("_", "")
        if n == rr or (n and (rr in n or n in rr)):
            return r
    return None


def select_tools(req: Requirements, docs: list[Document], llm: LLM, brief: str) -> tuple[list[ToolChoice], list[ToolChoice]]:
    """Two-key rule: LLM says needed AND deterministic evidence (precondition + trigger words found
    in brief / capabilities / must-answer topics). Disagreements are logged as rejected with reason."""
    reg = build_registry(docs)
    tool_desc = "\n".join(f"- {t.name}: {t.description}" for t in reg.values())
    names = list(reg)
    base_prompt = render("gen_tools", requirements=req.model_dump_json(indent=1, exclude={"groundability"}),
                         inventory=inventory(docs), tools=tool_desc)
    llm_view: dict = {}
    prompt = base_prompt
    for attempt in range(2):
        try:
            picks = llm.structured(SYSTEM, prompt, ToolPicks, task="gen.tools").picks
        except Exception:  # noqa: BLE001
            picks = []
        for pk in picks:
            m = _match_tool(pk.name, names)
            if m and m not in llm_view:
                llm_view[m] = pk
        missing = [n for n in names if n not in llm_view]
        if not missing:
            break
        prompt = (base_prompt + f"\n\nYour previous answer did not give a decision for: {missing}. Return one entry "
                  f"for EVERY tool, with name exactly one of {names}.")
    evidence_text = " ".join([brief, req.scope, " ".join(req.capabilities_needed), " ".join(req.must_answer_topics)]).lower()
    chosen, rejected = [], []
    for name, tool in reg.items():
        p = llm_view.get(name)
        pre_ok, pre_msg = tool.precondition(docs)
        hits = [w for w in tool.triggers if re.search(r"\b" + re.escape(w) + r"\b", evidence_text)]
        evidence_ok = bool(hits)
        if p is None:
            # model stayed silent even after a re-ask: decide on evidence alone, with a stricter bar
            llm_yes = len(hits) >= 2
            just = f"(model gave no opinion after re-ask; decided by evidence alone: {len(hits)} trigger words)"
        else:
            llm_yes = bool(p.needed)
            just = p.justification
        if llm_yes and pre_ok and evidence_ok:
            chosen.append(ToolChoice(name=name, justification=f"{just} | evidence words: {hits[:5]}"))
        else:
            why = []
            if not llm_yes:
                why.append("model judged not needed")
            if not pre_ok:
                why.append(pre_msg)
            if llm_yes and not evidence_ok:
                why.append("model wanted it but no requirement mentions a need for it (vetoed)")
            if not llm_yes and evidence_ok and pre_ok:
                why.append(f"trigger words {hits[:3]} present but model judged it unnecessary")
            rejected.append(ToolChoice(name=name, justification="; ".join(why) + f" | model: {just}"))
    return chosen, rejected


def generate_agent(req: Requirements, docs: list[Document], docs_dir: str, llm: LLM, brief: str) -> AgentDefinition:
    draft = llm.structured(SYSTEM, render("gen_prompt",
                                          requirements=req.model_dump_json(indent=1, exclude={"groundability", "clarifications"}),
                                          ungroundable="; ".join(req.ungroundable_topics) or "(none)"),
                           PromptDraft, task="gen.prompt", temperature=0.3)
    sections = draft.model_dump()
    sections["factory_guardrails"] = factory_guardrails(req)
    tools, rejected = select_tools(req, docs, llm, brief)
    return AgentDefinition(
        name=req.agent_name,
        description=req.scope,
        system_prompt_sections=sections,
        retrieval=retrieval_heuristics(docs),
        tools=tools,
        rejected_tools=rejected,
        documents_dir=docs_dir,
        model=os.getenv("FORGE_AGENT_MODEL") or None,
    )


def save_definition(defn: AgentDefinition, path: Path) -> None:
    path.write_text(defn.model_dump_json(indent=2), encoding="utf-8")
    # also a human-readable prompt file
    path.with_suffix(".prompt.md").write_text(f"# {defn.name} v{defn.version} - system prompt\n\n{defn.system_prompt}\n", encoding="utf-8")
