"""Stage 1+2: intake interview and groundability guard."""
from __future__ import annotations

import json
import re
import sys
from typing import Callable, Optional

from .docs import Document, chunk_documents, inventory
from .llm import LLM
from .prompts import SYSTEM, render
from .retrieval import BM25Index, tokenize
from .schemas import ClarifyingQuestions, Requirements, TopicJudgements, TopicSupport

MAX_QUESTIONS = 5


def interview(brief: str, docs: list[Document], llm: LLM, *,
              ask: Optional[Callable[[str], str]] = None, answers: Optional[list[str]] = None,
              log: Callable[[str], None] = print) -> Requirements:
    """ask: function that poses a question to a human (CLI input). If None -> unattended:
    use pre-supplied `answers` in order, else let the model answer conservatively, tagged ASSUMED."""
    inv = inventory(docs)
    qs = llm.structured(SYSTEM, render("intake_questions", brief=brief, inventory=inv),
                        ClarifyingQuestions, task="intake.questions").questions[:MAX_QUESTIONS]
    clar = []
    for i, q in enumerate(qs):
        if ask is not None:
            a = ask(q).strip()
            src = "requester"
            if not a:
                a, src = _auto(brief, inv, q, llm), "assumed (requester skipped)"
        elif answers and i < len(answers) and answers[i].strip():
            a, src = answers[i].strip(), "answers file"
        else:
            a, src = _auto(brief, inv, q, llm), "assumed (unattended)"
        clar.append({"question": q, "answer": a, "source": src})
        log(f"  Q{i + 1}: {q}\n     A [{src}]: {a}")
    req = llm.structured(SYSTEM, render("intake_requirements", brief=brief, inventory=inv,
                                        clarifications=json.dumps(clar, indent=1)),
                         Requirements, task="intake.requirements")
    req.clarifications = clar
    # assumptions from auto-answers must be visible
    for c in clar:
        if c["source"].startswith("assumed"):
            req.assumptions.append(f"{c['question']} -> {c['answer']}")
    req.groundability, req.ungroundable_topics, req.groundability_warning = [], [], ""
    return req


def _auto(brief, inv, q, llm: LLM) -> str:
    for temp in (0.2, 0.6):
        a = llm.text(SYSTEM, render("intake_autoanswer", brief=brief, inventory=inv, question=q),
                     task="intake.autoanswer", max_tokens=1000, temperature=temp).strip()
        body = re.sub(r"^\**\s*ASSUMED\s*:?\s*\**", "", a, flags=re.I).strip()
        if len(body) >= 5:
            return "ASSUMED: " + body
    return "ASSUMED: not settled by the brief; use the narrowest reading of the brief and refuse when unsure."


def cli_ask(q: str) -> str:
    print(f"\n? {q}")
    try:
        return input("  > ")
    except EOFError:
        return ""


# ------------------------------------------------------------ groundability
def groundability_guard(req: Requirements, docs: list[Document], llm: LLM,
                        score_floor: float = 1.5) -> Requirements:
    """Two-key check per must-answer topic:
       1. deterministic: does BM25 find ANY lexical evidence above a floor?
       2. LLM (judge model): do the retrieved passages actually support the topic?
    A topic is 'unsupported' if either key says so. Unsupported topics are moved to the refuse
    list and flagged, so the generated agent refuses instead of hallucinating the gap away."""
    chunks = chunk_documents(docs, 700, 100)
    idx = BM25Index(chunks)
    blocks, raw = [], {}
    for t in req.must_answer_topics:
        hits = idx.search(t, top_k=3)
        raw[t] = hits
        ev = "\n".join(f"  [{c.source}] {c.text[:400]}" for c, _ in hits) or "  (no passages found)"
        blocks.append(f"TOPIC: {t}\nTOP PASSAGES:\n{ev}")
    verdicts = {}
    if req.must_answer_topics:
        try:
            j = llm.structured(SYSTEM, render("guard_topics", topics_with_evidence="\n\n".join(blocks)),
                               TopicJudgements, task="guard.judge", judge=True)
            verdicts = {v.topic.strip().lower(): v for v in j.judgements}
        except Exception as e:  # noqa: BLE001 - guard must not crash the run; fall back to lexical
            print(f"  [guard] LLM judgement failed ({e}); using lexical evidence only", file=sys.stderr)
    out: list[TopicSupport] = []
    tables = [d for d in docs if d.kind == "csv"]
    for t in req.must_answer_topics:
        hits = raw[t]
        best = hits[0][1] if hits else 0.0
        # table support: topic words match CSV column names (answered via csv_lookup, not passages)
        tt = set(tokenize(t)) - {"lookup", "look", "list", "detail", "info", "find"}
        tab = next((d for d in tables
                    if tt & set(tokenize(" ".join(d.columns).replace("_", " ")))), None)
        if tab is not None:
            cols = [c for c in tab.columns if set(tokenize(c.replace("_", " "))) & tt]
            out.append(TopicSupport(topic=t, status="supported", evidence_sources=[tab.name],
                                    retrieval_score=round(best, 2),
                                    note=f"answerable from table columns {cols} via lookup"))
            continue
        v = verdicts.get(t.strip().lower())
        status = v.status if v else ("supported" if best >= score_floor * 2 else "partial" if best >= score_floor else "unsupported")
        note = v.note if v else "lexical evidence only"
        if best < score_floor and status != "unsupported":
            status, note = "unsupported", f"no lexical evidence (best BM25 {best:.2f} < {score_floor}); LLM said {v.status if v else 'n/a'}"
        out.append(TopicSupport(topic=t, status=status, evidence_sources=sorted({c.source for c, _ in hits}),
                                retrieval_score=round(best, 2), note=note))
    req.groundability = out
    req.ungroundable_topics = [s.topic for s in out if s.status == "unsupported"]
    partial = [s.topic for s in out if s.status == "partial"]
    if req.ungroundable_topics or partial:
        msg = []
        if req.ungroundable_topics:
            msg.append("The brief asks for topics the documents cannot support: "
                       + "; ".join(req.ungroundable_topics)
                       + ". The generated agent will REFUSE these and point the user elsewhere. "
                         "Add documents covering them to enable answers.")
        if partial:
            msg.append("Partially covered (answers may be incomplete): " + "; ".join(partial) + ".")
        req.groundability_warning = " ".join(msg)
        req.must_answer_topics = [t for t in req.must_answer_topics if t not in req.ungroundable_topics]
        for t in req.ungroundable_topics:
            if t not in req.must_refuse_topics:
                req.must_refuse_topics.append(t + " (not covered by documents)")
    return req
