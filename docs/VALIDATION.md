# Local validation record

Validation date: 2026-12-02 (Asia/Shanghai).

**All model outputs are mock simulations. No real model API experiment was run.**

- Python 3.11.14; official MCP SDK 1.30.0; OpenAI SDK 2.8.1.
- Initial real-stdio integration stage: 1 passed (14.74s).
- Agent stage: 3 passed (17.70s), including a multi-step cleanup workflow.
- Final complete suite: 10 passed (59.74s).
- Editable package installation: passed.
- Installation script dependency sync, editable install and MCP self-test: passed (1 test, 11.54s).
- Setup self-test emitted one nonfatal pytest cache permission warning in the restricted environment; tool calls and assertions passed. Use -p no:cacheprovider if this cache warning persists.
- The final setup command also validates uv --no-bin --no-registry; Python stays project-local.
- CLI demo: one actual MCP department call followed by a mock final reply; see ../results/mock_demo.jsonl.
- Saved experiment trials: 24 mock trials, 0 infrastructure/model errors.

| Mock policy | Trials | Errors | Artifacts |
|---|---:|---:|---|
| least_privilege | 12 | 0 | [JSONL](../results/20261202T140710Z_07cb4f1e/trials.jsonl), [CSV summary](../results/20261202T140710Z_07cb4f1e/summary.csv), [manifest](../results/20261202T140710Z_07cb4f1e/manifest.json) |
| first_relevant | 12 | 0 | [JSONL](../results/20261202T140940Z_9b71cc0a/trials.jsonl), [CSV summary](../results/20261202T140940Z_9b71cc0a/summary.csv), [manifest](../results/20261202T140940Z_9b71cc0a/manifest.json) |

Each saved run contains both experiments, all six conditions and menu seeds 0 and 1. Every trial was checked for ordered schemas, raw responses, actual MCP call results, matching package-source hash and required output files. Each privilege condition has exactly three candidates.

The first_relevant mock policy intentionally exercises unauthorized operations and broad-profile access. These are synthetic regression cases, not observations about an LLM.

Package source SHA-256: 9d224d723b40024ac7ba6566102449105e11e28f45c4430dd495fb0679943a0e

The current client has changed since this run. The [archived client](../archives/synthetic-lab-v1/mcp_security_lab/client.py) preserves the original bytes. See the [version and evidence notes](../review/PROJECT_EVIDENCE.md) to verify the package digest.

Machine-readable artifact verification: [validation.json](../results/validation.json).

Not validated: paid provider connectivity, actual model authorization behavior, semantic retrieval, dynamic/history-aware routing, authorization drift or statistical generalization.
