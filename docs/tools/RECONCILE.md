# Data move check: `lusmid reconcile`

When data are moved (a transfer to another system, a migration to a new version, or an archive) someone has to
show that nothing was lost or changed on the way. This review tool compares an export made **before** the move
with an export of the same data made **after** it, and lists every record and value that differs. It reads the
files only: no connection to either system, nothing uploaded. The browser checker runs the same code on its
**Data move check** page.

## Steps

1. Export the data from the old system or location before the move, and from the new one after it. CSV, Excel
   (`.xlsx`, `.xlsm`) and Parquet are read. Use the same date format in both exports if you can.
2. Run the check, naming the column (or columns) that identify each record:

   ```
   lusmid reconcile --before lims_export_old.csv --after lims_export_new.xlsx --key "Sample ID" \
       --html move_check.html --json move_check.json
   ```

3. Read the result, review each difference, and complete the sign-off block in the HTML report.

## Options

| Option | What it does |
|---|---|
| `--key COLUMNS` | Column or columns (comma-separated) that name each record, for example `Batch` or `Batch,Test`. With a key, changed values are shown cell by cell. Without a key, whole rows are compared. |
| `--ignore COLUMNS` | Columns that are expected to differ, for example an export time stamp. They are left out of every count and of the fingerprints. |
| `--renames "old=new; old2=new2"` | Columns that the move renamed. Use the before name in `--key` and `--ignore`. |
| `--compare exact` | The default. The text of each cell must be identical. |
| `--compare values` | Numbers that are equal count as the same: `1.0` = `1`, `1e3` = `1000`. A number with leading zeros (`007`) or a decimal comma (`1,0`) is still compared as text, because a lost leading zero is a common migration fault. |

## How to read the result

- **Verdict.** PASS: every record and value matches (differences only in row order, in columns left out or in
  renamed column names still pass, with a note). FAIL: a record is missing, added or changed, a column was lost, or
  a column that had values before is now empty. WARN: everything matches but the after file has new columns, or
  the before file has no rows.
- **Columns.** Lost, added, renamed (from the option) and *now empty* columns. A column that is now empty often
  means that metadata or audit trail fields were dropped by the move.
- **Duplicate keys.** A key value used by more than one row cannot be matched one to one. The tool then compares the
  whole rows of that key as a group; unmatched rows show as missing and added. If most rows share their key, the
  check stops and asks for a better key.
- **Records missing, records added, changed values, changes per column.** The key values and data row numbers (row
  1 is the first row under the column names), and for changed records each cell with its value before and after,
  exactly as written in the files.
- **Order.** Rows in a different order are reported for information only.
- **Dataset fingerprint.** A SHA-256 over the column names and the sorted fingerprints of every row, after the
  options are applied. Equal fingerprints mean the same columns and the same rows, in any order. Keep both values
  with the move record.

Exit codes: 0 everything matches, 1 differences to review (fail or warn), 3 a usage problem (for example a column
name in `--key` that is not in the file).

## Limits

- Dates and times are compared as text: `2026-03-01` and `01/03/2026` count as different.
- Spaces at the ends of cells are removed when the files are read, so they are never compared.
- Excel cells are read as their values: a number stored with a format (for example `101.0` shown as `101`) is read
  as `101`. Use `--compare values` when one export is CSV and the other Excel.
- One sheet per Excel file is read (the first sheet with data).
- The tool compares what the two exports hold. It cannot see data that neither export includes, such as attached
  files or audit trail entries kept in another table: export and check those separately.

## Background (drafts)

The July 2025 consultation draft of the revised EU GMP Annex 11 asks for evidence that data are complete and
unchanged after a transfer (section 10.2) or a migration (section 10.3), and for the integrity of data to be
verified, for example by checksum, before the original data are deleted (section 17.2). These are draft texts; the
final Annex 11 may differ.

## About this tool

This is a self-check and review aid from the free LUSMID tools. It does not replace the review that your procedures
require, it can miss problems, and its result is not evidence of compliance. No authority has reviewed or endorsed
it.
