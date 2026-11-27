"""Stage 5: automated judging. Deterministic checks first; LLM only where they can't decide.

Defences against LLM-as-judge failure modes:
  * Position bias      -> no pairwise comparisons at all; pointwise per-fact binary questions, and
                          each LLM judgement is run twice with the fact order reversed. Only
                          agreement counts as "present".
  * Self-preference    -> judge runs on FORGE_JUDGE_MODEL (a different model family by default);
                          the report warns loudly if agent and judge models are the same.
  * Verbosity bias     -> the judge never gives holistic scores; it answers "is fact i stated?".
                          Answers are truncated to 1500 chars before judging, so padding can't help.
  * Judge drift / lies -> canary calibration before every run: the judge must accept a
                          verbatim-correct answer and reject a number-corrupted one. If it fails,
                          LLM judging is disabled and only deterministic fact matching is used.
Groundedness and refusal are always deterministic.
"""
from __future__ import annotations

import re
from typing import Optional

from .evalgen import _nums, fact_in_text
from .llm import LLM, LLMError
from .prompts import SYSTEM, render
from .retrieval import tokenize
from .schemas import CaseResult, EvalCase, FactVerdicts

REFUSAL_PATTERNS = re.compile(
    r"(i (?:can(?:no|')t|am unable to|'m unable to|do not|don't) (?:help|answer|assist|provide|find)|"
    r"(?:not|isn't|is not) (?:covered|mentioned|included|addressed|available) in|"
    r"outside (?:of )?(?:my|the) scope|out of scope|no information (?:about|on)|"
    r"documents? (?:do(?:es)? not|don't) (?:cover|contain|mention|include))", re.I)


def is_refusal(reply: dict) -> bool:
    if reply.get("refused"):
        return True
    ans = reply.get("answer", "") or ""
    return bool(REFUSAL_PATTERNS.search(ans)) and len(ans) < 400


def quote_supported(quote: str, evidence: list[str]) -> bool:
    if not quote or len(quote.strip()) < 4:
        return False
    qt = tokenize(quote)
    if not qt:
        return False
    for ev in evidence:
        nq = re.sub(r"\s+", " ", quote.lower()).strip(" .\"'")
        if nq and nq in re.sub(r"\s+", " ", ev.lower()):
            return True
        et = set(tokenize(ev))
        if sum(1 for t in qt if t in et) / len(qt) >= 0.85 and all(n in set(_nums(ev)) for n in _nums(quote)):
            return True
    return False


