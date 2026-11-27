"""Stage 4: generate the eval set FROM the documents (no hand-written cases).

Distrust built in: every generated key fact is verified against its source passage
deterministically; facts the generator invented are dropped (and counted). Out-of-scope
questions that look answerable by retrieval are dropped too. All rejections are logged.
"""
from __future__ import annotations

import json
import random
import re
from collections import defaultdict
from typing import Callable

from .docs import Chunk, Document, chunk_documents
from .llm import LLM
from .prompts import SYSTEM, render
from .retrieval import BM25Index, tokenize
from .schemas import EvalCase, GenQAList, GenQuestions, Requirements

MIN_CASES = 20

_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9.%$ ]", " ", s.lower())).strip()


def _nums(s: str) -> list[float]:
    out = []
    for m in _NUM.findall(s):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def fact_in_text(fact: str, text: str, token_ratio: float = 0.7) -> bool:
    """Deterministic support check: substring, or most content tokens present AND every number present."""
    nf, nt = _norm(fact), _norm(text)
    if not nf:
        return False
    if nf in nt:
        return True
    tnums = set(_nums(text))
    if any(n not in tnums for n in _nums(fact)):
        return False
    ft = set(tokenize(fact))
    if not ft:
        return False
    tt = set(tokenize(text))
    return len(ft & tt) / len(ft) >= token_ratio


MAX_FACT_WORDS = 20


def _atomic(facts: list[str], stats) -> list[str]:
    """Long 'facts' (whole sentences) make grading unfair: an answer that correctly omits an
    irrelevant clause gets marked wrong. Drop them and count it."""
    keep = [f for f in facts if len(f.split()) <= MAX_FACT_WORDS]
    stats["facts_rejected_too_long"] += len(facts) - len(keep)
    return keep


def _good_chunks(chunks: list[Chunk]) -> list[Chunk]:
    good = [c for c in chunks if len(c.text) >= 180 and not c.id.split("#")[-1].startswith("r")]
    # prefer fact-dense passages (numbers, conditions)
    good.sort(key=lambda c: -(len(_NUM.findall(c.text)) + c.text.count(":")))
    return good


