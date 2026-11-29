# ForgeAI

**Demo video:** https://drive.google.com/file/d/1zYCf7CLlchF1VsGKXpMB7MX-qNGlcnHY/view?usp=sharing

So this is my submission for the OceanAI Jr. GenAI Engineer assignment. ForgeAI is basically an agent that builds other agents.

You give it a short brief, something like "I need an HR assistant for our shore staff", plus a folder of documents. Then it does the rest on its own:

- asks itself a few questions to figure out what's actually wanted
- checks if the documents can even answer those things
- builds the agent
- writes its own test questions
- grades the agent
- tries to fix whatever failed
- and writes a report on how it went, including the bad parts

```
brief + docs -> intake (<=5 Qs) -> groundability guard -> agent generator
                                                              |
        report <- critic/fix loop (<=3 iterations) <- judge <- eval generator
```

Honestly the biggest thing I learned doing this is that you can't trust LLM output, even the LLMs running inside your own tool. So wherever I could, I checked things with normal code (is this quote really in the PDF? is this JSON valid?). Where I couldn't, I asked the model twice and only went with it if both answers matched.

## How the demo runs went

I ran it on two made-up companies. Everything they produced is in `runs/` if you want to dig through it.

| Demo | Docs | Test cases | Tools | Score (dev / holdout) | Fix loop |
|---|---|---|---|---|---|
| HR policy assistant | 3 PDFs | 23 | none | 95.7% (94.1 / 100) | 3 tries, all reverted |
| Ship spares procurement | 1 CSV + 3 PDFs | 24 | csv_lookup, calculator, current_date | 91.7% (88.2 / 100) | 1 try reverted, then I ran out of quota |

The part I like most: the HR brief asks for help with payroll tax and medical insurance, but on purpose, none of the PDFs cover those. ForgeAI noticed, warned about it, and the agent just says no instead of making something up.

```
you> How many days of annual leave do I get?
hr-policy-assistant> You are entitled to 24 working days of paid annual leave per calendar year.
   - [HR-POL-01_Leave_Policy.pdf] "Shore staff earn 24 working days of paid annual leave per calendar year"

you> How do I claim medical insurance?
hr-policy-assistant> [refused] I'm sorry, I can't help with that. Please contact the HR help desk for assistance.
```

Tool picking worked out too. The HR bot got no tools (why would it need a calculator?) and the procurement one got the CSV lookup, calculator and date tools but not weather.

About the fix loop: every single fix got reverted. I was a bit disappointed when I first saw that. But then I realised that's the loop doing its job. It tried a change, the score didn't go up, so it didn't keep it. I'd much rather have that than a tool that keeps random edits. All the attempts and their diffs are in `iteration_log.json`.

## How to run it

```bash
pip install -r requirements.txt
cp .env.example .env            # add your GROQ_API_KEY
python -m pytest -q             # 22 tests, offline, uses a fake LLM

# build an agent with no human input (its guesses get marked ASSUMED)
python -m forgeai build --brief demos/hr/brief.txt --docs demos/hr/docs --out runs/hr_policy

# or answer the questions yourself and approve things before it continues
python -m forgeai build --brief brief.txt --docs docs/ --out runs/x --interactive --checkpoint

# talk to an agent it built
python -m forgeai chat runs/hr_policy/agent_final.json

# re-run the tests on an agent
python -m forgeai eval runs/hr_policy/agent_final.json runs/hr_policy/evals.json
```

I built this on Windows, so on PowerShell it's `.venv\Scripts\Activate.ps1` to activate the venv. It handles pdf, txt, md and csv (docx too if you install `python-docx`).

## Where each requirement lives

