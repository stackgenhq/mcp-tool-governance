"""Check the schema against every conformance case and example.

Run: pip install 'jsonschema>=4.18' && python scripts/check.py
Exits non-zero, naming each disagreement, when the schema and the spec's own
cases or examples disagree.
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
EXTENSION_ID = "io.github.stackgenhq/tool-governance"
SCHEMA = json.loads((ROOT / "schema" / "tool-governance.v1.schema.json").read_text())
REGISTRY = Registry().with_resource(SCHEMA["$id"], Resource.from_contents(SCHEMA))


def validator(definition):
    return Draft202012Validator({"$ref": f"{SCHEMA['$id']}#/$defs/{definition}"}, registry=REGISTRY)


def load(rel):
    return json.loads((ROOT / rel).read_text())


def main():
    Draft202012Validator.check_schema(SCHEMA)
    failures = []

    for case in load("conformance/cases.json")["bindings"]:
        errors = list(validator("Binding").iter_errors(load(f"conformance/{case['file']}")))
        got = "reject" if errors else "accept"
        if got != case["expect"]:
            failures.append(f"{case['file']}: schema says {got}, case says {case['expect']} ({case['rule']})")

    examples = [
        ("examples/capability.json", "Capability", ["capabilities", "extensions"]),
        ("examples/tools-call-request.json", "Binding", ["params", "_meta"]),
        ("examples/tools-call-result-allow.json", "Decision", ["result", "_meta"]),
        ("examples/tools-call-result-deny.json", "Decision", ["result", "_meta"]),
        ("examples/tools-call-result-needs-approval.json", "Decision", ["result", "_meta"]),
    ]
    for rel, definition, path in examples:
        value = load(rel)
        for key in [*path, EXTENSION_ID]:
            value = value[key]
        for error in validator(definition).iter_errors(value):
            failures.append(f"{rel}: {error.message}")

    for failure in failures:
        print(failure)
    print(f"{len(failures)} disagreement(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
