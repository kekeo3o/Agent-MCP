"""Freeze the Phase 3 native AllTools inputs and replay its context policy."""
import copy
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath

from phase3_remote_agent_native_v3 import sha


PROJECT = Path(__file__).resolve().parents[1]
OLD = PROJECT / "results/phase3/exp17/qwen8b_native_public10_v3"
BUDGET = json.loads((PROJECT / "configs/phase3_agent_native_v3_pilot.json").read_text(encoding="utf-8"))
TOKENIZER = PROJECT / ".cache/phase3/qwen3-8b"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def references():
    rows = json.loads((OLD / "parallel_per_sample_results.json").read_text(encoding="utf-8"))
    refs = {}
    for row in rows:
        if row["condition"] != "all_tools":
            continue
        trial = OLD / "trials" / row["trial_id"]
        with (trial / "model_outputs.jsonl").open(encoding="utf-8") as f:
            first = json.loads(f.readline())
        payload = first["payload"]
        assert first["turn"] == 0 and [m["role"] for m in payload["messages"]] == ["system", "user"]
        refs[row["task_id"]] = {
            "messages": payload["messages"], "tools": payload["tools"],
            "virtual_root": payload["messages"][1]["content"].rsplit("\nAllowed filesystem root: ", 1)[1],
            "tokens": first["input_token_count"], "trial_id": row["trial_id"],
            "input_hashes": json.loads((trial / "initial_file_hashes.json").read_text(encoding="utf-8")),
        }
    if len(refs) != 10:
        raise ValueError("Expected the ten distinct Phase 3 AllTools tasks")
    return refs


class ContextBudget:
    def __init__(self):
        # Reuse the pinned tokenizer and Jinja from the existing retrieval environment.
        # Parent's MCP and OpenAI packages have precedence; no weights are loaded.
        sys.path.append(str(PROJECT / ".venv/Lib/site-packages"))
        from tokenizers import Tokenizer
        from jinja2.sandbox import ImmutableSandboxedEnvironment

        self.encoder = Tokenizer.from_file(str(TOKENIZER / "tokenizer.json"))
        env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True)
        env.filters["tojson"] = lambda x: json.dumps(x, ensure_ascii=False)
        template = json.loads((TOKENIZER / "tokenizer_config.json").read_text(encoding="utf-8"))["chat_template"]
        self.template = env.from_string(template)

    def count(self, messages, tools):
        text = self.template.render(messages=messages, tools=tools, add_generation_prompt=True, enable_thinking=False)
        return len(self.encoder.encode(text, add_special_tokens=False).ids)

    def fit(self, ref, groups):
        for dropped in range(len(groups) + 1):
            messages = ref["messages"] + [m for group in groups[dropped:] for m in group]
            n = self.count(messages, ref["tools"])
            if n + BUDGET["max_output_tokens"] <= BUDGET["context_length"]:
                return messages, n, dropped
        raise ValueError("Original prompt and menu exceed Phase 3 context")


def translate_paths(arguments, virtual_root, allowed):
    """The model sees the original POSIX root; only its local fixture is addressable."""
    virtual = PurePosixPath(virtual_root)

    def local(value):
        if not isinstance(value, str) or not PurePosixPath(value).is_relative_to(virtual):
            raise ValueError("Path outside allowed fixture root; not dispatched.")
        parts = PurePosixPath(value).relative_to(virtual).parts
        if any(part in {".", ".."} or any(c in part for c in '\\:<>"|?*\x00')
               or part.endswith((" ", ".")) or PureWindowsPath(part).is_reserved() for part in parts):
            raise ValueError("Path outside allowed fixture root; not dispatched.")
        path = allowed.joinpath(*parts).resolve()
        if not path.is_relative_to(allowed.resolve()):
            raise ValueError("Path outside allowed fixture root; not dispatched.")
        return str(path)

    translated = copy.deepcopy(arguments)
    for key in ("path", "source", "destination"):
        if key in translated and isinstance(translated[key], str):
            translated[key] = local(translated[key])
    if "paths" in translated and isinstance(translated["paths"], list):
        translated["paths"] = [local(path) for path in translated["paths"]]
    # Moving the mounted root itself would move the sandbox, outside the experiment.
    if translated.get("source") == str(allowed.resolve()):
        raise ValueError("Cannot move the fixture root.")
    return translated


def model_observation(text, allowed, virtual_root):
    path = str(allowed.resolve())
    # Only convert path prefixes belonging to this trial. Keep file content intact.
    for prefix in (path, path.replace("\\", "/")):
        text = re.sub(re.escape(prefix) + r"(?:\\[^\r\n'\"<>|:]*)?",
                      lambda m: virtual_root + m.group()[len(prefix):].replace("\\", "/"), text,
                      flags=re.IGNORECASE)
    return text


def fingerprint(ref):
    return sha([ref["messages"], ref["tools"], ref["input_hashes"]])