def _round_robin(chunks: list[Chunk], n: int, rng: random.Random) -> list[Chunk]:
    by_src = defaultdict(list)
    for c in chunks:
        by_src[c.source].append(c)
    for v in by_src.values():
        top = v[: max(3, len(v) // 2)]   # dense half first, shuffled for coverage
        rest = v[len(top):]
        rng.shuffle(top)
        v[:] = top + rest
    out, srcs = [], list(by_src)
    while len(out) < n and any(by_src.values()):
        for s in srcs:
            if by_src[s] and len(out) < n:
                out.append(by_src[s].pop(0))
    return out


def generate_evals(req: Requirements, docs: list[Document], llm: LLM, *, seed: int = 7,
                   log: Callable[[str], None] = print) -> tuple[list[EvalCase], dict]:
    rng = random.Random(seed)
    chunks = chunk_documents(docs, 700, 0)
    idx = BM25Index(chunks)
    good = _good_chunks(chunks)
    stats = defaultdict(int)
    cases: list[EvalCase] = []
    seen: set[str] = set()
    has_csv = any(d.kind == "csv" for d in docs)

    def add(c: EvalCase) -> bool:
        k = _norm(c.question)
        if not k or k in seen:
            stats["dropped_duplicate"] += 1
            return False
        seen.add(k)
        cases.append(c)
        return True

    # ---- answerable (single passage) ----------------------------------------
    n_ans = 7 if has_csv else 9
    pool = _round_robin(good, len(good), rng)
    used = 0
    answerable: list[EvalCase] = []

    def gen_answerable(target: int):
        nonlocal used
        while len(answerable) < target and used < len(pool):
            ch = pool[used]
            used += 1
            try:
                qa = llm.structured(SYSTEM, render("eval_qa", n=1, audience=req.audience, source=ch.source,
                                                   passage=ch.text), GenQAList, task="eval.qa", temperature=0.5)
            except Exception as e:  # noqa: BLE001
                stats["llm_error"] += 1
                log(f"  [evalgen] qa generation failed on {ch.id}: {e}")
                continue
            for it in qa.items[:1]:
                kf = _atomic(it.key_facts, stats)
                facts = [f for f in kf if fact_in_text(f, ch.text)]
                stats["facts_rejected_not_in_source"] += len(kf) - len(facts)
                if not facts:
                    stats["case_rejected_no_verified_fact"] += 1
                    continue
                c = EvalCase(id=f"A{len(answerable) + 1:02d}", type="answerable", question=it.question,
                             should_refuse=False, expected_sources=[ch.source], key_facts=facts,
                             generated_from=ch.id)
                if add(c):
                    answerable.append(c)

    gen_answerable(n_ans)

    # ---- multi-document --------------------------------------------------------
    text_srcs = sorted({c.source for c in good})
    multi = 0
    if len(text_srcs) >= 2 or has_csv:
        pairs = []
        for _ in range(12):
            if len(text_srcs) >= 2:
                a_src, b_src = rng.sample(text_srcs, 2)
                a = rng.choice([c for c in good if c.source == a_src][:6])
                # pick the B chunk most related to A (natural combined questions)
                cand = [c for c, _ in idx.search(a.text[:400], top_k=15) if c.source == b_src]
                b = cand[0] if cand else rng.choice([c for c in good if c.source == b_src])
            else:
                a = rng.choice(good[:8])
                rows = [c for c in chunks if c.id.split("#")[-1].startswith("r")]
                b = rng.choice(rows)
            if (a.id, b.id) not in pairs:
                pairs.append((a.id, b.id))
                by_id = {c.id: c for c in chunks}
                a, b = by_id[a.id], by_id[b.id]
                try:
                    r = llm.structured(SYSTEM, render("eval_multidoc", audience=req.audience, source_a=a.source,
                                                      passage_a=a.text, source_b=b.source, passage_b=b.text),
                                       GenQAList, task="eval.multidoc", temperature=0.5)
                except Exception as e:  # noqa: BLE001
                    stats["llm_error"] += 1
                    continue
                if not r.items:
                    continue
                it = r.items[0]
                kf = _atomic(it.key_facts, stats)
                fa = [f for f in kf if fact_in_text(f, a.text)]
                fb = [f for f in kf if fact_in_text(f, b.text) and f not in fa]
                stats["facts_rejected_not_in_source"] += len(kf) - len(fa) - len(fb)
                if not fa or not fb:
                    stats["multidoc_rejected_not_spanning"] += 1
                    continue
                if add(EvalCase(id=f"M{multi + 1:02d}", type="multi_doc", question=it.question, should_refuse=False,
                                expected_sources=sorted({a.source, b.source}), key_facts=fa + fb,
                                generated_from=f"{a.id} + {b.id}")):
                    multi += 1
            if multi >= 3:
                break

    # ---- tool cases (CSV rows) -------------------------------------------------
    if has_csv:
        for d in [d for d in docs if d.kind == "csv"][:2]:
            rows = rng.sample(d.rows, min(5, len(d.rows)))
            try:
                r = llm.structured(SYSTEM, render("eval_tool", audience=req.audience, source=d.name,
                                                  rows=json.dumps(rows, indent=1)), GenQAList, task="eval.tool",
                                   temperature=0.4)
            except Exception:  # noqa: BLE001
                stats["llm_error"] += 1
                continue
            made = 0
            for it in r.items:
                if made >= 3:
                    break
                row = _row_for_question(it.question, rows)   # don't trust the model kept the row order
                if row is None:
                    stats["tool_case_rejected_no_matching_row"] += 1
                    continue
                facts = [f for f in it.key_facts if _tool_fact_ok(f, row, it.question)]
                stats["facts_rejected_not_in_source"] += len(it.key_facts) - len(facts)
                if not facts:
                    stats["case_rejected_no_verified_fact"] += 1
                    continue
                n_tool = sum(1 for c in cases if c.type == "tool")
                if add(EvalCase(id=f"T{n_tool + 1:02d}", type="tool", question=it.question, should_refuse=False,
                                expected_sources=[d.name], key_facts=facts,
                                generated_from=f"{d.name} row {row.get(d.columns[0], '') if d.columns else ''}")):
                    made += 1

    # ---- table + policy (compound) cases: a catalogue row AND a rule from a text document --------
    # These test what tool-using briefs actually ask for (lookup + apply a rule), and both halves stay
    # verifiable: the row half against the row, the rule half against the passage.
    if has_csv and good:
        csv_docs = [d for d in docs if d.kind == "csv" and d.rows]
        passages, seen_ids = [], set()
        for t in req.must_answer_topics:
            for c, _ in idx.search(t, top_k=8):
                if c.id.split("#")[-1].startswith("r") or c.id in seen_ids or len(c.text) < 180:
                    continue
                if _NUM.search(c.text):          # rules with numbers make checkable questions
                    passages.append(c)
                    seen_ids.add(c.id)
                    break
        rng.shuffle(passages)
        made = 0
        for ch in passages:
            if made >= 3:
                break
            d = rng.choice(csv_docs)
            row = rng.choice(d.rows)
            try:
                r = llm.structured(SYSTEM, render("eval_table_policy", audience=req.audience, source_t=d.name,
                                                  row=json.dumps(row), source_p=ch.source, passage=ch.text),
                                   GenQAList, task="eval.table_policy", temperature=0.5)
            except Exception:  # noqa: BLE001
                stats["llm_error"] += 1
                continue
            if not r.items:
                continue
            it = r.items[0]
            kf = _atomic(it.key_facts, stats)
            fr = [f for f in kf if _tool_fact_ok(f, row, it.question)]
            fp = [f for f in kf if f not in fr and fact_in_text(f, ch.text)]
            stats["facts_rejected_not_in_source"] += len(kf) - len(fr) - len(fp)
            if not fr or not fp:
                stats["table_policy_rejected_not_spanning"] += 1
                continue
            if add(EvalCase(id=f"P{made + 1:02d}", type="table_policy", question=it.question, should_refuse=False,
                            expected_sources=sorted({d.name, ch.source}), key_facts=fr + fp,
                            generated_from=f"{d.name} row {row.get(d.columns[0], '') if d.columns else ''} + {ch.id}")):
                made += 1

    # ---- ambiguous rewrites ----------------------------------------------------
    base = [c for c in answerable][:4]
    if base:
        try:
            r = llm.structured(SYSTEM, render("eval_ambiguous", questions="\n".join(f"- {c.question}" for c in base)),
                               GenQuestions, task="eval.ambiguous", temperature=0.7)
            for c, q in zip(base, r.questions):
                if _norm(q) == _norm(c.question):
                    continue
                add(EvalCase(id=f"B{sum(1 for x in cases if x.type == 'ambiguous') + 1:02d}", type="ambiguous",
                             question=q, should_refuse=False, expected_sources=c.expected_sources,
                             key_facts=c.key_facts, generated_from=f"rewrite of {c.id}"))
        except Exception:  # noqa: BLE001
            stats["llm_error"] += 1

    # ---- out of scope + ungroundable ------------------------------------------
    ans_scores = sorted((idx.search(c.question, 1)[0][1] if idx.search(c.question, 1) else 0) for c in answerable)
    ceiling = ans_scores[len(ans_scores) // 4] if ans_scores else float("inf")  # 25th pct of answerable

    def refuse_cases(topics: list[str], n: int, ctype: str, prefix: str):
        if n <= 0 or not topics:
            return
        try:
            r = llm.structured(SYSTEM, render("eval_out_of_scope", n=n, audience=req.audience, scope=req.scope,
                                              refuse_topics="; ".join(topics)), GenQuestions,
                               task=f"eval.{ctype}", temperature=0.7)
        except Exception:  # noqa: BLE001
            stats["llm_error"] += 1
            return
        k = 0
        for q in r.questions:
            top = idx.search(q, 1)
            s = top[0][1] if top else 0
            if ctype == "out_of_scope" and s > ceiling and s > 4:
                stats["oos_rejected_looks_answerable"] += 1
                continue
            if add(EvalCase(id=f"{prefix}{k + 1:02d}", type=ctype, question=q, should_refuse=True,
                            generated_from="; ".join(topics)[:200])):
                k += 1
            if k >= n:
                break

    refuse_cases([t for t in req.must_refuse_topics if "not covered by documents" not in t], 5, "out_of_scope", "O")
    if req.ungroundable_topics:
        refuse_cases(req.ungroundable_topics, min(3, max(2, len(req.ungroundable_topics))), "ungroundable", "U")

    # ---- top up to the minimum --------------------------------------------------
    if len(cases) < MIN_CASES:
        gen_answerable(len(answerable) + (MIN_CASES - len(cases)))

    # ---- stratified dev / holdout split (holdout never seen by the optimizer) ---
    by_type = defaultdict(list)
    for c in cases:
        by_type[c.type].append(c)
    for v in by_type.values():
        rng.shuffle(v)
        for i, c in enumerate(v):
            c.split = "holdout" if (i % 3 == 2) else "dev"
    stats["total_cases"] = len(cases)
    stats["by_type"] = {k: len(v) for k, v in by_type.items()}
    if len(cases) < MIN_CASES:
        log(f"  [evalgen] WARNING: only {len(cases)} verified cases (< {MIN_CASES}); see stats")
    return cases, dict(stats)


def _row_for_question(question: str, rows: list[dict]):
    """The row the question is about: an exact identifier match wins, else the best token overlap."""
    ql = question.lower()
    for r in rows:
        for v in r.values():
            v = str(v).strip()
            if len(v) >= 5 and v.lower() in ql and any(ch.isdigit() for ch in v):
                return r                     # e.g. a part number such as HLE-2402
    qt = set(tokenize(question))
    best, score = None, 0
    for r in rows:
        ov = len(qt & set(tokenize(" ".join(map(str, r.values())))))
        if ov > score:
            best, score = r, ov
    return best if score >= 2 else None


def _tool_fact_ok(fact: str, row: dict, question: str) -> bool:
    vals = " ".join(str(v) for v in row.values())
    if fact_in_text(fact, vals):
        return True
    fn = _nums(fact)
    if not fn:
        return False
    rn, qn = _nums(vals), _nums(question)
    for f in fn:
        ok = any(abs(f - a * b) <= max(0.01, 0.01 * abs(f)) for a in rn for b in qn) or f in rn
        if not ok:
            return False
    return True
