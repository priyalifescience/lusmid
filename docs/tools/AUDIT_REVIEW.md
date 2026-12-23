# Audit trail review aid (`lusmid audit-review`)

A review aid for QA reviewers. You export an audit trail from a GMP system (LIMS, CDS, MES, eQMS). The tool flags
entries that need a closer look and makes a worksheet with a sign-off box.

It does **not** replace the review that your procedure requires. It looks for words and time patterns, so it can
miss problems and it also flags entries that are fine. Read the trail as your procedure says, and use the flagged
list as a starting point.

## Command

```
lusmid audit-review --trail audit_trail.csv --when "Date/Time" --who "User" \
    --action "Action" --record "Sample ID" --field "Field" --old "Old Value" --new "New Value" --reason "Reason" \
    --result-fields "Result, Area, Concentration, Assay" --work-hours 07:00-19:00 \
    --users users.csv --json review.json --html review.html
```

Exit codes: 0 nothing flagged, 1 entries to review, 3 usage error or unreadable input. The HTML report is static
and printable, with a review and sign-off block. The same tool runs in the browser checker; nothing is uploaded.

## Inputs

| Input | Needed | What it is |
|---|---|---|
| `--trail` | yes | The audit trail export, one entry per row: CSV, Excel (.xlsx, .xlsm) or Parquet. |
| `--users` | no | A user list. The tool finds a user ID column (User ID, User, User name, Login, Account), a role column (Role, Group, Profile, Access level) and, if there is one, a name column (Full name, Display name). Accounts whose role contains admin, system or service count as admin accounts for F7. |

## Columns

Only the date and time and the user are needed. Each extra column lets more checks run; a check that needs a
missing column is shown as "not checked".

| Option | Column | Found from names such as |
|---|---|---|
| `--when` (needed) | Date and time | Date/Time, Timestamp, Event time, Time, Date |
| `--who` (needed) | User | User, User name, User ID, Changed by, Performed by, Login |
| `--action` | What was done | Action, Event, Activity, Operation, Change type, Audit action |
| `--record` | Record | Record, Object, Sample ID, Batch, Document, Entity, Item |
| `--field` | Field changed | Field, Attribute, Property, Item changed, Parameter |
| `--old` / `--new` | Values | Old value, Previous value, From, Before / New value, Current value, To, After |
| `--reason` | Reason | Reason, Reason for change, Comment, Justification, Remarks |

Other options: `--date-order dmy|mdy` (found from the data when a day above 12 shows the order; the tool stops and
asks when it cannot tell), `--admin-users` (extra admin, system or shared account names), `--result-fields` (field
names that hold GMP results), `--review-words` (default review, approve, approval, sign, signature, verify; a word
also finds longer forms, so approve finds approved), `--work-hours` (for example 07:00-19:00, or 22:00-06:00 for a
night shift).

If date and time are in two separate columns, join them into one column before you run the tool.

## The flags

- **F1 Missing who, when or what**: an empty user, an empty or unreadable time, or an empty action.
- **F2 Changes without a reason**: the action says change, modify, update, edit, correct or delete, or an old value
  was replaced by a different new value, and the reason is empty. "-", "n/a" and "none" count as empty.
- **F3 Deletions**: the action says delete, remove, void, purge, discard or cancel.
- **F4 Results changed after entry**: a result field (from `--result-fields`), or an action that mentions a result,
  where the old value was replaced by a different value. 10 and 10.0 count as the same value.
- **F5 Repeated processing**: reprocessing, reintegration, manual integration, reruns, reinjections, recalculation,
  reanalysis or retests; and records with more than one entry for the same result field.
- **F6 Changes after review or approval**: a change to a record later in time than the record's first review or
  approval entry.
- **F7 Admin, system or shared accounts making changes**: data changes by accounts named admin, administrator,
  root, system, sysadmin, service, svc_..., sa, test, guest, shared, generic, lab1, user1, qc1 and similar (whole
  names; a DOMAIN\ prefix or @domain is ignored), by names you give, or by users whose role in the user list
  contains admin, system or service.
- **F8 Audit trail, clock or configuration changes**: the audit trail switched off, disabled or paused; clock, system
  time, date or time zone changes; changes to configuration, settings, methods, roles, permissions, privileges or
  user accounts.
- **F9 Time problems**: unreadable times, dates without a time of day, entries out of time order (earlier than the
  entry above by more than one minute; when the export is sorted newest first, the check runs in that direction and
  a note says so), and times in the future. A note is added when the times have no time zone.
- **F10 Outside working hours**: entries with a time outside `--work-hours`.

## The report

Tiles with the counts, a **Review worksheet** (each flag, its count and an empty reviewer comment column), one
section per flag with the export row number and the reason, **All flagged entries** (each flagged entry once, with
all its flags and an empty reviewer comment column: export this table as the worksheet), and **Users and activity**
(entries, changes, deletions and flagged entries per user). Row numbers are the row in the export file, counting the
column-name row; they match the spreadsheet row when the file has no blank rows.

## Limits

- The checks are keyword and time based. Systems word actions differently, so some entries are missed and some are
  flagged that are fine.
- The tool sees only the export. It cannot show that the export is complete, that the audit trail was on all the
  time, or that the system clock was right.
- It does not replace the independent, procedure-based review your organisation requires, and its result is not
  evidence of compliance.

## Background (drafts)

The July 2025 draft revision of EU GMP Annex 11 (Computerised Systems), section 12 on audit trails, is the
background for the checks. It is a draft for consultation and can still change:

- 12.2: an audit trail entry records who, what, when (with the time zone), why, and the old and new values.
- 12.4: audit trails can be exported for review in a tool.
- 12.5: the use of tools to support the review is encouraged.
- 12.6: audit trails are reviewed independently and following a procedure.
- 12.7: the review is risk-based.
