---
version: alpha
name: LUSMID-Checker
description: "Design standard for the LUSMID Checker by Priya Life Science: a flat, square, industrial QMS interface. Dark side menu, light grey work area, numbered sections like a batch record, raised keys for every action, and one green used only for the current page, passed and the edge of the main action."

colors:
  primary: "#111111"
  on-primary: "#FFFFFF"
  ink: "#111111"
  ink-2: "#3F4541"
  muted: "#5C625D"
  paper: "#F4F5F1"
  surface: "#FFFFFF"
  title-bar: "#E3E4DF"
  table-head: "#EBECE7"
  row-rule: "#E3E4DF"
  inner-rule: "#C9CCC6"
  strong-rule: "#A4A9A2"
  control: "#767A72"
  brand-green: "#86BC24"
  warning: "#B26B00"
  warning-text: "#7A4300"
  warning-ground: "#FFF1D6"
  side-menu: "#111111"
  side-band: "#2F3430"
  side-text: "#C9CCC6"
  primary-hover: "#2F3430"
  primary-pressed: "#3F4541"
  secondary-hover: "#EBECE7"
  secondary-pressed: "#D2D4CC"

typography:
  page-title:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 27px
    fontWeight: 700
    lineHeight: 1.3
  section-title:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 18px
    fontWeight: 700
    lineHeight: 1.25
  number:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 30px
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.45
  table:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.45
  button:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 15px
    fontWeight: 600
  caption:
    fontFamily: "Segoe UI, system-ui, Roboto, Arial, sans-serif"
    fontSize: 14.5px
    fontWeight: 400
  mono:
    fontFamily: "Consolas, SFMono-Regular, Menlo, monospace"
    fontSize: 14.5px
    fontWeight: 400

rounded:
  none: 0px
  button: 5px

spacing:
  xs: 8px
  sm: 12px
  md: 16px
  lg: 24px
  xl: 32px

components:
  button-main:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    height: 50px
  button-main-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.on-primary}"
  button-main-pressed:
    backgroundColor: "{colors.primary-pressed}"
    textColor: "{colors.on-primary}"
  button-other:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.button}"
    height: 50px
  button-other-hover:
    backgroundColor: "{colors.secondary-hover}"
    textColor: "{colors.ink}"
  button-other-pressed:
    backgroundColor: "{colors.secondary-pressed}"
    textColor: "{colors.ink}"
  button-start:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.button}"
    height: 60px
  function-key:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.button}"
    height: 76px
  section:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: 24px
  section-title-bar:
    backgroundColor: "{colors.title-bar}"
    textColor: "{colors.ink}"
    typography: "{typography.section-title}"
    height: 50px
  section-purpose:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink-2}"
    typography: "{typography.table}"
  menu-item-current:
    backgroundColor: "{colors.brand-green}"
    textColor: "{colors.ink}"
    height: 44px
  status-warning:
    backgroundColor: "{colors.warning-ground}"
    textColor: "{colors.warning-text}"
    rounded: "{rounded.none}"
  status-failed:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.none}"
---

# LUSMID Checker design standard

Version: UI v9, 23 December 2026. Owner: Priya Life Science. Accepted and built into the checker (`checker/src`).
Sections marked **Changed** differ from the earlier UI v8.

## Overview

LUSMID is a free, open data standard for GMP data that will be used with AI. The LUSMID Checker is its browser app. It runs
the LUSMID Python engine inside the browser tab, so files are read on the user's computer and never uploaded.

Users are QA and QC staff, data stewards and validation engineers. They expect software that looks like a GMP system
(eQMS, LIMS, MES), not a consumer app and not an AI chat tool.

Every screen reads like a controlled record: what record this is, what the result is, what must be done, where the evidence
is, and who reviewed it. The result is a self-check or a review aid. It is never an approval, a certification or a
compliance verdict.

Key characteristics:

- Dark side menu, light grey page, white sections.
- Numbered sections with a grey title bar, a purpose line and square corners.
- Raised function keys at the top right of a page. Only clickable things look raised.
- Information is flat: no shadows, gradients, rounded boxes, illustrations, emoji, chat bubbles or AI motifs.
- Colour only carries meaning. The word always says the same as the colour.

