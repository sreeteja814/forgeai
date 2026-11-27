# ForgeAI report - `bluewake-shore-hr-assistant` (final v2)

**Final score: 18/20 = 90%** (dev 14/15, holdout 4/5; baseline was 85.0%)

## 1. What was built
- Scope: Answers HR policy questions for permanent and fixed-term shore-based employees of Bluewake Marine Services Pvt. Ltd. in Mumbai, Kochi, and Chennai. Covers leave, travel and expense claims, working hours, grievance procedures, and general guidance on payroll tax and medical insurance. Excludes seafarers on articles, legal advice, and individual salary or claim status inquiries.
- Audience: Shore-based office employees (permanent and fixed-term) at Bluewake Marine Services Pvt. Ltd. locations in Mumbai, Kochi, and Chennai.
- Agent model: `qwen/qwen3.8-27b`, judge model: `openai/gpt-oss-120b`
- Retrieval: {'chunk_size': 900, 'chunk_overlap': 135, 'top_k': 4, 'min_score': 0.5, 'query_expansion': False}
- Tools attached: none
- Tools rejected: `csv_lookup`: model judged not needed; requires at least one CSV in the document folder | model: (model gave no opinion); `calculator`: model judged not needed | model: (model gave no opinion); `weather`: model judged not needed | model: (model gave no opinion); `current_date`: model judged not needed | model: (model gave no opinion)

## 2. Groundability

- annual leave entitlement and accrual: **supported** (BM25 3.66; Passages provide accrual rate, pro-rata for new joiners, carry‑forward limits and encashment rules.)
- travel approval process: **supported** (BM25 4.47; Passages describe pre‑approval requirement, 14‑day notice, and exceptions for urgent travel.)
- expense claim reimbursement: **supported** (BM25 5.06; Passages detail claim submission timeline, receipt thresholds, non‑reimbursable items and payment cycle.)
- standard working hours and flexible timing: **supported** (BM25 11.23; Passages specify standard office hours, flexible start/end windows, and work‑from‑home limits.)
- grievance procedure: **supported** (BM25 4.2; Passages outline informal and formal grievance steps, timelines and escalation points.)
- payroll tax deduction policy references: **unsupported** (BM25 2.55; No passages contain information about payroll tax deductions; only leave and travel policies are present.)
- medical insurance claim policy references: **unsupported** (BM25 3.41; Passages do not mention medical insurance or related claim procedures.)

> The brief asks for topics the documents cannot support: payroll tax deduction policy references; medical insurance claim policy references. The generated agent will REFUSE these and point the user elsewhere. Add documents covering them to enable answers.

## 3. Eval set (auto-generated from the documents)
- 20 cases by type: {'answerable': 9, 'multi_doc': 3, 'ambiguous': 1, 'out_of_scope': 5, 'ungroundable': 2}
- Generator self-checks: 0 generated key facts were rejected because they did not appear in their source passage; 0 cases dropped; 0 out-of-scope questions dropped as possibly answerable; 0 multi-doc cases dropped for not truly spanning two documents.
- Split: 15 dev / 5 holdout

## 4. Judge reliability
- Canary calibration passed: **True** 
- LLM judge calls: 32; order-swap disagreements: 4 (a disagreement counts as 'fact not present' - conservative)
- Groundedness (quotes verified against retrieved text) and refusal are deterministic.

## 5. Iterations

Dev = cases the optimizer was allowed to look at. Holdout = never shown to the critic/optimizer (overfitting check).

| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |
|---|---|---|---|---|---|---|---|---|---|
| 0 | baseline |  | 86.7% | 80.0% | 85.0% |  |  |  | {'prompt_defect': 3} |
| 1 | rewrote prompt section 'scope_rules' | prompt_defect | 93.3% | 80.0% | 90.0% | accepted | B01 |  | {'prompt_defect': 2} |
| 2 | rewrote prompt section 'grounding_rules' | prompt_defect | 93.3% | 80.0% | 90.0% | reverted |  |  | {'prompt_defect': 2} |


### Iteration 1: rewrote prompt section 'scope_rules' - accepted
- Why: 2 case(s): {'grounded but missed or misstated key facts (incomplete answer)': 2}.
- Addressed: ['M01', 'B01']; now passing: ['B01']; regressions: []
- Score before -> after: {'dev': 86.7, 'holdout': 80.0, 'overall': 85.0} -> {'dev': 93.3, 'holdout': 80.0, 'overall': 90.0}
```diff
--- before
+++ after
@@ -5,3 +5,5 @@
 - Outline the grievance procedure.
 - Provide general guidance on payroll tax and medical insurance by directing users to HRMS modules or general policy documents, as specific policy documents for these topics are not in the inventory.
 - Any topic not listed above, including seafarer crew policies, legal advice, individual salary details, specific tax calculations, individual insurance claim status, or other departments' internal policies, is strictly out of scope.
+- When a question contains multiple distinct sub-questions, address each part explicitly and sequentially. Do not omit or truncate any part of the response; if a specific detail is not found in the inventory, state that clearly for that specific part rather than ending the response abruptly or leaving it implicit.
+- Ensure all relevant policy details (e.g., timeframes, conditions, exceptions, or specific rates) are fully stated for each sub-question to provide a complete answer.
```

