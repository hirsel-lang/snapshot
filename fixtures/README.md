# Snapshot diff corpus

The offline vectors are in `laws/corpus.hirsel`. The independent binary patch in `laws/snapshot_laws.hirsel` uses GNU diffutils 3.10 with `diff -a -U3 --label old --label new`, comparing `00 ff 0a` with `00 fe 0a`.

## Tally

- Rows run: 16 (13 generated, 2 harvested from CPython, 1 binary).
- Exact GNU unified-output rows: 13.
- Rows skipped: 3 upstream CPython test groups.
  - `TestAutojunk` (4 methods): autojunk is a Python heuristic outside the minimal-edit contract.
  - `TestInputTypes` type-error rows: API type validation, not byte-line diff behavior.
  - HTML/context/ndiff-only rows: not unified byte diffs.
- Upstream byte rows scanned mechanically: 2; harvested: 2.

The harvested inputs come from CPython `Lib/test/test_difflib.py` at revision
`6e8fc180ab27d2d5eec54e2e84a019771e1dcff5` (the `TestBytes` byte-vector assignments). Multi-element vectors are
adapted mechanically by inserting `\n` between elements that lack one; the final element's
newline state is unchanged. The clone used for generation lives outside the repository under
`/tmp/ref-cpython-difflib-4052`.

Every row records GNU `diff -U0` edit count and Python `difflib.SequenceMatcher` edit count
in `fixtures/corpus.json`. Exact rows record GNU `diff -U3 --label old --label new` bytes.
Generated rows cover empty, identical, no-trailing-newline in both directions, CRLF,
single-line, binary, repeated-line and large multi-hunk cases.