## Colors

| Token | Value | Use |
|---|---|---|
| ink | #111111 | Text, main actions, failed status, section number, side menu |
| ink-2 | #3F4541 | Secondary text; pressed main action |
| muted | #5C625D | Captions |
| paper | #F4F5F1 | Page ground, purpose line, matrix cells |
| surface | #FFFFFF | Sections, top bar, fields |
| title-bar | #E3E4DF | Section title bar, row rules |
| table-head | #EBECE7 | Table header row; other action under the pointer |
| inner-rule | #C9CCC6 | Rules between cells; not applicable |
| strong-rule | #A4A9A2 | Strong inner rules; for information |
| control | #767A72 | Borders of sections, fields and controls |
| brand-green | #86BC24 | Current page, passed, brand tag, key edge of the main action |
| warning | #B26B00 | Warning border and bar |
| warning-text | #7A4300 | Warning text on #FFF1D6 |
| side-band | #2F3430 | Group bands in the side menu, demo strip, main action under the pointer |

- Green is only #86BC24. Never use it as text on a light ground. Never use another green.
- There is no red. Failed is solid black with white text.

## Typography

System font: "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif.
Mono (IDs, file names, fingerprints): Consolas, "SFMono-Regular", Menlo, monospace.

| Use | Size |
|---|---|
| Page title | 27 px bold |
| Section title (**Changed**, was 20 px) | 18 px bold |
| Large number | 30 px bold, tabular figures |
| Body | 16 px |
| Tables, field labels, buttons | 15 px |
| Captions | 14 to 14.5 px |
| Smallest allowed | 13 px |

Sentence case everywhere. No all-caps labels, except the result tags PASS, REVIEW and FAIL.

## Layout

- Side menu 260 px (232 px on a tablet), four groups with solid bands: Check, Results, Review tools, Help. Items 44 px high.
  "Draft: fill in" shows only after an Excel or CSV draft exists.
- Top bar: breadcrumb left, engine status, Save PDF report right on result pages. Demo strip under it when demo data is shown.
- Page: title and one line of explanation left, function keys right, then the sections.
- 24 px between sections. 24 px padding inside. 32 px page side padding on PC, 16 px on a phone.
- Review tool pages have a "Go to section" bar that lists every section by number.
- Priority: PC 1280 to 1920 px and tablet 1024 and 820 px. Phones must work at 390 px. Wide tables scroll inside their section.

Order of sections on a result page:

1. Record details
2. Result and required actions, or Summary of results
3. The findings, tables or lists
4. Files and settings used, Source files and fingerprints, Remarks (review tools)
5. Review and sign-off (Dashboard and review tools)

## Elevation & Depth

Depth comes from grey steps: page, title bar, purpose line, white content. Never use a shadow to lift a box.
Only buttons are raised, with a solid key edge along the bottom (4 or 5 px). It is a border, not a shadow.

## Shapes

**Changed:** everything that only shows information has square corners (0 px). v8 used 4, 3 and 2 px. Only buttons have 5 px
rounded corners, so people can tell them apart. Radio buttons and the "i" button are round.

## Components

### Buttons (Changed)

Rule: only a button has a raised key edge and rounded corners. Status words, section numbers and boxes are flat and square.
Links are underlined. The current page in the side menu is a green fill.

| Type | Look | Use |
|---|---|---|
| Main action | Black, white text, green 5 px key edge, icon block on the left, 50 px high | The one thing to do next. One per section at most |
| Other action | White, 1 px black border, grey #767A72 5 px key edge, icon block on the left, 50 px | Every other action |
| Start action | Main action at 60 px, 17 px text | Starts a job: Start the check, Convert |
| Section action | White, 4 px key edge, 44 px high, inside the title bar | Acts on that section only: Open, Export to CSV |
| Function keys | Separate keys, 76 px high, 8 px apart, 24 px icon above one or two words | Page actions. Five at most. The main one is black |
| Tool key | White key with icon, name, one line of text and an arrow | Opens a review tool |

