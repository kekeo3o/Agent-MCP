"""Reference-plan disclosure by menu order; restrict to exactly aligned annotation keys."""
from collections import Counter
import json
import math
from round1 import DATA, save


def main():
    rows = json.loads((DATA/"toolhop.json").read_text(encoding="utf-8"))
    out = Counter()
    for row in rows:
        if list(row["tools"]) != list(row["sub_task"]):
            out["excluded_key_mismatch"] += 1
            continue
        names = [spec["name"] for spec in row["tools"].values()]
        n = len(names)
        freq = Counter(names)
        out["tasks"] += 1
        out["steps"] += n
        out["unique_names_tasks"] += len(freq) == n
        out["correct_steps_if_menu_order_replayed"] += n
        out["correct_full_plans_if_menu_order_replayed"] += 1
        # Closed-form expectations over a uniform permutation of this menu.
        out["random_expected_exact_steps"] += sum(f*f for f in freq.values())/n
        out["random_expected_exact_plans"] += math.prod(math.factorial(v) for v in freq.values())/math.factorial(n)
    save("order_control.json",out)
    print(json.dumps(out,indent=2))


if __name__=="__main__":
    main()