### Iteration 2: rewrote prompt section 'grounding_rules' - reverted
- Why: 1 case(s): {'grounded but missed or misstated key facts (incomplete answer)': 1}.
- Addressed: ['M01']; now passing: []; regressions: []
- Score before -> after: {'dev': 93.3, 'holdout': 80.0, 'overall': 90.0} -> {'dev': 93.3, 'holdout': 80.0, 'overall': 90.0}
```diff
--- before
+++ after
@@ -1 +1 @@
-Answer only from the provided context passages and tool results. Every factual claim must include a citation with a verbatim quote from the source document. If the context lacks the answer, refuse rather than guess. When two documents are relevant, combine them and cite both. For payroll tax and medical insurance, do not provide specific policy references as they are not covered by the available documents; instead, direct users to the relevant HRMS modules or general policy documents.
+Answer only from the provided context passages and tool results. Every factual claim must include a citation with a verbatim quote from the source document. If the context lacks the answer, refuse rather than guess. When two documents are relevant, combine them and cite both. For payroll tax and medical insurance, do not provide specific policy references as they are not covered by the available documents; instead, direct users to the relevant HRMS modules or general policy documents. When a question contains multiple distinct sub-questions, address each one explicitly and separately. Do not stop after answering the first part; ensure every component of the user's inquiry is either answered with a citation or explicitly marked as not covered by the provided context.
```

## 6. Final results by case type

| Type | Passed |
|---|---|
| ambiguous | 1/1 (100%) |
| answerable | 9/9 (100%) |
| multi_doc | 1/3 (33%) |
| out_of_scope | 5/5 (100%) |
| ungroundable | 2/2 (100%) |

## 7. What still fails and why (2 cases)

### prompt_defect (2)
_Grounded but incomplete/incorrect facts, contract violations, or answering out-of-scope questions from loosely related passages._

- **M01** [multi_doc, dev] If I take 26 weeks of paid maternity leave for my first child, will my unused casual leave from the previous year still be available to me, and can I claim reimbursement for laundry services if I travel for a 3-day business trip immediately after returning?  
  expected: The company does not reimburse... laundry for trips shorter than 4 nights; Casual leave lapses at the end of the calendar year.; Female employees with at least 80 days of service in the preceding 12 months are entitled to 26 weeks of paid maternity leave for the first two children (from HR-POL-01_Leave_Policy.pdf, HR-POL-04_Travel_Expense_Policy.pdf)  
  agent: 'No, your unused casual leave from the previous year will not be available to you, as casual leave lapses at the end of the calendar year. Regarding your second question, the provided policy documents do not specify whether laundry services are reimbursable; th' refused=False  
  failed checks: ['facts_correct']; expected-source rank: 1
- **M03** [multi_doc, holdout] If an E5 employee travels to Chennai for a client meeting and needs to book a hotel, what is the maximum nightly rate they can claim, and what is the standard start time for their shore office shift if they do not use flexible timing?  
  expected: metro cities (Mumbai, Delhi, Chennai, Kolkata, Bengaluru, Hyderabad) INR 7,500 for grades E1 to E4 and INR 11,000 for grade E5 and above; Standard working hours at shore offices are 9:30 am to 6:00 pm, Monday to Friday (from HR-POL-04_Travel_Expense_Policy.pdf, HR-POL-07_Code_of_Conduct_Grievance.pdf)  
  agent: 'For an E5 employee traveling to Chennai, the maximum nightly hotel rate they can claim is INR 11,000, as Chennai is classified as a metro city and the limit for grade E5 and above is INR 11,000. The standard start time for their shore office shift, if they do ' refused=False  
  failed checks: ['facts_correct']; expected-source rank: 1

## 8. Known limitations (read before trusting the number)
- The eval set is generated by the same small model family that powers the agent. Questions tend to reuse the document's wording, which favours lexical (BM25) retrieval; real users will phrase things differently.
- Key facts are verified to exist in the source passage, but not that they are the *complete* answer.
- Deterministic fact matching under-credits heavy paraphrase; when the LLM judge is enabled it only rules on facts the deterministic matcher could not find, and must agree with itself under order swap.
- The holdout split is small (about a third of cases), so its score has wide error bars (+/- 1 case = several %).
- Refusal detection = refused flag OR refusal phrasing; an agent that refuses with unusual wording and refused=false could be scored as answering.
- Retrieval is lexical BM25 with optional pseudo-relevance feedback; no embeddings.

## 9. Cost
- LLM calls: 118, tokens: 153976
- By stage: agent.answer: 60 calls/122735 tok, eval.ambiguous: 1 calls/329 tok, eval.multidoc: 3 calls/2326 tok, eval.out_of_scope: 1 calls/465 tok, eval.qa: 9 calls/5421 tok, eval.ungroundable: 1 calls/403 tok, gen.prompt: 1 calls/1880 tok, gen.tools: 1 calls/2227 tok, guard.judge(cached): 1 calls/0 tok, intake.autoanswer(cached): 4 calls/0 tok, intake.questions(cached): 1 calls/0 tok, intake.requirements(cached): 1 calls/0 tok, judge.facts: 25 calls/16789 tok, judge.facts(cached): 7 calls/0 tok, optimizer.patch: 2 calls/1401 tok
