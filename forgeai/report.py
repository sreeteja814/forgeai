"""Honest reporting: requirements.md, scorecard.md, report.md."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .schemas import Requirements


def requirements_md(req: Requirements) -> str:
    L = [f"# Requirements - {req.agent_name}", "", f"**Scope:** {req.scope}", f"**Audience:** {req.audience}",
         f"**Tone:** {req.tone}", "", "## Must answer"] + [f"- {t}" for t in req.must_answer_topics]
    L += ["", "## Must refuse"] + [f"- {t}" for t in req.must_refuse_topics]
    L += ["", "## Capabilities needed (non-retrieval)"] + ([f"- {c}" for c in req.capabilities_needed] or ["- none"])
    L += ["", "## Groundability check", "", "| Topic | Status | Best BM25 | Sources | Note |", "|---|---|---|---|---|"]
    for g in req.groundability:
        L.append(f"| {g.topic} | **{g.status}** | {g.retrieval_score} | {', '.join(g.evidence_sources)} | {g.note[:120]} |")
    if req.groundability_warning:
        L += ["", f"> **WARNING:** {req.groundability_warning}"]
    L += ["", "## Clarifications"]
    for c in req.clarifications:
        L.append(f"- **Q:** {c['question']}  \n  **A** ({c['source']}): {c['answer']}")
    if req.assumptions:
        L += ["", "## Assumptions"] + [f"- {a}" for a in req.assumptions]
    return "\n".join(L) + "\n"


def _pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "n/a"


def write_report(out: Path, req, defn, cases, results, records, stats, canary, judge, llm) -> None:
    by_id = {c.id: c for c in cases}
    # ---------------- scorecard
    S = ["# Scorecard - per iteration", "", "Dev = cases the optimizer was allowed to look at. "
         "Holdout = never shown to the critic/optimizer (overfitting check).", "",
         "| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for r in records:
        ch = r.change or {}
        S.append(f"| {r.iteration} | {ch.get('description', 'baseline' if r.iteration == 0 else ch.get('stopped', ''))} | "
                 f"{ch.get('category', '')} | {r.dev_score}% | {r.holdout_score}% | {r.overall_score}% | "
                 f"{'' if r.accepted is None else ('accepted' if r.accepted else 'reverted')} | "
                 f"{', '.join(ch.get('now_passing', []))} | {', '.join(ch.get('regressions', []))} | {r.failures_by_category} |")
    (out / "scorecard.md").write_text("\n".join(S) + "\n", encoding="utf-8")

    # ---------------- report
    infra = [r for r in results if r.failure_category == "infra_error"]
    scored_results = [r for r in results if r.failure_category != "infra_error"]
    total = len(scored_results)
    passed = sum(r.passed for r in scored_results)
    L = [f"# ForgeAI report - `{defn.name}` (final v{defn.version})", "",
         f"**Final score: {passed}/{total} = {_pct(passed, total)}** "
         f"(dev {_split(results, by_id, 'dev')}, holdout {_split(results, by_id, 'holdout')}; "
         f"baseline was {records[0].overall_score}%)", ""]
    if infra:
        L += [f"> **{len(infra)} case(s) were not scored** because the LLM API failed (rate/daily limits), not "
              f"because the agent failed: {', '.join(r.case_id for r in infra)}. They are excluded from every score.", ""]
    L += ["## 1. What was built", f"- Scope: {req.scope}", f"- Audience: {req.audience}",
          f"- Agent model: `{defn.model or llm.model}`, judge model: `{llm.judge_model}`",
          f"- Retrieval: {defn.retrieval.model_dump()}",
          "- Tools attached: " + (", ".join(f"`{t.name}` ({t.justification[:140]})" for t in defn.tools) or "none"),
          "- Tools rejected: " + "; ".join(f"`{t.name}`: {t.justification[:140]}" for t in defn.rejected_tools), ""]
    if (defn.model or llm.model) == llm.judge_model:
        L += ["> **WARNING: agent and judge use the same model** - self-preference bias is possible; "
              "deterministic checks still gate groundedness and refusals.", ""]
    L += ["## 2. Groundability", ""]
    L += [f"- {g.topic}: **{g.status}** (BM25 {g.retrieval_score}; {g.note[:120]})" for g in req.groundability]
    if req.groundability_warning:
        L += ["", f"> {req.groundability_warning}"]
    L += ["", "## 3. Eval set (auto-generated from the documents)",
          f"- {total} cases by type: {stats.get('by_type')}",
          f"- Generator self-checks: {stats.get('facts_rejected_not_in_source', 0)} generated key facts were rejected because "
          f"they did not appear in their source passage and {stats.get('facts_rejected_too_long', 0)} for being whole sentences rather than atomic facts; {stats.get('case_rejected_no_verified_fact', 0)} cases dropped; "
          f"{stats.get('oos_rejected_looks_answerable', 0)} out-of-scope questions dropped as possibly answerable; "
          f"{stats.get('multidoc_rejected_not_spanning', 0)} multi-doc cases dropped for not truly spanning two documents.",
          f"- Split: {sum(c.split == 'dev' for c in cases)} dev / {sum(c.split == 'holdout' for c in cases)} holdout", ""]
    L += ["## 4. Judge reliability",
          f"- Canary calibration passed: **{canary.get('passed')}** {canary.get('action', '')}",
          f"- LLM judge calls: {judge.calls}; order-swap disagreements: {judge.disagreements} "
          "(a disagreement counts as 'fact not present' - conservative)",
          "- Groundedness (quotes verified against retrieved text) and refusal are deterministic.", ""]
    L += ["## 5. Iterations", "", (out / "scorecard.md").read_text(encoding="utf-8").split("\n", 2)[2], ""]
    for r in records[1:]:
        ch = r.change or {}
        L += [f"### Iteration {r.iteration}: {ch.get('description')} - {'accepted' if r.accepted else 'reverted'}",
              f"- Why: {ch.get('why')}", f"- Addressed: {ch.get('addressed_cases')}; now passing: {ch.get('now_passing')}; "
              f"regressions: {ch.get('regressions')}",
              f"- Score before -> after: {ch.get('score_before')} -> {ch.get('score_after')}"]
        if ch.get("diff") and ch["diff"].startswith("---"):
            L += ["```diff", ch["diff"][:2500], "```"]
        L.append("")
    # per type
    L += ["## 6. Final results by case type", "", "| Type | Passed |", "|---|---|"]
    bt = defaultdict(lambda: [0, 0])
    for r in results:
        t = by_id[r.case_id].type
        bt[t][1] += 1
        bt[t][0] += r.passed
    for t, (p, n) in sorted(bt.items()):
        L.append(f"| {t} | {p}/{n} ({_pct(p, n)}) |")
    # what still fails
    fails = [r for r in results if not r.passed]
    L += ["", f"## 7. What still fails and why ({len(fails)} cases)", ""]
    if not fails:
        L += ["Nothing failed. Treat this with suspicion: the generated eval set may be too easy "
              "(see limitations).", ""]
    groups = defaultdict(list)
    for r in fails:
        groups[r.failure_category].append(r)
    explain = {
        "retrieval_miss": "BM25 did not surface the source passage (vocabulary mismatch between question and document, "
                          "or the fact sits in a chunk dominated by other content).",
        "wrong_refusal": "The right passage was retrieved but the agent refused - the small model is conservative "
                         "with informal or multi-part questions.",
        "hallucination": "Claims not backed by retrieved text (missing or non-verbatim citations, or answering a "
                         "must-refuse question).",
        "prompt_defect": "Grounded but incomplete/incorrect facts, contract violations, or answering out-of-scope "
                         "questions from loosely related passages.",
        "infra_error": "Not an agent failure: the LLM API call failed (rate or daily limit). Excluded from scores.",
    }
    for cat, rs in groups.items():
        L += [f"### {cat} ({len(rs)})", f"_{explain.get(cat, '')}_", ""]
        for r in rs:
            c = by_id[r.case_id]
            failed_checks = [k for k, v in r.checks.items() if v is False]
            L.append(f"- **{c.id}** [{c.type}, {c.split}] {c.question}  \n"
                     f"  expected: {'REFUSE' if c.should_refuse else '; '.join(c.key_facts)} (from {', '.join(c.expected_sources) or '-'})  \n"
                     f"  agent: {str(r.reply.get('answer', ''))[:260]!r} refused={r.reply.get('refused')}  \n"
                     f"  failed checks: {failed_checks}; expected-source rank: {r.expected_source_rank}")
        L.append("")
    L += ["## 8. Known limitations (read before trusting the number)",
          "- The eval set is generated by the same small model family that powers the agent. Questions tend to reuse "
          "the document's wording, which favours lexical (BM25) retrieval; real users will phrase things differently.",
          "- Key facts are verified to exist in the source passage, but not that they are the *complete* answer.",
          "- Deterministic fact matching under-credits heavy paraphrase; when the LLM judge is enabled it only rules "
          "on facts the deterministic matcher could not find, and must agree with itself under order swap.",
          "- The holdout split is small (about a third of cases), so its score has wide error bars (+/- 1 case = several %).",
          "- Refusal detection = refused flag OR refusal phrasing; an agent that refuses with unusual wording and "
          "refused=false could be scored as answering.",
          "- Retrieval is lexical BM25 with optional pseudo-relevance feedback; no embeddings.", ""]
    L += ["## 9. Cost", f"- LLM calls: {llm.usage.calls}, tokens: {llm.usage.total}",
          "- By stage: " + ", ".join(f"{k}: {v['calls']} calls/{v['prompt_tokens'] + v['completion_tokens']} tok"
                                     for k, v in sorted(llm.usage.by_task.items())), ""]
    (out / "report.md").write_text("\n".join(L), encoding="utf-8")


def _split(results, by_id, split):
    rs = [r for r in results if by_id[r.case_id].split == split and r.failure_category != "infra_error"]
    return f"{sum(r.passed for r in rs)}/{len(rs)}" if rs else "n/a"
