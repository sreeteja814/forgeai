"""Orchestrator: brief + docs -> requirements -> agent -> evals -> judge/critic/optimize loop -> report."""
from __future__ import annotations

import copy
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Optional

from .critic import classify, group_failures, propose_fix
from .docs import load_documents
from .evalgen import generate_evals
from .generator import generate_agent, save_definition
from .intake import cli_ask, groundability_guard, interview
from .judge import Judge
from .llm import LLM, LLMError
from .report import requirements_md, write_report
from .runtime.agent import AgentRuntime
from .schemas import AgentDefinition, CaseResult, EvalCase, IterationRecord, Requirements

MAX_ITERATIONS = 3


def evaluate(defn: AgentDefinition, cases: list[EvalCase], docs, llm: LLM, judge: Judge,
             workers: int = 2) -> list[CaseResult]:
    rt = AgentRuntime(defn, llm, docs=docs)

    def one(c: EvalCase) -> CaseResult:
        try:
            run = rt.ask(c.question)
            rank = _rank(c)
            r = judge.score(c, run, rank)
        except LLMError as e:
            if "DAILY limit" in str(e):
                raise                                   # stop the whole pass; nothing more can run today
            # API / infrastructure failure: recorded, but NOT scored as an agent failure
            return CaseResult(case_id=c.id, passed=False, reply={"answer": f"[infrastructure error: {str(e)[:300]}]",
                              "citations": [], "refused": False}, retrieved_sources=[],
                              checks={"infra_error": True}, failure_category="infra_error")
        r.failure_category = classify(c, r)
        return r

    def _rank(c: EvalCase):
        if c.type == "multi_doc" and c.expected_sources:
            ranks = [rt.index.rank_of_source(c.question, [s]) for s in c.expected_sources]
            return None if None in ranks else max(ranks)   # rank of the WORST-ranked needed source
        return rt.index.rank_of_source(c.question, c.expected_sources) if c.expected_sources else None

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        return list(ex.map(one, cases))


def _infra(results) -> list:
    return [r for r in results if r.failure_category == "infra_error"]


def _scores(cases, results):
    """Pass rates over SCORED cases only: infrastructure errors are excluded (and reported separately)."""
    by_id = {c.id: c for c in cases}

    def pct(split):
        rs = [r for r in results if (split is None or by_id[r.case_id].split == split)
              and r.failure_category != "infra_error"]
        return round(100 * sum(r.passed for r in rs) / len(rs), 1) if rs else 0.0
    return pct("dev"), pct("holdout"), pct(None)


def _fail_counts(results):
    d = {}
    for r in results:
        if r.failure_category:
            d[r.failure_category] = d.get(r.failure_category, 0) + 1
    return d


