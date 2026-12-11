# Design notes and future extensions

These are design goals for a production host. See the [README](../README.md) for the implemented CLI.

## 3. The memory model

| Layer | Store | Read policy |
|---|---|---|
| Governing instructions | Application policy and current authorized instructions | Always preserve required instructions, outside editable memory |
| Active work | Goal, unresolved requirements, current decisions, constraints, blockers and next action | Compact, scoped selection every turn |
| Recent continuity | Short unresolved references, choices just presented, pending clarifications and live tool context | Keep until resolved. Preserve protocol-required blocks intact |
| Durable knowledge | Confirmed project facts, dated preferences, decision evidence and artifact references | Fetch by exact key, dependency or relevant query |
| Optional evidence | Approved transcripts, file versions, reports and tool results | Retrieve the smallest necessary excerpt with a source pointer |

Separate owners, workspaces, projects and tasks before retrieval. A constraint from one application should never become a universal preference. Use stable keys such as goal.current, decisions.database, constraints.output, tasks.migration, evidence.tests and next.action. Avoid a single ever-growing prose summary.

### Record design for a production host

| Field | Reason |
|---|---|
| owner_id, project_id, task_id | Access isolation and applicability |
| key, value, units | Compact, independently editable facts |
| kind, status | Distinguish confirmed requirement, proposal, observation, blocker and completed work |
| source_id, author_type, observed_at | Explain why a fact is believed without replaying the source |
| revision, supersedes, expires_at | Avoid stale writes and outdated facts |
| sensitivity, retention, dependencies | Limit collection, redact records and invalidate affected work |

The CLI stores keys, values and revisions in a separate database per project. The host implements authorization, retrieval, source access, expiry, dependencies and retention. Do not put an entire project in the skill definition.


## 4. Turn-by-turn workflow

### Before calling the model

1. Assign a stable event ID. Authenticate and isolate the current project. Resolve a retry before repeating any external side effect.
2. Load the current revision and project essentials. Interpret short references such as “the second one” using the most recent unresolved choice list. If two plausible referents remain, ask one focused question.
3. Search exact keys and artifact IDs first. For a historical question, locate the cited original. For a current-file question, check its current revision. For an exact quote, fetch the text or say it is unavailable.
4. Keep a small amount of recent dialogue only if needed. Preserve live tool calls, results and provider-required blocks across the tool loop. A compact checkpoint starts a new request sequence only at a valid boundary.
5. Assemble the request, measure its estimated size, and drop redundant optional material. Never trim a binding constraint just to hit a token target.

### During the model call

Send stable instructions and necessary tool schemas first. Then include explicitly labeled untrusted memory data, any narrow evidence, unresolved context and the latest user request. Keep the user's original wording where precision matters. Ask for the answer and an optional small structured change set in one response when the provider supports it. The host should parse changes separately from the visible answer.

### After the completed turn

1. Compare new user instructions and verified outcomes only against affected entries. Accept an empty patch. Skip the model-based memory writer for greetings, acknowledgments and unchanged state.
2. Validate field types, scope, source, permissions, revision, maximum size and allowed keys. Use the original input and real tool result to check consequential changes. A model-generated patch is a proposal.
3. Commit all changes atomically. Update the processed-event cursor with the commit in production. If persistence fails, retain a retryable event where authorized and clearly flag the unsaved state.
4. On revision conflict, fetch affected keys and reconcile. Merge disjoint changes. Resolve same-field changes using source, scope and chronology. Never blindly retry stale content against a newer revision.
5. Invalidate any dependent plan, cached result or generated artifact that relied on a corrected assumption. Mark it pending until independently verified.
6. Record input, output, memory overhead, retrieval size and save status. Do not log raw prompts by default.


## 7. Example project over several turns

| New information | Memory operation | Result |
|---|---|---|
| Build a weekly report of serviceable addresses using Python and PostgreSQL | Add goal, language, database and cadence | Four active facts |
| Export eligible addresses as CSV and flag uncertain ones for review | Add export and review rules | Existing facts stay intact |
| Actually, use SQLite | Replace database, invalidate incompatible work | One current database target |
| Could we use Parquet? | Discuss an alternative | CSV remains the confirmed format |
| Use Parquet for the archive only | Add archive.format | Delivery remains CSV |
| I ran the pipeline and five addresses failed validation | Store a user-reported observation tied to this run | No claim that the model verified it |
| Fix those five | Retrieve just the five failing rows and relevant validation rules | No need to replay the whole project |
| What did we originally choose for storage? | Fetch authorized decision history if retained | Answer from evidence, or explain the earlier value is unavailable |
| Forget the sample addresses | Delete affected records and invalidate derived caches | Keep only non-identifying project requirements |

The difference between replacing current state and preserving authorized history matters. The bundled helper keeps current values and revisions. It cannot recover superseded text. An optional decision log can retain selected non-sensitive changes when the owner explicitly wants that behavior.


## 9. Measure savings without fooling yourself

Replay the same representative conversations through two workflows using the same provider, model, tools and expected outcomes. For an offline input comparison, reuse a fixed transcript so answers do not change the next turn. Separately run live tests for task accuracy. Use the provider's token counter for estimates and actual usage metadata for results.

**Input reduction** = 1 − (all optimized input tokens ÷ all baseline input tokens). Include auxiliary model requests. Count cache reads and writes consistently with the provider's reporting model, avoiding double counting. Measure total cost independently using applicable rates for uncached input, cache creation, cache reads, outputs and other services.

**Illustration only.** A 20-turn workflow has a stable 500-token prompt and a new 100-token user message each turn. Each completed exchange adds 300 tokens to future history. Replaying all history uses 20 × 600 + 300 × 190 = 69,000 input tokens. Using 400 tokens of working memory on turns 2–20 and four 500-token evidence lookups uses 12,000 + 7,600 + 2,000 = 21,600 input tokens. That is 68.7% less input under these assumptions. If a patch averages 40 extra output tokens per turn, add 800 output tokens to the cost comparison. This is not a measured saving or a claim about subscription limits.

Track answer correctness, forgotten constraints, obsolete fact use, unnecessary retrieval, missed corrections, p95 latency, failed saves, additional output tokens and cost per completed task. Small conversations may cost more with memory enabled. Keep a bypass for self-contained questions.
