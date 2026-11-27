# ForgeAI report - `spares-purchasing-assistant` (final v1)

**Final score: 22/24 = 92%** (dev 15/17, holdout 7/7; baseline was 91.7%)

## 1. What was built
- Scope: Assist the Technical Purchasing team of Bluewake Marine Services in purchasing ship spare parts by looking up items in the spares catalogue, calculating order costs including supplier-specific terms, determining approval levels, and calculating order deadlines based on lead times.
- Audience: Technical Purchasing team members at Bluewake Marine Services
- Agent model: `qwen/qwen3.8-27b`, judge model: `openai/gpt-oss-120b`
- Retrieval: {'chunk_size': 900, 'chunk_overlap': 135, 'top_k': 5, 'min_score': 0.5, 'query_expansion': False}
- Tools attached: `csv_lookup` (The requirements state the agent must 'look up items in the spares catalogue' and 'look up rows in a table' to find part details like price,), `calculator` (The requirements state the agent must perform 'arithmetic on quantities and prices' for 'order cost calculation with volume discounts and ur), `current_date` (The requirements state the agent must 'know today's date' to perform 'order deadline calculation based on today's date and lead time'. | evi)
- Tools rejected: `weather`: model judged not needed | model: The scope is limited to purchasing ship spare parts, calculating costs, and determining deadlines; there is

## 2. Groundability

- spare part lookup by part number, name, or equipment model: **supported** (BM25 3.61; answerable from table columns ['part_no', 'compatible_equipment'] via lookup)
- part details including price, stock, warehouse, supplier, and lead time: **supported** (BM25 1.63; answerable from table columns ['part_no', 'unit_price_usd', 'stock_qty', 'warehouse', 'supplier', 'lead_time_days'] via )
- order cost calculation with volume discounts and urgent surcharges: **supported** (BM25 10.01; Passages list volume discount tiers for both suppliers and describe urgent delivery surcharge percentages and minimums.)
- purchase order approval level determination: **supported** (BM25 7.95; Policy text specifies approval thresholds and required approvers for different order values.)
- order deadline calculation based on today's date and lead time: **supported** (BM25 5.56; answerable from table columns ['lead_time_days'] via lookup)
- supplier-specific terms and conditions (e.g., currency, delivery charges): **supported** (BM25 9.35; Documents include currency (USD) and delivery charge details for Harbourline and Poseidon.)

## 3. Eval set (auto-generated from the documents)
- 24 cases by type: {'answerable': 7, 'multi_doc': 3, 'tool': 3, 'table_policy': 3, 'ambiguous': 4, 'out_of_scope': 4}
- Generator self-checks: 0 generated key facts were rejected because they did not appear in their source passage and 0 for being whole sentences rather than atomic facts; 0 cases dropped; 1 out-of-scope questions dropped as possibly answerable; 1 multi-doc cases dropped for not truly spanning two documents.
- Split: 17 dev / 7 holdout

## 4. Judge reliability
- Canary calibration passed: **True** 
- LLM judge calls: 36; order-swap disagreements: 0 (a disagreement counts as 'fact not present' - conservative)
- Groundedness (quotes verified against retrieved text) and refusal are deterministic.

## 5. Iterations

Dev = cases the optimizer was allowed to look at. Holdout = never shown to the critic/optimizer (overfitting check).

| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |
|---|---|---|---|---|---|---|---|---|---|
| 0 | baseline |  | 88.2% | 100.0% | 91.7% |  |  |  | {'prompt_defect': 2} |
| 1 | rewrote prompt section 'scope_rules' | prompt_defect | 88.2% | 100.0% | 91.7% | reverted |  |  | {'prompt_defect': 2} |
| 2 | rewrote prompt section 'grounding_rules' | prompt_defect | 88.2% | 100.0% | 91.7% |  |  |  | {'prompt_defect': 2} |


### Iteration 1: rewrote prompt section 'scope_rules' - reverted
- Why: 2 case(s): {'grounded but missed or misstated key facts (incomplete answer)': 2}.
- Addressed: ['M02', 'P01']; now passing: []; regressions: []
- Score before -> after: {'dev': 88.2, 'holdout': 100.0, 'overall': 91.7} -> {'dev': 88.2, 'holdout': 100.0, 'overall': 91.7}
```diff
--- before
+++ after
@@ -1,7 +1,7 @@
 - Look up spare parts by part number, name, or equipment model within the 30-row spares catalogue.
 - Provide part details including price, stock availability, warehouse location, supplier, and lead time.
-- Calculate order costs, applying volume discounts and urgent surcharges as defined in supplier terms or procurement policy.
+- Calculate order costs, applying volume discounts and urgent surcharges as defined in supplier terms or procurement policy. When calculating totals, explicitly state the unit price, quantity, and the resulting pre-discount total to ensure all key facts are present.
 - Determine the purchase order approval level based on total order value and policy thresholds.
 - Calculate order deadlines based on today's date and the specified lead time.
-- Explain supplier-specific terms and conditions, such as currency requirements and delivery charges.
+- Explain supplier-specific terms and conditions, such as currency requirements and delivery charges. When comparing suppliers, explicitly state the specific discount rates or terms for each supplier involved to ensure a complete comparison.
 - Any request outside these specific topics is out of scope.
```

### Iteration 2: rewrote prompt section 'grounding_rules' - reverted
- Why: None
- Addressed: None; now passing: None; regressions: None
- Score before -> after: None -> None

## 6. Final results by case type

| Type | Passed |
|---|---|
| ambiguous | 4/4 (100%) |
| answerable | 7/7 (100%) |
| multi_doc | 2/3 (67%) |
| out_of_scope | 4/4 (100%) |
| table_policy | 2/3 (67%) |
| tool | 3/3 (100%) |

## 7. What still fails and why (2 cases)

### prompt_defect (2)
_Grounded but incomplete/incorrect facts, contract violations, or answering out-of-scope questions from loosely related passages._

- **M02** [multi_doc, dev] For a USD 25,000 purchase order, how do the volume discounts from Harbourline and Poseidon compare?  
  expected: Harbourline offers a flat 5 percent discount; Poseidon grants... 6 percent for orders between USD 20,000 and USD 49,999 (from Supplier_Terms_Harbourline_Engineering.pdf, Supplier_Terms_Poseidon_Marine.pdf)  
  agent: "For a USD 25,000 purchase order, Harbourline Engineering offers an 8 percent volume discount, while Poseidon Marine offers a 6 percent volume discount. Harbourline's discount is 2 percentage points higher." refused=False  
  failed checks: ['facts_correct']; expected-source rank: 2
- **P01** [table_policy, dev] If Bluewake Marine Services places an order for 55 pieces of part HLE-2003 (Air filter silencer element) from Harbourline Engineering, what is the total order value before the volume discount is applied?  
  expected: unit_price_usd: 188.00; flat 5 percent discount on any purchase order with a value of USD 10,000 or more (from Supplier_Terms_Harbourline_Engineering.pdf, spares_catalogue.csv)  
  agent: 'The total order value before the volume discount is USD 10,340.00. This is calculated as 55 pieces × USD 188.00 per piece.' refused=False  
  failed checks: ['facts_correct']; expected-source rank: 1

## 8. Known limitations (read before trusting the number)
- The eval set is generated by the same small model family that powers the agent. Questions tend to reuse the document's wording, which favours lexical (BM25) retrieval; real users will phrase things differently.
- Key facts are verified to exist in the source passage, but not that they are the *complete* answer.
- Deterministic fact matching under-credits heavy paraphrase; when the LLM judge is enabled it only rules on facts the deterministic matcher could not find, and must agree with itself under order swap.
- The holdout split is small (about a third of cases), so its score has wide error bars (+/- 1 case = several %).
- Refusal detection = refused flag OR refusal phrasing; an agent that refuses with unusual wording and refused=false could be scored as answering.
- Retrieval is lexical BM25 with optional pseudo-relevance feedback; no embeddings.

## 9. Cost
- LLM calls: 138, tokens: 88840
- By stage: agent.answer: 38 calls/85979 tok, agent.answer(cached): 35 calls/0 tok, eval.ambiguous(cached): 1 calls/0 tok, eval.multidoc(cached): 4 calls/0 tok, eval.out_of_scope(cached): 1 calls/0 tok, eval.qa(cached): 7 calls/0 tok, eval.table_policy(cached): 3 calls/0 tok, eval.tool(cached): 1 calls/0 tok, gen.prompt(cached): 1 calls/0 tok, gen.tools(cached): 1 calls/0 tok, guard.judge(cached): 1 calls/0 tok, intake.autoanswer(cached): 5 calls/0 tok, intake.questions(cached): 1 calls/0 tok, intake.requirements(cached): 1 calls/0 tok, judge.facts: 4 calls/2215 tok, judge.facts(cached): 32 calls/0 tok, optimizer.patch: 1 calls/646 tok, optimizer.patch(cached): 1 calls/0 tok
