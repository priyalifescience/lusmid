# LUSMID checker (browser)

The LUSMID checker runs the LUSMID self-check in a web browser. The LUSMID Python code runs inside the browser tab
through [Pyodide](https://pyodide.org), so the files a user chooses are read on their own computer and are never
uploaded. It is a self-check and a review aid, not a certification. No authority has reviewed or endorsed it.

It has two parts:

- **The LUSMID checks.** Check a package folder or ZIP, or turn an Excel, CSV or Parquet file into a first draft
  package. The result pages are Dashboard, Findings, Checks register, AI use gate, Evidence and Checker notes, with a
  PDF report that lists the SHA-256 of every file checked and has a review and sign-off box.
- **Review tools.** The same code as the command line:

| Page | Command line | What it does |
| --- | --- | --- |
| QMS import | `lusmid qms-import` | Turns the document-list export of any eQMS (CSV or Excel) into `qms_index.csv` and `qms_index.meta.json`. See [docs/QMS_IMPORT.md](../docs/QMS_IMPORT.md) |
| Data move check | `lusmid reconcile` | Compares the export made before a data move with the export made after it |
| Audit trail review | `lusmid audit-review` | Flags audit-trail entries for a closer look and makes a review worksheet |
| AI test data check | `lusmid testdata` | Finds overlap between training and test data and subgroups that are too small |
| Partner exchange | `lusmid exchange` | Makes or checks a file manifest for data sent between companies |
| Qualification kit | `lusmid qualify` | Records what is installed and runs the 31 Level 1 conformance cases |

Each tool is described in [docs/tools](../docs/tools). The tools never change the level of a package. They look for
words, keys and patterns, and they can miss problems.

## Build

You need Python 3.11 or later, Node.js 20 or later, and an internet connection for the first build.

    cd checker
    npm install                    # Pyodide 314.0.8
    node cache_pyodide.mjs         # caches the Pyodide packages the checker needs
    pip download --no-deps --only-binary=:all: -d wheels openpyxl==3.1.5 et_xmlfile==2.0.0 rdflib==7.6.0 pyshacl==0.40.2 owlrl==7.6.2 isodate==0.7.2 pyparsing==3.3.4 prettytable==3.19.0 wcwidth==0.2.13
    cd ..
    python checker/build_site.py   # writes checker/site/lusmid-check/

The build checks the SHA-256 of every Pyodide package and every wheel (`wheels.txt`). It packs the LUSMID source, the
fictional example and the Level 1 conformance cases, and writes `THIRD_PARTY.txt` with the licence of every bundled
package. The page loads nothing from other websites.

Serve the folder from any web server. To try it on your own computer:

    cd checker/site
    python -m http.server 8765
    # open http://127.0.0.1:8765/lusmid-check/

## Test

`tests/app_check.mjs` drives the built page with the real engine in headless Microsoft Edge: the example loads by
itself, every page opens, the register filters and exports, the PDF report lists the files checked, the draft, Stop,
QMS import and the five review tools with their sample files, the design rules (numbered sections, sign-off in the PDF,
no browser button for the release check) and four screen sizes.

    node checker/tests/app_check.mjs http://127.0.0.1:8765/lusmid-check/index.html checker/test_output examples/fictional_tablet_plant/data/batch_records.csv

Set `EDGE` to the path of another Chromium-based browser if Edge is not installed.

`tests/visual_check.mjs` opens the 15 screens at 1440, 1280, 1024, 820 and 390 px and fails when any text is wider than
its box, is cut off, or sticks out of its box or past the screen edge. It lists wide tables that scroll inside their box.
`SHOTS=1` also saves full-page screenshots.

    node checker/tests/visual_check.mjs http://127.0.0.1:8765/lusmid-check/index.html checker/test_output x

## Files

| Path | Contents |
| --- | --- |
| `src/index.html`, `src/app.css`, `src/app.js` | The screens. `app.js` inserts report text as text, never as HTML |
| `src/worker.js` | Starts Pyodide and runs the LUSMID code in a web worker |
| `src/example_qms_export.csv`, `src/tool_samples/` | Made-up sample files for QMS import and the review tools |
| `DESIGN.md` | The design standard of the screens (UI v9) |
| `build_site.py`, `cache_pyodide.mjs`, `wheels.txt`, `package.json` | The build |
| `tests/app_check.mjs`, `tests/visual_check.mjs` | The browser test and the visual check |

## Privacy

The checker reads files with the browser's file API and runs every check inside the tab. It sends no file, no result
and no usage data anywhere. Nothing is stored after the tab is closed. Sample data on the pages is made up and is
labelled "Demo data".