| State | Look |
|---|---|
| Pointer over it | #2F3430 (main) or #EBECE7 (other) |
| Pressed | #3F4541 or #D2D4CC, key edge 2 px, button moves down 3 px |
| Keyboard focus | 3 px #111111 outline, 2 px offset |
| Not available | 45 % opacity, no key edge |

Button text starts with a verb or names the output: "Open register", "Data file".

### Sections (Changed)

1. Number: black square, 48 px wide, mono 17 px. Numbered from 1 on every page. Side boxes and optional boxes have no number.
2. Title bar: #E3E4DF, at least 50 px high, 2 px black line under it.
3. Status word, then section actions, at the right end of the title bar.
4. Purpose line: "Purpose" and one sentence on #F4F5F1. In review tool results the label is "Details".
5. Content: tables run edge to edge. Text and forms have 24 px padding.
6. Border: 1 px #767A72 (v8 used #D2D4CC).

### Status words

| Word | Look |
|---|---|
| Passed | White, green left bar |
| Warning | #FFF1D6, amber border and left bar, text #7A4300 |
| Failed | Solid black, white text |
| Waiting for input | White, dashed black left bar |
| For information, Not applicable | White, grey left bar |
| Not run | White, light left bar, muted text |

### Records and forms

- **Record details:** joined cells with a small label and a bold value.
- **Finding record:** ID and status on top, then Requirement, LUSMID reference, Level, File, Observation, Effect, Action required.
- **Summary of results:** joined cells with a 5 px status line on top.
- **Tables:** header row #EBECE7 with a 2 px black line, row rules #E3E4DF, first column starts at 24 px.
- **Fields:** at least 44 px high, 1 px #767A72 border, label above, help text below.
- **Review and sign-off (new on screen):** reviewed by, role, date, decision (Accepted, Accepted with actions, Not accepted),
  remarks. The entries go into the PDF report. It is not an electronic signature, and the screen says so.

## Screens

Dashboard, New check, Draft: fill in, Findings, Checks register, AI use gate, Evidence, Checker notes, QMS import,
QMS import result, Data move check, Audit trail review, AI test data check, Partner exchange, Qualification kit, User guide.

**Changed names:** the v8 titles on the left become the titles on the right.

| v8 | v9 |
|---|---|
| Plain-language answer | Result and required actions |
| Extra details for QA | Additional QA information |
| Files reviewed | Source files and fingerprints |
| Notes (review tools) | Remarks |
| Record of the export | Export record |

The release check P2-REL-01 runs only in the LUSMID command-line tool. No button may suggest that the browser app runs it.

## Do's and Don'ts

Do:

- Write "Priya Life Science" (singular) and "LUSMID" in capitals.
- Use plain English, short sentences and numbers with units.
- Say "self-check", "review aid" and "supports evidence for".
- Meet WCAG 2.2 AA: text 4.5:1, controls 3:1, targets 44 x 44 px, visible focus, a text label on every icon.
- Label sample data "Demo data". User IDs look like U-201.

Don't:

- Don't write "compliant", "certified", "validated", "approved by", "guarantees" or "proves" about a result.
- Don't imply endorsement by EMA, HPRA, FDA or PIC/S.
- Don't copy another company's colours, logo, wording, fonts or signature components.
- Don't put a box inside a box. Don't use more than one main action in a section.
- Don't invent company names, people or real results in mock-ups.
- Don't start a CSS class with "ad-". Ad blockers hide it.

## Responsive Behavior

| Width | Change |
|---|---|
| Up to 1280 px | Summary cells drop to three in a row |
| Up to 1100 px | Menu 232 px, side-by-side sections stack |
| Up to 900 px | Summary cells two in a row, function keys move under the title |
| Up to 760 px | The side menu becomes a top bar |
| Up to 560 px | One column |

## Sample data for mock-ups (fictional; label it "Demo data")

- Package: `lusmid-example-fictional-tablet-plant`, version 0.3.0+data.2026-12-08, record class gmp_record, claims
  Level 3, confirmed Level 2 (Level 3 claim not met).
