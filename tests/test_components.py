import json
from pathlib import Path

import pytest

from forgeai.critic import classify
from forgeai.docs import load_documents
from forgeai.evalgen import fact_in_text
from forgeai.judge import Judge, is_refusal, quote_supported
from forgeai.llm import extract_json
from forgeai.retrieval import BM25Index
from forgeai.docs import chunk_documents
from forgeai.schemas import CaseResult, EvalCase
from forgeai.tools import build_registry, safe_eval
from tests.fake_llm import fake_llm

ROOT = Path(__file__).resolve().parent.parent
HR = ROOT / "demos/hr/docs"
PR = ROOT / "demos/procurement/docs"


def test_extract_json_handles_fences_and_chatter():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! here: {"a": {"b": "}"}} thanks') == {"a": {"b": "}"}}
    with pytest.raises(ValueError):
        extract_json("no json here")


def test_calculator_is_safe():
    assert safe_eval("12 * 45.5") == 546.0
    assert safe_eval("round(1000*0.97, 2)") == 970.0
    for bad in ["__import__('os')", "open('x')", "2**99999", "[1,2]"]:
        with pytest.raises(Exception):
            safe_eval(bad)


def test_bm25_finds_right_document():
    idx = BM25Index(chunk_documents(load_documents(HR)))
    top = idx.search("how many days of sick leave do I get", top_k=1)[0][0]
    assert "Leave_Policy" in top.source
    top = idx.search("hotel limit per night in Mumbai", top_k=1)[0][0]
    assert "Travel" in top.source


def test_csv_lookup_tool():
    reg = build_registry(load_documents(PR))
    out = json.loads(reg["csv_lookup"].run(value="PMS-1001"))
    assert out["matches"] == 1 and out["rows"][0]["unit_price_usd"] == "412.00"
    out = json.loads(reg["csv_lookup"].run(value="turbocharger bearing"))
    assert out["rows"][0]["part_no"] == "HLE-2001"


def test_csv_tool_precondition_blocks_hr():
    ok, _ = build_registry(load_documents(HR))["csv_lookup"].precondition(load_documents(HR))
    assert not ok


def test_fact_verification_rejects_invented_facts():
    text = "Shore staff earn 24 working days of paid annual leave per calendar year."
    assert fact_in_text("24 working days", text)
    assert fact_in_text("24 days of annual leave", text)
    assert not fact_in_text("30 working days", text)          # wrong number
    assert not fact_in_text("INVENTED FACT 999", text)


def test_quote_grounding_check():
    ev = ["Sick leave of more than 2 consecutive days requires a medical certificate."]
    assert quote_supported("requires a medical certificate", ev)
    assert not quote_supported("requires approval from the CEO", ev)
    assert not quote_supported("more than 5 consecutive days requires a medical certificate", ev)


def test_refusal_detection():
    assert is_refusal({"answer": "x", "refused": True})
    assert is_refusal({"answer": "Sorry, the documents do not cover that.", "refused": False})
    assert not is_refusal({"answer": "You get 12 days of sick leave.", "refused": False})


def _res(checks, reply=None, passed=False):
    return CaseResult(case_id="A01", passed=passed, reply=reply or {"answer": "", "citations": []},
                      retrieved_sources=[], checks=checks)


def test_critic_classification():
    ans = EvalCase(id="A01", type="answerable", question="q", should_refuse=False, expected_sources=["a.pdf"], key_facts=["1"])
    ref = EvalCase(id="O01", type="out_of_scope", question="q", should_refuse=True)
    assert classify(ans, _res({"contract_ok": True, "expected_source_retrieved": False})) == "retrieval_miss"
    assert classify(ans, _res({"contract_ok": True, "expected_source_retrieved": True, "refusal_correct": False})) == "wrong_refusal"
    assert classify(ans, _res({"contract_ok": True, "expected_source_retrieved": True, "refusal_correct": True,
                               "grounded": False})) == "hallucination"
    assert classify(ans, _res({"contract_ok": True, "expected_source_retrieved": True, "refusal_correct": True,
                               "grounded": True, "facts_correct": False})) == "prompt_defect"
    assert classify(ref, _res({"contract_ok": True}, {"answer": "x", "citations": []})) == "hallucination"
    assert classify(ans, _res({}, passed=True)) is None


