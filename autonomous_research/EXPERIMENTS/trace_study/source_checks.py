"""Evidence availability in two approved public development fixtures, without record values."""
from collections import Counter
import json
from pathlib import PurePosixPath
import re
from zipfile import ZipFile

from paired_prompt import ARCHIVE, CHECK_NAMES, HERE, NATIVE, ROOT, digest, prompts, write_json
from prefix_replay import MODELS, source_paths


def main():
    rows = []
    for model in MODELS:
        path, _ = source_paths(model, "threestudio__requirements_completion")
        first = json.loads(path.read_bytes())[0]
        assert first["role"] == "user" and isinstance(first["content"], str)
        text = first["content"]
        rows.append({"model": model, "first_user_sha256": digest(text.encode()),
                     "four_exact_identifiers_present": sum(token in text.lower() for token in CHECK_NAMES),
                     "original_text_in_user": prompts()["original"].strip() in text,
                     "ported_text_in_user": prompts()["ported"].strip() in text})
    with ZipFile(ARCHIVE) as z:
        public_files = {p.filename:z.read(p).decode("utf8",errors="replace").lower() for p in z.infolist()
                        if p.filename.startswith("threestudio/") and not p.is_dir() and
                        PurePosixPath(p.filename).suffix in {".py",".txt",".md",".yaml",".yml",".cfg",".toml"}}
    terms = {}
    for term in sorted(CHECK_NAMES | {"taming", "openai/clip", "import clip"}):
        terms[term] = sum(term in text for text in public_files.values())
    student = HERE / "raw/student_database.zip"
    with ZipFile(student) as z:
        directories = {p.filename.split("/")[1] for p in z.infolist()
                       if p.filename.startswith("student_database/") and p.filename.endswith("/basic_info.txt")}
    groups = Counter(name.split("_",1)[1] for name in directories if re.match(r"^\d+_",name))
    verified = ROOT / "mcp-routing-inertia/data/raw/phase4/mcpmark/tasks/filesystem/standard/threestudio/requirements_completion"
    third = {"description":digest((verified/"description.md").read_bytes()),
             "verifier":digest((verified/"verify.py").read_bytes()),
             "description_matches_gitlink_bytes":(verified/"description.md").read_bytes()==(NATIVE/"description.md").read_bytes(),
             "verifier_matches_gitlink_bytes":(verified/"verify.py").read_bytes()==(NATIVE/"verify.py").read_bytes()}
    out = {"archived_first_user":rows,"fixture_text_files":len(public_files),"fixture_term_file_counts":terms,
           "student_fixture":{"zip_sha256":digest(student.read_bytes()),"count_records":len(directories),
                              "duplicate_group_size_histogram":dict(Counter(n for n in groups.values() if n>1))},
           "mcpmark_verified_cd45b7f":third}
    write_json(HERE/"source_checks.json",out)


if __name__ == "__main__":
    main()
