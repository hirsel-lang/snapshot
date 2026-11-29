# Hirsel snapshot

`hirsel.ai/snapshot@1.0.0` provides exact byte snapshot fixtures and a pure,
bounded unified byte-line diff. It depends only on toolchain `std@1` and is
pinned to Hirsel `v0.4.2-pre`.

## API

- `diff.unified(old, new, options)` compares two byte sequences as lines and
  returns GNU-style unified diff bytes. `Options` caps context lines, hunk
  count, output bytes, and Myers edit distance. A too-large edit distance is
  the typed `TooDifferent` error rather than unbounded quadratic work. Output
  truncated by a cap ends with the exact marker `... diff truncated ...\n`.
  Missing trailing newlines use GNU diff's `\ No newline at end of file`
  marker. Inputs are exact bytes by default; CRLF normalization happens only
  when `normalize_line_endings` is explicitly true.
- `diff.equal(old, new, normalize_line_endings)` is the exact byte equality
  predicate, with the same explicitly selected line-ending normalization.
- `snapshot.check(dir, name, actual)` reads `<dir>/<name>.snap`. A byte match
  passes. A mismatch is `Mismatch` carrying the bounded unified diff. A
  missing fixture is `Missing`. It never writes implicitly. `name` must be
  one path segment accepted by `std.path.is_name`.
- `snapshot.check_with_options` is `check` with caller-selected diff options.
- `snapshot.accept(dir, name, actual)` is the explicit update operation. It
  writes the fixture through `std.file.replace`, which writes and syncs a
  temporary file, renames it over the fixture, and syncs the directory.

The application chooses when to call `accept` — for example from an explicit
environment flag it owns. The package has no ambient update switch.

## Verification

Use the v0.4.2-pre Linux release pinned in the workflow.

```sh
hirsel test . --locked --rerun --test-timeout 300
hirsel laws check .
tools/check-packed
```

The packed check packs this package, stages and runs the downstream example,
and inspects the exact reached authority of every export. The example binds
the package with `Dir` and receives one confined directory from `hirsel run`.

| Export | Reached authority |
|---|---|
| `diff/defaults` | Pure |
| `diff/equal` | Pure |
| `diff/unified` | Pure |
| `snapshot/accept` | Dir |
| `snapshot/check` | Dir |
| `snapshot/check_with_options` | Dir |

The package verdict and archive binding ceiling are exactly `[Dir]`: fixture
operations act through the caller-supplied directory, while the diff layer is
capability-free.

The oracle corpus combines generated cases with two mechanically harvested
CPython byte-input vectors. Exact rows compare complete GNU `diff -U3` bytes;
rows with multiple legitimate minimal hunks are validated by patch round-trip
and GNU's minimal edit count. See [the corpus tally](fixtures/README.md).

[Packed example](examples/consumer/main.hirsel) · [Workflow](.github/workflows/laws.yml)
