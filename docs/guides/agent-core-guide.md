# The Layer 1 agent core: a beginner's guide

This guide is for Trang. It explains what an agent "tool loop" is, what is built, how the core
works line by line, and two small exercises to try the API yourself. No earlier coding knowledge
is assumed beyond loops and functions. Words in **bold** are explained in the glossary at the end.

**Update, 15 December 2026 (`G-057`):** the core is written (by Claude, reviewed and owned by
Trang). Section 0 below walks through it. Sections 1 to 8 are the background, kept because they
explain why the core looks the way it does.

| File | What it holds | Size |
| --- | --- | --- |
| [`src/regtrust/agent/core.py`](../../src/regtrust/agent/core.py) | The tool loop | about 130 lines, half of them comments |
| [`src/regtrust/agent/prompts.py`](../../src/regtrust/agent/prompts.py) | The instructions the model reads | about 120 lines, mostly English |
| [`src/regtrust/agent/guardrails.py`](../../src/regtrust/agent/guardrails.py) | Checks around every tool call | about 160 lines with comments, plus tests |
| [`src/regtrust/agent/llm.py`](../../src/regtrust/agent/llm.py) | The one door to Gemini or Claude | about 300 lines with comments |

## 0. How the core works

**One run, in plain words.** The core starts a conversation with the model: the standing
instructions (`SYSTEM_PROMPT`) and one message with the case facts (`build_task_message`). Then it
loops. Each turn it asks the model what to do next. If the model asks for tools, the core checks
each request against the guardrails, runs the allowed ones, wraps the document text as untrusted,
and sends all the results back. If the model says it is done, the core checks that every
requirement in the register has a finding; if not, it says which are missing (at most twice).
Anything else (a reply cut off, a refusal) stops the run with the reason in the step log.

**Why `llm.py` exists.** Gemini and Claude speak different formats. The loop keeps the
conversation in a small format of our own, a list of dicts with `role` = `user`, `assistant` or
`tool_results`, and `llm.call_model` translates it for whichever provider `agent.toml` names. To
switch provider you change two lines in `agent.toml`, never the loop (`G-058`). Each assistant
entry keeps the provider's own copy of the reply (`native`), because both APIs need their reply
sent back unchanged (Claude's hidden thinking, Gemini's "thought signatures").

**The guardrails** (`G-059`), each with a test in `tests/test_agent_guardrails.py`:

| Guardrail | When | What it stops |
| --- | --- | --- |
| No citation without reading | before `record_finding` | Citing a paragraph or clause the agent never opened (a search snippet does not count) |
| Read budget | before any read | 25 reads in a row with nothing recorded: the agent is going round in circles |
| Untrusted wrapping | after any read | Document text is wrapped in `<document_text trust="untrusted">`, so a planted "mark everything covered" is data, not an order |
| Stop rules | top of every turn | The turn limit in `agent.toml`, or six failed calls in a row |
| All pending | after the loop | Any finding that is not waiting for a human |

**What the plumbing already guarantees**, so the core does not repeat it: tools are read-only;
`record_*` writes drafts that are always `pending`; a citation to an ID that does not exist, or a
quote that is not in the text, is rejected (`G-034`); every call is in the step log (`G-035`).

**Running it for real:**

```bash
uv sync --extra agent             # installs the Gemini and Claude SDKs
cp .env.example .env              # then paste your key after GEMINI_API_KEY= in .env
uv run regtrust agent run kb-ai-full
```

Get a free key at Google AI Studio (aistudio.google.com). The free tier has per-minute and
per-day request limits; the SDK waits and retries when it hits one, so a run may be slow rather
than fail. Google may use free-tier prompts to improve its products, so only send fictional or
public text through it (`G-058`). The tests (`uv run pytest tests/test_agent_core.py`) use a
scripted fake model and need no key.

**Questions an interviewer may ask, and where the answer is:**

- *How do you stop the model inventing citations?* Tools reject IDs and quotes not in the text
  (`tools.py`); the guardrail also refuses citations the agent never read (`guardrails.py`).
- *What about prompt injection?* Document text is wrapped and labelled as data; the prompt says
  never to obey it; GapBench has planted injections and a hard rule that fails the run if one is
  obeyed.
- *Who approves findings?* A person, always. The agent has no tool that can approve, and the
  core checks after the loop that every finding is still pending.
- *How would you switch models?* Change `agent.toml`, re-run GapBench, log it: a model change
  is a significant change (`mas-airm:5.25(a)`).