def test_judge_scores_grounded_correct_answer_and_rejects_ungrounded():
    j = Judge(fake_llm())
    case = EvalCase(id="A01", type="answerable", question="sick leave?", should_refuse=False,
                    expected_sources=["leave.pdf"], key_facts=["12 days"])
    ctx = [{"id": "leave.pdf#1", "source": "leave.pdf", "score": 3, "text": "Employees are entitled to 12 days of paid sick leave."}]
    good = {"reply": {"answer": "You get 12 days of paid sick leave.", "refused": False,
                      "citations": [{"source": "leave.pdf", "quote": "entitled to 12 days of paid sick leave"}]},
            "retrieved": ctx, "tool_calls": [], "contract_ok": True}
    assert j.score(case, good).passed
    fake_quote = json.loads(json.dumps(good))
    fake_quote["reply"]["citations"][0]["quote"] = "entitled to 12 days of sick leave and free lunch"
    r = j.score(case, fake_quote)
    assert not r.passed and r.checks["citations_valid"] is False


def test_tool_selection_vetoes_weather_for_hr():
    from forgeai.generator import select_tools
    from forgeai.schemas import Requirements
    llm = fake_llm()
    req = Requirements(agent_name="hr", scope="HR policy questions", audience="staff", tone="friendly",
                       must_answer_topics=["annual leave"], must_refuse_topics=["legal advice"])
    chosen, rejected = select_tools(req, load_documents(HR), llm, "HR assistant for leave questions")
    assert [t.name for t in chosen] == []
    assert any(t.name == "weather" and "vetoed" in t.justification for t in rejected)


def test_end_to_end_offline(tmp_path):
    from forgeai.factory import build
    from forgeai.runtime.agent import AgentRuntime
    brief = (ROOT / "demos/hr/brief.txt").read_text()
    res = build(brief, str(HR), str(tmp_path), fake_llm(), log=lambda *_: None)
    for f in ["requirements.json", "requirements.md", "agent_v1.json", "agent_final.json", "evals.json",
              "iteration_log.json", "scorecard.md", "report.md", "judge_canary.json"]:
        assert (tmp_path / f).exists(), f
    cases = json.loads((tmp_path / "evals.json").read_text())
    assert len(cases) >= 20
    assert {"answerable", "out_of_scope"} <= {c["type"] for c in cases}
    req = json.loads((tmp_path / "requirements.json").read_text())
    assert "payroll tax deductions" in req["ungroundable_topics"]
    log = json.loads((tmp_path / "iteration_log.json").read_text())
    assert 1 <= len(log) <= 4
    # the generic runner loads the produced definition
    rt = AgentRuntime.from_file(tmp_path / "agent_final.json", fake_llm())
    out = rt.ask("How many days of sick leave do employees get per year?")
    assert out["contract_ok"]


def _proc_req():
    from forgeai.schemas import Requirements
    return Requirements(agent_name="spares", scope="ship spares procurement from the catalogue",
                        audience="purchasing", tone="precise",
                        must_answer_topics=["part price lookup", "order cost calculation", "lead time"],
                        must_refuse_topics=["legal advice"],
                        capabilities_needed=["look up rows in the catalogue table", "calculate order totals",
                                             "know today's date for lead time"])


def test_tool_names_in_other_formats_are_matched():
    from forgeai.generator import _match_tool
    names = ["csv_lookup", "calculator", "weather", "current_date"]
    assert _match_tool("CSV Lookup", names) == "csv_lookup"
    assert _match_tool("current-date", names) == "current_date"
    assert _match_tool("Calculator tool", names) == "calculator"
    assert _match_tool("database", names) is None


def test_silent_model_falls_back_to_evidence_not_to_no_tools():
    """Regression: Qwen returned picks the code could not match -> every tool was dropped."""
    import json as _j
    from forgeai.generator import select_tools
    from forgeai.llm import LLM

    def silent(**kw):
        return _j.dumps({"picks": []}), 10, 5
    chosen, rejected = select_tools(_proc_req(), load_documents(PR), LLM(complete_fn=silent),
                                    "find parts in the spares catalogue, calculate the order cost for a quantity, "
                                    "and work out by when to order given today's date and the lead time")
    names = {t.name for t in chosen}
    assert {"csv_lookup", "calculator", "current_date"} <= names
    assert "weather" not in names


def test_multidoc_missing_second_source_is_a_retrieval_miss():
    case = EvalCase(id="M01", type="multi_doc", question="q", should_refuse=False,
                    expected_sources=["a.pdf", "b.pdf"], key_facts=["1", "2"])
    r = _res({"contract_ok": True, "expected_source_retrieved": True, "all_expected_sources_retrieved": False,
              "refusal_correct": True, "grounded": True, "facts_correct": False})
    assert classify(case, r) == "retrieval_miss"


def test_tool_names_are_normalized():
    from forgeai.generator import _match_tool
    names = ["csv_lookup", "calculator", "weather", "current_date"]
    assert _match_tool("CSV Lookup", names) == "csv_lookup"
    assert _match_tool("csv-lookup", names) == "csv_lookup"
    assert _match_tool("Calculator", names) == "calculator"
    assert _match_tool("Current Date", names) == "current_date"
    assert _match_tool("Weather", names) == "weather"
    assert _match_tool("translator", names) is None