def build(brief: str, docs_dir: str, out_dir: str, llm: LLM, *, interactive: bool = False,
          answers: Optional[list[str]] = None, checkpoint: bool = False, max_iterations: int = MAX_ITERATIONS,
          log: Callable[[str], None] = print) -> dict:
    t0 = time.time()
    out = Path(out_dir)
    (out / "iterations").mkdir(parents=True, exist_ok=True)
    workers = int(os.getenv("FORGE_WORKERS", "2"))
    (out / "brief.txt").write_text(brief, encoding="utf-8")

    log(f"[1/6] Loading documents from {docs_dir}")
    docs = load_documents(docs_dir)
    if not docs:
        raise SystemExit("No supported documents found (.pdf .txt .md .csv .docx)")
    log("      " + ", ".join(f"{d.name}({d.kind})" for d in docs))

    log("[2/6] Intake interview" + (" (interactive)" if interactive else " (unattended - answers are ASSUMED)"))
    req = interview(brief, docs, llm, ask=cli_ask if interactive else None, answers=answers, log=log)
    log("      Groundability guard ...")
    req = groundability_guard(req, docs, llm)
    for g in req.groundability:
        log(f"      - {g.topic}: {g.status} (bm25={g.retrieval_score})")
    if req.groundability_warning:
        log(f"      !! {req.groundability_warning}")
    _save_req(req, out)
    if checkpoint and interactive:
        req = _human_checkpoint(req, out, log)

    log("[3/6] Generating agent definition")
    defn = generate_agent(req, docs, docs_dir, llm, brief)
    save_definition(defn, out / "agent_v1.json")
    log(f"      tools attached: {[t.name for t in defn.tools] or 'none'}; rejected: {[t.name for t in defn.rejected_tools]}")
    log(f"      retrieval: {defn.retrieval.model_dump()}")

    log("[4/6] Generating eval set from documents")
    cases, stats = generate_evals(req, docs, llm, log=log)
    (out / "evals.json").write_text(json.dumps([c.model_dump() for c in cases], indent=2), encoding="utf-8")
    (out / "eval_generation_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    log(f"      {len(cases)} cases {stats.get('by_type')}; rejected facts: {stats.get('facts_rejected_not_in_source', 0)}")

    log("[5/6] Judge calibration (canary)")
    judge = Judge(llm)
    canary = judge.calibrate(cases)
    (out / "judge_canary.json").write_text(json.dumps(canary, indent=2), encoding="utf-8")
    log(f"      canary passed: {canary.get('passed')} {canary.get('action', '')}")

    log("[6/6] Evaluate -> critique -> fix loop (max %d iterations)" % max_iterations)
    best = defn
    try:
        results = evaluate(best, cases, docs, llm, judge, workers)
    except LLMError as e:
        log(f"\n  STOPPED during baseline evaluation: {e}\n  Rerun the same command later: finished calls "
            "are cached (FORGE_CACHE=1), so it resumes cheaply.")
        raise SystemExit(2)
    if _infra(results):
        log(f"      WARNING: {len(_infra(results))} case(s) hit API errors and are excluded from the baseline score")
    dev, hold, overall = _scores(cases, results)
    records = [IterationRecord(iteration=0, dev_score=dev, holdout_score=hold, overall_score=overall,
                               failures_by_category=_fail_counts(results), tokens_used=llm.usage.total)]
    _dump_results(out / "iterations" / "iter0_results.json", results)
    log(f"      iter 0 (baseline): dev {dev}%  holdout {hold}%  overall {overall}%  failures {_fail_counts(results)}")
    best_results = results
    tried: set[str] = set()
    last_pass_tokens = llm.usage.total
    for it in range(1, max_iterations + 1):
        groups = group_failures(cases, best_results, split="dev")
        if not groups:
            log("      all dev cases pass - stopping")
            break
        left = llm.budget_left()
        if left is not None and left < last_pass_tokens * 1.1:
            log(f"      budget stop: {left} tokens left < cost of one eval pass (~{last_pass_tokens})")
            records[-1].change = {"stopped": "token budget"}
            break
        fix = propose_fix(best, groups, tried, llm)
        if fix is None:
            log("      no further targeted fix available - stopping")
            break
        tried.add(fix["target"])
        cand = fix["apply"](copy.deepcopy(best))
        cand.version = best.version + 1
        before_tokens = llm.usage.total
        try:
            new_results = evaluate(cand, cases, docs, llm, judge, workers)
        except LLMError as e:
            log(f"      iter {it}: ABORTED - {str(e)[:160]}")
            records.append(IterationRecord(iteration=it, dev_score=records[-1].dev_score,
                                           holdout_score=records[-1].holdout_score,
                                           overall_score=records[-1].overall_score,
                                           failures_by_category=_fail_counts(best_results),
                                           change={"description": fix["description"], "category": fix["category"],
                                                   "stopped": f"aborted: API limit reached ({str(e)[:120]})"},
                                           accepted=None, tokens_used=llm.usage.total))
            break
        last_pass_tokens = llm.usage.total - before_tokens
        bad = _infra(new_results)
        if bad:
            # a pass polluted by API errors can't fairly judge the fix: don't accept or revert on it
            log(f"      iter {it}: {fix['description']} - INCONCLUSIVE ({len(bad)} cases hit API errors); stopping")
            records.append(IterationRecord(iteration=it, dev_score=records[-1].dev_score,
                                           holdout_score=records[-1].holdout_score,
                                           overall_score=records[-1].overall_score,
                                           failures_by_category=_fail_counts(best_results),
                                           change={"description": fix["description"], "category": fix["category"],
                                                   "stopped": f"inconclusive: {len(bad)} API errors during evaluation"},
                                           accepted=None, tokens_used=llm.usage.total))
            _dump_results(out / "iterations" / f"iter{it}_results.json", new_results)
            break
        ndev, nhold, nover = _scores(cases, new_results)
        prev_dev, prev_hold, prev_over = _scores(cases, best_results)
        accepted = ndev > prev_dev or (ndev == prev_dev and nover > prev_over)
        fixed = [cid for cid in fix["addressed_cases"]
                 if next(r for r in new_results if r.case_id == cid).passed]
        broke = [r.case_id for r, o in zip(new_results, best_results) if o.passed and not r.passed]
        change = {"target": fix["target"], "category": fix["category"], "description": fix["description"],
                  "why": fix["why"], "addressed_cases": fix["addressed_cases"], "now_passing": fixed,
                  "regressions": broke, "diff": fix["diff"],
                  "score_before": {"dev": prev_dev, "holdout": prev_hold, "overall": prev_over},
                  "score_after": {"dev": ndev, "holdout": nhold, "overall": nover}}
        records.append(IterationRecord(iteration=it, dev_score=ndev, holdout_score=nhold, overall_score=nover,
                                       failures_by_category=_fail_counts(new_results), change=change,
                                       accepted=accepted, tokens_used=llm.usage.total))
        _dump_results(out / "iterations" / f"iter{it}_results.json", new_results)
        save_definition(cand, out / "iterations" / f"agent_v{cand.version}_candidate.json")
        log(f"      iter {it}: {fix['description']}  [{fix['category']}]  dev {prev_dev}->{ndev}  "
            f"holdout {prev_hold}->{nhold}  {'ACCEPTED' if accepted else 'REVERTED'}  fixed={fixed} broke={broke}")
        if accepted:
            best, best_results = cand, new_results

    save_definition(best, out / "agent_final.json")
    (out / "iteration_log.json").write_text(json.dumps([r.model_dump() for r in records], indent=2), encoding="utf-8")
    (out / "usage.json").write_text(json.dumps({**llm.usage.to_dict(), "wall_time_s": round(time.time() - t0, 1),
                                                "agent_model": best.model or llm.model,
                                                "judge_model": llm.judge_model}, indent=2), encoding="utf-8")
    write_report(out, req, best, cases, best_results, records, stats, canary, judge, llm)
    log(f"\nDone in {time.time() - t0:.0f}s. Final agent: {out / 'agent_final.json'}  Report: {out / 'report.md'}")
    return {"final": best, "records": records, "results": best_results}


def _save_req(req: Requirements, out: Path):
    (out / "requirements.json").write_text(req.model_dump_json(indent=2), encoding="utf-8")
    (out / "requirements.md").write_text(requirements_md(req), encoding="utf-8")


def _human_checkpoint(req: Requirements, out: Path, log) -> Requirements:
    """Stretch goal: requester approves or edits requirements.json before generation."""
    log(f"\n  Requirements written to {out / 'requirements.md'} (editable: requirements.json)")
    while True:
        a = input("  Approve requirements? [Y]es / [e]dited the JSON, reload / [q]uit: ").strip().lower()
        if a in ("", "y", "yes"):
            return req
        if a == "q":
            raise SystemExit("aborted at requirements checkpoint")
        if a == "e":
            try:
                req = Requirements.model_validate_json((out / "requirements.json").read_text(encoding="utf-8"))
                (out / "requirements.md").write_text(requirements_md(req), encoding="utf-8")
                log("  reloaded edited requirements")
            except Exception as e:  # noqa: BLE001
                log(f"  invalid requirements.json: {e}")


def _dump_results(path: Path, results: list[CaseResult]):
    path.write_text(json.dumps([r.model_dump() for r in results], indent=2), encoding="utf-8")