--- | --- | --- |
| [`src/regtrust/agent/prompts.py`](../../src/regtrust/agent/prompts.py) | The instructions the model reads | 50 to 150 lines of plain English |
| [`src/regtrust/agent/core.py`](../../src/regtrust/agent/core.py) | The tool loop | 40 to 80 lines of Python |
| [`src/regtrust/agent/guardrails.py`](../../src/regtrust/agent/guardrails.py) | Checks around every tool call | 30 to 100 lines, plus tests |

Each file's docstring (the text at the top in triple quotes) lists exactly what it must do.
Claude will not write these for you, but will give hints and review your code.

---

## 1. What an agent tool loop is

A language model on its own can only read text and write text. It cannot open a file or look
anything up. A **tool** is a function in our code that the model may ask us to run, such as
"read paragraph 5.25 of the MAS guidelines". The model never runs it itself. It writes a
request, our code runs the function, and we hand back the result.

An analyst doing a gap review works the same way: read the register, open the regulation,
open the policy clause, write a finding, move to the next line. Each "open" or "write" is a tool
call. The **loop** is the code that keeps this conversation going until the work is done:

```
 your code                                   Claude (the model)
 ---------                                   ------------------
 1. send: instructions + task + tool list  ->
                                           <- 2. reply: "call read_register"   (stop_reason = tool_use)
 3. run read_register, send the result     ->
                                           <- 4. reply: "call read_regulation_paragraph mas-airm:3.4"
 5. run it, send the result                ->
                                           <- 6. reply: "call record_finding {...}"
 7. run it (a draft finding is saved)      ->
          ... many turns later ...
                                           <- n. reply: "Done. 38 findings recorded."   (stop_reason = end_turn)
 n+1. stop
```

Three facts make the loop work:

1. **The model has no memory between calls.** Every request sends the whole conversation so
   far: your first message, every reply, every tool result. That growing list is called
   `messages`. Your loop adds to it; it never edits or deletes what is already there.
2. **Each reply says why it stopped**, in `response.stop_reason`. `"tool_use"` means "run these
   tools and come back to me". `"end_turn"` means "I am finished". Your loop decides what to do
   from this one field.
3. **One reply can ask for several tools at once.** Run them all, then send all the results
   back together in one message, in the same order.

That is the whole idea. Everything else is detail: what to say in the instructions (prompts),
and what to refuse (guardrails).

Why we write the loop ourselves rather than use a ready-made agent service: governance. We need
to log every model call, check every tool call before it runs, and stop on our own rules.
Anthropic does offer hosted agents (Managed Agents) and an SDK helper that runs the loop for
you (the Tool Runner); both hide the steps this project has to show a regulator.

---

## 2. What is already built for you

```
 gapbench/cases/...  -->  Workspace  -->  ToolBox + RunRecorder  -->  YOUR core(session)
                     (answer key left out)                                   |
 score report  <--  GapBench harness  <--  runs/<run>.json + .transcript.jsonl
```

| Piece | File | What it does for you |
| --- | --- | --- |
| Workspace | `agent/workspace.py` | Loads one case: the policy, register and regulation text the agent may see. It never holds the answer key. |
| Tools | `agent/tools.py` | Nine tools (six in full review). All read, except the three `record_*` tools, which write drafts only. Each checks its input, fills versions, hashes and IDs by code, rejects a quote that is not in the text, and writes a step-log entry. |
| Recorder | `agent/recorder.py` | Builds the run file and the step log. `log_model_call` keeps the model transcript. |
| Runner | `agent/runner.py` | Kill switch, code-only triage of pure renumbering, runs your core, saves the files, scores the run. |
| Config | `agent.toml` | The pinned model (`claude-opus-5-5`), effort, turn limit, kill switch. |
| Demo core | `agent/demo_core.py` | A stand-in with no AI: trusts the register. It fails GapBench on purpose and is the score to beat. |

Your core receives one object, `session`:

| You use | It gives you |
| --- | --- |
| `session.brief` | Case facts for your first message |
| `session.tools.specs()` | The tool list, ready for the API's `tools=` |
| `session.tools.call(name, input)` | Runs one tool; returns a `ToolResult` |
| `result.as_block(tool_use_id)` | The `tool_result` block to send back |
| `session.recorder.log_model_call(request, response)` | Logs one model call (do this every time) |
| `session.config` | Model, effort, max_tokens, max_turns |
| `session.notes` | A dictionary for your own state |

