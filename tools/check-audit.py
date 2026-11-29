import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    card = json.load(source)

packages = card["packages"]
if len(packages) != 1 or packages[0]["id"] != "hirsel.ai/snapshot@1":
    raise SystemExit("expected one packed snapshot binding")
package = packages[0]["card"]
if set(package["verdict"]) != {"Dir"}:
    raise SystemExit("package authority changed")

expected = {
    "snapshot/accept": {"Dir"},
    "snapshot/check": {"Dir"},
    "snapshot/check_with_options": {"Dir"},
}
modules = {"diff", "snapshot"}
seen_modules = set()
for export, reach in package["reached"].items():
    module = export.split("/", 1)[0]
    seen_modules.add(module)
    wanted = expected.get(export, set())
    kinds = set(reach["kinds"])
    if kinds != wanted:
        raise SystemExit(f"authority mismatch in {export}: got {sorted(kinds)}, want {sorted(wanted)}")
    if reach["unresolved"] is not None or reach["contained"] or reach["provided"]:
        raise SystemExit(f"unexpected authority shape in {export}: {reach}")
missing = set(expected) - package["reached"].keys()
if missing:
    raise SystemExit(f"missing effectful exports: {sorted(missing)}")
if modules - seen_modules:
    raise SystemExit(f"missing audit modules: {sorted(modules - seen_modules)}")
