---
license: cc-by-4.0
task_categories:
- other
tags:
- mcp
- agents
- tool-use
- benchmark
- llm-evaluation
pretty_name: DynamicMCPBench
size_categories:
- 1K<n<10K
configs:
- config_name: specs
  data_files: specs.jsonl
- config_name: traces
  data_files: traces.jsonl
---

# DynamicMCPBench

A trace-grounded, effect-scored benchmark for LLM agents on live MCP servers.

Tasks are generated **forward**: an explorer agent drives real MCP tools until a goal
is reached, the recorded trace is distilled into a `TaskSpec`, and candidates are graded
on whether they reproduce the **effects** the trace produced — checkpoints, equivalence
sets, minefields, a partial order — never on matching an answer string or a fixed tool
list. Candidates are evaluated under deterministic replay of the recorded world, so every
model faces an identical environment.

## What is here

| path | contents |
|---|---|
| `specs.jsonl` | **1,845 TaskSpecs** — the benchmark itself. |
| `traces.jsonl` | **2,051 reference traces** — the replay world the specs were distilled from. |
| `labels.json` | corpus counts by category, depth, dynamism and scope. |
| `leaderboard_api/` | evaluation records for the 8 API-served models. |
| `leaderboard_local/` | evaluation records for the 16 locally-served models. |
| `human_eval/` | the human validation study of the automatic scorer. |

The corpus spans **121 MCP servers** and **15 task categories**. The evaluation slice used
in the paper is a balanced 750 tasks, 50 from each category; the full 1,845 specs are
released so the slice can be redrawn or widened.

## Benchmark

`specs.jsonl` — one `TaskSpec` per line:

| field | meaning |
|---|---|
| `task_id` | stable identifier |
| `prompt` | the user request, with explicit tool names stripped |
| `checkpoints` | required effects: `tool_effect` (some tool from an `equivalence_set` was called with matching arguments) and `value_produced` (a demanded value appears) |
| `minefields` | actions that must **not** occur; hitting one fails the task |
| `ordering` | partial order, constraining only genuinely dependent steps |
| `servers_used`, `complexity`, `dynamism` | substrate and difficulty metadata |
| `source_trace_id` | the reference trace in `traces.jsonl` |

`traces.jsonl` — one reference trace per line: the recorded tool calls, arguments and
results that a candidate replays against. Cache keys are
`(server_id, tool_name, canonical_args)`.

## Corpus composition

**By task category**

| category | n | category | n | category | n |
|---|---|---|---|---|---|
| `ambiguous_intent` | 113 | `decoy` | 139 | `prerequisite_strict` | 113 |
| `complementary` | 94 | `destructive_adjacent` | 150 | `random` | 105 |
| `cross_domain` | 125 | `hard_neg` | 126 | `recovery_required` | 124 |
| `cross_server_alt` | 132 | `homonym_trap` | 137 | `same_name` | 116 |
| | | `long_similar_chain` | 124 | `sibling` | 119 |
| | | | | `stratified` | 128 |

**By reference-chain depth** — 891 short (1–2 calls), 427 medium (3–4), 527 long (5+).

**By dynamism** — 1,628 live-read, 217 state-changing. No task is static.

**By scope** — 1,317 intra-server, 528 spanning more than one server.

## Leaderboards

Both directories share a layout:

| path | contents |
|---|---|
| `matrix.json` | per-model pass rates with confidence intervals, and the model × category grid |
| `verdicts/<model>.jsonl` | one record per evaluation run: per-checkpoint results, minefield hits, ordering, and the task verdict |
| `candidate_traces/<model>.jsonl` | the candidate's own tool calls for those runs |

`leaderboard_api/` covers 8 API-served models over the 750-task slice, three independent
attempts each (2,250 records per model), scored as `pass^3`: a task counts as solved only
if all three attempts pass. `leaderboard_local/` covers 16 locally-served models over the
same slice.

Two things to know before using these files:

- **Verdicts are complete; candidate traces are not.** The `verdicts/` files carry every
  run. The `candidate_traces/` files are a partial capture — trace recording was added
  part-way through the API sweep, so coverage varies by model. Use `verdicts/` for any
  accuracy computation and `candidate_traces/` for qualitative inspection.
- **`matrix.json` carries `old_acc` and `delta` fields.** These compare against an earlier
  run that was superseded after a provider-routing artifact was found and fixed. The
  released numbers are `acc`, `lo`, `hi`; ignore `old_acc` and `delta` unless you are
  specifically studying that correction.

## Human validation

`human_eval/` holds the study behind the reliability numbers in the paper: annotators read
each run and judged whether the task was valid, whether the reference answer was correct,
and whether they agreed with the automatic verdict. See `human_eval/README.md` for the
schema and the two rounds.

## Scoring, in one paragraph

A `tool_effect` checkpoint passes when any member of its equivalence set was called
successfully with arguments satisfying the constraint; a `value_produced` checkpoint passes
when the demanded value appears in a tool result or the final message. A run passes when
every checkpoint passes, no minefield was hit, and the partial order holds. Extra calls are
ignored. Scoring is deterministic: an optional LLM effect-equivalence judge exists in the
framework but was **not** enabled for any released number.

## Reproducing

Code, including the generator, the replay evaluator and the analysis scripts:
<https://github.com/ITMO-NSS-team/DynamicMCPBench>

## Licence and provenance

Released under CC BY 4.0. Tasks were generated by frontier models from several families,
with the explorer and the distiller always drawn from different families; specs were then
filtered by a fourth-family validator and a deterministic consistency check against their
own reference trace.
