# Partner exchange package (`lusmid exchange`)

Sponsors, contract manufacturers (CDMO/CMO) and contract labs send each other GMP data: deviations, test
results and certificates of analysis, batch records, stability data. This tool makes a manifest for the files
you send. The receiver uses it to check that every file arrived complete and unchanged.

It runs on the command line and in the browser checker. In the browser nothing is uploaded.

## For the sender

1. Put the files to send in one folder. Sub-folders are kept.
2. Run make:

   ```
   lusmid exchange --files outgoing/ --sender "Sponsor A" --receiver "CDMO B" \
       --agreement "QA-2026-014" --purpose "November deviation transfer" \
       --prepared-by U-1234 --record-type deviation --key "Deviation ID, Site" \
       --save-to made/ --html report.html
   ```

3. Read the warnings. Fix what needs fixing and run again.
4. Send the files and `exchange_manifest.json` together, unchanged, by your agreed transfer route.
5. Record the manifest fingerprint (`manifest_sha256`) in your QMS or quality agreement records, or sign
   the manifest file with your own e-signature tool.
6. Give the receiver the fingerprint by a second route, for example in a QMS record or a signed e-mail.

Make refuses (result FAIL, no manifest) when a path is absolute, has a `..` part or appears twice.
An older `exchange_manifest.json` in the folder is left out of the new manifest.

## For the receiver

```
lusmid exchange --mode verify --files received/ --manifest exchange_manifest.json \
    --fingerprint <value the sender recorded> --html verify.html
```

Exit code 0 means everything matches. 1 means there are findings to review. 3 means a usage problem, for
example verify without a manifest.

If the files arrive under a different top folder, or as loose files without folders, the tool matches them
by the rest of the path or by file name, when the name is unique. The report says when it did this.

## Manifest fields

| Field | Meaning |
|---|---|
| `format` | `lusmid-exchange/0.1` |
| `created_at` | when the manifest was made (UTC, seconds) |
| `sender`, `receiver` | the two organisations |
| `agreement_ref` | quality agreement or contract reference |
| `purpose` | why the files are sent |
| `record_type` | deviation, test_results, batch_record, stability, complaint, change_control or other |
| `prepared_by` | the individual who prepared the package |
| `tool` | `lusmid <version>` |
| `key` | composite key column names (may be empty) |
| `files` | one entry per file: `path` (relative, forward slashes), `size` (bytes), `sha256`, and for CSV, XLSX, XLSM and Parquet files that read as tables `table`: `columns`, `rows`, `key_unique` (true, false, or null when the key was not checked) |
| `manifest_sha256` | the manifest fingerprint: sha256 of the manifest without this field, as JSON with sorted keys, UTF-8, separators `,` and `:` and no spaces |

Anyone can recompute the fingerprint with a few lines of code in any language.

## What verify checks

- The manifest is valid JSON in the `lusmid-exchange/0.1` format. Otherwise: FAIL.
- The fingerprint matches the manifest content. A changed field: FAIL.
- If you give `--fingerprint`, the manifest is the one the sender recorded. Otherwise: FAIL.
- Every listed file is present, with the same size and sha256. Missing or changed: FAIL.
- Table files still have the recorded columns and row count. Changed: FAIL, with what changed.
- Files received but not listed: WARN.
- Composite key values are unique in each table that has the key columns. Duplicates: WARN, listed.
- The manifest header fields are shown so you can compare them with your records.

Make also warns about empty files, missing sender, receiver or prepared by, and duplicate key values. It
gives an information note when column names suggest personal data (names, e-mail, phone, date of birth,
patient details), so you can check that sending them is allowed.

## Signing and recording

The tool does not sign. The self-hash only shows accidental changes: anyone could make a new manifest with
a new fingerprint. What ties the manifest to the sender is the fingerprint the sender records in the QMS or
quality agreement records, or the sender's own e-signature on the manifest file. The receiver checks that
value with `--fingerprint`. Keep the printed HTML report, with its sign-off block, with the transfer record.

## Limits

- No signing and no encryption.
- Not a transfer channel: use your agreed secure route to send the files.
- A matching file shows that what arrived is what was listed. It does not show that the data is correct.
- Table checks read the first sheet with data in Excel files.
- This is a review aid. It does not replace the review your procedures require.

## Background

- The approach BioPhorum describes for sponsor and CMO deviation data exchange (November 2025): today's
  exchange is often manual and fragmented; CSV as a minimum format, a composite key and digital signatures.
  This tool follows the same general ideas. It is not endorsed by BioPhorum and does not copy its material.
- The marketing authorisation holder stays accountable for data that a CDMO produces for it.
- The July 2025 draft revision of EU GMP Chapter 4 (Documentation) asks for periodic review of service
  providers. Exchange reports can support that review.
