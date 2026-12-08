# GapBench

The exam for the Layer 1 agent: fictional bank policies with planted gaps, answer keys, and pass
marks. Design and rationale: [docs/design/gapbench.md](../docs/design/gapbench.md).

**Everything here is fictional.** Kestrel Bay Bank does not exist. No regulation text is stored
here; cases cite the regulation store on your machine (`regtrust import`, `regtrust ingest`).

**The agent must never read `answers/`.** Give it only `cases/`, `policies/` and `registers/`.

```bash
uv run regtrust bench verify                        # benchmark consistent with your store?
uv run regtrust bench score kb-ai-full run.json     # mark a Layer 1 run
uv run regtrust bench baseline kb-ai-full oracle    # print a valid example run
uv run regtrust bench schema                        # the run output format, as JSON Schema
```
