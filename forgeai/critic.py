"""Stage 6: classify failures and pick ONE targeted fix per iteration.

Classification is rule-based on the judge's deterministic signals (so the critic can't
hallucinate a diagnosis):
  retrieval_miss : the expected source was not in the retrieved context
  wrong_refusal  : should have answered, evidence WAS retrieved, but the agent refused
                   (or should have refused but answered while evidence was absent ... see below)
  hallucination  : answered with claims not backed by context (invalid/missing citations, or
                   answered a must-refuse question with no supporting evidence)
  prompt_defect  : evidence retrieved, grounded, but wrong/incomplete facts, contract violations,
                   or answering an out-of-scope question from real but irrelevant passages
"""
from __future__ import annotations

import difflib
from collections import Counter, defaultdict
from typing import Optional

from .llm import LLM
from .prompts import SYSTEM, render
from .schemas import AgentDefinition, CaseResult, EvalCase
from pydantic import BaseModel

CATEGORIES = ["retrieval_miss", "prompt_defect", "hallucination", "wrong_refusal"]


def classify(case: EvalCase, r: CaseResult) -> Optional[str]:
    if r.passed:
        return None
    c = r.checks
    if not c.get("contract_ok", True):
        return "prompt_defect"
    if case.should_refuse:
        # answered something it must refuse
        cits = r.reply.get("citations") or []
        return "prompt_defect" if cits else "hallucination"
    if not c.get("expected_source_retrieved", True) or not c.get("all_expected_sources_retrieved", True):
        return "retrieval_miss"
    if not c.get("refusal_correct", True):
        return "wrong_refusal"
    if not c.get("grounded", True):
        return "hallucination"
    return "prompt_defect"


class SectionPatch(BaseModel):
    new_text: str


# section of the system prompt most responsible for each category
TARGET_SECTION = {
    "wrong_refusal": "refusal_policy",
    "hallucination": "grounding_rules",
    "prompt_defect": "scope_rules",
}
SECTION_ORDER = {
    "wrong_refusal": ["refusal_policy", "scope_rules", "grounding_rules"],
    "hallucination": ["grounding_rules", "refusal_policy", "scope_rules"],
    "prompt_defect": ["scope_rules", "grounding_rules", "refusal_policy"],
}


def diagnose(category: str, failed: list[tuple[EvalCase, CaseResult]]) -> str:
    n = len(failed)
    if category == "retrieval_miss":
        ranks = [r.expected_source_rank for _, r in failed]
        found = [x for x in ranks if x]
        return (f"{n} case(s): expected source not in top-k. Expected source rank in a wide search: {ranks}. "
                + ("Mostly just below the cut-off -> widen top_k." if found and max(found) <= 10 else
                   "Often not found at all -> vocabulary mismatch; enable query expansion / smaller chunks."))
    if category == "wrong_refusal":
        return (f"{n} answerable question(s) were refused although the right passages were retrieved. "
                "The assistant is over-refusing: it treats informal, ambiguous or two-part questions as out of scope.")
    if category == "hallucination":
        bad = Counter()
        for c, r in failed:
            if c.should_refuse:
                bad["answered a must-refuse question without evidence"] += 1
            elif not r.checks.get("has_citation"):
                bad["no citations"] += 1
            else:
                bad["citation quotes not found in context"] += 1
        return f"{n} case(s) not grounded: {dict(bad)}. Quotes must be verbatim and every claim cited."
    # prompt_defect
    kinds = Counter()
    for c, r in failed:
        if not r.checks.get("contract_ok", True):
            kinds["invalid output JSON / contract violation"] += 1
        elif c.should_refuse:
            kinds["answered an out-of-scope question using loosely related passages"] += 1
        else:
            kinds["grounded but missed or misstated key facts (incomplete answer)"] += 1
    return f"{n} case(s): {dict(kinds)}."