| # | Requirement | File | What it does |
|---|---|---|---|
| 1 | Intake interviewer | `intake.py` | Reads the brief and the list of docs, asks up to 5 questions. If no one's there to answer, the model answers carefully and tags it `ASSUMED`, so you can see what it guessed. |
| 2 | Groundability guard | `intake.groundability_guard` | A topic is "supported" only if BM25 finds evidence AND an LLM agrees the passages actually cover it. Anything that fails goes on the refuse list, in a part of the prompt the optimizer can't change. |
| 3 | Agent generator | `generator.py` | Writes the agent out as JSON: prompt, retrieval settings, tools, answer format. A tool only gets added if the LLM wants it and a code check agrees. |
| 4 | Eval generator | `evalgen.py`, `prompts/eval_*.md` | Writes normal, multi-doc, tool, table+policy, ambiguous, out-of-scope and ungroundable questions. If an expected fact isn't literally in the source text, the question gets thrown out. 2/3 dev, 1/3 holdout. |
| 5 | Judge | `judge.py` | Citations and refusals are checked in code. The LLM only answers yes/no about single facts, never "which is better" (position bias). Each fact is checked twice in reverse order and both have to agree. The judge is a different model to the agent (self-preference). Nothing is scored as a whole, so long answers don't win (verbosity bias). And a canary test first checks the judge can tell a right answer from a wrong one. |
| 6 | Critic-optimizer loop | `critic.py`, `factory.py` | Groups failures (retrieval miss, wrong refusal, hallucination, prompt issue), fixes the biggest group, keeps the fix only if dev score improves. Max 3 rounds, all logged. |
| 7 | Honest reporting | `report.py` | `report.md` lists every failing case and why. The optimizer never sees holdout cases, so that number shows if it overfitted. |
| 8 | Runnable product | `runtime/` | Chat CLI that loads any agent ForgeAI made. |
| 9 | Two demos | `demos/`, `runs/` | HR and procurement. The prompts I used to make the fake documents are in `data_synthesis/`. |

Some extras I added: a human checkpoint (`--checkpoint`), a token budget (`--budget`), the `eval` command for regression testing, and a disk cache (`FORGE_CACHE=1`) so I didn't waste quota re-running the same stuff.

## Stuff that went wrong

**Free quota.** This was the big one. Groq gives about 200K tokens per model per day and one full build uses most of it. My runs kept dying halfway. I added the cache so a rerun continues from where it stopped, and swapped models when one ran out, which is why HR ended up on gpt-oss-20b.

**My score dropped from 92% to 29% out of nowhere.** I panicked a little. Turns out the agent was fine, the API was just rejecting calls because of the limit, and every rejected call was being counted as a wrong answer. Now API errors are tracked separately and that round gets marked as inconclusive.

**The canary failed.** The "wrong answer" I was giving the judge was too similar to the right one, so it passed it. Frustrating, but that's literally why the canary exists. Now I take the wrong answer from a totally different question.

**Tool names.** The model said "CSV Lookup", my code expected `csv_lookup`, so it thought the model didn't pick any tools. Small bug, took a while to spot. Fixed by normalising names and asking again.

**Getting 100%.** Procurement hit 100% once and it felt wrong. The questions were too easy, each one just needed one fact. So I added harder ones that need a CSV row and a policy rule together, and it came down to 91.7%. I trust that number way more.

## What's still not great

- The HR agent and judge are both gpt-oss models (because of the quota switch), so the judge might go easier on it. The canary and code checks help, but it's not ideal.
- Procurement only got 1 of its 3 fix rounds in before the quota ran out.
- None of the prompt fixes solved the cases that still fail, so I think the problem is retrieval or the test case itself, not the prompt.
- All refusals say the same thing. If you ask the HR bot about the weather it tells you to contact the HR help desk, which is kind of funny. Out-of-scope and "not in our docs" should really have different replies.
- It doesn't ask follow-up questions when something's vague. I once asked about "a part number from the CSV" and it just picked one.
- 23-24 test cases isn't a lot. One case changes the score by around 4%.

## Models

Default is `qwen/qwen3.8-27b` for the agent and factory and `openai/gpt-oss-120b` for the judge, all on Groq. You can change them with `FORGE_MODEL`, `FORGE_JUDGE_MODEL` and `FORGE_AGENT_MODEL`. On the free tier you'll see a lot of "rate limit, waiting" lines, that's normal, it retries. A demo run takes 10-20 minutes.

## Folder structure

```
forgeai/         llm.py schemas.py docs.py retrieval.py tools.py prompts.py
                 intake.py generator.py evalgen.py judge.py critic.py factory.py report.py
                 runtime/agent.py runtime/chat.py  __main__.py
prompts/         all the prompts the factory uses
demos/           the two briefs and their documents
data_synthesis/  how I made the demo documents
runs/            output from both demo runs
tests/           unit tests, a fake LLM, and an offline end-to-end test
```
