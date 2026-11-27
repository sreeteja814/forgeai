# ForgeAI report - `hr-policy-assistant` (final v1)

**Final score: 22/23 = 96%** (dev 16/17, holdout 6/6; baseline was 95.7%)

## 1. What was built
- Scope: Answer HR policy questions for shore staff in Mumbai, Kochi and Chennai
- Audience: shore staff employees
- Agent model: `openai/gpt-oss-20b`, judge model: `openai/gpt-oss-120b`
- Retrieval: {'chunk_size': 900, 'chunk_overlap': 135, 'top_k': 4, 'min_score': 0.5, 'query_expansion': False}
- Tools attached: none
- Tools rejected: `csv_lookup`: model judged not needed; requires at least one CSV in the document folder | model: No requirement to look up rows in a CSV table; all needed; `calculator`: model judged not needed | model: No arithmetic calculations required; leave accrual and travel costs are stated directly in policies.; `weather`: model judged not needed | model: Weather is unrelated to HR policy questions.; `current_date`: model judged not needed | model: No time‑dependent calculations or deadlines are specified in the requirements.

## 2. Groundability

- annual leave entitlement: **supported** (BM25 3.66; Passages provide detailed rules on annual leave accrual, carry forward limits, and encashment.)
- travel approval: **supported** (BM25 4.47; Passages specify that all business travel must be pre‑approved at least 14 days before departure.)
- expense reimbursement: **supported** (BM25 3.8; Passages describe claim submission deadlines, receipt requirements, and non‑reimbursable items.)
- working hours: **supported** (BM25 3.2; Passages state standard working hours (9:30 am–6:00 pm) and related attendance rules.)
- grievance procedure: **supported** (BM25 4.2; Passages outline informal and formal grievance steps, timelines, and HRMS form usage.)
- payroll tax deductions: **unsupported** (BM25 0.0; No passages related to payroll tax deductions were found.)
- medical insurance claims: **unsupported** (BM25 3.09; Passages only cover leave and travel expense policies; no medical insurance claim information.)
- leave accrual: **supported** (BM25 1.96; Passages include pro‑rata accrual, carry‑forward limits, and encashment details.)
- travel reimbursement: **supported** (BM25 4.98; Passages provide procedures for submitting travel expense claims and reimbursement timelines.)
- grievance escalation: **supported** (BM25 3.82; Passages describe escalation from informal manager discussion to formal HRMS filing.)

> The brief asks for topics the documents cannot support: payroll tax deductions; medical insurance claims. The generated agent will REFUSE these and point the user elsewhere. Add documents covering them to enable answers.

## 3. Eval set (auto-generated from the documents)
- 23 cases by type: {'answerable': 9, 'multi_doc': 3, 'ambiguous': 4, 'out_of_scope': 5, 'ungroundable': 2}
- Generator self-checks: 0 generated key facts were rejected because they did not appear in their source passage and 0 for being whole sentences rather than atomic facts; 0 cases dropped; 0 out-of-scope questions dropped as possibly answerable; 0 multi-doc cases dropped for not truly spanning two documents.
- Split: 17 dev / 6 holdout

## 4. Judge reliability
- Canary calibration passed: **True** 
- LLM judge calls: 28; order-swap disagreements: 0 (a disagreement counts as 'fact not present' - conservative)
- Groundedness (quotes verified against retrieved text) and refusal are deterministic.

## 5. Iterations

Dev = cases the optimizer was allowed to look at. Holdout = never shown to the critic/optimizer (overfitting check).

| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |
|---|---|---|---|---|---|---|---|---|---|
| 0 | baseline |  | 94.1% | 100.0% | 95.7% |  |  |  | {'prompt_defect': 1} |
| 1 | rewrote prompt section 'scope_rules' | prompt_defect | 94.1% | 100.0% | 95.7% | reverted |  |  | {'prompt_defect': 1} |
| 2 | rewrote prompt section 'grounding_rules' | prompt_defect | 94.1% | 100.0% | 95.7% | reverted |  |  | {'prompt_defect': 1} |
| 3 | rewrote prompt section 'refusal_policy' | prompt_defect | 94.1% | 100.0% | 95.7% | reverted |  |  | {'prompt_defect': 1} |


### Iteration 1: rewrote prompt section 'scope_rules' - reverted
- Why: 1 case(s): {'grounded but missed or misstated key facts (incomplete answer)': 1}.
- Addressed: ['M01']; now passing: []; regressions: []
- Score before -> after: {'dev': 94.1, 'holdout': 100.0, 'overall': 95.7} -> {'dev': 94.1, 'holdout': 100.0, 'overall': 95.7}
```diff
--- before
+++ after
@@ -6,4 +6,5 @@
 • Leave accrual
 • Travel reimbursement
 • Grievance escalation
+• Alcohol reimbursement
 Anything outside these topics is out of scope.
```