def propose_fix(defn: AgentDefinition, by_cat: dict[str, list[tuple[EvalCase, CaseResult]]],
                tried: set[str], llm: LLM) -> Optional[dict]:
    """Pick the category with the most failures (excluding fixes already tried) and build ONE change.
    Returns {target, category, description, why, addressed_cases, apply(defn)->defn, diff}."""
    # most failures first; ties -> cheaper / more mechanical fixes first
    prio = {"retrieval_miss": 0, "wrong_refusal": 1, "hallucination": 2, "prompt_defect": 3}
    order = sorted(by_cat, key=lambda k: (-len(by_cat[k]), prio.get(k, 9)))
    for cat in order:
        failed = by_cat[cat]
        if not failed:
            continue
        diag = diagnose(cat, failed)
        ids = [c.id for c, _ in failed]
        if cat == "retrieval_miss":
            r = defn.retrieval
            ranks = [x.expected_source_rank for _, x in failed if x.expected_source_rank]
            if "retrieval:top_k" not in tried and ranks and max(ranks) <= 10 and r.top_k < 8:
                new_k = min(8, max(r.top_k + 2, max(ranks)))
                key, desc = "retrieval:top_k", f"top_k {r.top_k} -> {new_k}"
                def apply(d, new_k=new_k):
                    d.retrieval.top_k = new_k
                    return d
            elif "retrieval:expand" not in tried and not r.query_expansion:
                key, desc = "retrieval:expand", "enable pseudo-relevance-feedback query expansion"
                def apply(d):
                    d.retrieval.query_expansion = True
                    return d
            elif "retrieval:chunks" not in tried and r.chunk_size > 450:
                ns = max(400, int(r.chunk_size * 0.65))
                key, desc = "retrieval:chunks", f"chunk_size {r.chunk_size} -> {ns}, top_k +1"
                def apply(d, ns=ns):
                    d.retrieval.chunk_size = ns
                    d.retrieval.chunk_overlap = int(ns * 0.15)
                    d.retrieval.top_k = min(8, d.retrieval.top_k + 1)
                    return d
            else:
                continue
            return {"target": key, "category": cat, "description": desc, "why": diag,
                    "addressed_cases": ids, "apply": apply, "diff": desc}
        # escalate through the prompt sections most responsible for this category, first untried wins
        section = next((s for s in SECTION_ORDER[cat] if f"prompt:{s}" not in tried), None)
        if section is None:
            continue
        key = f"prompt:{section}"
        examples = "\n".join(
            f"- Q: {c.question}\n  agent: {str(r.reply.get('answer', ''))[:220]} (refused={r.reply.get('refused')})"
            for c, r in failed[:4])
        current = defn.system_prompt_sections.get(section, "")
        try:
            patch = llm.structured(SYSTEM, render("optimizer_patch", section=section, current=current,
                                                  category=cat, diagnosis=diag, examples=examples),
                                   SectionPatch, task="optimizer.patch", temperature=0.2)
        except Exception as e:  # noqa: BLE001
            import sys
            print(f"      [critic] could not generate a patch for '{section}': {str(e)[:160]}", file=sys.stderr)
            if "DAILY limit" in str(e):
                return None
            continue
        new = patch.new_text.strip()
        if not new or new == current.strip():
            continue
        diff = "\n".join(difflib.unified_diff(current.splitlines(), new.splitlines(), "before", "after", lineterm=""))
        temp_change = cat == "hallucination" and defn.temperature > 0.0

        def apply(d, section=section, new=new, temp_change=temp_change):
            d.system_prompt_sections[section] = new
            if temp_change:
                d.temperature = 0.0
            return d
        desc = f"rewrote prompt section '{section}'" + (" and set temperature 0.0" if temp_change else "")
        return {"target": key, "category": cat, "description": desc, "why": diag, "addressed_cases": ids,
                "apply": apply, "diff": diff}
    return None


def group_failures(cases: list[EvalCase], results: list[CaseResult], split: Optional[str] = "dev"):
    by_id = {c.id: c for c in cases}
    groups: dict[str, list] = defaultdict(list)
    for r in results:
        c = by_id[r.case_id]
        if split and c.split != split:
            continue
        if r.failure_category and r.failure_category != "infra_error":
            groups[r.failure_category].append((c, r))
    return groups
