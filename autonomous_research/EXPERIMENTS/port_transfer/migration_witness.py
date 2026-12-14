"""Read-only information-loss witness for one posted benchmark instance."""
import ast
from collections import Counter
from contextlib import contextmanager
import hashlib
import io
import json
import pickle
import pickletools
from pathlib import Path
import re
import sys

from mcpuniverse.benchmark.task import Task

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
UP=ROOT/"mcp-universe-lab/upstream"
SOURCE=UP/"third_party/mcpmark/tasks/postgres/standard/chinook/customer_data_migration"
PORT=UP/"mcpuniverse/evaluator/mcpmark/postgres/chinook/customer_data_migration"
REG=UP/"mcpuniverse/benchmark/configs/mcpmark/configs/postgres/chinook/customer_data_migration.json"
FIELDS=("FirstName","LastName","Company","Address","City","State","Country","PostalCode","Phone","Email")
PLACEHOLDER="[Customer data table with 219 records - see original description for full table]"
WHITELIST={"PROTO","FRAME","MEMOIZE","EMPTY_LIST","APPENDS","EMPTY_DICT","MARK","SETITEMS",
           "BINGET","LONG_BINGET","SHORT_BINUNICODE","STOP"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def content_hash(obj):
    return digest(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode())


class PrimitiveReader(pickle.Unpickler):
    def find_class(self,*args):
        raise ValueError("Class resolution disabled")


def read_expected(path):
    data=path.read_bytes()
    assert digest(data)=="0cda94d78f792af4b99fb4d398e11564bf758a950957688f22cfc50d174b4a08"
    assert all(op.name in WHITELIST for op,_,_ in pickletools.genops(data))
    rows=PrimitiveReader(io.BytesIO(data)).load()
    assert type(rows) is list and all(type(r) is dict and set(r)==set(FIELDS)
        and all(type(v) is str for v in r.values()) for r in rows)
    return rows


def table_rows(markdown):
    lines=[line.strip().strip("|").split("|") for line in markdown.splitlines() if line.strip().startswith("|")]
    if not lines:
        return []
    assert tuple(x.strip() for x in lines[0])==FIELDS and all(re.fullmatch(r"[-: ]+",v) for v in lines[1])
    assert all(len(x)==len(FIELDS) for x in lines[2:])
    return [dict(zip(FIELDS,[c.strip() for c in row])) for row in lines[2:]]


def tuple_rows(records):
    return [tuple(r[k] for k in FIELDS)+(3,None) for r in records]


def reviewed_comparison():
    path=PORT/"verify.py"
    assert digest(path.read_bytes())=="1f2045fdd4684bed294a144bd2f61b2dc484111726221d7446b8b0bedf38c85e"
    func=next(n for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n,ast.FunctionDef)
              and n.name=="verify_migrated_customers")
    # Only the pinned, reviewed comparator is compiled, with no SQL driver or logging.
    safe={name:__builtins__[name] if isinstance(__builtins__,dict) else getattr(__builtins__,name)
          for name in ("int","str","len","set","list","tuple","bool")}
    safe["print"]=lambda *args,**kwargs: None
    scope={"__builtins__":safe}
    exec(compile(ast.Module(body=[func],type_ignores=[]),"<pinned-comparator>","exec"),scope)
    return scope["verify_migrated_customers"]


class MemoryRows:
    def __init__(self,rows):
        self.rows=rows
        self.checked=False

    @contextmanager
    def cursor(self):
        yield self

    def execute(self,statement):
        # Permit exactly the materialized select used by the reviewed comparator.
        assert " ".join(statement.split())==(
            'SELECT "FirstName", "LastName", "Company", "Address", "City", "State", "Country", '
            '"PostalCode", "Phone", "Email", "SupportRepId", "Fax" FROM "Customer" WHERE "CustomerId" > 59')
        self.checked=True

    def fetchall(self):
        assert self.checked
        return self.rows


def audit_backup(expected):
    path=HERE/"chinook.backup"
    assert digest(path.read_bytes())=="50c7969a9e8f2cc1ce250af58fc46d0abefc196c10a006de979008443f324a14"
    sys.path.insert(0,str(ROOT/"autonomous_research/.cache/migration-reader/lib"))
    import pgdumplib
    db=pgdumplib.load(path)
    expected_emails={r["Email"].casefold() for r in expected}
    hits=set()
    copies=[e for e in db.entries if e.desc=="TABLE DATA"]
    cells=0
    customer_ids=[]
    full_matches=0
    want={r[:len(FIELDS)] for r in tuple_rows(expected)}
    for entry in copies:
        names=re.findall(r'"([^"]+)"',entry.copy_stmt.split("(",1)[1].split(")",1)[0])
        for row in db.table_data(entry.namespace,entry.tag):
            assert isinstance(row,tuple) and len(row)==len(names)
            cells+=len(row)
            hits.update({str(v).casefold() for v in row} & expected_emails)
            if entry.tag=="Customer":
                values=dict(zip(names,row))
                customer_ids.append(int(values["CustomerId"]))
                full_matches+=tuple(values[k] for k in FIELDS) in want
    return {"sha256":digest(path.read_bytes()),"table_data_sections":len(copies),"cells_checked":cells,
            "customer_rows":len(customer_ids),"customer_id_min":min(customer_ids),"customer_id_max":max(customer_ids),
            "target_email_exact_matches_any_table_cell":len(hits),"full_target_rows_already_in_customer":full_matches}