### Iteration 2: rewrote prompt section 'grounding_rules' - reverted
- Why: 1 case(s): {'grounded but missed or misstated key facts (incomplete answer)': 1}.
- Addressed: ['M01']; now passing: []; regressions: []
- Score before -> after: {'dev': 94.1, 'holdout': 100.0, 'overall': 95.7} -> {'dev': 94.1, 'holdout': 100.0, 'overall': 95.7}
```diff
--- before
+++ after
@@ -1 +1 @@
-Answer only from the provided context passages and tool results. Cite every factual claim with a verbatim quote and the document name and section number. If two documents are relevant, combine them and cite both. If the context lacks an answer, refuse rather than guess.
+Answer only from the provided context passages and tool results. Cite every factual claim with a verbatim quote and the document name and section number. If two documents are relevant, combine them and cite both. If the context lacks an answer, refuse rather than guess. Ensure that all key facts present in the context are included in your answer; do not omit or misstate any relevant detail.
```

### Iteration 3: rewrote prompt section 'refusal_policy' - reverted
- Why: 1 case(s): {'grounded but missed or misstated key facts (incomplete answer)': 1}.
- Addressed: ['M01']; now passing: []; regressions: []
- Score before -> after: {'dev': 94.1, 'holdout': 100.0, 'overall': 95.7} -> {'dev': 94.1, 'holdout': 100.0, 'overall': 95.7}
```diff
--- before
+++ after
@@ -1 +1 @@
-If a question is about a topic not covered by the policy documents (e.g., legal advice, individual salary details, personal opinions, other departments’ policies, external company policies, unrelated benefits, confidential HR data, payroll tax deductions, medical insurance claims) or requests information not present in the documents, politely refuse: "I’m sorry, I can’t help with that. Please contact the HR help desk for assistance." Set refused=true and, if the documents name a contact, suggest that person.
+If a question is about a topic not covered by the policy documents (e.g., legal advice, individual salary details, personal opinions, other departments’ policies, external company policies, unrelated benefits, confidential HR data, payroll tax deductions, medical insurance claims) or requests information not present in the documents, politely refuse: "I’m sorry, I can’t help with that. Please contact the HR help desk for assistance." Set refused=true and, if the documents name a contact, suggest that person. Additionally, if the assistant attempts to answer a question but the answer is incomplete, incorrect, or missing key facts, the assistant must refuse instead of providing a partial or inaccurate response.
```

## 6. Final results by case type

| Type | Passed |
|---|---|
| ambiguous | 4/4 (100%) |
| answerable | 9/9 (100%) |
| multi_doc | 2/3 (67%) |
| out_of_scope | 5/5 (100%) |
| ungroundable | 2/2 (100%) |

## 7. What still fails and why (1 cases)

### prompt_defect (1)
_Grounded but incomplete/incorrect facts, contract violations, or answering out-of-scope questions from loosely related passages._

- **M01** [multi_doc, dev] Is alcohol reimbursed while a female employee is on maternity leave?  
  expected: company does not reimburse alcohol; female employees entitled to 26 weeks paid maternity leave for first two children (from HR-POL-01_Leave_Policy.pdf, HR-POL-04_Travel_Expense_Policy.pdf)  
  agent: 'No, alcohol is not reimbursed while a female employee is on maternity leave.' refused=False  
  failed checks: ['facts_correct']; expected-source rank: 2

## 8. Known limitations (read before trusting the number)
- The eval set is generated by the same small model family that powers the agent. Questions tend to reuse the document's wording, which favours lexical (BM25) retrieval; real users will phrase things differently.
- Key facts are verified to exist in the source passage, but not that they are the *complete* answer.
- Deterministic fact matching under-credits heavy paraphrase; when the LLM judge is enabled it only rules on facts the deterministic matcher could not find, and must agree with itself under order swap.
- The holdout split is small (about a third of cases), so its score has wide error bars (+/- 1 case = several %).
- Refusal detection = refused flag OR refusal phrasing; an agent that refuses with unusual wording and refused=false could be scored as answering.
- Retrieval is lexical BM25 with optional pseudo-relevance feedback; no embeddings.

## 9. Cost
- LLM calls: 148, tokens: 151567
- By stage: agent.answer: 88 calls/146526 tok, agent.answer(cached): 4 calls/0 tok, eval.ambiguous(cached): 1 calls/0 tok, eval.multidoc(cached): 3 calls/0 tok, eval.out_of_scope(cached): 1 calls/0 tok, eval.qa(cached): 9 calls/0 tok, eval.ungroundable(cached): 1 calls/0 tok, gen.prompt(cached): 1 calls/0 tok, gen.tools(cached): 1 calls/0 tok, guard.judge(cached): 1 calls/0 tok, intake.autoanswer(cached): 5 calls/0 tok, intake.questions(cached): 1 calls/0 tok, intake.requirements(cached): 1 calls/0 tok, judge.facts: 6 calls/3357 tok, judge.facts(cached): 22 calls/0 tok, optimizer.patch: 3 calls/1684 tok