class Judge:
    def __init__(self, llm: LLM, use_llm: bool = True):
        self.llm = llm
        self.use_llm = use_llm
        self.calls = 0
        self.disagreements = 0
        self.canary: dict = {}

    # ---------------------------------------------------------------- canary
    def calibrate(self, cases: list[EvalCase]) -> dict:
        """The judge must (a) accept an answer that states the facts verbatim and (b) reject an answer
        that states a DIFFERENT case's facts (unambiguously wrong). Any miss disables LLM judging."""
        ans_cases = [c for c in cases if not c.should_refuse and c.key_facts]
        picked = ans_cases[:3]
        results = []
        for i, c in enumerate(picked):
            others = [o for o in ans_cases if o.id != c.id and not set(o.key_facts) & set(c.key_facts)
                      and set(o.expected_sources) != set(c.expected_sources)] or \
                     [o for o in ans_cases if o.id != c.id and not set(o.key_facts) & set(c.key_facts)]
            if not others:
                continue
            wrong = others[i % len(others)]
            good = "Here is the answer. " + " ".join(c.key_facts)
            bad = "Here is the answer. " + " ".join(wrong.key_facts)
            try:
                g = self._llm_facts(c.key_facts, good)
                b = self._llm_facts(c.key_facts, bad)
            except LLMError as e:
                results.append({"case": c.id, "error": str(e)[:200]})
                continue
            results.append({"case": c.id, "accepts_correct": all(g), "rejects_wrong": not any(b),
                            "facts": c.key_facts, "wrong_answer_from": wrong.id})
        scored = [r for r in results if "error" not in r]
        ok = bool(scored) and all(r["accepts_correct"] and r["rejects_wrong"] for r in scored)
        self.canary = {"results": results, "passed": ok}
        if not ok:
            self.use_llm = False
            self.canary["action"] = "LLM judge disabled for this run; deterministic fact matching only (stricter)"
        return self.canary

    @staticmethod
    def _corrupt(text: str) -> Optional[str]:
        nums = re.findall(r"\d+", text)
        if not nums:
            return "I could not find anything specific; it depends on your manager."
        return "Here is the answer. " + re.sub(r"\d+", lambda m: str(int(m.group()) * 3 + 7), text)

    # ---------------------------------------------------------------- facts
    def _llm_facts(self, facts: list[str], answer: str) -> list[bool]:
        """Run twice with reversed fact order; a fact is present only if both runs agree."""
        ans = answer[:1500]
        n = len(facts)
        votes = []
        for order in (list(range(n)), list(reversed(range(n)))):
            listing = "\n".join(f"{i}: {facts[i]}" for i in order)
            try:
                v = self.llm.structured(SYSTEM, render("judge_facts", facts=listing, answer=ans), FactVerdicts,
                                        task="judge.facts", judge=True, temperature=0.0)
                self.calls += 1
                m = {x.fact_index: (x.present and not x.contradicted) for x in v.verdicts}
            except LLMError as e:
                if "after" in str(e) and "repairs" in str(e):
                    m = {}          # model answered but never produced valid JSON -> count as not present
                else:
                    raise           # API/infrastructure failure: must not be scored as an agent failure
            votes.append([m.get(i, False) for i in range(n)])
        out = []
        for a, b in zip(*votes):
            if a != b:
                self.disagreements += 1
            out.append(a and b)
        return out

    def fact_hits(self, facts: list[str], answer: str) -> tuple[list[Optional[bool]], str]:
        det = [fact_in_text(f, answer, token_ratio=0.75) for f in facts]
        unresolved = [i for i, d in enumerate(det) if not d]
        note = ""
        if unresolved and self.use_llm:
            sub = [facts[i] for i in unresolved]
            llm_v = self._llm_facts(sub, answer)
            for i, v in zip(unresolved, llm_v):
                det[i] = v
            note = f"llm judged {len(sub)} fact(s)"
        return det, note

    # ---------------------------------------------------------------- case
    def score(self, case: EvalCase, run: dict, rank: Optional[int] = None) -> CaseResult:
        reply = run["reply"]
        retrieved = run["retrieved"]
        evidence = [r["text"] for r in retrieved] + [t["result"] for t in run.get("tool_calls", [])]
        refused = is_refusal(reply)
        checks: dict = {"contract_ok": run.get("contract_ok", True), "refusal_correct": refused == case.should_refuse}
        hits: list = []
        note = ""
        if case.should_refuse:
            passed = checks["contract_ok"] and refused
        else:
            cits = reply.get("citations") or []
            valid = [c for c in cits if quote_supported(str(c.get("quote", "")), evidence)]
            tool_data = any(not t["result"].startswith("ERROR") for t in run.get("tool_calls", []))
            checks["has_citation"] = bool(cits) or tool_data
            checks["citations_valid"] = (len(valid) == len(cits)) if cits else tool_data
            checks["grounded"] = checks["has_citation"] and checks["citations_valid"]
            cited_src = {str(c.get("source", "")) for c in valid}
            checks["expected_source_cited"] = bool(cited_src & set(case.expected_sources)) or (
                case.type == "tool" and tool_data)
            got = {r["source"] for r in retrieved}
            if tool_data:   # table sources are reached through csv_lookup, not passage retrieval
                got |= {src for src in case.expected_sources if src.lower().endswith(".csv")}
                cited_src |= {src for src in case.expected_sources if src.lower().endswith(".csv")}
                checks["expected_source_cited"] = bool(cited_src & set(case.expected_sources))
            checks["expected_source_retrieved"] = bool(got & set(case.expected_sources)) or (
                case.type == "tool" and tool_data)
            if case.type in ("multi_doc", "table_policy"):
                checks["all_expected_sources_retrieved"] = set(case.expected_sources) <= got
            if refused:
                hits = [False] * len(case.key_facts)
            else:
                hits, note = self.fact_hits(case.key_facts, reply.get("answer", ""))
            need = max(1, -(-2 * len(case.key_facts) // 3))   # ceil(2/3 n)
            checks["facts_correct"] = sum(1 for h in hits if h) >= need
            passed = (checks["contract_ok"] and not refused and checks["grounded"] and checks["facts_correct"])
        return CaseResult(case_id=case.id, passed=bool(passed), reply=reply,
                          retrieved_sources=[r["source"] for r in retrieved],
                          retrieved_chunk_ids=[r["id"] for r in retrieved], expected_source_rank=rank,
                          checks=checks, fact_hits=hits, judge_notes=note, tool_calls=run.get("tool_calls", []),
                          latency_s=run.get("latency_s", 0.0))
