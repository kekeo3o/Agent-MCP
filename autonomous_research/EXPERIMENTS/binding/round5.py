"""Match published MathQA programs to derived NESTFUL graphs, without running source code."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
import re
from zipfile import ZipFile
from round1 import records, ROOT, DATA, parse_ref, save
from round2 import OPS


def norm(q):
    return re.sub(r"[^\w]+","",q.casefold())


def decode(program):
    nodes=[]
    for call in program.strip().rstrip("|").split("|"):
        m=re.fullmatch(r"\s*(\w+)\(([^()]*)\)\s*",call)
        if not m or m[1] not in OPS:
            return []
        nodes.append((m[1],m[2].split(",")))
    return nodes


def align(src, calls, question):
    """Check root, both operand roles, bijective producers and repeated-leaf consistency."""
    if not src or len(src)!=len(calls):
        return None
    names={c["label"]:i for i,c in enumerate(calls)}
    mapping={}
    leaves={}
    numbers = re.findall(r"\d+(?:\.\d+)?", question)
    def walk(si,di):
        if si in mapping:
            return mapping[si]==di
        if di in mapping.values() or si<0 or si>=len(src):
            return False
        mapping[si]=di
        name,operands=src[si]
        if name!=calls[di]["name"] or len(operands)!=2:
            return False
        for child,slot in zip(operands,("arg_0","arg_1")):
            literal=calls[di]["arguments"][slot]
            target=parse_ref(literal)
            child=child.strip()
            if child.startswith("#") and target:
                if not walk(int(child[1:]),names[target[0]]):
                    return False
            elif child.startswith("#") or target:
                return False
            elif child in leaves and leaves[child]!=literal:
                return False
            else:
                if re.fullmatch(r"n\d+",child):
                    pos=int(child[1:])
                    if pos>=len(numbers):
                        return False
                    value=numbers[pos]
                elif re.fullmatch(r"const_\d+(?:_\d+)?",child):
                    value=child.removeprefix("const_").replace("_",".")
                else:
                    return False
                if Fraction(str(literal))!=Fraction(value):
                    return False
                leaves[child]=literal
        return True
    if not walk(len(src)-1,len(calls)-1) or len(mapping)!=len(calls):
        return None
    return tuple(mapping[s] for s in range(len(src)))


def main():
    ref=defaultdict(list)
    with ZipFile(DATA/"MathQA.zip") as z:
        for split in ("train","dev","test"):
            for i,row in enumerate(json.loads(z.read(split+".json"))):
                ref[norm(row["Problem"])].append((split,i,row))
    pool=json.loads((ROOT/"round4_pairs.json").read_text(encoding="utf-8"))
    task_ids={r["task"] for r in pool}
    counts=Counter()
    lines=[]
    for r,calls,_ in records():
        if r["sample_id"] not in task_ids:
            continue
        options=ref[norm(r["input"])]
        counts["eligible"]+=1
        counts["question_matches"]+=bool(options)
        mappings=defaultdict(list)
        for split,i,original in options:
            nodes=decode(original["linear_formula"])
            mapping=align(nodes,calls,original["Problem"])
            if mapping is not None:
                mappings[mapping].append([split,i])
        if len(mappings)!=1:
            counts["no_unique_graph_match"]+=1
            continue
        order,locations=next(iter(mappings.items()))
        seq=list(range(len(calls)))
        a,b=[parse_ref(calls[-1]["arguments"][k])[0] for k in ("arg_0","arg_1")]
        index={c["label"]:i for i,c in enumerate(calls)}
        agrees=order.index(index[a])<order.index(index[b])
        counts["graph_matches"]+=1
        counts["different_legal_order"]+=list(order)!=seq
        counts["earlier_operand_first_published"]+=index[a]<index[b]
        counts["earlier_operand_first_original_mathqa"]+=agrees
        lines.append({"task":r["sample_id"],"source_records":locations,"source_order_in_derived_indices":order,
                      "derived_order":seq,"consumer_operands_in_derived_indices":[index[a],index[b]],
                      "earlier_operand_first_in_source":agrees})
    save("round5.json",counts)
    save("round5_matches.json",lines)
    print(json.dumps(counts,indent=2))
    with ZipFile(DATA/"MathQA.zip") as z:
        test=json.loads(z.read("test.json"))
        idx,row=next((idx,row) for idx,row in enumerate(test) if "das decided to walk down the escalator" in row["Problem"])
        save("source_disagreement.json",{"split":"test","row_index":idx,"nestful_id":"5188d443-b4ce-4f3b-9e35-442c1af059be",
                                        "source":{k:row[k] for k in ("Problem","Rationale","correct","options","linear_formula")}})


if __name__=="__main__":
    main()
