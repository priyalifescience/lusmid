# AI test data check: `lusmid testdata`

Before an AI model is tested on GMP data, the test data should be kept apart from the data the model learned
from, be large enough for each subgroup you report on, and be real rather than generated. `lusmid testdata`
compares plain files (CSV, Excel `.xlsx`/`.xlsm`, Parquet) and points out where that may not hold. The browser
checker runs the same code; nothing is uploaded.

It is a self-check. It finds exact copies and shared IDs, but test data can be related to training data in ways a
file comparison cannot see (the same batch under a new ID, the same instrument run, the same period). A clean
result does not prove independence.

## Command

```
lusmid testdata --train train.csv --test test.csv [--validation validation.csv] \
    --key Batch --group Product --label Result --date "Sample date" \
    --json report.json --html report.html
```

Exit codes: 0 = no point found, 1 = points to review (warn or fail), 3 = the tool could not run (missing file,
unknown column, option out of range).

## Options

| Option | What it is |
|---|---|
| `--key COLUMNS` | ID columns: record, batch, lot, sample, subject or equipment. Comma-separated. Each column is checked on its own and all together, so give only columns that each name one item. |
| `--ignore COLUMNS` | Columns left out of the row comparison, such as a split column or a row number. Rows that match on every other column count as the same row. |
| `--group COLUMN` | Subgroup to size-check: product, site, strength, line, equipment. |
| `--label COLUMN` | The answer the model must give (class, outcome, pass or fail). |
| `--generated COLUMN` | Flag for generated, synthetic or augmented rows. These values count as flagged: true, yes, 1, y, synthetic, generated, augmented (any case). |
| `--date COLUMN` | Date or time, for the time-split check. |
| `--expected VALUE` | Rate the model is expected to reach, for example accuracy 0.9 (0.5 to 0.999, default 0.9). |
| `--margin VALUE` | Largest acceptable plus-or-minus of the confidence interval (0.005 to 0.25, default 0.05). |
| `--confidence 90\|95\|99` | Confidence level (default 95). |

Column names are those of the test file. The same names are looked up in the training and validation files.

## How to read the results

- **Columns** (warn): the sets have different columns. Rows are then compared on the columns all sets share.
- **Rows found in more than one set**: exact copies, after trimming spaces, over all shared columns except those
  you left out. Any test row also in the training or validation data is a **fail**. The tables show each copied
  row with its row number in both files (row 1 is the first row under the header), up to 1000 rows. Copies
  between training and validation, and repeats inside the test data, are shown for review but do not change the
  result.
- **Same ID in more than one set**: an ID value found in both the training (or validation) and the test data is a
  **fail**, even when no row is an exact copy. The shared values are listed with their row counts.
- **Labels**: count and share of each label per set. A label in test that never occurs in training is a warn: the
  model cannot have learned it. A shift in share of more than 0.2 is shown for review. Blank labels are counted.
- **Subgroup sizes**: per subgroup, the test rows, the minimum rows needed, and the plus-or-minus that size gives.
  A subgroup below the minimum, a test set below the minimum, or a training subgroup missing from the test data
  is a warn.
- **Generated rows**: flagged rows per set. Any in the test data is a warn.
- **Time split**: the date range of each set, and how many test rows are dated before the latest training date
  (warn). If you chose a random split on purpose, read this as information and record why. The date order (day
  first or month first) is found from the data; dates such as 03/04/2026 that could be either are listed as
  unreadable when the data does not settle the order.

The overall result is **fail** when any test row or ID is also in the training or validation data, **warn** when
only other points need review, and **pass** otherwise.

## The size formula in plain words

To report a rate p (say accuracy 0.9) to within plus or minus m (say 0.05) at a chosen confidence, you need about
z x z x p x (1 - p) / (m x m) rows, rounded up. z is 1.645 for 90 %, 1.960 for 95 % and 2.576 for 99 %. For
p = 0.9, m = 0.05 and 95 %: 1.96 x 1.96 x 0.9 x 0.1 / 0.0025 = 138.3, so 139 rows. The half-width column uses the
Wilson interval, which behaves better than the simple formula for small groups and rates near 1. Both are a rough
planning guide, not a full statistical plan; your statistician may use a different method.

## Limits

- Comparisons are exact after trimming spaces. `Lot 1` and `lot 1`, or `1.0` and `1`, are different values.
- Near-copies (the same record with one value changed, a re-measured sample) are found only through the ID check.
- The tool does not look at images, signals or free text inside cells.
- It reads one sheet per Excel file.

## Relation to LUSMID Level 3 and 3+C

A LUSMID Level 3 or 3+C package has its own, stricter test custody checks (P3-SPL-*, P3C-*): sealed test data,
split records and custody of the test set. `lusmid testdata` is a lighter pre-check on plain files. Use it early,
before anyone builds a package; it does not change a package's level and does not replace those checks.

## Background (drafts)

The July 2025 draft EU GMP Annex 22 (Artificial Intelligence), published for consultation, includes:

- Section 5, test data: test data should cover the relevant subgroups, be large enough for statistical
  confidence, have verified labels, have any exclusions justified, and generated data is discouraged unless
  justified.
- Section 6, independence of test data: no overlap with the training data, controlled access to the test data,
  and a record of which data was used and when.

The draft can still change. This tool helps you look at these points; it does not show that data meets the draft.
The report records the SHA-256 of each input file and the run time, so it can be kept with the test record, and the
HTML form has a review and sign-off block for your reviewer.
