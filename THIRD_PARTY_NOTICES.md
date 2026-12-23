# Third-party notices

LUSMID software is under the Apache License 2.0 (`LICENSE`). The files below come from other publishers and keep their own terms. They are stored so that the checks run without a network. Web addresses and sha256 values are in the two `SOURCES.json` files. Terms were read on 15 December 2026.

None of these publishers endorses LUSMID or is connected with it. The legal notices for LUSMID are in `LEGAL_NOTICES.md`.

## Stored files

Paths are under `src/lusmid/data/`. "Unchanged" means byte for byte as published.

| Files | Publisher and copyright | Licence | Changed? |
| --- | --- | --- | --- |
| `schemas/vendor/datapackage.json`, `dataresource.json`, `tableschema.json` | Frictionless Data Package v2 authors | [The Unlicense](https://github.com/frictionlessdata/datapackage) (public domain) | Unchanged |
| `schemas/vendor/*.lusmid-patched.json` | As above | The Unlicense | Yes: the `list` field type was added |
| `schemas/vendor/odcs-json-schema-v3.2.0.json` | Open Data Contract Standard, Bitol project | [Apache License 2.0](https://github.com/bitol-io/open-data-contract-standard/blob/v3.2.0/LICENSE) (text in `LICENSE`) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/shacl/` (all files except the patched one) | DCAT-AP 3.0.1, SEMIC, European Union | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/shacl/shapes.lusmid-patched.ttl` | As above | CC BY 4.0 | Yes: five `sh:shape` links became `sh:node` |
| `schemas/vendor/dcat-ap-3.0.1/imports/adms.ttl` | ADMS, SEMIC, European Union | CC BY 4.0 (stated in the file) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/dcat2.ttl` | Data Catalog Vocabulary, W3C | CC BY 4.0 (stated in the file) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/time.ttl` | OWL-Time, Copyright © 2006-2017 W3C, OGC | CC BY 4.0 (stated in the file) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/dublin_core_terms.ttl` | Copyright © Dublin Core Metadata Initiative (DCMI) | [CC BY 4.0](https://www.dublincore.org/about/copyright/) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/locn.ttl` | ISA Programme Location Core Vocabulary, Copyright © European Union, 2012-2015 | [ISA Open Metadata Licence v1.1](https://interoperable-europe.ec.europa.eu/licence/isa-open-metadata-licence-v11) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/foaf.rdf` | FOAF Vocabulary Specification, Copyright © 2000-2014 Dan Brickley and Libby Miller | [CC BY 1.0](https://creativecommons.org/licenses/by/1.0/) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/spdx-ontology.owl.xml` | SPDX 2.3, Copyright © 2010-2026 Linux Foundation and its Contributors | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), as stated for the [SPDX 2.3 specification](https://spdx.github.io/spdx-spec/v2.3.1/) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/prov-o.ttl` | [PROV-O](https://www.w3.org/TR/prov-o/), a W3C Recommendation. Copyright © 2011-2013 W3C (MIT, ERCIM, Keio, Beihang) | [W3C Document License](https://www.w3.org/copyright/document-license/) (see note 1) | Unchanged |
| `schemas/vendor/dcat-ap-3.0.1/imports/vcard.ttl` | [vCard Ontology](https://www.w3.org/TR/vcard-rdf/), a W3C Interest Group Note. Copyright © 2014 W3C | W3C Document License (see note 1) | Unchanged |
| `vocab/ucum-essence.xml` | UCUM essence 2.2, Regenstrief Institute, Inc. | UCUM License (notice below) | Unchanged. It must never be edited (UCUM License, section 3) |
| `vocab/eu_licence.rdf` | Licence authority table, version 20260617-0, © European Union, Publications Office | [CC BY 4.0](https://op.europa.eu/en/web/eu-vocabularies/dataset/-/resource?uri=http://publications.europa.eu/resource/dataset/licence) (see note 2) | Unchanged |

The files are provided by their publishers "as is", without warranties. The warranty disclaimers in the linked licences apply.

### UCUM notice

> Copyright © Regenstrief Institute, Inc. All rights reserved. Licensed under the UCUM License (the "License"); you may not use this file except in compliance with the License. You may obtain a copy of the License at <https://unitsofmeasure.org/license>
>
> Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the specific language governing permissions and limitations under the License.

## Code lists made from other sources

| File | What it holds | Source |
| --- | --- | --- |
| `iso4217.json` | Currency code values only (such as `EUR`), no names or other content | ISO 4217 lists, maintained by SIX Group. The lists themselves are not stored here, because SIX's website terms do not allow copying. Their addresses and sha256 values are in `vocab/SOURCES.json` |
| `spdx_ids.json` | Licence identifiers only (such as `MIT`) | [SPDX License List](https://spdx.org/licenses/), Linux Foundation (see note 3) |
| `gmp_rules.json`, `us_gmp_rules.json` | Names of rules only, no rule text | EudraLex Volume 4 (European Commission); eCFR Title 21 (US Government) |

## Example data

`examples/airmid_cso_pharma_exports/` holds table TSM10 from the Central Statistics Office, Ireland (CC BY 4.0), as reshaped by Airmid Éireann. See the README in that folder. All other example data is fictional and under CC0 1.0.

## Browser checker (`checker/`)

The browser checker stores only its own screens, build script and tests in this repository. When it is built
(`checker/build_site.py`), it downloads and bundles the following software made by others. Each package keeps its
own licence; the build checks the SHA-256 of every file and writes this list again as `THIRD_PARTY.txt` next to the
page.

| Software | Version | Licence |
| --- | --- | --- |
| Pyodide (Python 3.14.2 for WebAssembly) | 314.0.8 | MPL-2.0 |
| attrs | 26.1.0 | MIT |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| micropip | 0.11.1 | MPL-2.0 |
| numpy | 2.4.6 | BSD-3-Clause (with 0BSD, MIT, Zlib and CC0-1.0 parts) |
| packaging | 26.1 | Apache-2.0 or BSD-2-Clause |
| pandas | 3.0.2 | BSD-3-Clause |
| pyarrow | 22.0.0 | Apache-2.0 |
| pyodide-unix-timezones | 1.0.0 | MIT |
| pyrsistent | 0.20.0 | MIT |
| python-dateutil | 2.9.0.post0 | Apache-2.0 or BSD-3-Clause |
| pytz | 2026.1.post1 | MIT |
| PyYAML | 6.0.3 | MIT |
| referencing | 0.37.0 | MIT |
| rpds-py | 0.30.0 | MIT |
| six | 1.17.0 | MIT |
| typing_extensions | 4.15.0 | PSF-2.0 |
| et_xmlfile | 2.0.0 | MIT |
| isodate | 0.7.2 | BSD-3-Clause |
| openpyxl | 3.1.5 | MIT |
| owlrl | 7.6.2 | W3C Software Notice and License (2015) |
| prettytable | 3.19.0 | BSD-3-Clause |
| pyparsing | 3.3.4 | MIT |
| pyshacl | 0.40.2 | Apache-2.0 |
| rdflib | 7.6.0 | BSD-3-Clause |
| wcwidth | 0.2.13 | MIT |

The made-up sample files in `checker/src/tool_samples/` and `checker/src/example_qms_export.csv` were written for
LUSMID and contain no real company, person or record.

## Notes

1. W3C does not say which of its licences covers these two vocabulary files. The stricter one, the Document License, is followed here: the files are unchanged, and the link, copyright line and status are given.
2. The Publications Office page for the table states CC BY 4.0. The copy of the record on data.europa.eu names the European Commission reuse notice (Decision 2011/833/EU) instead.
3. No licence for the SPDX list was found on the pages read.
