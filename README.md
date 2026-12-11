# Token Optimizer

A Python CLI and Claude skill for carrying project decisions across conversations. By default each request contains instructions, selected project memory and the latest question. The wrapper never appends a chat transcript. A correction replaces the affected key in SQLite.

## Use it without installing the CLI

Pick one option. Both use identical instructions. No Python, API key or database needed.

- **Claude custom skill** — [Download token-optimizer.zip](standalone/token-optimizer.zip?raw=true). Upload the intact ZIP through Customize → Skills, enable it, then say “Use Token Optimizer for this project.”
- **Any chat model** — [Open the plain-text prompt](standalone/Token_Optimizer_Prompt.txt). Copy its contents into a chat or project instructions. Add your task below the prompt.

For a short handoff, type **Checkpoint**. In a fresh chat, enable the skill or paste the instructions again, type **Resume**, and paste the block. Bring along any files needed for the next step. A new chat with just the checkpoint avoids copying the old transcript. Neither format can control the chat host's automatic context or guarantee persistent memory.

Quick check: start with “Weekly CSV on Friday using PostgreSQL.” Then say “Change the database to SQLite. Checkpoint.” The checkpoint should keep Friday and CSV, use SQLite, and avoid claiming the migration ran.

Maintainers can edit the text prompt and run `python standalone/build.py` to regenerate the matching SKILL.md and upload ZIP.

## Try the CLI offline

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

### Answer delivery and cost

By default a successful ask makes **two billable requests**. The first returns unrestricted text, including code. The second receives the same selected memory and question, without the answer, and proposes edits through a forced Anthropic tool or a strict OpenAI JSON schema. Choose a model supporting these options. Use **--answer-only** to make just the first request. It still reads memory. The second call increases input usage and latency and can outweigh savings on short chats.

The CLI prints a JSON result. Read `answer` even if `warnings` is nonempty. A partial answer includes its stop reason and skips memory extraction. The default answer cap is 8,192 tokens. Use `--max-tokens` within your model's supported range. Extraction has its own 2,048-token cap. No automatic retries incur extra charges.

Without **--apply**, inspect `proposed` before saving. With **--apply**, only structurally validated changes reach the store. Invalid edits produce a warning. A failed write or revision conflict returns the proposed patch for manual reconciliation. Retrieve the current revision and review differences before retrying. A successful answer can exit with status zero even when a memory update failed. Check `applied`, `warnings` and `proposed` in scripts. Usage totals cover both responses when available. Provider errors include a short diagnostic excerpt.

### Optional one-answer follow-ups

```sh
token-optimizer -p reports ask --model YOUR_CLAUDE_MODEL --answer-only --save-last "Draft an introduction"
token-optimizer -p reports preview --with-last "Make that shorter"
token-optimizer -p reports ask --model YOUR_CLAUDE_MODEL --answer-only --with-last "Make that shorter"
token-optimizer -p reports clear-last
```

Only **--save-last** stores a completed answer in the project's local plaintext database. **--with-last** includes that saved answer in the answer request only, outside the memory budget. It can increase token use and can send the text to a different provider if you switch models. Combine both flags to replace the saved answer after a follow-up. Other turns leave it untouched. Removing a memory key also clears the follow-up slot. Preview reveals the saved text when explicitly requested.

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

The default memory budget is 4,096 serialized Unicode characters. It excludes the latest message, policy and provider framing. The storage ceiling for mandatory state is 4,096 characters. If mandatory or explicitly included entries exceed the request budget, the CLI stops before calling the provider. Shorten active entries, move detail into facts, or increase --budget. Optional facts can be omitted. Ask explicit questions or include a key when a reference would be ambiguous. There is no automatic recall of previously generated answer text.

Stats aggregates provider-reported input and output tokens by model, including cache reads and writes in the input total. Do not add the cache columns again. Calls counts provider requests. Accepted counts model patches that actually changed memory starting in v0.2. Existing statistics are retained. Usage can be recorded even if a returned patch fails validation. No cost savings are assumed.

## CLI-integrated Claude skill

Copy [skills/incremental-memory](skills/incremental-memory) into a trusted project's .claude/skills/ directory for Claude Code. Install this CLI where the agent can access it. For a surface that accepts skill archives, zip the incremental-memory directory with SKILL.md inside it. A hosted skill cannot access a laptop database without a configured integration. The skill provides instructions only. Use the CLI's ask command for control over the actual API payload.

## Privacy and limitations

- Single local user. Project names partition files, not people or permissions. The default folder is ~/.token-optimizer. Override with TOKEN_OPTIMIZER_HOME or --home. Keep it private and outside source control.
- New and existing SQLite files use mode 0600 on POSIX when opened. Use a trusted directory. Local records are plaintext. No raw chat log is stored. Shell history, provider retention, backups and saved values may still contain sensitive data. Keep credentials out of prompts and records.
- Preview, show, remember, forget, patch, stats, clear-last and demo are offline. Only ask contacts an API. Forget removes a local key, not copies elsewhere.
- Text only. No streaming, embeddings, historical version recovery, automatic source verification or live tool execution. If provider JSON is malformed, edits fail closed. Resolve concurrent edits manually.

## Development

```sh
python -m unittest discover -s tests -v
```

Tests use temporary databases and mocked network responses. [Design notes](docs/design.md) cover extended orchestration, provenance and an evaluation plan.

## License

[MIT](LICENSE)
