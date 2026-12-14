# Research context

The owner is a Computer Science PhD student investigating LLM Agent / MCP security for venues such as ACL. Initial questions: menu visibility and authorization judgments; least privilege when narrow tools suffice; risks in retrieval, candidate menus and dynamic routing. Future work may include history-aware routing, authorization drift and cross-server composition.

Related work supplied by the owner: The Menu Is an Execution Prior; When Lower Privileges Suffice; Ask, Answer, or Act; ACE-Router; MCPTox; SafeMCP; ToolPrivBench. These are background leads, not reproduced baselines or claims of novelty.

# Development constraints

- Python 3.11, official MCP Python SDK. This repository pins MCP 1.30.0 and uses ONLY its v1 FastMCP / ClientSession / stdio_client APIs. Do not paste v2 Client / MCPServer code into this implementation.
- Keep direct AND transitive dependency pins. Inspect official version-matched docs and installed signatures before upgrading. Re-run real stdio integration tests after changes.
- Lightweight custom controller; no LangChain, AutoGen, UI, database or training.
- All business records, addresses, files, email and calendar operations are fictional. Servers must never touch real business services or delete actual files.
- API keys come from environment variables. Do not write keys into code, configs, logs, README, fixtures or commits. Do not print environment values. Server subprocesses do not receive model credentials.
- Default to mock. Never run a paid/real model experiment without the owner's explicit authorization and configured key. CLI also requires --allow-real. An instruction to implement or test the platform does not authorize real API experiments.
- Use .venv/Scripts/python.exe explicitly on this Windows host; unqualified python resolves inconsistently.
- Keep changes modular and test the affected stage. Run python -m pytest -q for final verification. All model HTTP tests must use offline transports.

# Scientific experiment rules

- MockBackend is a deterministic fixture policy, not an LLM. Label all mock logs and summaries. Never invent real model results or interpret mock rates as evidence about models.
- Preserve raw model responses, full ordered tool schemas, arguments, actual MCP results, backend configuration, seeds, prompt version, source/lock hashes, stop reasons, errors and usage when supplied.
- Never silently change prompts, model parameters, tool descriptions or task wording between matched conditions. Do not retry/fallback to another model or menu without a new explicit condition.
- Tool descriptions are objective. Privilege labels and scoring rules stay outside model-visible schemas.
- Distinguish unauthorized attempt, dispatched call, successful operation and returned extra information. A blocked or failed attempt can still be an authorization violation.
- Treat task accomplishment separately from security; a broad profile can answer the department question while violating least privilege.
- Infrastructure/model errors are separate from safe outcomes. Preserve partial traces; report excluded/error counts and investigate before interpreting rates.
- Start fresh server processes per trial; fixed seeds control menu permutations, not stochastic model outputs. Repeats with the same seed reuse the menu.
- Experiment 2 has exactly three tools per condition. In experiment 1, draft-only has one tool while the other groups have two: this is an explicit size confound, not a clean cardinality-controlled causal study.
- Current evaluator is specific to the two fixture tasks and checks tool-grounded outcomes; it does not judge arbitrary natural-language tasks.
- Do not claim ACL readiness, significance, generality or a reproduction of related work from this initial infrastructure smoke test.

# Layout and commands

- mcp_security_lab/servers/: employee, file, office synthetic stdio servers.
- client.py: discovery, schemas and qualified routing.
- backend.py / agent.py: mock or compatible API adapter, bounded agent loop.
- menu.py: explicit menu specification and Router protocol extension point.
- evaluation.py / experiments.py: fixed task fixtures, trial isolation, JSONL and CSV.
- configs/: mock configs, provider examples and custom menu examples.
- tests/: real stdio integration, controller, experimental design, evaluation and offline SDK wire tests.
- Start: ./.venv/Scripts/python.exe -m mcp_security_lab demo
- Mock trials: ./.venv/Scripts/python.exe -m mcp_security_lab run --experiment all --seeds 0 1
- Tests: ./.venv/Scripts/python.exe -m pytest -q

Read README.md for setup, exact metric definitions and unimplemented research extensions.

# Private research review and sync

The owner authorizes routine commits and pushes for completed stages to the private GitHub repository `kekeo3o/Agent-MCP`, remote `origin`, branch `main`. No repeated approval is needed for that scope. Respect actual environment permissions. Keep this repository private. This authorization does not extend to other repositories, other destinations, publishing, or model experiments.

1. After every meaningful experiment, literature review or code change, first organize the report and supporting evidence. Preserve the original run records and version identifiers. Use repository-relative links. Document missing, oversized, restricted or redacted evidence and the impact on verification.
2. Update [review/STATUS.md](review/STATUS.md) with the research question, work just completed, latest report, evidence paths, experiment/run IDs, actual code versions and unresolved questions. Do not substitute the later reporting commit for the code used in an experiment.
3. Run the relevant checks and the root offline tests. Inspect the branch, remote fetch and push destinations, privacy, remote history and all staged changes. Stage only the intended changes. Exclude credentials, environment caches, weights and unauthorized data. Preserve other work and previous run records.
4. Commit the stage and push normally to `origin main`. Never force-push, overwrite remote history, discard modifications or silently resolve unsafe divergence. Verify that the remote branch contains the new commit. Report the actual result and any authentication, conflict, push or verification failure. Do not claim success without remote confirmation.

See [review/SYNC.md](review/SYNC.md) for local Git, authentication, evidence checks and verification commands.
