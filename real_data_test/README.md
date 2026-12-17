# Real-data test, 17 December 2026

Priya Life Science tested LUSMID on open data. This is our own test, not an independent one.

| File or folder | What it is |
|---|---|
| `packages/` | Five packages made from real open data. Each confirms Level 2 |
| `airmid_95_datasets.json` | The self-check of all 95 datasets of Airmid Éireann: 3,330,058 rows |
| `attacks_on_tablet_data.json` | 13 attempts to change the tablet data unseen |
| `security_attacks_before.json`, `security_attacks_after.json` | 10 hidden tricks, before and after the three security checks were built |
| `attacks_on_ten_packages.json` | 12 attacks on each of ten real datasets |

| Package | Source | Licence | Fingerprint |
|---|---|---|---|
| `tablet_batches` | Žagar and Mihelič, figshare, https://doi.org/10.6084/m9.figshare.c.5645578.v3 | CC BY 4.0 | `bce39b7d4fd5cb979d2a3d91827b7c2a13fd8d80d70607fd4608527f937a61bd` |
| `tablet_press_10s` | The same authors, https://doi.org/10.6084/m9.figshare.16676320.v1 | CC BY 4.0 | `db864061a50319c2461771267a6d006646271950acf978e093e1191aabcc6cba` |
| `fda_483_drugs_fy2025` | US FDA, inspection observations | Public domain (US) | `040be5ade82405b1670608b6308104fc49d30124bb1e48523cb2f272e859e849` |
| `fda_cgmp_recalls` | openFDA, drug enforcement reports | CC0 1.0 | `cbd00b3a1e5aad20047482027d457e69e6bb4a1b2c8e3cf815d8ee9252a8ff36` |
| `fda_drug_shortages` | openFDA, drug shortages | CC0 1.0 | `06bdd826e3373b71d33fe149a0dbf74033ae99b30e2babe134e63907d4821d74` |

Check one yourself: `lusmid validate real_data_test/packages/tablet_batches --no-report`

**Limits.** The tool does not find every order to an AI that is hidden in a text: it found 7 of 15 new wordings. The tablet data is published and anonymised, not a live factory. The authors, the FDA and the other sources are not connected with LUSMID and have not endorsed this test. The data says nothing about the quality of any company or medicine.
