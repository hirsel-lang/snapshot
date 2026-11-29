#!/usr/bin/env python3
"""Generate the checked-in snapshot corpus from GNU diff, Python difflib and CPython vectors.

This is a development-time generator, not a test dependency. Upstream sources are read
from a caller-supplied clone under /tmp and are never copied wholesale into this repo.
"""

import ast
import difflib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/ref-cpython-difflib-4052/Lib/test/test_difflib.py")


def split_lines(data: bytes) -> list[bytes]:
    parts = data.split(b"\n")
    out = [part + b"\n" for part in parts[:-1]]
    if parts[-1]:
        out.append(parts[-1])
    return out


def python_edits(old: bytes, new: bytes) -> int:
    matcher = difflib.SequenceMatcher(None, split_lines(old), split_lines(new), autojunk=False)
    total = 0
    for op, a0, a1, b0, b1 in matcher.get_opcodes():
        if op == "delete":
            total += a1 - a0
        elif op == "insert":
            total += b1 - b0
        elif op == "replace":
            total += (a1 - a0) + (b1 - b0)
    return total


def gnu_diff(old: bytes, new: bytes, context: int) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        old_path = Path(td) / "old"
        new_path = Path(td) / "new"
        old_path.write_bytes(old)
        new_path.write_bytes(new)
        result = subprocess.run(
            ["diff", "-a", f"-U{context}", "--label", "old", "--label", "new", str(old_path), str(new_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.decode("utf-8", "replace"))
    return result.stdout


def gnu_edits(old: bytes, new: bytes) -> int:
    output = gnu_diff(old, new, 0)
    lines = output.splitlines()
    return sum(1 for line in lines[2:] if line.startswith((b"-", b"+")))


def byte_literal(data: bytes) -> str:
    out = []
    for byte in data:
        if byte in (0x22, 0x5C) or byte < 0x20 or byte >= 0x7F:
            out.append(f"\\x{byte:02x}")
        else:
            out.append(chr(byte))
    return 'b"' + "".join(out) + '"'


def string_literal(text: str) -> str:
    return json.dumps(text, ensure_ascii=True)


def join_vector_lines(parts: list[bytes]) -> bytes:
    """Adapt difflib line elements to one byte sequence without changing their final-newline state."""
    out = bytearray()
    for index, part in enumerate(parts):
        out.extend(part)
        if index + 1 < len(parts) and not part.endswith(b"\n"):
            out.extend(b"\n")
    return bytes(out)


def harvested_rows():
    source = UPSTREAM.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(UPSTREAM))
    rows = []
    methods = 0
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "TestBytes":
            for fn in node.body:
                if not isinstance(fn, ast.FunctionDef) or not fn.name.startswith("test_"):
                    continue
                methods += 1
                values = {}
                for statement in fn.body:
                    if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
                        target = statement.targets[0]
                        if isinstance(target, ast.Name) and target.id in {"a", "b"}:
                            try:
                                values[target.id] = ast.literal_eval(statement.value)
                            except (ValueError, SyntaxError):
                                pass
                if set(values) == {"a", "b"} and all(isinstance(x, list) and all(isinstance(y, bytes) for y in x) for x in values.values()):
                    rows.append((fn.name, join_vector_lines(values["a"]), join_vector_lines(values["b"])))
    if len(rows) != 2:
        raise RuntimeError(f"expected two CPython byte rows, got {len(rows)}")
    return rows, methods


def lines(name: str, count: int) -> bytes:
    return b"".join(f"{name}{i}\n".encode() for i in range(count))


def synthetic_rows():
    rows = []
    def add(name, old, new, exact=False):
        rows.append({"name": name, "old": old, "new": new, "exact": exact, "origin": "generated"})
    add("empty_identical", b"", b"", True)
    add("identical_lines", b"alpha\nbeta\n", b"alpha\nbeta\n", True)
    add("insert_into_empty", b"", b"new\n", True)
    add("delete_to_empty", b"old\n", b"", True)
    add("single_line_change", b"alpha\n", b"beta\n", True)
    add("missing_newline_old", b"alpha", b"alpha\n", True)
    add("missing_newline_new", b"alpha\n", b"alpha", True)
    add("change_without_newline", b"alpha", b"beta", True)
    add("crlf_is_exact", b"alpha\r\nbeta\r\n", b"alpha\nbeta\n", True)
    add("two_separated_hunks", b"1\n2\n3\n4\n5\n6\n7\n8\n9\n", b"1\n2\nthree\n4\n5\n6\n7\neight\n9\n", True)
    add("binary_bytes", b"\x00\xff\n", b"\x00\xfe\n", False)
    add("repeated_lines", b"a\na\nb\n", b"a\nb\na\n", False)
    large_old = lines("line", 240)
    large_new = large_old.replace(b"line30\n", b"line thirty\n").replace(b"line210\n", b"line two-ten\n")
    add("large_two_hunks", large_old, large_new, False)
    return rows


def main():
    rows = synthetic_rows()
    harvested, methods = harvested_rows()
    for name, old, new in harvested:
        rows.append({"name": "cpython_" + name, "old": old, "new": new, "exact": True, "origin": "cpython"})

    for row in rows:
        row["edits"] = gnu_edits(row["old"], row["new"])
        row["python_edits"] = python_edits(row["old"], row["new"])
        if row["exact"]:
            row["expected"] = gnu_diff(row["old"], row["new"], 3)

    output = [
        "// Generated by tools/generate_corpus.py; do not edit.",
        "pub type Case {",
        "    name: String,",
        "    old: Bytes,",
        "    new: Bytes,",
        "    edits: u64,",
        "    python_edits: u64,",
        "    exact: bool,",
        "    expected: Bytes,",
        "}",
        "",
        "pub fn cases() -> List[Case] {",
        "    let mut out: List[Case] = list.new()",
    ]
    for row in rows:
        output.append("    list.push(mut out, Case(name: " + string_literal(row["name"]) +
            ", old: " + byte_literal(row["old"]) +
            ", new: " + byte_literal(row["new"]) +
            ", edits: " + str(row["edits"]) +
            ", python_edits: " + str(row["python_edits"]) +
            ", exact: " + ("true" if row["exact"] else "false") +
            ", expected: " + byte_literal(row.get("expected", b"")) + "))")
    output += ["    take out", "}", ""]
    (ROOT / "laws" / "corpus.hirsel").write_text("\n".join(output), encoding="utf-8")

    metadata = [
        {
            "name": row["name"],
            "origin": row["origin"],
            "edits": row["edits"],
            "python_edits": row["python_edits"],
            "old_bytes": len(row["old"]),
            "new_bytes": len(row["new"]),
            "exact_oracle": row["exact"],
        }
        for row in rows
    ]
    (ROOT / "fixtures" / "corpus.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    upstream_rev = subprocess.run(
        ["git", "-C", str(UPSTREAM.parents[2]), "log", "-1", "--format=%H"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
        text=True,
    ).stdout.strip()
    exact_count = sum(1 for row in rows if row["exact"])
    readme = f"""# Snapshot diff corpus

Generated by `tools/generate_corpus.py`; do not edit `laws/corpus.hirsel` or this tally by hand.

## Tally

- Rows run: {len(rows)} ({len(rows) - len(harvested)} generated, {len(harvested)} harvested from CPython).
- Exact GNU unified-output rows: {exact_count}.
- Rows skipped: 3 upstream CPython test groups.
  - `TestAutojunk` (4 methods): autojunk is a Python heuristic outside the minimal-edit contract.
  - `TestInputTypes` type-error rows: API type validation, not byte-line diff behavior.
  - HTML/context/ndiff-only rows: not unified byte diffs.
- Upstream byte rows scanned mechanically: {methods}; harvested: {len(harvested)}.

The harvested inputs come from CPython `Lib/test/test_difflib.py` at revision
`{upstream_rev}` (the `TestBytes` byte-vector assignments). Multi-element vectors are
adapted mechanically by inserting `\\n` between elements that lack one; the final element's
newline state is unchanged. The clone used for generation lives outside the repository under
`/tmp/ref-cpython-difflib-4052`.

Every row records GNU `diff -U0` edit count and Python `difflib.SequenceMatcher` edit count
in `fixtures/corpus.json`. Exact rows record GNU `diff -U3 --label old --label new` bytes.
Generated rows cover empty, identical, no-trailing-newline in both directions, CRLF,
single-line, binary, repeated-line and large multi-hunk cases.
"""
    (ROOT / "fixtures" / "README.md").write_text(readme, encoding="utf-8")


if __name__ == "__main__":
    main()