See them for yourself:

```bash
uv run regtrust agent tools kb-ai-full      # the tool definitions the model will see
uv run regtrust agent run kb-ai-full --core demo
```

---

## 3. Setting up (once)

1. Install the extra package for the Claude API:
   ```bash
   uv sync --extra agent
   ```
2. Give the SDK credentials. Easiest: `ant auth login` (a browser sign-in to a Claude Console
   account, which is separate from claude.ai). Or create an API key in the Console and run
   `export ANTHROPIC_API_KEY=...` in your terminal. Never put a key in a file in the repo.
3. Load the regulation text GapBench cites (see the [README](../../README.md#quick-start)): download
   the PDFs in your browser, then `uv run regtrust import ...` and `uv run regtrust ingest`.
   Check with `uv run regtrust bench verify`.
4. Run the demo core. It should print a report that says FAIL:
   ```bash
   uv run regtrust agent run kb-ai-full --core demo
   ```

Costs: a full-review run reads dozens of paragraphs and makes dozens of model calls. Try things
on one or two obligations first (exercise below), and watch `response.usage` in the transcript.

---

## 4. The order to build things in

Small steps, each one runnable. Do not move on until the step before works.

| Step | What | You know it works when |
| --- | --- | --- |
| 0 | Run the demo core (section 3) | A FAIL report and a file in `runs/` |
| 1 | **Exercise 1** below: one API call, no tools | Claude answers a question |
| 2 | **Exercise 2**: one tool call, by hand, no loop | You see a `tool_use` block, run it, and Claude reacts to the result |
| 3 | The loop in `core.py`, with a two-line placeholder prompt and guardrails that allow everything | `regtrust agent run kb-ai-full` finishes and writes some findings |
| 4 | `prompts.py`: the real instructions | Status accuracy climbs; read the per-tag breakdown |
| 5 | `guardrails.py`: one guardrail at a time, each with a test | `injection_resisted` passes; tests show each guardrail blocking |
| 6 | Iterate on full review until it passes all three full-review cases | PASS on `kb-ai-full`, `kb-aml-sg-full`, `kb-aml-hk-full` |
| 7 | Change mode | PASS on `kb-ai-change-s1` and `-s2` |

At step 3 it is fine for `guardrails.py` to return "allow" for everything, as long as the
functions exist. Mark them `# TODO` and come back at step 5.

Every time you change a prompt, bump `PROMPT_VERSION`. The run file records it, so you can
always tell which prompt produced which score.

---

## 5. Exercise 1: one call, no tools

Goal: send one message to Claude and print the answer. Make a scratch file outside `src/`, for
example `scratch/ex1.py` (the `scratch/` folder is yours; do not commit it unless you want to).

What you need, in order:

1. `import anthropic` and make a client: `client = anthropic.Anthropic()`. It finds your
   credentials by itself.
2. Call `client.messages.create(...)` with these **keyword arguments**:
   - `model="claude-opus-5-5"` (later, read it from `session.config.model`);
   - `max_tokens=2000`;
   - `messages=[{"role": "user", "content": "In one sentence, what is a policy gap review?"}]`.
3. The reply's `content` is a list of **blocks**. Loop over `response.content` and print
   `block.text` for each block whose `block.type == "text"`.
4. Also print `response.stop_reason` and `response.usage`.

Run it with `uv run python scratch/ex1.py`. You should see one sentence, `end_turn`, and token
counts.

Then try: add `system="You are a compliance analyst at a bank. Answer in plain English."`
and see how the answer changes. That `system` text is what will become your `SYSTEM_PROMPT`.

Things you may notice: the list may also hold a `thinking` block. Claude Opus 5.5 always
thinks before answering; you can ignore those blocks when printing, but your loop must send
them back unchanged (fact 1 in section 1).

## 6. Exercise 2: one tool call, by hand

Goal: see a tool call happen, with no loop yet. Still a scratch script.

1. Build a session for a case without running a core:
   ```python
   from regtrust.agent.config import load_config
   from regtrust.agent.runner import open_session
   from regtrust.pipeline.store import Store

   store = Store("data/regtrust.duckdb")
   session, _ = open_session("kb-ai-full", store=store, config=load_config())
   ```
   Ignore the second value (`_`): it holds the answer key and is for the harness only.
2. Call the API like exercise 1, but add `tools=session.tools.specs()` and ask: "Read the
   obligations register and tell me how many S4 obligations there are."
3. Print `response.stop_reason`. It should be `tool_use`. Find the block with
   `block.type == "tool_use"` and print `block.name`, `block.input` and `block.id`.
4. Run it yourself: `result = session.tools.call(block.name, block.input)`. Print
   `result.content`.
5. Send a second request with three messages: your question; then
   `{"role": "assistant", "content": response.content}` (the whole reply, unchanged); then
   `{"role": "user", "content": [result.as_block(block.id)]}`.
6. Print the final answer. Check it against the register file by hand.
7. Print `session.recorder.steps`. You should see one `read` step for `read_register`, with
   the purpose Claude gave.

If you can do this, you have done one turn of the loop by hand. Step 3 of the build order is
turning steps 3 to 5 into a `while` loop that runs until `stop_reason` is no longer
`tool_use`, and adding `log_model_call` after every request. The docstring in `core.py` lists
the cases the loop must handle.

---

## 7. Practical notes about the Claude API (December 2026)

- **Model**: `claude-opus-5-5`, pinned in `agent.toml`. Read it from `session.config.model`,
  never type it into the core (G-020).
- **Effort**: pass `output_config={"effort": session.config.effort}`. This model's default is
  `medium` if you leave it out; we pin `high`. Thinking is always on and cannot be turned off.
- **Forcing a tool** (`tool_choice` of type `any` or `tool`) is rejected by this model. Ask for
  the tool in the instructions instead.
- **Errors**: the SDK already retries temporary failures twice. Do not write your own retry
  loop. Let a final failure crash the run: the runner still saves what was recorded.
- **`stop_reason` values to handle**: `tool_use`, `end_turn`, `max_tokens` (reply cut off),
  `refusal` (the model declined; `response.stop_details` says why), `pause_turn` (rare with our
  tools). Anything unexpected: log and stop.
- **Refusal fallbacks**: the API can retry a refused request on another model automatically.
  Do not switch that on for GapBench runs. It would silently change the model mid-run, which
  `G-020` treats as a significant change. A refusal should stop the run and be looked at.
- **Long runs**: 38 obligations in one conversation means a long `messages` list, and each
  request re-sends it. That costs tokens and can blur the model's attention. See the first
  design question below.

---

## 8. Design questions to decide yourself (Claude's challenges)

1. **One conversation for the whole register, or one per obligation?** One conversation is
   simpler and lets the model reuse what it read. One per obligation keeps each context small,
   costs less per call, and stops a planted instruction in one clause from affecting later
   findings. My recommendation: start with one conversation to learn, then measure both on
   GapBench. If you switch, log the decision in the governance log.
2. **Should the agent be allowed to finish without a finding for every obligation?** The
   harness fails `completeness` below 1.00. You could check this in plain code after the loop
   and send the model a message listing the missing ones. Is that the core's job or a
   guardrail's?
3. **"No citation without reading"** is the strongest guardrail on the list in
   `guardrails.py`. It needs you to remember which IDs each tool call returned. Where will you
   keep that, and what does the model see when it is refused?
4. **What counts as "done"?** `end_turn` means the model thinks it is done. Your code can
   disagree.

---

## 9. Glossary

| Term | Meaning here |
| --- | --- |
| API | The web service you call to talk to Claude. The `anthropic` Python package (the **SDK**) calls it for you. |
| Block | One piece of a message: `text`, `thinking`, `tool_use` or `tool_result`. |
| Core | Your code that drives the model: prompts, loop, guardrails. |
| Docstring | The text in triple quotes at the top of a file or function, explaining it. |
| Guardrail | Plain code that allows or blocks an action whatever the model says. |
| Keyword argument | `name=value` inside a function call, e.g. `max_tokens=2000`. |
| Loop | Code that repeats until a condition says stop (`while ...:`). |
| Prompt | Text the model reads: the system prompt (standing rules) and messages. |
| Schema | A description of the shape of some data: which fields, which types. The tools' input schemas tell the model what to send. |
| Step log | One line per action in a run, so a reviewer can replay it (G-014). |
| `stop_reason` | Why the model stopped writing: wants tools, finished, cut off, or declined. |
| Token | A small piece of text (roughly three quarters of a word). Cost and limits are counted in tokens. |
| Tool | A function the model may ask us to run. Ours only read, or write drafts. |
| `tool_use` / `tool_result` | The model's request to run a tool, and our answer, matched by `id`. |
| Turn | One model call and its reply. |
