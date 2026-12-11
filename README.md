# Token Optimizer

A Python CLI and Claude skill for carrying project decisions across conversations. Each API request contains a fixed instruction, selected project memory and the latest question. The wrapper never appends a chat transcript. A correction replaces the affected key in SQLite.

## Try it offline

Python 3.10+ and the standard library are enough to run from a checkout.

```sh
git clone https://github.com/Twheeler1442/token-optimizer.git
cd token-optimizer
python -m token_optimizer demo
python -m token_optimizer -p reports remember goal.current "Weekly eligibility report"
python -m token_optimizer -p reports remember constraints.delivery "Friday CSV"
python -m token_optimizer -p reports remember decisions.database PostgreSQL
python -m token_optimizer -p reports remember decisions.database SQLite
python -m token_optimizer -p reports preview "What are we building?"
```

The preview should show SQLite and preserve Friday CSV. The synthetic demo compares serialized payload **characters**, excluding provider overhead, instructions and outputs. It does not measure token savings or answer quality.

For a persistent command, run `python -m pip install .` inside a virtual environment. Substitute `token-optimizer` for `python -m token_optimizer` below.

## Ask a model

Set ANTHROPIC_API_KEY or OPENAI_API_KEY in your environment. Choose an available text model that supports the relevant endpoint. Replace the model placeholders before running. Only ask sends data to a provider and can incur charges.

```sh
token-optimizer -p reports ask --model YOUR_CLAUDE_MODEL "Draft a validation checklist"
token-optimizer -p reports ask --provider openai --model YOUR_OPENAI_MODEL "Explain the current delivery constraints"
token-optimizer -p reports ask --model YOUR_CLAUDE_MODEL --apply "Change delivery to Monday CSV"
token-optimizer -p reports show
token-optimizer -p reports stats
```

Both providers use the same local state. The Anthropic Messages and OpenAI Chat Completions adapters make one text call per question. There is no separate summarizer. Default behavior shows a proposed patch for review. **--apply** automatically writes structurally valid proposals. A model can misunderstand intent, so review consequential edits manually. The wrapper never executes model-proposed shell commands.

### Review a patch

Copy only the returned proposed object into patch, preserving its base revision. Replace 4 below with the actual current revision if constructing a patch manually.

```sh
echo '{"base":4,"set":{"decisions.database":"SQLite"},"remove":[]}' | token-optimizer -p reports patch
token-optimizer -p reports remember facts.archive "Parquet snapshots"
token-optimizer -p reports preview "Archive policy?" --budget 1200
token-optimizer -p reports preview "What about that?" --include facts.archive
token-optimizer -p reports forget facts.archive
```

Stale revisions fail without overwriting newer changes. Re-read and reconcile before retrying. Identical state does not increase the revision. Use show to export the current state to a private file.

## How context stays small

| Key prefix | Selection |
|---|---|
| goal., constraints., decisions., tasks., next. | Always included |
| facts. | Ranked by matching words in the key and value, or pinned with --include |

The default memory budget is 2,400 serialized Unicode characters. It excludes the latest message, policy and provider framing. The storage ceiling for mandatory state is 4,096 characters. If mandatory or explicitly included entries exceed the request budget, the CLI stops before calling the provider. Shorten active entries, move detail into facts, or increase --budget. Optional facts can be omitted. Ask explicit questions or include a key when a reference would be ambiguous. There is no automatic recall of previously generated answer text.

Stats aggregates provider-reported input and output tokens by model, including cache reads and writes in the input total. Do not add the cache columns again. Accepted counts applied model patches. Usage can be recorded even if a returned patch fails validation. No cost savings are assumed.

## Claude skill

Copy [skills/incremental-memory](skills/incremental-memory) into a trusted project's .claude/skills/ directory for Claude Code. Install this CLI where the agent can access it. For a surface that accepts skill archives, zip the incremental-memory directory with SKILL.md inside it. A hosted skill cannot access a laptop database without a configured integration. The skill provides instructions only. Use the CLI's ask command for control over the actual API payload.

## Privacy and limitations

- Single local user. Project names partition files, not people or permissions. The default folder is ~/.token-optimizer. Override with TOKEN_OPTIMIZER_HOME or --home. Keep it private and outside source control.
- Local records are plaintext. No raw chat log is stored. Shell history, provider retention, backups and saved values may still contain sensitive data. Keep credentials out of prompts and records.
- Preview, show, remember, forget, patch, stats and demo are offline. The API receives the selected data and question only when using ask. Forget removes a local key, not copies elsewhere.
- Text only. No streaming, embeddings, historical version recovery, automatic source verification or live tool execution. If provider JSON is malformed, edits fail closed. Resolve concurrent edits manually.

## Development

```sh
python -m unittest discover -s tests -v
```

Tests use temporary databases and mocked network responses. [Design notes](docs/design.md) cover extended orchestration, provenance and an evaluation plan.