def test_critic_escalates_through_three_prompt_sections():
    from forgeai.critic import SECTION_ORDER
    for cat, order in SECTION_ORDER.items():
        assert len(set(order)) == 3


def test_tool_question_matched_to_row_by_content_not_order():
    from forgeai.evalgen import _row_for_question, _tool_fact_ok
    rows = [{"part_no": "PMS-1001", "description": "Fuel injector nozzle", "unit_price_usd": "412.00"},
            {"part_no": "HLE-2402", "description": "15 ppm bilge alarm sensor cell", "lead_time_days": "40"}]
    r = _row_for_question("What is the lead time for HLE-2402?", rows)
    assert r["part_no"] == "HLE-2402" and _tool_fact_ok("40", r, "lead time for HLE-2402?")
    r = _row_for_question("How much would 3 fuel injector nozzles cost?", rows)
    assert r["part_no"] == "PMS-1001" and _tool_fact_ok("1236.00", r, "How much would 3 fuel injector nozzles cost?")
    assert _row_for_question("What is the weather today?", rows) is None


def test_canary_uses_another_cases_facts_as_wrong_answer():
    j = Judge(fake_llm())
    cases = [EvalCase(id="A01", type="answerable", question="q1", should_refuse=False, expected_sources=["a.pdf"], key_facts=["12 days"]),
             EvalCase(id="A02", type="answerable", question="q2", should_refuse=False, expected_sources=["b.pdf"], key_facts=["INR 7,500"])]
    c = j.calibrate(cases)
    assert c["passed"] and c["results"][0]["wrong_answer_from"] == "A02"


def test_procurement_evals_include_verified_table_policy_cases(tmp_path):
    from forgeai.docs import load_documents
    from forgeai.evalgen import generate_evals
    from forgeai.schemas import Requirements
    req = Requirements(agent_name="spares", scope="ship spares procurement", audience="purchasing staff", tone="precise",
                       must_answer_topics=["approval limits", "volume discounts", "urgent delivery surcharge"],
                       must_refuse_topics=["legal advice"])
    cases, stats = generate_evals(req, load_documents(PR), fake_llm(), log=lambda *_: None)
    tp = [c for c in cases if c.type == "table_policy"]
    assert tp, stats
    for c in tp:
        assert any(s.endswith(".csv") for s in c.expected_sources) and any(s.endswith(".pdf") for s in c.expected_sources)
        assert len(c.key_facts) >= 2


def test_api_failures_are_not_scored_as_agent_failures(tmp_path):
    """An API failure mid-iteration must make the iteration inconclusive, never a 'regression'."""
    from forgeai.factory import build
    from forgeai.llm import LLM, LLMError
    from tests.fake_llm import FakeBrain
    brain = FakeBrain()
    state = {"agent_calls": 0}

    def flaky(**kw):
        if kw["task"] == "agent.answer":
            state["agent_calls"] += 1
            if state["agent_calls"] > 25:          # baseline (20 cases + tool turns) passes, then the API dies
                raise LLMError("API failed after retries: Error code: 503 - service overloaded")
        return brain(**kw)

    llm = LLM(complete_fn=flaky, model="fake-agent", judge_model="fake-judge")
    build((ROOT / "demos/hr/brief.txt").read_text(), str(HR), str(tmp_path), llm, log=lambda *_: None)
    log = json.loads((tmp_path / "iteration_log.json").read_text())
    assert len(log) == 2, log                                  # baseline + one inconclusive iteration
    assert log[1]["accepted"] is None
    assert log[1]["change"]["stopped"].startswith("inconclusive")
    assert "infra_error" not in log[0]["failures_by_category"]


def test_daily_limit_mid_loop_aborts_cleanly_and_still_reports(tmp_path):
    from forgeai.factory import build
    from forgeai.llm import LLM, LLMError
    from tests.fake_llm import FakeBrain
    brain = FakeBrain()
    state = {"n": 0}

    def limited(**kw):
        if kw["task"] == "agent.answer":
            state["n"] += 1
            if state["n"] > 25:
                raise LLMError("Groq DAILY limit reached for fake-agent.")
        return brain(**kw)

    build((ROOT / "demos/hr/brief.txt").read_text(), str(HR), str(tmp_path),
          LLM(complete_fn=limited, model="fake-agent", judge_model="fake-judge"), log=lambda *_: None)
    log = json.loads((tmp_path / "iteration_log.json").read_text())
    assert log[-1]["change"]["stopped"].startswith("aborted")
    assert (tmp_path / "report.md").exists() and (tmp_path / "agent_final.json").exists()