- Checks: 96 in LUSMID, 84 in scope, 80 passed, 2 for information, 1 not applicable, 0 failed, 0 warnings,
  1 waiting for input (P2-REL-01), 12 not run.
- AI use gate: Closed, 1 reason. Evidence: 42 of 42 pointers resolved.
- Data move check sample: 40 rows before, 40 after; 1 record missing, 1 added, 1 changed, 1 column now empty.
- Audit trail review sample: 15 entries, 5 users, 8 records, 11 flagged (F1 to F10 counts).
- AI test data check sample: 300 training rows, 151 test rows, 1 row shared, 2 batch IDs shared: FAIL.
- Partner exchange sample: manifest made for 2 files: PASS.
- Qualification kit: 31 of 31 conformance cases as expected: PASS.
- QMS import sample: 48 documents (43 effective, 2 superseded, 1 obsolete, 1 draft, 1 approved not yet effective).

Never invent real company names, real people or real results in mock-ups. User IDs look like U-201.

## Keep these element IDs (the code depends on them)

Redesign freely, but keep these IDs, the `hidden` behaviour and the `data-v` / `data-title` attributes:

- Shell: `content`, `crumb`, `engine`, `engine-text`, `engine-bar`, `sys-ver`, `a-print`, `demo`, `demo-t`, `demo-a`, `v-<view>`, `h-<view>`.
- Dashboard: `dash`, `dash-wait`, `dash-err`, `d-act`, `d-rec`, `d-answer`, `d-checks`, `d-kpis`, `d-matrix`, `d-find`, `d-gate`, `d-ev`,
  `d-sign`, `a-json`, `a-zip`, `a-sign`; sign-off fields `so-by`, `so-role`, `so-date`, `so-dec`, `so-rem` (tools: `ts-*`).
- New check: `go`, `go-t`, `stop`, `restart`, `in-folder`, `in-zip`, `in-csv`, `opt`, `o-level`, `o-qms`, `o-hash`, `o-family`, `o-hosting`, `o-strict`.
- Results: `f-rec`, `f-seg`, `r-fix`, `f-obs`, `r-st`, `r-lv`, `r-q`, `r-count`, `r-csv`, `r-all`, `r-pages`, `g-band`, `g-reasons`, `g-cond`,
  `g-fpb`, `ev-sum`, `r-ptr`, `r-notes`, `r-lnotes`.
- QMS import: `q-file`, `q-sample`, `q-map`, `q-words`, `q-go`, `q-res`, `q-keys`, `q-out`.
- Review tools: `t-keys`, `t-verdict`, `t-goto`, `t-res`, `t-tiles`, `t-sections`, `t-body`, `t-inputs`, `t-opts`, `t-go`, `t-sample`.

Side-menu links use `href="#/<view>"`.

## Print and PDF

The PDF report is a separate print layout: A4, black and white friendly, green only as a 3 pt rule under the header,
page numbers "Page X of Y" in the footer, tables with repeated headers, a "Files checked" table with SHA-256 and a
"Review and sign-off" box (Reviewed by, Role, Date, Signature; Accepted / Accepted with actions / Not accepted).

## Notes on the build

- **Passed** has one meaning on every screen, in the CSV, in the PDF and in the command line: the check ran and found nothing
  wrong. Checks for information and checks that do not apply (with a reason) are counted on their own. They do not stop a level.
- The cells of **Summary of results** are flat information, not links. The matrix numbers and the **Open** keys go to the pages.
- On **Findings**, **Check again** is shown only where the browser can run the check again. It is never shown under P2-REL-01:
  the release check runs only in the command-line tool.
- The draft page key is **Draft results** (it opens the dashboard of the draft check). A key named "Check draft" would suggest
  that a new check starts.
- **AI use gate, Gate conditions** is read from the gate's own reasons and warnings; a row is shown only when the result says
  something about that condition.
- The demo strip shows on result pages for the fictional example, and on review tool pages when the result came from the
  sample files ("Use your own files").

## References

- Source: `checker/src/index.html`, `checker/src/app.css`, `checker/src/app.js`.
- File format: design tokens in YAML front matter, then the written standard. No other company's style was used.