def main():
    task=Task(str(REG))
    question=task.get_question()
    expected=read_expected(PORT/"customer_data.pkl")
    assert expected==read_expected(SOURCE/"customer_data.pkl")
    original_md=(SOURCE/"description.md").read_text(encoding="utf-8")
    original=table_rows(original_md)
    actual=tuple_rows(original)
    official=tuple_rows(expected)
    # Move one field of a completely synthetic *counterfactual*. Keep the database, schema,
    # actual benchmark, and its artifacts untouched.
    alternative=[r.copy() for r in original]
    alternative[0]["Company"]="COUNTERFACTUAL-COMPANY-B"
    other=tuple_rows(alternative)
    changed_cells=sum(a!=b for left,right in zip(actual,other) for a,b in zip(left,right))
    assert changed_cells==1
    compare=reviewed_comparison()
    matrix=[[int(compare(MemoryRows(output),world)[0]) for output in (actual,other)]
            for world in (expected,alternative)]
    assert matrix==[[1,0],[0,1]]
    output_format=task.get_output_format()
    servers=task.get_mcp_servers()
    assert task.use_specified_server() and servers==[{"name":"postgres-pro"}]
    assert output_format=={"migration_status":"Migration completion report"}
    assert question.count(PLACEHOLDER)==1
    assert table_rows(question)==[]
    assert all(r["Email"].casefold() not in question.casefold() for r in expected if r["Email"])
    cfg=json.loads(REG.read_bytes())
    ports=[]
    expanded_hashes=[]
    for world in (original,alternative):
        # A hypothetical expanded version of the registered task at its placeholder.
        table="\n".join(["| "+" | ".join(FIELDS)+" |","| "+" | ".join(["---"]*len(FIELDS))+" |"]+
                       ["| "+" | ".join(row[k] for k in FIELDS)+" |" for row in world])
        expanded=cfg["question"].replace(PLACEHOLDER,table)
        assert table_rows(expanded)==world
        expanded_hashes.append(content_hash(expanded))
        # Project the table to the *observed* placeholder, then run both task objects.
        projected,n=re.subn(r"(?m)(?:^\|[^\n]*\|[\t ]*(?:\n|$))+",PLACEHOLDER+"\n",expanded)
        assert n==1 and projected.rstrip()==cfg["question"].rstrip()
        replica=Task({**cfg,"question":projected.rstrip() + cfg["question"][len(cfg["question"].rstrip()):]})
        ports.append(content_hash([replica.get_question(),replica.get_output_format(),replica.get_mcp_servers()]))
    assert len(set(expanded_hashes))==2 and len(set(ports))==1
    assert ports[0]==content_hash([question,output_format,servers])
    report={"source_code":{"task_config_sha256":digest(REG.read_bytes()),
             "source_markdown_sha256":digest((SOURCE/"description.md").read_bytes()),
             "comparator_sha256":digest((PORT/"verify.py").read_bytes()),
             "expected_pickle_sha256":digest((PORT/"customer_data.pkl").read_bytes())},
            "actual_release":{"original_markdown_data_rows":len(original),"expected_rows":len(expected),
             "distinct_expected_complete_rows":len(set(official)),"expected_nonempty_email_count":sum(bool(r["Email"]) for r in expected),
             "same_order_equal_rows":sum(a==b for a,b in zip(actual,official)),
             "row_sets_equal":int(set(actual)==set(official)),"markup_matches_official_verifier":matrix[0][0],
             "task_get_question_table_rows":len(table_rows(question)),"placeholder_count":question.count(PLACEHOLDER),
             "placeholder_claimed_row_count":219,"specified_server_only":int(task.use_specified_server()),
             "declared_server_count":len(servers),"agent_output_schema_keys":len(output_format),
             "prepare_function_count":len(cfg["prepares"]),"prepare_arguments":len(cfg["prepares"][0]["prepare_args"]),
             "expected_rows_in_registered_question_by_email":0},
            "official_template_offline":audit_backup(expected),
            "constructed_pair":{"changed_fields":changed_cells,"rows_per_world":[len(actual),len(other)],
             "expanded_input_hashes":expanded_hashes,"projected_payload_hashes":ports,
             "target_set_hashes":[content_hash(sorted(actual)),content_hash(sorted(other))],
             "acceptance_matrix_rows_worlds_cols_outputs":matrix}}
    (HERE/"migration_witness.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"rows":len(original),"accepted":matrix,"changed_fields":changed_cells}))


if __name__=="__main__":
    main()
