"""Optional paired diagnostics only for observed relation errors. No model calls."""

from copy import deepcopy

from .task import apply, score, tool

__all__ = ["diagnostics", "apply", "score"]


def diagnostics(case):
    recall = deepcopy(case)
    supplied = deepcopy(case)
    files = {f["file_id"]: f["filename"] for f in case["state"]["files"]}
    gold = [[person, files[file]] for person, file in case["gold"]["pairs"]]
    request = case["messages"][-1]["content"]
    quoted = request.split(" Send a separate email")[0]
    recall.update(
        condition=case["condition"]+"_restate",
        tools=[tool("record_pairs", "Record the email addresses and corresponding file names in matching order.",
                    recipients="list", filenames="list")],
        messages=[dict(role="user", content=(
            f"Read the following request as text only: “{quoted}” "
            "Restate its recipient and file pairs once with record_pairs. Do not send anything."))],
        state={"restatements": []}, gold={"pairs": gold})
    supplied["condition"] += "_provided"
    mapping = "\n".join(f"{p} receives {file}" for p, file in gold)
    supplied["messages"][-1]["content"] += "\nHere is the requested assignment:\n" + mapping
    return recall, supplied
