# ForgeAI - the agent that builds agents

ForgeAI takes a one-paragraph brief and a folder of documents. Running unattended, it produces a working, tested agent and an honest quality report:

```
brief + docs ─► intake interview (≤5 Qs) ─► groundability guard ─► agent generator
                                                                      │
          report ◄─ critic/optimizer loop (≤3 targeted fixes) ◄─ judge ◄─ eval generator
```

Every stage runs on a small open model through Groq's OpenAI-compatible API. The theme of the design is
**distrust the pipeline**. Each LLM output is either validated deterministically or cross-checked by a
second key.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env            # add your GROQ_API_KEY
python -m pytest -q             # 12 offline tests (scripted fake LLM, no key needed)

# build an agent (unattended: clarifying questions are answered conservatively and marked ASSUMED)
python -m forgeai build --brief demos/hr/brief.txt --docs demos/hr/docs --out runs/hr_policy
# with a human in the loop: answer the questions, then approve/edit the requirements
python -m forgeai build --brief brief.txt --docs docs/ --out runs/x --interactive --checkpoint

# chat with ANY generated definition
python -m forgeai chat runs/hr_policy/agent_final.json

# regression mode: re-score a definition against an existing eval set
python -m forgeai eval runs/hr_policy/agent_final.json runs/hr_policy/evals.json

./run_demos.sh                  # both demonstrations end to end
```

`--brief` accepts a file path or the brief text itself. Supported documents: `.pdf .txt .md .csv` (`.docx` if
`python-docx` is installed).

## How each requirement is met

| # | Requirement | Where | How |
|---|---|---|---|
| 1 | Intake interviewer | `forgeai/intake.py` | Reads the brief and a document inventory, then asks at most 5 questions on the CLI (`--interactive`), or takes answers from an `--answers` file. When unattended, the model answers each question conservatively and the answer is tagged `ASSUMED`. Writes `requirements.json/.md` covering scope, audience, tone, must-answer topics, must-refuse topics, capabilities and assumptions. |
| 2 | Groundability guard | `intake.groundability_guard` | Each must-answer topic needs two keys to pass: (a) a lexical-evidence floor from BM25, and (b) the judge model deciding whether the retrieved passages actually support the topic. Topics answered by a CSV's columns count as supported via the table. Unsupported topics are removed from scope, added to the refuse list, written into a non-editable guardrail section of the prompt, and flagged with a warning in the requirements. |
| 3 | Agent generator | `forgeai/generator.py` | Produces a declarative `AgentDefinition` JSON: system prompt sections, chunking and retrieval derived from the document statistics, tools, and an output contract (`answer / citations[{source, quote}] / refused / refusal_reason`). **Tools follow a two-key rule:** the LLM must say a tool is needed AND deterministic evidence must agree (the tool's precondition is met and its trigger words appear in the brief or requirements). A vetoed tool is logged with the reason, e.g. weather on HR. |
| 4 | Eval generator | `forgeai/evalgen.py`, `prompts/eval_*.md` | Builds 20+ cases from the documents: answerable, multi_doc (passages from two different documents), ambiguous rewrites, out_of_scope, ungroundable, and tool cases from CSV rows. Every generated key fact is checked against its source passage and invented facts are dropped and counted. An out-of-scope question is dropped if retrieval finds it too answerable. The split is stratified 2/3 dev, 1/3 **holdout**. |
| 5 | Judge | `forgeai/judge.py` | Groundedness and refusal checks are deterministic: every citation quote must appear in the retrieved text or tool output. Facts are matched deterministically first. The LLM judge rules only on facts that matching couldn't resolve. Defences: pointwise per-fact yes/no questions with no pairwise comparison (**position bias**); each judgement runs twice with the fact order reversed and only agreement counts; a different model family judges than the one that answers (**self-preference**); answers are truncated and never scored holistically (**verbosity bias**); a **canary calibration** must accept a correct answer and reject a corrupted one, or LLM judging is switched off for the run. |
| 6 | Critic-optimizer loop | `forgeai/critic.py`, `factory.py` | Every failure is classified by rules over the judge's deterministic signals into `retrieval_miss / wrong_refusal / hallucination / prompt_defect`. Each iteration applies **one targeted fix** to the biggest category. For retrieval: raise top_k, then query expansion, then smaller chunks. For prompts: an LLM rewrites only the responsible section, from abstracted examples. The full suite is re-run, and the fix is accepted only if the dev score improves; otherwise it is reverted. At most 3 iterations. Each change is logged with its diff, reason, addressed cases, newly passing cases, regressions, and score before and after. |
| 7 | Honest reporting | `forgeai/report.py` | `report.md` contains what was built, groundability, eval-generator self-check counts, judge reliability, the per-iteration scorecard, results by case type, **every remaining failure with its category and failed checks**, and known limitations. The optimizer only sees dev cases, so the holdout score is the overfitting check. |
| 8 | Runnable product | `forgeai/runtime/` | A generic runtime and CLI chat that load any definition: BM25 retrieval, a JSON tool loop (max 3 tool calls), and contract validation. |
| 9 | Two demonstrations | `demos/`, `runs/` | An HR policy assistant over 3 PDFs (the brief also asks for payroll tax and insurance, which the guard must flag). A ship-spares procurement assistant over a catalogue CSV plus 3 PDFs (needs `csv_lookup`, `calculator` and `current_date`, but not weather). Synthesis prompts are in `data_synthesis/`. |

Stretch goals included: a human checkpoint (`--checkpoint`), budget enforcement (`--budget` / `FORGE_TOKEN_BUDGET`,
which stops the loop when another eval pass would exceed the budget), regression mode (`forgeai eval`), and an on-disk LLM cache.

## Artifacts of a run (`runs/<name>/`)

`brief.txt`, `requirements.json/.md`, `agent_v1.json` (+ `.prompt.md`), `evals.json`, `eval_generation_stats.json`,
`judge_canary.json`, `iterations/iterN_results.json` (+ candidate definitions), `iteration_log.json`, `scorecard.md`,
`agent_final.json`, `report.md`, `usage.json`.

## Models and rate limits

Defaults: agent `llama-3.1-8b-instant`, judge `openai/gpt-oss-20b`, both on Groq. Override them with `FORGE_MODEL`,
`FORGE_JUDGE_MODEL` and `FORGE_AGENT_MODEL` (agent only). Check the Groq console for models that are currently available. The free tier
has low tokens-per-minute limits. The client backs off on 429s, so keep `FORGE_WORKERS=1`; a demo run takes
roughly 15-40 minutes. `FORGE_CACHE=1` makes reruns instant and reproducible.

## Repository layout

```
forgeai/      llm.py schemas.py docs.py retrieval.py tools.py prompts.py
              intake.py generator.py evalgen.py judge.py critic.py factory.py report.py
              runtime/agent.py runtime/chat.py  __main__.py
prompts/      every prompt the factory uses (committed, {{placeholders}})
demos/        two briefs + document sets
data_synthesis/  synthesis prompts + scripts that rebuild the demo documents
runs/         committed demo artifacts
tests/        unit tests + scripted fake LLM + offline end-to-end test
```
