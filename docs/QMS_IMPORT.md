# Making the QMS index from your eQMS: `lusmid qms-import`

For GMP records, LUSMID resolves the package's evidence pointers (scope decision, validation reports, change
controls, SOPs) against a **QMS index**: `qms_index.csv` with a companion `qms_index.meta.json` (R13-10, R13-10a).
`lusmid qms-import` makes both from the controlled-documents list that your eQMS already exports. It works with any
eQMS, because it only reads the exported file: no connection to the eQMS, no password, nothing uploaded. The
browser checker has the same feature on its **QMS import** page, running the same code.

## Steps

1. In your eQMS, run the controlled-documents list report and export it to Excel (`.xlsx`, `.xlsm`) or CSV. It
   needs the document number, the version (or major and minor version) and the status; add effective, end and
   approval dates if you can.
2. Look at what the tool finds:

   ```
   lusmid qms-import documents_export.xlsx --show
   ```

   It finds the row with the column names (title rows above it are skipped), suggests a column for each field and
   lists the status words with their meaning in LUSMID.
3. Convert, correcting any column with `--set FIELD=COLUMN`:

   ```
   lusmid qms-import documents_export.xlsx --system eqms:QMS-01 --date-order dmy --utc-offset +00:00 \
       --exported-at 2026-12-23T09:30+00:00 --exported-by U-5KD20M \
       --interface-doc VAL-QMS-EXPORT-0002 --interface-version 1 \
       --out qms_index.csv --save-mapping qms_mapping.json
   ```

4. Use it: `lusmid validate <package> --qms-index qms_index.csv`.
5. Next month: `lusmid qms-import new_export.xlsx --mapping qms_mapping.json --out qms_index.csv --force` gives the
   same result for the same export.

## Rules the tool follows

- **Nothing partial.** An unclear date (03/04/2026 without a date order), a row without document number, version or
  status, a checksum that is not SHA-256, or the same document and version twice stops the conversion. Nothing is
  written, and the rows to fix are listed (exit code 1).
- **Status words.** Effective, Current, Released, Active, Issued and similar become `effective`; Superseded,
  Obsolete, Withdrawn, Draft, In Review, Pending Effective and others are mapped to statuses that are not in force.
  Only `effective` and `approved` count as in force in LUSMID. A word the tool does not know is kept (lower case),
  never counts as in force, and is named in a warning; map it with `--status "WORD=STATUS"`. When an export has
  both "Approved" and effective rows, "Approved" is read as `pending_effective` (approved, not yet effective).
  The original word is kept in the extra column `source_status`.
- **Pointer IDs.** Each row gets `ref_id` = `{document_id}@{version}` (change with `--ref-id-template`), or the
  value of an eQMS field mapped with `--set ref_id=COLUMN`. Use these IDs in `evidence/refs.json`.
- **Dates.** Excel dates are read as dates; text dates in ISO, `03-Apr-2026`, `Apr 3, 2026` and numeric forms are
  read; numeric day/month order is found from the data or given with `--date-order`. Approval times keep their time
  zone, get `--utc-offset`, or are cut to the date with a warning.
- **Checksums.** Most eQMS exports have no SHA-256 of each document. A Veeva Vault checksum is MD5 and is refused as
  a SHA-256; a plain "Checksum" column is never mapped automatically.
- **Excel safety.** Free text (`title`, `source_status`) that could run as a formula in Excel is prefixed with `'`.
  IDs, versions and dates are written exactly as read, because pointers must match them.

## The export record and validation

`qms_index.meta.json` holds what R13-10a asks for (`source_system`, `exported_at`, `exported_by`,
`export_interface_ref`) plus a `conversion` block: the tool version, the SHA-256 of the export file and of the
mapping file, the number of rows and the time of conversion. The site validates the export interface once (its
eQMS report, this tool version and its mapping file) and cites that validation report as `export_interface_ref`.
The report must be listed in the same export, so the pointer resolves against the same index; the tool takes its
ID, system and version from that row and says so when it is missing or has another version.

The meta file is written only when it is complete. Without it the index still works at Level 1; GMP packages need
it from Level 2.

The column names and status words the tool recognises come from public eQMS documentation (research of 23 Dec
2026). Exact report headers differ between sites; check the suggested mapping every time you set up a new report.
LUSMID is not affiliated with any eQMS vendor.
