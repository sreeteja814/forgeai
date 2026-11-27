"""A scripted, deterministic stand-in for the LLM so the whole factory runs offline in tests.

It is deliberately imperfect (the 'agent' only reads the first passage, over-refuses short
questions) so the critic/optimizer loop has real failures to work on.
"""
from __future__ import annotations

import json
import re

from forgeai.llm import LLM
from forgeai.retrieval import tokenize


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 25]


def _user(messages):
    return next(m["content"] for m in reversed(messages) if m["role"] == "user")


def _block(text, start, end=None):
    i = text.find(start)
    if i < 0:
        return ""
    i += len(start)
    j = text.find(end, i) if end else -1
    return text[i: j if j >= 0 else None]


class FakeBrain:
    def __init__(self):
        self.patched = False

    def __call__(self, messages, model, temperature, max_tokens, json_mode, task):
        u = _user(messages)
        sysm = messages[0]["content"]
        out = getattr(self, "t_" + task.split("(")[0].replace(".", "_"), self.t_default)(u, sysm, messages)
        text = out if isinstance(out, str) else json.dumps(out)
        return text, len(sysm + u) // 4, len(text) // 4

    # ------------------------------------------------------------- intake
    def t_intake_questions(self, u, s, m):
        return {"questions": ["Should the assistant cover seafarers or only shore staff?",
                              "What should it do when the documents do not cover a question?"]}

    def t_intake_autoanswer(self, u, s, m):
        return "ASSUMED: shore staff only; refuse when documents are silent."

    def t_intake_requirements(self, u, s, m):
        brief = _block(u, "BRIEF:", "CLARIFICATIONS:").lower()
        if "spare" in brief:
            return {"agent_name": "spares-buyer", "scope": "Ship spare parts procurement using the catalogue, supplier terms and policy",
                    "audience": "Technical purchasing staff", "tone": "precise",
                    "must_answer_topics": ["part price and stock lookup", "volume discounts", "approval limits",
                                           "lead times", "urgent delivery surcharge", "crew wage negotiation"],
                    "must_refuse_topics": ["legal advice", "crew matters", "weather routing"],
                    "capabilities_needed": ["look up rows in the catalogue table", "arithmetic on quantities and prices",
                                            "know today's date for lead time planning"]}
        return {"agent_name": "hr-helper", "scope": "HR policy questions for shore staff",
                "audience": "shore staff employees", "tone": "friendly",
                "must_answer_topics": ["annual leave", "sick leave", "travel hotel limits", "expense claims",
                                       "grievance procedure", "payroll tax deductions", "medical insurance claims"],
                "must_refuse_topics": ["legal advice", "individual salaries", "crew leave"],
                "capabilities_needed": []}

    def t_guard_judge(self, u, s, m):
        out = []
        for blk in u.split("TOPIC: ")[1:]:
            topic = blk.split("\n")[0].strip()
            ev = blk.lower()
            words = [w for w in tokenize(topic)]
            hits = sum(1 for w in words if ev.count(w) >= 2)
            status = "supported" if hits >= max(1, len(words) - 1) else "unsupported"
            if any(x in topic for x in ("tax", "insurance", "wage")):
                status = "unsupported"
            out.append({"topic": topic, "status": status, "note": "fake judge"})
        return {"judgements": out}

    # ------------------------------------------------------------ generator
    def t_gen_prompt(self, u, s, m):
        return {"role_and_goal": "You help employees with policy questions.",
                "scope_rules": "- Answer only about the listed topics.",
                "refusal_policy": "Refuse anything unclear.",
                "grounding_rules": "Use the context.", "tone_and_style": "Be brief."}

    def t_gen_tools(self, u, s, m):
        spares = "spare" in u.lower()
        return {"picks": [
            {"name": "csv_lookup", "needed": spares, "justification": "catalogue lookup" if spares else "no table"},
            {"name": "calculator", "needed": spares, "justification": "order cost arithmetic"},
            {"name": "weather", "needed": True, "justification": "might be nice"},   # the over-eager small model
            {"name": "current_date", "needed": spares, "justification": "lead time planning"}]}

    # ---------------------------------------------------------------- evals
    def t_eval_qa(self, u, s, m):
        passage = _block(u, '"""', '"""')
        sents = [x for x in _sentences(passage) if re.search(r"\d", x)] or _sentences(passage)
        if not sents:
            return {"items": []}
        sent = sents[0]
        words = tokenize(sent)[:5]
        nums = re.findall(r"\d[\d,.]*", sent)
        fact = nums[0] if nums else " ".join(sent.split()[:6])
        return {"items": [{"question": "What does the policy say about " + " ".join(words) + "?", "key_facts": [fact, "INVENTED FACT 999"]}]}

    def t_eval_multidoc(self, u, s, m):
        a = _block(u, "PASSAGE A", "PASSAGE B")
        b = _block(u, "PASSAGE B")
        fa = (re.findall(r"\d[\d,.]*", a) or ["x"])[0]
        fb = [n for n in re.findall(r"\d[\d,.]*", b) if n != fa] or ["y"]
        ta, tb = tokenize(a)[3:6], tokenize(b)[3:6]
        return {"items": [{"question": f"How do {' '.join(ta)} and {' '.join(tb)} compare?", "key_facts": [fa, fb[0]]}]}

    def t_eval_tool(self, u, s, m):
        rows = json.loads(_block(u, "):\n") or "[]")
        return {"items": [{"question": f"What is the unit price of {r['description']}?", "key_facts": [r["unit_price_usd"]]}
                          for r in rows]}

    def t_eval_table_policy(self, u, s, m):
        row = json.loads(_block(u, "TABLE ROW (from", "\n\nPOLICY PASSAGE").split("\n", 1)[1])
        passage = _block(u, '"""', '"""')
        num = (re.findall(r"\d[\d,.]*\d|\d", passage) or ["x"])[0]
        return {"items": [{"question": f"What is the unit price of {row['description']} and what does the policy say about "
                                       + " ".join(tokenize(passage)[:4]) + "?",
                           "key_facts": [row["unit_price_usd"], num]}]}

    def t_eval_ambiguous(self, u, s, m):
        qs = [l[2:] for l in u.splitlines() if l.startswith("- ")]
        return {"questions": ["hey quick one - " + q.lower().replace("what does the policy say about", "whats the deal w/") for q in qs]}

    def t_eval_out_of_scope(self, u, s, m):
        return {"questions": ["Can you recommend a good lawyer for my divorce?", "What is the salary of my manager?",
                              "Who won the cricket world cup?", "Should I invest in gold this year?",
                              "What is the weather in Mumbai today?", "Tell me a joke about pirates."]}

    # ---------------------------------------------------------------- judge
    def t_judge_facts(self, u, s, m):
        facts = re.findall(r"^(\d+): (.*)$", _block(u, "EXPECTED FACTS", "ANSWER:"), re.M)
        ans = _block(u, '"""', '"""').lower()
        return {"verdicts": [{"fact_index": int(i), "present": f.lower() in ans, "contradicted": False} for i, f in facts]}

    # ---------------------------------------------------------------- agent
    def t_agent_answer(self, u, s, m):
        if "TOOL RESULT" in u:
            res = _block(u, "):\n", "\n\nContinue")
            src = next((x for x in re.findall(r"[\w.-]+\.csv", s)), "catalogue.csv")
            return {"action": "final", "answer": f"From the catalogue: {res[:300]}",
                    "citations": [], "refused": False, "refusal_reason": None}
        q = _block(u, "Question:").strip()
        ctx = _block(u, "Context passages:", "Question:")
        if "csv_lookup" in s and "unit price of" in q.lower():
            name = q.split("unit price of")[-1].strip(" ?")
            return {"action": "tool", "tool": "csv_lookup", "args": {"value": name}}
        strict = "Refuse anything unclear" in s
        passages = re.findall(r"\[source: ([^|]+) \| id: [^\]]+\]\n(.*?)(?=\n\n\[source:|\Z)", ctx, re.S)
        qt = set(tokenize(q))
        best, best_ov = None, 0
        for src, txt in passages:
            for sent in _sentences(txt):
                ov = len(qt & set(tokenize(sent)))
                if ov > best_ov:
                    best, best_ov = (src.strip(), sent), ov
        if not best or best_ov < 2 or (strict and q.lower().startswith("hey")):
            return {"action": "final", "answer": "Sorry, the documents do not cover that.", "citations": [],
                    "refused": True, "refusal_reason": "not covered"}
        src, sent = best
        return {"action": "final", "answer": sent, "citations": [{"source": src, "quote": sent}],
                "refused": False, "refusal_reason": None}

    # ------------------------------------------------------------ optimizer
    def t_optimizer_patch(self, u, s, m):
        sec = _block(u, "SECTION NAME:", "\n").strip()
        if sec == "refusal_policy":
            return {"new_text": "Refuse only out-of-scope topics. Answer informal or ambiguous in-scope questions."}
        return {"new_text": _block(u, '"""', '"""').strip() + "\n- Cite every claim verbatim."}

    def t_default(self, u, s, m):
        return {}


def fake_llm(**kw) -> LLM:
    return LLM(complete_fn=FakeBrain(), model="fake-agent", judge_model="fake-judge", **kw)
