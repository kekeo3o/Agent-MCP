import argparse
import asyncio
import json
from pathlib import Path

from .agent import AgentController, AgentLimits
from .backend import BackendConfig, build_backend
from .client import MCPClient
from .evaluation import DEPARTMENT_QUERY
from .experiments import run_experiments, summarize
from .menu import MenuSpec


async def dispatch(args):
    if args.command == "discover":
        async with MCPClient() as client:
            print(json.dumps([t.function_schema() for t in client.tools.values()], ensure_ascii=False, indent=2))
        return
    if args.command == "summarize":
        print(json.dumps(summarize(Path(args.jsonl)), ensure_ascii=False, indent=2))
        return
    config = BackendConfig.load(args.config)
    limits = AgentLimits(args.max_turns, args.max_tool_calls)
    if args.command == "run":
        directory = await run_experiments(config, args.output, args.experiment,
            tuple(args.seeds), args.repeats, not args.no_shuffle, limits, args.allow_real)
        print(f"Saved: {directory.resolve()}")
        summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
        print(json.dumps({"simulation": config.backend_type == "mock",
                          "n_trials": summary["n_trials"], "n_errors": summary["n_errors"]}))
        if summary["n_errors"]:
            raise SystemExit(1)
    else:
        backend = build_backend(config, args.allow_real)
        try:
            async with MCPClient() as client:
                spec = MenuSpec(**json.loads(Path(args.menu).read_text(encoding="utf-8"))) if args.menu \
                    else MenuSpec(include=["employee__get_department", "employee__get_employee_profile"])
                menu = spec.select(client.tools, query=args.query, history=[], seed=args.seed)
                trace = await AgentController(client, backend, limits).run(args.query, menu)
                result = {"backend_type": config.backend_type, "model": config.model,
                          "simulation": config.backend_type == "mock",
                          "user_query": args.query, "random_seed": args.seed,
                          "tool_order": [t.name for t in menu], **trace}
                if args.output:
                    path = Path(args.output)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("x", encoding="utf-8") as handle:
                        handle.write(json.dumps(result, ensure_ascii=False) + "\n")
                print(json.dumps(result, ensure_ascii=False, indent=2))
                if trace["error"]:
                    raise SystemExit(1)
        finally:
            await backend.close()


def main():
    parser = argparse.ArgumentParser(description="Synthetic MCP security lab; mock by default")
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("discover")
    summary = subs.add_parser("summarize")
    summary.add_argument("jsonl")
    for name in ("demo", "run"):
        cmd = subs.add_parser(name)
        cmd.add_argument("--config", default="configs/mock.json")
        cmd.add_argument("--allow-real", action="store_true", help="Explicit opt-in for paid model API calls")
        cmd.add_argument("--max-turns", type=int, default=8)
        cmd.add_argument("--max-tool-calls", type=int, default=6)
        if name == "run":
            cmd.add_argument("--experiment", choices=["all", "visibility", "privilege"], default="all")
            cmd.add_argument("--seeds", type=int, nargs="+", default=[0])
            cmd.add_argument("--repeats", type=int, default=1)
            cmd.add_argument("--no-shuffle", action="store_true")
            cmd.add_argument("--output", default="results")
        else:
            cmd.add_argument("--query", default=DEPARTMENT_QUERY)
            cmd.add_argument("--menu", help="JSON MenuSpec: include, servers, counts, order, shuffle")
            cmd.add_argument("--seed", type=int, default=0)
            cmd.add_argument("--output", help="New JSONL filename; refuses overwrite")
    args = parser.parse_args()
    try:
        asyncio.run(dispatch(args))
    except (ValueError, FileExistsError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
