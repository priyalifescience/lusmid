"""LUSMID review tools: self-check aids beside the conformance checks (they never change a package's level).

Each tool is a module in this package with the same shape, so the command line and the browser checker run it the
same way (see base.py):

    COMMAND  "reconcile"                     command-line name: lusmid reconcile ...
    TITLE    "Data move check"               page and report title
    SUMMARY  one plain sentence              shown under the title
    INPUTS   [{"id", "label", "help", "accept", "required", "multiple"}]
    OPTIONS  [{"id", "label", "help", "type": "columns"|"text"|"number"|"bool"|"select", "input" (for columns),
               "multiple", "required", "synonyms" (for columns), "choices" (for select), "default"}]
    run(inputs, options) -> report dict      inputs: {input id: [(file name, bytes), ...]}

A report (base.Report.to_dict()) has the same layout for every tool: verdict, tiles, sections with tables,
input file fingerprints, notes and the disclaimer. Exit codes on the command line: 0 nothing found, 1 findings
to review, 3 usage error or unreadable input.
"""
TOOLS = ("reconcile", "audit_review", "testdata", "exchange", "qualify")


def load(name: str):
    import importlib
    return importlib.import_module(f"{__name__}.{name}")


def available():
    """Tool modules that import (a tool whose module is missing is skipped, never breaks the CLI)."""
    out = []
    for n in TOOLS:
        try:
            out.append(load(n))
        except ModuleNotFoundError as e:  # only a tool that is not there yet is skipped; any other error is raised
            if e.name != f"{__name__}.{n}":
                raise
    return out
