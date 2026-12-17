# LUSMID: an open data standard for AI-ready GMP records

Designed to support work under EU GMP Annex 22 (draft). Covers GMP manufacturing, quality and life-science data.

## Draft specification, text version 0.1: draft for public consultation

| | |
|---|---|
| Document date | 15 December 2026 |
| Steward and editor | Priya Life Science (Ireland) |
| Status | **Public draft for comment.** Not a final specification, and not for live GMP use. |
| Release this text prepares | LUSMID 0.1. This text is its consultation draft, and every identifier in it (namespace paths, profile identifiers, schema paths) uses `0.1` (FW.2). |
| Regulatory baseline pinned | `xw-2026.12-a22draft2025-07`: the July 2025 consultation drafts of EU GMP Annex 22, revised Annex 11 and revised Chapter 4, plus the other texts listed in Annex A |
| Licence of this text | CC BY 4.0 (the Steward, 15 December 2026). A royalty-free patent commitment is proposed but not yet made (FW.4). |
| Name | "LUSMID" (say "LUS-mid"; Life-science Unified Standard for Machine-ready, Inspectable Data) is the chosen name (the Steward, 7 December 2026). It is not a registered trade mark and has not been legally cleared. The w3id namespace is proposed and not yet registered, so its addresses do not open yet. |

> **Read this first.** LUSMID is a data-packaging and evidence-indexing specification. A package that passes the LUSMID checks has been described, hashed and cross-checked in the ways this text sets out, and nothing more. Conformance does not mean that any data, system, model, process or organisation meets any law, regulation or guideline. LUSMID *supports evidence for* requirements; it never makes a regulatory determination, and the regulated user remains fully responsible. EU GMP Annex 22 was still a consultation draft when this text was written (0.3).

---

## Contents

- Foreword
- Introduction
- 1 Scope
  - 1.1 What this specification defines
  - 1.2 Data and users in scope
  - 1.3 Two evidence layers
  - 1.4 Out of scope
  - 1.5 Design rules
- 2 Normative references
- 3 Terms and definitions
- 4 Conformance: levels, profiles, required artefacts and machine checks
  - 4.1 Conformance targets
  - 4.2 Levels at a glance
  - 4.3 Profiles
  - 4.4 Level 1: Described
  - 4.5 Level 2: Traceable
  - 4.6 Level 3: Evidence-ready (any AI use, critical or not)
  - 4.7 Module C: critical use (mandatory when criticality is critical)
  - 4.8 Items that do not apply
  - 4.9 Conformance claims and the badge
  - 4.10 How each requirement is verified
- 5 Metadata model: a profile of Data Package, Croissant, DCAT-AP and ODCS
  - 5.1 Principle
  - 5.2 Package layout
  - 5.3 Canonical descriptor
  - 5.4 The `lusmid` package block
  - 5.5 Field-level keys and reserved columns
  - 5.6 Namespaces (proposed only)
  - 5.7 Pointer objects and `evidence/refs.json`
  - 5.8 Generated views
  - 5.9 Constraints and shapes
  - 5.10 Lakehouse anchors (option for large internal tables)
  - 5.11 File collections (images, spectra, video)
  - 5.12 External anchor of the package hash
- 6 GMP data layer
  - 6.1 Record classes
  - 6.2 Data domains and profiles
  - 6.3 Wrapping payload standards
  - 6.4 Alignment with ISA-88/95 and Allotrope (informative)
  - 6.5 gmp-record profile: record status and ALCOA+ role mapping
  - 6.6 gmp-record profile: governance block
  - 6.7 Audit-trail linkage
  - 6.8 Decision records rule
  - 6.9 Retention
  - 6.10 Change control
  - 6.11 qc-results profile
  - 6.12 batch-process profile
  - 6.13 AI dataset evidence (Level 3)
  - 6.14 Module C: critical use
  - 6.15 Draft profiles (informative)
  - 6.16 Site code lists
  - 6.17 Use gate (fail-safe)
- 7 Value rules
- 8 Identifiers and pharma vocabularies
  - 8.1 Vocabulary register
  - 8.2 Product and substance identity
  - 8.3 Organisations, sites and trade items
  - 8.4 Units, time, place and catalogue terms
  - 8.5 Site-local identifiers
  - 8.6 Content-derived record IDs
  - 8.7 Data quality, usage and AI terms
  - 8.8 Deliberately excluded
- 9 Provenance and lineage
  - 9.1 Principle
  - 9.2 `provenance.json`
  - 9.3 Field origin and derivation
  - 9.4 Transfer verification
  - 9.5 Exclusions
  - 9.6 Optional OpenLineage serialisation
  - 9.7 Mirrors in other views
- 10 Quality report
  - 10.1 Principle
  - 10.2 Claims
  - 10.3 Recomputation
  - 10.4 Coverage (Level 3)
  - 10.5 Exports and mappings
  - 10.6 Example
- 11 Dataset card
  - 11.1 Form
  - 11.2 Questions under each heading
  - 11.3 Example front matter
- 12 AI-readiness criteria
  - 12.1 Criteria
  - 12.2 Entry points (informative)
- 13 Privacy, confidentiality and access for internal data
  - 13.1 Private conformance mode
  - 13.2 Personal data
  - 13.3 Confidentiality and residency
  - 13.4 QMS pointer resolution
  - 13.5 What leaves the company
  - 13.6 Exchange between companies
  - 13.7 Packages as GMP records
- 14 Versioning
  - 14.1 Specification
  - 14.2 Profiles
  - 14.3 Data
  - 14.4 Crosswalk
- 15 Validator behaviour
  - 15.1 Scope
  - 15.2 Commands and options (reference implementation)
  - 15.3 Determinism, pinning and network
  - 15.4 Results
  - 15.5 Report
  - 15.6 Pointer statuses
  - 15.7 Wording lint
  - 15.8 Traceability of requirements
  - 15.9 Use of the validator at regulated sites (informative)
- Annex A (informative): Regulatory and standards crosswalk
- Annex B (informative): Mapping from ADS-1; Airmid Éireann as reference implementation
- Annex C (informative): References
- Annex D (informative): Inspector question map
- Annex E (informative): Editor's notes, open issues and consultation questions
- Annex F (informative): Requirement verification map (draft requirements.csv)
- Annex G (informative): AI model types and GMP use: selection guide

---

## Foreword

**FW.1 Steward.** This document is prepared and maintained by Priya Life Science, a small Irish life-science publisher, acting as Steward and Editor of the LUSMID specification. Stewardship is to run under a public charter (an outline exists; nothing has been adopted yet) covering mission, scope, decision rules, intellectual property and patents, antitrust, conflicts of interest, liability and transfer. The charter is written so that stewardship can later be handed to a neutral body (FW.6).

**FW.2 Status and numbering.** This text is the consultation draft of the first public release, LUSMID 0.1, and carries the release's number: text version 0.1. Conformance claims name the release (`LUSMID 0.1`, R4-12), never the date of a draft. Working drafts before 11 December 2026 were numbered 0.9; that number is no longer used. Comments are open for at least 60 days from publication, through a public route (GitHub issues and pull requests at https://github.com/priyalifescience/lusmid) and a confidential route (info@priyalifescience.com) whose comments are published in anonymised form only. A table will show what was done with each comment. After 0.1, every normative change gets a comment period of at least 30 days.

**FW.3 Structure.** This consolidated draft holds material that is intended to be split later into four Parts, so that a future formal deliverable can take only the evidence-packaging core:

| Part | Content | Clauses here |
|---|---|---|
| Part 1: Core package and conformance | Package, descriptor, views, value rules, identifiers, provenance, quality report, card, versioning, validator; Levels 1 and 2 core | 4.1-4.5, 5, 7-11, 14, 15 |
| Part 2: GMP record profile | Record status, ALCOA+ role mapping, governance, audit-trail linkage, GMP-decision records, retention, change control | 6.1-6.10 |
| Part 3: AI dataset evidence | Intended use, subgroups, splits, labels, synthetic data, pre-processing, coverage, monitoring, model bindings; critical-use module C; model-type selection guide | 4.6-4.7, 6.13-6.14, Annex G |
| Part 4: Use-case profiles | qc-results, batch-process (normative in 0.1); draft profiles | 6.11, 6.12, 6.15 |

Annexes A to G are informative. Annex H holds the legal notices. Machine-readable schemas (JSON Schema 2020-12, Table Schema, SHACL shapes), `requirements.csv` and the conformance fixtures are in the software repository, not in this text.

**FW.4 Licence and patents (licences decided by the Steward on 15 December 2026; patent commitment still a proposal).**

- **Specification text:** CC BY 4.0. This allows company-internal profiles and reuse by formal standards bodies. The name is protected by the naming policy (FW.7), not by a no-derivatives licence.
- **Credit:** whoever shares or publishes this text, the schemas or the tools, changed or not, credits Priya Life Science as the licences require (CC BY 4.0 section 3(a); Apache License 2.0 section 4) with this line and both links: "LUSMID by Priya Life Science, licensed under CC BY 4.0, provided "as is" without warranty. Web page: https://priyalifescience.com/lusmid. Source: https://github.com/priyalifescience/lusmid". Changes are stated. The software keeps its `LICENSE` and `NOTICE` files. Internal use needs no credit line; organisations that say in public that they use LUSMID are asked to show it. The credit does not suggest approval by the Steward.
- **Patents:** CC BY 4.0 grants no patent rights. Proposal: a written royalty-free patent commitment (non-assertion against full implementations) from the Steward and from every contributor, given together with a Developer Certificate of Origin (DCO) sign-off. Alternative under consideration: the Community Specification License 1.0, whose s.2.1 grants a royalty-free patent licence for implementing draft and approved specifications; the repository says it was developed via the Joint Development Foundation ([Community Specification repository, README and 01-community-specification-license-v1.md](https://github.com/CommunitySpecification/Community_Specification), chk 2026-12-07). Nothing is decided yet.
- **Schemas, SHACL shapes, validator, loaders and reference servers:** Apache-2.0, whose section 3 contains a patent licence ([Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), chk 2026-12-06).
- **Example and synthetic data:** CC0 where the sources allow it.
- **Stored files of other publishers:** each keeps its own licence. The software carries a list of them (`THIRD_PARTY_NOTICES.md`).
- Inbound licence equals outbound licence. DCO sign-off; no copyright assignment.
- Anyone may read, copy, embed, index and process this text with software, including AI tools.
- No fee is ever charged to read, implement, validate or list.

**FW.5 Third-party texts.** This document reproduces no text from other standards:

- The Croissant specification text is licensed CC BY-ND 4.0 ([Croissant repository](https://github.com/mlcommons/croissant), chk 2026-12-06). LUSMID links to it and never copies or modifies it.
- ISO's Online Browsing Platform terms of 18 September 2026 bar AI and machine-learning use of ISO content ([ISO OBP terms](https://www.iso.org/home/store/iso-obp-terms.html), chk 2026-12-06). ISA states that its standards must not be entered into AI tools ([ISA-95 page](https://www.isa.org/standards/isa-95-series-of-standards), chk 2026-12-06). ISPE reserves AI-training rights in the GAMP AI Guide ([ISPE GAMP AI Guide](https://ispe.org/publications/guidance-documents/gamp-guide-artificial-intelligence), chk 2026-12-06). ISO, IEC, ISA, ASTM, ISPE and PDA documents are therefore cited by identifier and clause number only, and are never quoted or summarised here. **Process disclosure:** during the research for this draft (6 December 2026), free publisher previews of ISO/IEC 5259-1, 5259-2, 5259-3, 5259-5, ISO/IEC 42001 and ISO/IEC 8183, and the ISPE GAMP AI Guide table of contents, were text-extracted and read by an AI tool. Those extracts were deleted on 7 December 2026. Every ISO, IEC or ISPE clause number in this text (8.7, 10.2 and Annex A rows A35-A38) is therefore marked "unconfirmed, to be set by a person from a licensed copy". From 7 December 2026, no ISO, IEC, ISA, ASTM, ISPE or PDA text, including free publisher previews and tables of contents, is given to AI tools. Every crosswalk row that cites them (marked † in Annex A) is to be written or confirmed by a person holding a licensed copy, without AI drafting.
- The Data & Trust Alliance Data Provenance Standards are licensed CC BY-SA 4.0 ([D&TA DPS](https://github.com/Data-and-Trust-Alliance/DPS), chk 2026-12-06). Any mapping is by reference only, so that share-alike terms are not triggered.
- The public Allotrope Simple Model repository carries a CC BY-NC 4.0 licence label ([GitLab API record](https://gitlab.com/api/v4/projects/42714196?license=true), chk 2026-12-06). ASM schemas are referenced by URL and never redistributed. A legal reading is needed before any reuse.
- The Pistoia Alliance has published its CMC Process Ontology under the MIT licence ([public repository](https://github.com/Pistoia-Alliance-Inc/Pharmaceutical-CMC-Process-Ontology-Public-Release), chk 2026-12-15; the project page calls the release 1.1.0, the repository text 1.1.1). Version 2.0 is for members only ([project page](https://pistoiaalliance.org/project/cmc-process-ontology/), chk 2026-12-15) and is not used here.

**FW.6 Governance (summary).** The Steward runs a public change process. Each request for comments (RFC) is a GitHub pull request with a sponsor, a working prototype on real data (Airmid Éireann or the synthetic GMP example) and `requirements.csv` rows with fixtures. This follows the Specification Enhancement Proposal pattern of the Model Context Protocol ([MCP SEP guidelines](https://modelcontextprotocol.io/community/sep-guidelines), chk 2026-12-06). Releases use SemVer with dates and leave at least 12 months between deprecating a feature and removing it, as the MCP policy of July 2026 does ([AAIF post, 28 Jul 2026](https://aaif.io/blog/mcp-graduates-to-enterprise-infrastructure-stateless-architecture-formal-governance-and-security), chk 2026-12-06). Each major version carries a long-support statement whose length the Steward sets.

A steering group forms only when at least 3 independent implementers exist, at least 2 of them GMP manufacturers or contract manufacturers. It would have 5-9 organisations from at least 3 EU member states and a Technical Steering Committee of individuals, at most 2 per organisation, the rule Bitol uses ([Bitol TSC](https://github.com/bitol-io/tsc), chk 2026-12-06). After year 1 the Steward holds at most one third of seats. Decisions are by consensus with at least two thirds of members taking part, the pattern of the Data Package Working Group ([Data Package governance](https://datapackage.org/overview/governance/), chk 2026-12-06). A GMP/QA advisory panel reviews every crosswalk and wording change. Antitrust and conflict-of-interest policies apply. Regulators may observe; they are never presented as endorsing the specification.

A later formal deliverable could be a CEN Workshop Agreement (CWA) proposed through NSAI ([NSAI](https://www.nsai.ie/standards/standards-innovation/get-started/), chk 2026-12-06). CEN-CENELEC Guide 29 states that a CWA is not designed to support legislative requirements and excludes safety matters (clause 3). It gives CEN and CENELEC the reproduction rights in a CWA (6.1.2-6.1.3), while experts keep using their own pre-existing works (6.1.4-6.1.5) ([CEN-CENELEC Guide 29, Ed. 3, March 2024](https://boss.cen.eu/media/Guides/CEN-CLC/cenclcguide29.pdf), chk 2026-12-06). A CWA would therefore carry only the evidence-packaging requirements. Annex A and Annex D stay in the open specification.

**FW.7 Naming policy.** Anyone may say `implements LUSMID 0.1, Level N, <profile> (self-checked with lusmid-validate x.y on <date>)` or "compatible with LUSMID", and may use the vocabulary prefix and namespace freely. Nobody, the Steward included, may combine the name with "certified", "compliant", "approved", "GMP-validated" or their translations. Third-party tools carry a notice that they are not affiliated with the Steward, as the open-source converter `allotropy` does for the Allotrope Foundation ([allotropy](https://github.com/Benchling-Open-Source/allotropy), chk 2026-12-06). The model is the Linux Foundation projects trademark policy, which allows accurate referential use and forbids "certified" claims without testing and authorisation ([LF Projects trademark policy](https://lfprojects.org/policies/trademark-policy/), chk 2026-12-06). Any trade mark would be an ordinary word mark that can be assigned to a foundation, never a certification or collective mark. No trade mark has been registered.

**FW.8 Limitation of liability (not reviewed by a lawyer).** Modelled on the limitation-of-liability statement that Guide 29 clause 7 requires in every CWA ([Guide 29](https://boss.cen.eu/media/Guides/CEN-CLC/cenclcguide29.pdf), chk 2026-12-06):

> The Steward and the contributors provide this specification, its schemas and its reference tools as they are, without warranty. They accept no liability for any use of them. Using LUSMID does not transfer any responsibility from the regulated user. A LUSMID self-check report is not a certification, an audit, a validation or a regulatory assessment. Any statement that data, systems or processes meet a law, regulation or guideline is the sole responsibility of whoever makes it.

The full legal notices are in Annex H. They are part of this document.

**FW.9 Neutral text.** No company is named in normative text. Airmid Éireann, the Steward's own public data release, appears only in informative Annex B. Companion documents of the Steward (not published) hold the adoption, cost and governance planning and are not part of this specification.

---

## Introduction

### 0.1 The problem

AI and machine learning are being used or explored in GMP manufacturing for process control, monitoring and fault detection (including predictive maintenance and vision-based checks), and for mining deviation and complaint text. In 2023 FDA noted that few industry standards existed for developing and validating AI models that affect product quality ([FDA discussion paper, AI in Drug Manufacturing, 2023](https://www.fda.gov/media/165743/download), chk 2026-12-06). EMA's reflection paper expects AI use in manufacturing to grow and asks that every data processing step be documented traceably in line with GxP ([EMA reflection paper EMA/CHMP/CVMP/83833/2023, s.2.3.6 and 2.5.1](https://www.ema.europa.eu/en/documents/scientific-guideline/reflection-paper-use-artificial-intelligence-ai-medicinal-product-lifecycle_en.pdf), chk 2026-12-06).

The July 2025 draft of EU GMP Annex 22 sets out concrete expectations for data: an approved intended use describing the input sample space and its subgroups (s.3); representative, verified and justified test data (s.5); test data kept independent of development, under access control and with a record of its use (s.6); retention of test evidence (s.7.4); and input-drift monitoring (s.10.4) ([Annex 22 consultation draft](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-06).

The research for this draft found no openly available standard that packages this evidence at dataset level. Common machine-learning metadata formats describe datasets for loading and cataloguing. The HL7 FHIR Pharmaceutical Quality implementation guide exchanges quality data between companies but has no fields for training and test splits, label provenance or dataset quality ([FHIR PQ IG STU1](https://hl7.org/fhir/uv/pharm-quality/), chk 2026-12-06). Croissant's responsible-AI vocabulary maps no properties to its traceability use case ([Croissant RAI 1.0](https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html), chk 2026-12-06). EU industry associations told EMA in February 2026 that they wanted templates, checklists and proportionate frameworks for small and medium-sized enterprises (SMEs) ([EMA/40804/2026, notes of 4 Feb 2026](https://www.ema.europa.eu/en/documents/minutes/summary-notes-meeting-hma-ema-group-focused-ai-industry-stakeholders-february-2026_en.pdf), chk 2026-12-06).

### 0.2 The approach

- **An envelope, not a new format.** Tables, time series, spectra and images from a LIMS, MES, historian, eQMS, CMMS, vision station or public source stay in open formats that teams already use. LUSMID adds one descriptor, a dataset card, evidence files and automatic checks.
- **One source of truth.** A single Frictionless Data Package v2 descriptor (`datapackage.json`) holds typed schemas, units and the hash of every file. Croissant (for ML loading), ODCS (for enterprise catalogues), DCAT-AP (for portals) and the regulatory crosswalk are generated from it and carry its hash, so drift between them is detected.
- **Two evidence layers.** (a) Evidence carried in the package, which the validator checks mechanically. (b) Hash-bound pointers to evidence that only the site's quality management system (QMS) or IT can hold: SOPs, approvals, audit trails, access logs, validation reports and deviations. LUSMID never claims to be the audit trail, the validated system or the record of approval.
- **Three levels plus a module.** Level 1 Described, Level 2 Traceable, Level 3 Evidence-ready, and a critical-use module (module C) that becomes mandatory when the declared criticality is critical. In 0.1, Level 3 and module C are reported as advice only: the highest level a report confirms is Level 2 (R4-17).
- **Private conformance mode.** Internal data that never leaves the company uses the same files and the same offline checks.
- **A self-check validator.** It is intended to be free and open source (proposed Apache-2.0, FW.4), offline and deterministic. Its dated report states what it confirmed, what it checked for format only and what rests on QMS attestation.

**What a package looks like.** A package is a folder. Its **descriptor**, `datapackage.json`, is a JSON file that lists every file with its type and hash. A trimmed example (5.2 gives the full layout):

```
batch-qc-2026/
  datapackage.json          descriptor: every file, its schema and sha256 (5.3)
  README.md                 dataset card, written by a person (11)
  croissant.json            generated view for ML tools (5.8.1)
  data/qc_results.parquet   a data table
  provenance.json           where the data came from (9, Level 2)
  quality.json              quality claims (10, Level 2)
  evidence/refs.json        pointers to QMS records (5.7, Level 2)
```

### 0.3 Regulatory status when this text was written

- On 15 December 2026 Annex 22 was still the July 2025 consultation draft. EudraLex Volume 4 listed annexes up to Annex 21 only, with Annex 11 and Chapter 4 still in their January 2011 versions; the latest annex change it showed was Annex 19, applicable from 24 September 2026 ([EudraLex Vol. 4](https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en), chk 2026-12-15). The first page of EMA news (items to 15 December 2026) and the PIC/S news page (items to 14 December 2026) carried no Annex 22 item ([EMA news](https://www.ema.europa.eu/en/news), [PIC/S news](https://picscheme.org/en/news), chk 2026-12-15).
- The joint consultation on revised Chapter 4, revised Annex 11 and new Annex 22 ran from 7 July to 7 October 2025 ([consultation page](https://health.ec.europa.eu/consultations/stakeholders-consultation-eudralex-volume-4-good-manufacturing-practice-guidelines-chapter-4-annex_en), chk 2026-12-06).
- Minutes of the HMA-EMA Network Data Steering Group meeting of 16 June 2026 list Annex 22 timing as "publication early 2027", with no application date ([EMA/143308/2026](https://www.ema.europa.eu/en/documents/minutes/minutes-hma-ema-joint-network-data-steering-group-meeting-16-june-2026_en.pdf), chk 2026-12-06).
- In February 2026 EMA expected the final Annex 22 to be published by the end of 2026 ([EMA/40804/2026](https://www.ema.europa.eu/en/documents/minutes/summary-notes-meeting-hma-ema-group-focused-ai-industry-stakeholders-february-2026_en.pdf), chk 2026-12-07); by June the timing was early 2027 (above), so the target has slipped once. The three-year work plan of the GMP/GDP Inspectors Working Group (January 2026 to December 2028) sets "GMP Guide: Annex 22 Artificial Intelligence, Target date Q4 2026", with inspector training for the revised Chapter 4, Annex 11 and Annex 22 "during 2026 - 2028" ([IWG work plan](https://www.ema.europa.eu/en/documents/other/3-year-work-plan-inspectors-working-group_en.pdf), chk 2026-12-11).
- EMA held an Annex 22 workshop on 30 June 2026 (open session) and 1 July 2026 (closed session of the drafting group) ([event page](https://www.ema.europa.eu/en/events/good-manufacturing-practice-multistakeholder-workshop-expert-contributions-artificial-intelligence-guidance-development-annex-22), chk 2026-12-15). Its report (EMA/156789/2026, dated 30 June 2026) records discussion of widening the scope to adaptive, probabilistic and generative models; nothing was decided ([EMA/156789/2026](https://www.ema.europa.eu/en/documents/report/report-multistakeholder-workshop-expert-contributions-artificial-intelligence-guidance-development-annex-22_en.pdf), chk 2026-12-06).

LUSMID 0.x is therefore labelled **aligned to the July 2025 consultation drafts**. The Steward targets a re-mapping release about 6 weeks after any final text appears. That is a target, not a promise.

### 0.4 What conformance means

A conformance claim says that a frozen version of a package passed the checks for a stated level and set of profiles, with a stated validator version, on a stated date. It does not say that the data are correct, fit for any purpose, or that any regulatory expectation has been met. Pointer checks can confirm only that a pointer is well formed, resolves in an offline index, or rests on an attestation (15.6). Deciding whether data are fit for use stays with the subject-matter experts and quality assurance of the regulated user.

### 0.5 Relationship with other work

LUSMID builds on Croissant 1.1 with RAI 1.0, Data Package v2, DCAT-AP 3.0.1, PROV-O, DQV, ODCS 3.2.0 and, optionally, OpenLineage. It relies on, and does not replace, management-system and data-quality standards such as ISO/IEC 42001, the ISO/IEC 5259 series, ISO/IEC 8183, ISO 8000 and the ISPE GAMP guides, all cited by number only.

CEN-CENELEC JTC 21 is developing EN 18229-1 "Datasets" within its AI Act series ([JTC 21 post, 18 Nov 2026](https://jtc21.eu/new-numbers-and-titles-for-european-ai-standards-reveal-a-clearer-architecture/), chk 2026-12-06). DIN lists its work item as covering quality and governance of AI datasets under the planned number prEN 18229-1 ([DIN project page](https://www.din.de/en/getting-involved/standards-committees/nia/projects/wdc-proj:din21:382610989), chk 2026-12-06). That this is the renumbered prEN 18284 is an **unconfirmed inference**. LUSMID will map to EN 18229-1 once it can be read and does not compete with it. Measurement methods for data quality are left to it and to ISO/IEC 5259.

### 0.6 Conventions

- **Keywords.** MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are used as described in RFC 2119 and RFC 8174, and only when written in capitals ([RFC 2119](https://www.rfc-editor.org/rfc/rfc2119.html), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174.html), chk 2026-12-11). If this text is submitted as a CWA draft, the editor will convert them to the verbal forms required by the CEN-CENELEC drafting rules in force at that time.
- **Requirement IDs** take the form `R<clause>-<nn>`, for example R5-04. Each requirement maps to one or more check IDs. `requirements.csv` will list every MUST and SHOULD with its check ID and positive and negative fixtures. No requirement becomes final without a check and a fixture.
- **Check IDs** take the form `P1-…` (core), `P2-…` (gmp-record profile), `P3-…` (AI dataset evidence), `P3C-…` (critical-use module) and `P4-…` (use-case profiles). Severity: **E** = error (the check fails), **W** = warning, **A** = advisory warning that never blocks a level.
- **Notes, examples and editor's notes** are informative. Editor's notes flag a decision taken while drafting or an open issue (Annex E). They will be removed before release.
- **Wording.** Relations to regulatory texts use only "supports evidence for", "partial", "not addressed" or "to be confirmed"; the status of LUSMID is described only as "aligned to the July 2025 consultation drafts". This document and every LUSMID output never say that something complies with, conforms to, or is certified, approved or validated against any regulation.
- **Citations.** Every factual, regulatory, cost or timeline statement carries a link and the date its source was checked, written "chk YYYY-MM-DD". Sources marked chk 2026-12-06 were checked in the research for this draft and not reopened while drafting. Sources marked chk 2026-11-21 come from the ADS-1 research of that date. "URL not opened" marks a reference whose URL was not opened during the research; it is to be verified before publication (Annex E.3).
- **Placeholders.** `<…>` marks a value to be filled in. Every example identifier is fictional.

### 0.7 How to read this document

| Reader | Start with |
|---|---|
| GMP QA and QPs | 0.4, 4.2, 6.5-6.9, Annex A, Annex D |
| Data teams | 4.4-4.5, 5, 7, 9-11 |
| AI vendors and model developers | 4.6-4.7, 6.13-6.14, Annex G |
| Validator implementers | 4.1, 15, Annex F |

Clause 3 defines the terms. Annex E lists the open issues and the questions for consultees.

---

## 1 Scope

### 1.1 What this specification defines

This specification defines:

a) a **package**: a folder of data files and metadata built around one canonical Data Package v2 descriptor;
b) **conformance levels** (Described, Traceable, Evidence-ready) and a **critical-use module** (C);
c) **profiles**, which add requirements for a class of records or a use case;
d) the **required artefacts** and **machine checks** for each level and profile;
e) the **behaviour of a validator** and the content of its report;
f) rules for **conformance claims** and for wording.

### 1.2 Data and users in scope

It applies to data used to analyse, train, tune, test, monitor or operate AI, machine-learning or analytics systems in GMP manufacturing, quality control and supply, and to public life-science reference data. The domains are:

- batch and process records (MES and electronic batch records) and historian and PAT time series;
- spectra;
- QC, LIMS and chromatography data system results;
- stability data;
- deviations and CAPA, including free text;
- equipment and maintenance (CMMS) data;
- visual-inspection images and video;
- supplier raw-material data;
- public and reference data (registers, approvals, shortages, trials).

The intended users are manufacturers, contract manufacturers and contract laboratories, biotechs, their raw-material and equipment suppliers, AI vendors supplying models to a regulated user, and public data publishers. The same files and checks apply to internal (never published) data and to public data.

### 1.3 Two evidence layers

a) **Package-carried evidence** (descriptors, hashes, splits, labels, exclusions, provenance, coverage) is checked mechanically by the validator.
b) **QMS-held evidence** (SOPs, approvals, e-signatures, audit trails, access logs, validation reports, deviations, change controls) is referenced through pointer objects (5.7). The validator checks that pointers are present, well formed, hash-bound where a hash is given, and resolvable where an index is supplied. It cannot check the content behind them, and its report says so.

### 1.4 Out of scope

- **Payload formats.** Allotrope ASM, MESA B2MML/BatchML, the HL7 FHIR Pharmaceutical Quality IG, ASTM E3077 and GS1 EPCIS are wrapped and referenced by identifier, never redefined (6.3).
- **Model development and validation methods,** metrics, acceptance criteria and statistical adequacy. LUSMID records what the subject-matter expert (SME) and QA decided; it does not decide.
- **QMS processes,** computerised-system validation, access control, audit trails and archives. LUSMID points to them and checks the pointers.
- **Management-system and quality-model standards.** ISO/IEC 42001, ISO/IEC 5259-3, ISO 8000-61, GAMP 5 and the GAMP AI Guide are relied on, not replaced. Quality measurement methods are left to ISO/IEC 5259-2 and the future EN 18229-1.
- **Product and patient safety decisions.**
- **Legal classification** under the EU AI Act, any presumption of conformity, and any certification scheme.
- **Any claim** that data or tools are compliant, certified, approved or GMP-validated.

### 1.5 Design rules

1. **No new container format.** Every artefact is one of three things: a Data Package resource (Parquet or CSV with a Table Schema, or a file in its original capture format), a JSON or JSONL file with a published JSON Schema 2020-12, or a view generated from the canonical descriptor.
2. **No lossy conversion.** A static extract of a dynamic record is labelled `derived_extract` and points to the system of record. A table delivered only as PDF or as an image does not conform. This follows PIC/S PI 041-1 7.7, MHRA 6.7 and FDA's 2018 data-integrity Q&A (Annex A).
3. **Individual user IDs, never names or roles.** In private conformance mode (`access` = `internal`), actor fields MAY hold the system-of-record user ID unchanged. Pseudonymisation is REQUIRED when a package leaves the regulated user's control (13.5, 13.6). A pseudonymised table is a derived extract, never an original or true copy (R6-05a), and the identity map is a GMP record kept as long as the packages that use it (R13-05a).
4. **Every regulatory reference is version-pinned** in a crosswalk identifier. Relations to regulatory texts use only "supports evidence for", "partial", "not addressed" or "to be confirmed"; the status of LUSMID is described only as "aligned to the July 2025 consultation drafts".
5. **The regulated user keeps full responsibility.** The draft Annex 11 (s.7.1) and draft Chapter 4 (s.4.24) both place responsibility with the regulated user (Annex A). Every validator report says so.

---

## 2 Normative references

The documents below are referred to in such a way that some or all of their content forms requirements of this document. For dated references only the edition cited applies. Only documents that anyone can read free of charge are normative references. Documents cited by number only (ISO, IEC, ISA, ASTM, ISPE, PDA) are listed in Annex C and are never normative here.

| Reference | Edition / status | Location |
|---|---|---|
| MLCommons Croissant Format Specification | 1.1, published 2026-01-29; text CC BY-ND 4.0 (linked, never copied) | [croissant-spec-1.1](https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html), chk 2026-12-06 |
| Croissant RAI (Responsible AI) vocabulary | 1.0, 2024-03-06 | [croissant-rai-spec](https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html), chk 2026-12-06 |
| Data Package standard, including Table Schema | v2.0 (OKFN release announced 2024-06-26); extensions page updated 2026-08-25 | [Data Package](https://datapackage.org/standard/data-package/) and [Table Schema](https://datapackage.org/standard/table-schema/), chk 2026-11-21; [extensions](https://datapackage.org/standard/extensions/), chk 2026-12-06 |
| DCAT-AP | 3.0.1, SEMIC Recommendation 2025-10-27 | [DCAT-AP 3.0.1](https://semiceu.github.io/DCAT-AP/releases/3.0.1/), chk 2026-12-06 |
| W3C PROV-O | W3C Recommendation, 30 April 2013 | [PROV-O](https://www.w3.org/TR/prov-o/), chk 2026-12-06 |
| W3C Data Quality Vocabulary (DQV) | W3C Working Group Note, 15 December 2016 | [DQV](https://www.w3.org/TR/vocab-dqv/), chk 2026-12-06 |
| Open Data Contract Standard (ODCS) | v3.2.0, released 2026-09-08, Apache-2.0 | [ODCS repository](https://github.com/bitol-io/open-data-contract-standard), chk 2026-12-06 |
| EMA Data Quality Framework for EU medicines regulation | EMA/326985/2023, adopted by CHMP 30 October 2023 (dimension names only) | [EMA DQF](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/data-quality-framework-eu-medicines-regulation_en.pdf), chk 2026-12-06 |
| JSON Schema | Draft 2020-12 | [json-schema.org](https://json-schema.org/draft/2020-12), chk 2026-12-11 |
| JSON-LD | 1.1 (W3C Recommendation) | [W3C JSON-LD 1.1](https://www.w3.org/TR/json-ld11/), chk 2026-12-11 |
| W3C SHACL | W3C Recommendation | [W3C SHACL](https://www.w3.org/TR/shacl/), chk 2026-12-11 |
| RFC 2119 and RFC 8174 | Requirement keywords | [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119.html), [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174.html), chk 2026-12-11 |
| RFC 3339 | Date and time on the Internet | [RFC 3339](https://www.rfc-editor.org/rfc/rfc3339.html), chk 2026-12-11 |
| RFC 4180 | CSV format | [RFC 4180](https://www.rfc-editor.org/rfc/rfc4180.html), chk 2026-12-11 |
| RFC 8785 | JSON Canonicalization Scheme (JCS) | [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html), chk 2026-12-11 |
| SPDX License List | Current list | [spdx.org/licenses](https://spdx.org/licenses/), chk 2026-12-11 |
| UCUM | Unified Code for Units of Measure | [ucum.org](https://ucum.org/), chk 2026-12-11 |
| EU Publications Office authority tables | Access rights, file type, frequency, data theme, country, language, licence | Base URI `http://publications.europa.eu/resource/authority/`, chk 2026-11-21 (ADS-1 research) |
| Apache Parquet file format | Current format specification | [Parquet file format](https://parquet.apache.org/docs/file-format/), chk 2026-12-11 (reachability only) |

> Note: RFC 8785 writes every JSON number as an IEEE 754 double. An integer above 2^53 in magnitude can therefore change when the descriptor is canonicalised (for example 9007199254740993 is hashed as 9007199254740992), and an integer outside the double range has no canonical form, so P1-HASH-01 fails it. Values of that size, such as long system identifiers, are written as strings (R5-08a, R7-09).

**Code lists.** This document uses the code values of ISO 4217 (currency), ISO 3166-1 alpha-2 (country) and ISO 639-1 (language) as published by their maintenance agencies. It uses the codes only and requires no access to the ISO texts (Editor's note E.1.5).

---

## 3 Terms and definitions

Definitions are written for this document. Where a term comes from a regulatory text, the source is named. No definition is copied from an ISO, IEC, ISA, ASTM, ISPE or PDA document.

**3.1 package.** A folder containing data files, a canonical descriptor and the other artefacts required by the claimed level and profiles.

**3.2 canonical descriptor.** The package's `datapackage.json`. It is the single source of truth for schemas, units, licences, file list and hashes, and every generated view is derived from it.

**3.3 resource.** A file listed in the canonical descriptor, with its path, size in bytes and sha256 hash.

**3.4 generated view.** A file produced from the canonical descriptor by a tool (for example `croissant.json`, `odcs.yaml`, `dcat.jsonld`, `crosswalk.json`, `dictionary.csv`). It carries, or can be regenerated to check, the canonical hash.

**3.5 canonical hash (package hash).** The sha256 of the canonicalised descriptor, computed as set out in 5.3.

**3.6 profile.** A named set of additional requirements for a record class or use case, identified as `lusmid:<name>/<version>`, for example `lusmid:gmp-record/0.1`.

**3.7 level.** One of Level 1 (Described), Level 2 (Traceable) or Level 3 (Evidence-ready). Levels are cumulative.

**3.8 critical-use module (module C).** The additional artefacts and checks required when the intended use is declared critical. A claim with it reads "Level 3+C".

**3.9 regulated user.** The legal entity responsible under GMP for the activity the data supports. Draft Annex 11 s.7.1 and draft Chapter 4 s.4.24 place responsibility with the regulated user (Annex A).

**3.10 system of record.** The computerised system that holds the original record (for example a LIMS, MES, historian or eQMS), or, for paper originals, the document-control location of the paper record (R6-05b).

**3.10a original medium.** The medium of the original record: `electronic`, `paper` or `hybrid` (part paper, part electronic, as in the hybrid systems of draft Chapter 4 s.4.82-4.85).

**3.11 record status.** One of: **original** (the record as held in the system of record), **true copy** (a copy made under a declared true-copy procedure that keeps all content, meaning and metadata), or **derived extract** (any other extract, including a static export of dynamic data, any pseudonymised or redacted table, and any table captured from paper).

**3.12 pointer.** A structured reference (5.7) to evidence held outside the package, typically in the QMS.

**3.13 pointer status.** The validator's finding for a pointer: **format-only** (well formed, not looked up, or not found in the index), **resolved** (found in the offline QMS index or by a site resolver plug-in, with matching system, document ID, version and hashes), **mismatch** (found in the index, but its details or hashes differ: checked and wrong), or **attested, not resolvable offline** (15.6).

**3.14 GMP-decision record.** An evidence file or pointer that records a GMP decision (GMP scope, criticality, intended use, exclusions, label verification, custody attestation, test-plan reference). In LUSMID it is an index of a master document held in the QMS, bound to it in both directions by sha256 (6.8).

**3.15 ALCOA+ role mapping.** A declaration that maps existing columns (or package-level constants) to the data-integrity roles in 6.5, without renaming or converting the columns.

**3.16 ALCOA attribute vocabulary.** The attributes attributable, legible, contemporaneous, original, accurate, complete, consistent, enduring, available and traceable. It covers ALCOA+ as used in the draft Annex 11, PIC/S PI 041-1, WHO and MHRA, and ALCOA++ with "traceable" as used in the draft Chapter 4 (Annex A).

**3.17 pseudonymous user ID.** An identifier for an individual person that is not their name or e-mail address and that resolves to the person only through an identity map held in the QMS (R13-05a). It is assigned from an identity register, never from a truncated hash. The validator tests it as an individual ID (5.5) that matches `lusmid.actor_id_pattern` and does not look like an e-mail address or a personal name.

**3.18 split.** The assignment of records to **train**, **tune** or **test**, or to unused or excluded.

**3.19 tune data.** Data used during development to select or adjust a model. The Annex 22 draft calls it the validation dataset; FDA's January 2025 draft guidance calls it tuning data (Annex A). In LUSMID the word "validation" is never used for a split; it is kept for GMP validation.

**3.20 split unit.** The level at which records are kept together when splitting: record, batch, lot, product, site or physical object.

**3.21 physical object.** A physical item (for example a vial, container or test piece) whose images or measurements form records. Annex 22 draft s.6.4 addresses reuse of physical test objects.

**3.22 subgroup.** A declared part of the input sample space (for example a decision output, site or equipment, material or product, defect type or severity) for which coverage and test size are recorded. The term follows Annex 22 draft s.3.2.

**3.23 input sample space.** The description of the inputs a model is intended to handle, including common and rare variations, limitations and possibly erroneous or biased inputs (Annex 22 draft s.3.1).

**3.24 context of use; question of interest.** The terms FDA's January 2025 draft guidance uses for the specific role and scope of a model and the question it addresses (Annex A).

**3.25 criticality.** The declared class of an AI use, `critical` or `non_critical`, recorded with a pointer to the QA scope decision. Under the Annex 22 draft a critical application has direct impact on patient safety, product quality or data integrity.

**3.26 model class.** One of `static_deterministic`, `dynamic`, `probabilistic` or `generative`. `static_deterministic`: a frozen model whose parameters are finally set and which gives identical outputs for identical inputs (Annex 22 draft s.1 and glossary). `dynamic`: a model that learns or adapts during use by incorporating new data. `probabilistic`: a model that may give different outputs for identical inputs. `generative`: generative AI, including large language models. A class is declared per model component (3.42). When more than one applies to a component, its class is the first in this order that applies: `generative`, `dynamic`, `probabilistic`, `static_deterministic`.

**3.26a model family.** The kind of model or algorithm behind a model component (3.42), from the closed list in Table 6.13.1-A. It says how the model works; the model class (3.26) says how it behaves in use. Annex G (informative) explains the list.

**3.27 development package; sealed test package.** For module C, the package holding train and tune data only, and the separate package holding test data that exists only in the controlled repository. Both are bound to the same split hash.

**3.28 usage log.** The record of each use of the test data: when, for what purpose, which model and version, and by whom. The authoritative log is the controlled repository's.

**3.29 human in the loop.** An operating arrangement in which a qualified person reviews AI output and takes the decision.

**3.30 synthetic record.** A record or label produced by a generator (including generative AI or simulation) rather than captured from the process.

**3.31 quality claim.** A statement in `quality.json` that a stated part of the data meets a stated target by a stated method, with its result, evidence, date and checker (10.2).

**3.32 data quality dimension.** One of the five dimensions of the EMA Data Quality Framework: reliability, extensiveness, coherence, timeliness and relevance ([EMA DQF s.6.1-6.5](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/data-quality-framework-eu-medicines-regulation_en.pdf), chk 2026-12-06).

**3.33 frozen version; live copy.** A frozen version (`lusmid.frozen` = `true`) never changes after release and carries hashes for all files and `lusmid.package_hash`. A live copy (`lusmid.frozen` = `false`) may change and may omit `bytes` and `hash`. Conformance claims attach only to frozen versions (R4-04).

**3.34 lakehouse anchor.** An immutable table snapshot reference (an Iceberg snapshot ID, or a Delta table version plus table UUID) used to bind large internal tables instead of per-file hashes (5.10).

**3.35 private conformance mode.** Use of LUSMID on internal data with no publication, no network access by the validator and no indexing by third parties (Clause 13).

**3.36 regulatory baseline (crosswalk ID).** A pinned identifier of the set of regulatory and standards document versions a package maps to, for example `xw-2026.12-a22draft2025-07`.

**3.37 self-check report.** The validator's output (`conformance_report.json` and `.html`). It is not a certification.

**3.38 data criticality; data risk.** Classes recording how much a dataset matters to GMP decisions and how vulnerable it is, set on the site's own scale. PIC/S PI 041-1 s.5.4-5.5 and draft Chapter 4 s.4.13 use these concepts (Annex A).

**3.39 raw data; derived data.** Raw data are as captured or as held by the system of record. Derived data result from a processing step recorded in provenance.

**3.40 exclusion.** A record removed or not used, recorded in `exclusions.csv` with its reason and decision.

**3.41 site code list; starter list.** A versioned, site-defined list of codes (for example defect classes), and a shared LUSMID list that site lists can map to (6.16).

**3.42 model component; component role.** One model in an AI use, declared in `intended_use.json` `model_components` with its model family (3.26a), model class (3.26) and role. Its role is `decision` when its output decides or directly drives a GMP action, and `assist` when it drafts, ranks or flags and a person or a decision component makes the call (R6-25, R6-25d).

**3.43 package set.** A development package and a sealed test package made by `lusmid seal` from one package and bound to the same `split.json` (R4-19).

**3.44 sealed hash.** The canonical hash of a sealed test package, calculated as if the test-run outputs `evidence/test_usage_log.csv` and `evidence/predictions.parquet` were not there. It fixes the test data at the moment of sealing (R4-19, R5-08).

**3.45 custody run.** A validator run of the development package of a package set with `--custody-env` naming the sealed test package, in which the P3C checks reach both members (4.7, 15.2).

**3.46 dataset role.** What a package holds for an AI use: `development`, `test`, `monitoring` or `full`, declared in `lusmid.dataset_role` (R4-18).

**3.47 decision file.** An evidence file that records a GMP decision and is bound in both directions to its approved master record (R6-13).

**3.48 split table.** A data table whose records are assigned to splits in `evidence/splits.csv` (6.13.3).

**3.49 QMS index.** The site's offline export `qms_index.csv`, against which the validator resolves pointers, with its companion metadata file (R13-10, R13-10a).

**3.50 individual ID; system ID.** An actor value that identifies one person (3.17) and is not a declared system ID; and the ID of a provenance agent of kind `system`, or of an actor role declared with `actor_kind` = `system` (5.5).

**3.51 pre-release run; release-verification run.** A validator run before QA release, which writes its report into the package, and a run with `--verify-release` after release, which writes its report outside the frozen package (R6-14).

**3.52 external anchor.** A controlled record outside the package that cites the package hash: normally the QA release pointer, or a declared detached signature or DOI record (5.12, R5-38).

**3.53 report content hash.** The sha256 of the conformance report's content without its volatile fields, written `report_content_sha256` and bound by the QA release (6.8, R15-08a).

**3.54 aggregate step.** A pre-processing step that learns anything from the data, such as normalisation, scaling, PCA or mean imputation (R6-29).

**3.55 first acceptance-test use.** The earliest recorded use of the test data for acceptance testing, from the usage log or `evidence/test_events.csv` (R6-45a).

**3.56 level note.** A statement in the report that explains a cap, an unresolved pointer, a missing check or another limit on the confirmed level (15.4, 15.5).

**3.57 advisory.** A finding of severity A, reported for information; it never blocks a level (0.6).

**Abbreviations.** CDS chromatography data system; CI continuous integration; CMMS computerised maintenance management system; CSV comma-separated values; in "IT/CSV" (4.2), computerised system validation; EBR electronic batch record; eQMS electronic quality management system; HITL human in the loop; LIMS laboratory information management system; MES manufacturing execution system; PAT process analytical technology; QMS quality management system; SME subject matter expert (in 0.1, "SMEs" means small and medium-sized enterprises, as the cited source writes).

---

## 4 Conformance: levels, profiles, required artefacts and machine checks

### 4.1 Conformance targets

- A **package** conforms at a level for a set of profiles when every check that applies to that level and those profiles returns pass, warning, advisory or n/a-justified, and none returns fail or `not-run` for a missing input (R4-01a). Under `--strict` a warning also blocks the level (15.2).
- A **validator** conforms when it behaves as set out in Clause 15.
- A **conformance claim** conforms when it follows 4.9.

Package conformance covers only the requirements whose verification in Annex F is a machine check or a manual QA checklist item. Steward obligations and site processes are listed in 4.10; they matter, but a validator cannot check them and they are outside package conformance.

**R4-01** (MUST) A package declares `lusmid.level_claimed` and `lusmid.profiles` (5.4). The validator confirms the claimed level or downgrades it to the highest level whose checks all pass. It never upgrades a claim.

**R4-01a** (MUST, for validators) A level is confirmed only when every check that the level's table lists (4.4 to 4.6, and 4.7 for 3+C) ran in this validator build and none of them blocks. Check results block as follows:

| Result | Blocks the level? |
|---|---|
| `fail` | Yes |
| `warn` | Only under `--strict` |
| `pass` (including "nothing to check", 4.8), `advisory`, `n/a-justified` | No |
| `not-run` because the check is outside the package's scope (4.3, R4-18): the reason begins "not in scope" (R15-05) | No, never |
| `not-run` because the check is above the claimed level: the reason begins "outside claimed level" (R15-05) | No |
| `not-run` because an input is missing (R15-05), or after an internal error (exit code 3, R15-06) | Yes, for every level that includes the check |
| `not-run` of P2-REL-01 with the reason "pre-release" (R6-14) | No |
| `not-run` of P3-LEAK-01 in a `development` package: the reason begins "development package" (R4-18) | No |
| A check of the level that this build does not implement | Yes; the report names it |

**R4-02** (MUST) Levels are cumulative. A Level 3 package meets every Level 1 and Level 2 requirement that applies to its profiles.

**R4-03** (MUST) Module C is present whenever `intended_use.criticality` is `critical`. It MAY be present otherwise. If `criticality` is declared `critical` and module C is absent, the confirmed level is capped at 2 and the report says why. A missing or unreadable `criticality` does not trigger the cap. R4-16 and R6-25b treat it as critical for check severities, for R4-09 and R4-11, and for P3-INT-03.

**R4-04** (MUST) Conformance claims attach only to frozen versions. A live copy (`lusmid.frozen` = `false`) MAY omit hashes (Croissant `isLiveDataset`). Its claim then refers to the latest frozen version. The validator still reports the level it confirms for the live copy, with a note that the claim refers to the latest frozen version.

**Fixtures for the conformance suite (R15-13).** A negative fixture shows one broken rule. For checks that cannot fail on their own, the suite uses these forms:

| Check kind | Negative fixture |
|---|---|
| A check whose findings are warnings only (for example P2-MAN-01, P2-GOV-02, P3-LEAK-01) | A package on which the check warns, run with `--strict` so that the warning blocks the level |
| An advisory (P2-ANC-01 outside `gmp_record`) | A package on which the check gives the advisory |
| A row whose severity R4-16 lowers (P3-SPL-04, P3-SPL-05, P3-LAB-01) | A critical package in which only that check fails. `level3.would_confirm` is then false for this check and also because of the R4-03 cap. The non-critical W form is shown by unit tests, not by a fixture |
| P3-INT-03 | A critical package with one `decision` component of class `dynamic`, with an `annex22_scope_ref` that is listed and resolves, so that the fixture shows the pointer does not clear the failure. `level3.would_confirm` is false. Fixture pending: the fixture of the 0.1 reference build still shows an earlier advisory form |
| P3-INT-04 | A non-critical package with one component {`generative_llm`, `generative`, `assist`} and `human_in_the_loop.declared` = `false` |
| P3-INT-05 | A non-critical package with one component {`generative_llm`, `static_deterministic`, `decision`}; and a mixed declaration: {`ml_classical`, `static_deterministic`, `decision`} with {`generative_llm`, `static_deterministic`, `assist`} |
| P2-ANC-01 (fail) | An `outside_gmp` `gmp_record` package run with `--verify-release`. In an `in_gmp` package P2-ANC-01 fails only together with P2-REL-01, and the suite allows that co-failure |
| P3-SUB-01 | A subgroup with no marked column. The suite allows the co-failures it causes: P3-COV-01 fails, and P3-SPL-04 gives a finding at its R4-16 severity (W for a non-critical package). It is the only Level 3 co-failure known in 0.1 |

### 4.2 Levels at a glance

| Level | Name | What it adds | Typical users | Effort (design estimate, untested; to be measured in pilots) |
|---|---|---|---|---|
| 1 | Described | Typed data, canonical descriptor, hashes, human-written card, generated Croissant | Every data team, AI team and public publisher; the entry point | 0.5-1 day for a first dataset once `lusmid` 0.1 ships, then minutes per dataset; for `gmp_record` add the lead time of a QA scope decision |
| 2 | Traceable | Provenance to the system of record, lineage, transfer reconciliation, exclusions, quality claims, pointers; for GMP records: ALCOA+ role mapping, governance, audit-trail and retention pointers | GMP data teams; sponsor-CDMO and supplier exchange; provenance-grade public data | 2-6 weeks for a first GMP data product, then mostly automatic regeneration |
| 3 | Evidence-ready | Intended use, subgroups, leakage-checked splits, verified labels, synthetic flags, pre-specified pre-processing, coverage, drift baselines, model bindings | Any dataset used to train, tune, test or monitor a model that touches GMP; AI vendors | 1-2 weeks per AI use case, mostly SME and labelling time |
| 3+C | Evidence-ready, critical use | Sealed test package, custody, usage log, hash-bound test plan, predictions, change triggers, test-evidence retention, supplier evidence | Critical GMP AI applications; supplier models used in them | 2-6 weeks, depending on how fast QMS and IT supply pointers |
| — | Site enablement (once per site) | Authoring, approving and training on the SOPs (LUSMID adoption kit: companion document, not yet published) through document control; qualifying the tooling; building the `qms_index.csv` export interface; setting up the identity map and the custody repository | QA, IT/CSV, data owners | Design estimate only, unmeasured: no figure until pilots measure it. The per-package figures above assume enablement is complete |

Proportionality: requirements grow with the risk of the use, in the spirit of ICH Q9, to which the EMA reflection paper points for manufacturing pending revised GMP texts ([EMA reflection paper s.2.3.6](https://www.ema.europa.eu/en/documents/scientific-guideline/reflection-paper-use-artificial-intelligence-ai-medicinal-product-lifecycle_en.pdf), chk 2026-12-06).

### 4.3 Profiles

| Profile ID | Status in 0.1 | Applies when | Checks apply from |
|---|---|---|---|
| `lusmid:public-reference/0.1` | Normative | `record_class` = `public_reference`. Declaring the profile is optional: the checks are selected by `record_class` (table below) | Level 1; at Level 2 the checks named for `public_reference` in the table below; at Level 3 the P3 checks under R4-16 and R4-18; the master MAY be a published, hash-bound decision record instead of a QMS pointer (R4-16) |
| `lusmid:gmp-record/0.1` | Normative | MUST be declared when `record_class` = `gmp_record` (P1-DP-01) | P2-REC-01 (including the scope decision), P2-PII-01 and P2-PII-02 from Level 1; all other P2 checks from Level 2 |
| `lusmid:qc-results/0.1` | Normative | QC, LIMS or CDS results | Level 2 (P4-QC-01, P4-QC-02) |
| `lusmid:batch-process/0.1` | Normative | Batch, MES/EBR, historian or PAT process data | Level 2 (P4-BAT-01) |
| `lusmid:stability/0.1`, `lusmid:deviation-text/0.1`, `lusmid:equipment/0.1`, `lusmid:pat-spectra/0.1`, `lusmid:vi-images/0.1`, `lusmid:adaptive/0.1`, `lusmid:genai-io/0.1` | Draft (informative) | May be declared for trial use; their checks report as advisory | n/a |
| `lusmid:ai-act/0.1` | Draft (informative) mapping profile | Generates AI Act rows into `crosswalk.json`; adds no checks | n/a |

**Checks in scope by record class.** Level 1 checks run on every package; their own "Applies to" column (4.4) decides whether their subject exists. From Level 2, the validator selects checks by `record_class`, then by the "Applies to" column of 4.5:

| `record_class` | Level 2 checks in scope | Level 3 checks in scope |
|---|---|---|
| `gmp_record` | All 34 Level 2 checks of 4.5, each subject to its "Applies to" column | Every P3 check, by dataset role (R4-18) |
| `public_reference` | Exactly P1-PRV-01, P1-LIN-01, P1-XFR-01, P1-EXC-01, P1-QUA-01, P1-QUA-02, P1-DIC-01, P1-CAT-01, P1-REF-01, P1-VER-01 and P2-ANC-01. No ODCS, snapshot, P2 (other than P2-ANC-01) or P4 check | Every P3 check, by dataset role (R4-18) |
| `research`, or a class the profile does not know (P1-DP-01 reports it) | Every P1 check that its "Applies to" column allows (for example P1-CAT-01 only when `access` = `public`; P1-LIN-02, P1-REF-02 and P1-REF-03 never, as they apply to `gmp_record`); no P2 check; the P4 checks of any use-case profile the package declares | Every P3 check, by dataset role (R4-18) |

At Level 3, R4-18 decides which P3 checks are in scope for the package's dataset role. P3-HIT-01 is in scope only when `human_in_the_loop.declared` is `true` in `evidence/intended_use.json`, whatever the role. P3-SYN-02 is in scope for every record class; its own subject limits it to `gmp_record` data tables (4.8). A check outside this scope is reported `not-run` with a reason that begins "not in scope" (R15-05) and never blocks a level (R4-01a).

**R4-05** (MUST) A package with `record_class` = `research` uses the core (P1) checks and the P4 checks of the profiles it declares, and, at Level 3, the P3 checks under R4-16 and R4-18; P2 checks do not apply. A public research package MAY declare `lusmid:public-reference/0.1`; the declaration does not change which checks run.

**R4-06** (MUST) The report of a `public_reference` package at Level 2 states that the data are not GMP records. The report of a `public_reference` package at Level 3 also states that its test set is public and has no independence controls of the kind described in Annex 22 draft s.6.2.

**R4-06a** (MUST) Every report of a Level 3 claim, and of a 3+C claim without module C, says: "The test split was distributed with the development data; no evidence of access independence is provided." (Module C is checked only for a 3+C claim.) A 3+C report on a member of a package set (R4-19) says instead: "This package is one member of a package set; module C evidence is in the development package's custody run."

**R4-07** (MUST NOT) A package with `record_class` = `public_reference` does not declare `lusmid:gmp-record/0.1` or module C, and its card makes no ALCOA+, GMP-record or Annex 22 claim.

**R4-08** (MUST) A package exchanged between a sponsor and a contract manufacturer as GMP data uses `gmp-record` + `batch-process` and/or `qc-results` at Level 2, with `access` = `restricted`. The receiving site re-runs the LUSMID self-check; that does not replace its own evaluation of the provider's data-integrity controls (13.6). This is a package type, not a separate profile.

**Access and licence.** `lusmid.access` states how this copy of the package is distributed: it selects the catalogue view (L2-6), the residency and external-LLM rules (P1-LIC-01) and the anchor wording (P2-ANC-01). The licence states the terms of use. They are independent: no pair of access value and licence is refused in 0.1, so an internal or restricted copy may carry an open licence (for example a fictional example exchanged in the R4-08 format). The card's Distribution section explains such a pair.

### 4.4 Level 1: Described

**Required artefacts**

| # | Artefact | Clause | Notes |
|---|---|---|---|
| L1-1 | Data files in allowed formats | 5.2, 7 | Parquet recommended; CSV allowed (RFC 4180, UTF-8, declared dialect); JSON/JSONL for nested data; images and spectra in original capture format under a FileSet folder (5.11). A table supplied only as PDF or image does not conform. The allowed list is below |
| L1-2 | `datapackage.json` (canonical descriptor) | 5.3 | Data Package v2 with `$schema` pointing to the LUSMID profile; one typed Table Schema per table; every file listed with bytes and sha256. Drafted by `lusmid init <SOURCE>` from CSV or Parquet (ODCS and SQL DDL input planned, 15.2) |
| L1-3 | `lusmid` package block | 5.4 | Including `residency` and `external_llm_allowed` when access is not public |
| L1-4 | `README.md` dataset card | 11 | Written by a person; tools generate only the skeleton |
| L1-5 | `croissant.json` | 5.8.1 | Generated; Croissant 1.1 + RAI 1.0; carries the canonical hash |
| L1-6 | For `gmp_record` only: `record_status` and `originalMedium` per table, `system_of_record` pointer, true-copy procedure pointer where applicable; individual actor IDs matching `actor_id_pattern`; `governance.gmp_scope_decision` with a listed `approval` pointer in `evidence/refs.json` that carries `sha256` (resolved when a QMS index is given) | 6.5, 6.6 | Applies from Level 1 |
| L1-7 | Optional views: `dictionary.csv` (required from Level 2), `SHA256SUMS` | 5.8 | |

**Allowed media types (P1-FMT-01).** The list ships with each release as `media_types.json`, a starter list that later releases may extend. A file is matched by its extension, or by its exact name.

| Class | Extensions or names | Where allowed |
|---|---|---|
| table | `.parquet`, `.csv` | Anywhere; tables under `data/` (R5-02) |
| structured | `.json`, `.jsonl`, `.jsonld`, `.yaml`, `.yml` | Anywhere; may hold a table (`type: "table"`) |
| text | `.md`, `.txt`, `.svg`, `.html`; the exact names `SHA256SUMS` and `conformance_report.json.sha256` | Anywhere |
| capture | `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.dcm`, `.jdx`, `.dx`, `.spc`, `.mzml` | Under a FileSet folder (5.11) or as evidence; never under `data/` |
| document | `.pdf` | As evidence or under a FileSet folder (for example a cited procedure or a scanned original); never under `data/` |

A PDF or image under `data/` fails, whatever its `lusmid:role`, because `data/` holds tables. A resource with role `data` in a capture or document format fails wherever it sits. The terms file named by a `LicenseRef-` licence (`path`) is allowed whatever its name, so a bare `LICENSE` file without an extension passes.

**Machine checks**

| Check | Applies to | The validator verifies | Sev. |
|---|---|---|---|
| P1-LAY-01 | all | `datapackage.json` and `README.md` are at the package root, and every file named in 5.2 that is present uses exactly that name and location. The names bind only at the package root and, for the evidence files, under `evidence/`; data tables live under `data/` and code lists under `codelists/` (R5-01, R5-02) | E |
| P1-DP-01 | all | `datapackage.json` validates against the LUSMID profile JSON Schema, which includes the Data Package v2 profile through `allOf`; every boolean field declares `trueValues: ["true"]` and `falseValues: ["false"]` (R7-08) | E |
| P1-DP-02 | tables | Every table's values meet the Table Schema v2 rules declared for it: field types and formats, constraints, `categories`, `primaryKey` non-null and unique, and `foreignKeys` inside the package ([Table Schema v2](https://datapackage.org/standard/table-schema/), chk 2026-12-07). Parquet tables are checked against the same rules (reference implementation: 15.2 note). Date-times without an offset are left to P1-TIME-01 (R7-04). Numbers use the ASCII digits `0` to `9` only (R7-05) | E |
| P1-DP-03 | tables | Every field has a `type` and a `description` (E). An identifier (R7-09: a field with `lusmid:vocabulary` or its alias `x_vocabulary`, or whose name ends in `_id`, `_code`, `_no` or `_number`, any case) typed other than `string` fails (E). Any other `string` field whose non-empty values all parse as integer, number, date or boolean raises a warning (W); raw local-time strings with `lusmid:timezoneAssumed` are exempt (R7-04a), and no number type is suggested for the `version` column of a code list (R6-51), a column of a primary, unique or foreign key, or a column whose name is or ends in `id`, `code`, `batch`, `lot`, `serial` or `campaign` (R7-09). An `integer` or `number` field with a value that starts with 0, such as `016395`, raises a warning (W), because it is most likely a code | E/W |
| P1-ROLE-01 | all | Every resource carries a valid `lusmid:role` (R5-06); `README.md` has role `card` | E |
| P1-UNIT-01 | tables | Every field of type `number` or `integer` declares `lusmid:unit` (UCUM; `1` for dimensionless) or, for money, `lusmid:currency`. A measurement without a unit fails (E). A currency is an ISO 4217 code from the list shipped with the release; a withdrawn code warns (W), as it is right only for historical values. A unit is read against the UCUM grammar and the UCUM unit table shipped with the release; a code that does not exist fails (E). Text inside braces is not judged. The ADS-1 aliases `x_unit` and `x_currency` are accepted with a warning (R5-10) | E/W |
| P1-TIME-01 | tables | Date fields use the RFC 3339 full-date form; fields typed `datetime` hold RFC 3339 values with an offset, and a Parquet timestamp column typed `datetime` carries a time zone. A source local time without an offset is allowed only as a raw `string` field with `lusmid:timezoneAssumed` plus a derived RFC 3339 field (R7-04a). P1-TIME-01 owns every date-time without an offset (P1-DP-02 accepts it); a `string` field that mixes values with and without an offset fails for each value without one (R7-04). Dates and date-times use the ASCII digits `0` to `9` only (R7-05) | E |
| P1-HASH-01 | all | Every listed file exists, appears once, stays inside the package and matches its `bytes` and sha256; every file is listed or in a FileSet index, whose rows also match; names and paths are unique. A live copy may omit `bytes` and `hash` (R4-04); a frozen copy gives them for every file and carries `lusmid.package_hash`. The canonical hash reproduces; a descriptor that is not I-JSON fails. Details: R5-01a, R5-03, R5-05, R5-08, R5-37 | E |
| P1-FMT-01 | all | Every file has a media type on the allowed list above; no PDF or image is under `data/`; no data table is supplied only as PDF or image; a resource of `type: "table"` is CSV, Parquet or JSON (E). A declared `mediatype` that differs from the one the list gives for the extension warns (W) | E/W |
| P1-LIC-01 | all | `lusmid.licences` is declared. Every licence entry (package, `lusmid` block and resource) has a name that is a valid SPDX identifier or a `LicenseRef-<publisher>-<slug>` with a terms `path` that exists in the package or is an http(s) URL (E). An SPDX identifier that matches only when case is ignored, or that SPDX lists as deprecated, warns (W). `access` and `personal_data` are present. Internal and restricted packages declare `residency` and `external_llm_allowed` (true or false). No pair of access value and licence is refused (4.3) | E/W |
| P1-CARD-01 | all | The card's front matter parses; the seven level-2 headings of R11-01 are present (case-insensitive exact match) and non-empty; the Uses section has a non-empty "Not for" list; author role, reviewer role and review date are set (R11-03), or the card carries `lusmid_review_status: pending`, which gives the single error "card review pending" (R11-03a). Headings, content and front-matter dates are read by the card format rules of R11-01. Extra sections are allowed in any order. The validator does not judge the content | E |
| P1-CRS-01 | all | `croissant.json` has the properties of R5-15a, and every RecordSet yields records from the package files ([Croissant 1.1](https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html), chk 2026-12-06). FileObjects and FileSets map to the package files and every schema field is mapped (R5-20a). JSON-LD is expanded with vendored contexts and no network; internal files are mapped to local paths | E |
| P1-CRS-02 | all | `conformsTo` lists Croissant 1.1, RAI 1.0 and the LUSMID spec IRI; the minimal RAI and provenance fields of R5-17 are present; `rai:hasSyntheticData` agrees with `lusmid:syntheticDataStatus` | E |
| P1-CRS-03 | packages with more than one licence | A package with more than one effective licence (5.4 licence rule) has no `croissant.json` and one Croissant file per licence, each listing only the resources under that licence (R5-18) | E |
| P1-CODE-01 | when `codelists/` exists | Every code-list table carries a `version` (R6-51) | E |
| P1-VAL-01 | tables | No cell holds a placeholder that means missing (starter list in the release's `placeholders.json`: `N/A`, `NA`, `-`, `Unknown`, `null`, `None` and spreadsheet error values such as `#N/A`, case-insensitive; a cell that holds only spaces counts too) unless the field declares it in `categories` (R7-02). A table-level `missingValues` that declares one fails. Legacy placeholders in a field-level `missingValues` fail without `lusmid:missingRetireBy` (E) and warn with it (W); the date is never compared with the run date (R7-01) | E/W |
| P1-VAL-02 | tables | Every `string` field whose values match `YYYY` or `YYYY-MM` has a `<field>_precision` column, whose value matches each date's form (R7-03). Identifier fields (R7-09) are exempt, and fields holding only full dates are skipped. `YYYY` and `YYYY-MM` are matched in ASCII digits only (R7-05) | E |
| P1-VAL-03 | CSV tables with `list` fields | Each `list` field passes the R7-10 tests: a non-empty declared `delimiter`; no delimiter escaped with `\` or next to a `"`; no empty item; no item with a leading or trailing space; every item parses as the declared `itemType` (R7-10) | E |
| P1-VAL-04 | tables | Text values are Unicode NFC and contain no control characters other than line feed (E). An HTML entity left undecoded warns (W) (R7-11) | E/W |
| P1-SEC-01 | all | No table cell, column name, card line (hidden comments included) or other text of the package holds a hidden character of R7-15 a, text of a known form that tries to steer an AI (R7-15 b), also when it is written with look-alike or spaced letters, over a line break or in Base64, or a word that mixes Latin and Cyrillic letters. Values in JSON files are read after decoding. Known forms only: a pass does not show that the package is safe | E |
| P1-SEC-02 | all | No table cell starts a spreadsheet formula (R7-16 a), and no text in the package looks like a password, key or access token (R7-16 b). The secret itself is never repeated in the report | E |
| P1-SEC-03 | tables, when `lusmid.personal_data` is `none` | No table cell or column name holds an e-mail address (E). An address in the card or a JSON file that is not the declared contact warns (W) (R7-17). Other kinds of personal data are not found by this check | E/W |
| P1-VIEW-01 | packages with views | The descriptor is I-JSON (R5-01a). Every JSON, YAML or JSON-LD view carries the canonical hash and it matches; `dictionary.csv` and `SHA256SUMS` regenerate byte for byte (5.8.5, 5.8.6) (E). A CSV or text view that this validator version cannot regenerate warns (W) (R5-14) | E/W |
| P1-LNT-01 | all | Wording lint (15.7): the regular expressions of `lint_terms.json` over the exact paths listed in R15-11, minus the R15-12 allow-list and denied terms (E). Each use of an exemption is reported as an advisory (A) | E/A |
| P1-RPT-01 | report | The report records spec version, profiles, level, regulatory baseline, validator version and hash, every pinned dependency version, date and the fixed disclaimer (15.5). The report is I-JSON (R15-08) and is built in the order of R15-08a: P1-RPT-01 checks a draft report against `conformance_report.schema.json`, then the final report and its hashes are written | E |
| P2-REC-01 | `gmp_record` | `lusmid:recordStatus` and `lusmid:originalMedium` are declared per table and `lusmid:systemOfRecord` is present; a `true_copy` table carries `lusmid:trueCopyProcedure`; both keys hold pointer references (5.7) to listed pointers (R6-05); `governance.gmp_scope_decision` is present with a listed `approval` pointer that carries `sha256` (R6-10) (E). With a QMS index the pointer resolves; not found or a mismatch fails (E). Without a QMS index the pointer is reported format-only and the check warns (W), so Level 1 can be confirmed; a Level 2 claim is then capped at 1 (R15-10a) | E/W |
| P2-PII-01 | `gmp_record` | Actor columns match `lusmid.actor_id_pattern` (E); values that look like e-mail addresses or personal names, in actor columns or free text, raise a warning (W) (R13-07) | E/W |
| P2-PII-02 | `gmp_record` | A pseudonymised or redacted table is not declared `original` or `true_copy`. Such a table is found through a provenance activity with `activity_type` `pseudonymisation` or `redaction` (or whose `id` or `kind` contains "pseudonym" or "redact"), through `redaction_status` values that say the record was changed, or, when `personal_data` = `pseudonymised`, through its actor columns (R6-05a) | E |

In the "Applies to" column, "tables" means the check has nothing to check, and reports `pass` with "nothing to check" (4.8), in a package with no table resource.

### 4.5 Level 2: Traceable

**Required artefacts** (in addition to Level 1)

| # | Artefact | Clause | Notes |
|---|---|---|---|
| L2-1 | `provenance.json` | 9.2 | PROV-O-shaped; activities, agents, sources, extraction method, record status, field origin |
| L2-2 | Transfer verification (inside `provenance.json`) | 9.4 | Counts, checksums or control totals, transfer audit-trail pointer |
| L2-3 | `exclusions.csv` | 9.5 | Required whenever the transfer record shows dropped records, or anything was excluded or cleaned |
| L2-4 | `quality.json` | 10 | Claims labelled with the EMA DQF dimensions |
| L2-5 | `dictionary.csv` | 5.8.5 | Generated from the schema |
| L2-6 | `dcat.jsonld` when `access` = `public`; `odcs.yaml` when `access` = `internal` or `restricted` | 5.8.2, 5.8.3 | Generated views |
| L2-7 | `evidence/refs.json` | 5.7 | Index of QMS pointers |
| L2-8 | gmp-record: ALCOA+ role mapping | 6.5 | Onto existing columns or package-level constants |
| L2-9 | gmp-record: governance block | 6.6 | Scope decision, criticality, risk, roles, regulated user |
| L2-10 | gmp-record: `evidence/audit_trail_refs.json` | 6.7 | Per source system |
| L2-11 | gmp-record: `evidence/retention.json` and `evidence/retention_inputs.csv` | 6.9 | Retention class, product type, per-batch inputs and computed date |
| L2-11a | gmp-record: source-verification record inside `provenance.json` | 9.4 | Risk-based sample compared with the system of record |
| L2-11b | gmp-record, before GMP use: `release_ref.json` (not listed in the descriptor) | 6.8, 5.12 | QA release pointer bound to the package hash |
| L2-11c | gmp-record with free text: `evidence/preprocessing.json` holding the redaction steps | 6.13.8, 13 | Required at Level 2 when a data table has a free-text field (R13-06); the full file is a Level 3 artefact (L3-7) |
| L2-12 | Option: lakehouse anchor | 5.10 | Instead of per-file hashes for large internal tables |
| L2-13 | Use-case profile fields | 6.11, 6.12 | qc-results, batch-process |

**Machine checks**

| Check | Applies to | The validator verifies | Sev. |
|---|---|---|---|
| P1-PRV-01 | all | `provenance.json` validates against its JSON Schema. Every resource with role `data`, `codelist` or `fileset-index` has a generating activity, and the activities on its lineage reach a `used` source entity with a `source_system_id`. Activity `id`s are unique; `started_at` and `ended_at` are real RFC 3339 date-times with offset, and the end is not before the start. Source entities give `extraction_method`, `original_medium` and `record_status`, and, for `gmp_record`, a listed `validated_state_ref` (R9-01) | E |
| P1-LIN-01 | all | Every field of a table resource declares `lusmid:origin`; a `derived` field's `lusmid:derivedBy` names an activity on the lineage of its resource with a code reference, parameters and a run time (R9-02). Generated items and internal inputs chain back to the descriptor hashes, and a `used` item with neither `sha256` nor `source_system_id` names a listed pointer under a `*_ref` key (R9-03). An untraced derived field fails | E |
| P1-LIN-02 | `gmp_record` | Each activity's code reference carries `change_control_ref` or `validation_report_ref`, naming a listed pointer of kind `change_control` or `validation_report`. A bare commit hash, or a `script_id` with `script_version` and no pointer, fails. A pointer that names its `code_version` (5.7) names the activity's code version (R9-01a) | E |
| P1-XFR-01 | all | `provenance.json` holds one `transfer` object whose counts are JSON integers. Over the covered `resources`, source count = package count + the number of `exclusions.csv` rows with `exclusion_scope` = `package`; the control totals of the declared kind (`sha256`, `row_count` or `sum`) match; `audit_trail_ref` names a listed pointer of kind `audit_trail_export`, or `run_record` for a `public_reference` collector run (R9-04) | E |
| P1-EXC-01 | packages with exclusions | `exclusions.csv` is present when the transfer record shows excluded records, and is checked whenever it is present (R9-05). Every exclusion row is complete, including `table` and `exclusion_scope`; every row with scope `package` resolves in the retained raw set (by ID or by the hash list `evidence/retained_records.csv`); every row with scope `split` or `analysis` refers to a record present in the named table | E |
| P1-QUA-01 | all | `quality.json` exists and holds at least one claim; every claim validates and has a dimension (and any sub-dimension under its own dimension), scope, measure, method, target, result, evidence in an allowed form, date and checker role; empty `result` or `target` values fail (R10-01) | E |
| P1-QUA-02 | all | The validator recomputes every claim of completeness, uniqueness, type conformance or code validity, whatever its `method_ref`; results match the declared claims within the stated tolerance (R10-02). A missing `quality.json` fails. No overall score is computed | E |
| P1-VER-01 | all | Schema diff against the previous frozen version (R14-05, R14-06). The previous version is the one given with `--previous`; otherwise the folders next to the package that have the same `name`, `frozen` = `true` and an earlier `lusmid.created_at`, of which the latest is used and named in the report. A first version passes with nothing compared. A previous version whose files fail their own hashes, that is not frozen or that is not earlier gives `not-run` with the reason. Removing, renaming or incompatibly retyping a field, or changing a key, without a MAJOR version increase fails; a `dataset_version` that goes down fails; the same `dataset_version` as the previous frozen version with different content fails (R14-06) (E). A change that needs a MINOR increase without one, a different package `name`, or a change R14-05 does not classify warns (W) | E/W |
| P1-DIC-01 | all | `dictionary.csv` exists and has the R5-31 columns and one row per field of every table resource (role `data`, `codelist` or `fileset-index`), tables in descriptor order and fields in schema order. The content defects it looks for also fail P1-VIEW-01, which regenerates the file; the overlap is intended, and P1-DIC-01 alone fails only a missing or unreadable dictionary | E |
| P1-CAT-01 | `access` = public | `dcat.jsonld` holds one Dataset with the structure of R5-26 and R5-27, and meets the DCAT-AP 3.0.1 SHACL shapes stored with their hashes (R5-27a): `shapes.ttl` and `range.ttl` from `html/shacl/` with the `owl:imports` of `imports.ttl` (a Violation fails, a lower severity warns) and `shapes_recommended.ttl` (warns). The shapes run without inference, on the patched copy of R5-27a, and only results whose focus node is a subject in `dcat.jsonld` are reported ([DCAT-AP 3.0.1 SHACL](https://semiceu.github.io/DCAT-AP/releases/3.0.1/html/shacl/shapes.ttl), chk 2026-12-09) | E/W |
| P1-ODCS-01 | internal or restricted | `odcs.yaml` meets the ODCS v3.2.0 JSON Schema and R5-21 and R5-21a (`apiVersion`, `kind`, schema objects, claim rules, team members); LUSMID `customProperties` carry `vendor: lusmid`; `lusmid:packageHash` matches the canonical hash, which needs an I-JSON descriptor (R5-01a) | E |
| P1-ODCS-02 | internal or restricted | `servers` hold one entry per source system and pass the credential rule of 5.8.2 (R5-22); the `context` block follows R5-23 and carries every card "Not for" item and the residency and `external_llm_allowed` constraints | E |
| P1-REF-01 | all | Every pointer reference (5.7) names a pointer listed in `refs.json`, and every pointer is well formed (R5-13); an inline pointer whose details differ from `refs.json` fails; `uri` values pass the credential rule (E). Each pointer is reported as format-only, resolved, mismatch or attested-not-resolvable (15.6); a mismatch warns here (W) and blocks wherever a resolved pointer is needed. The report lists all unresolved pointers. For `gmp_record` at Level 2 and above, R15-10a caps the level when QMS evidence is unresolved | E/W |
| P1-REF-02 | `gmp_record`, Level 2+ | The `qms_index.csv` used for resolution has a companion `qms_index.meta.json` naming its source system, `exported_at`, `exported_by` (individual ID, 5.5) and an `export_interface_ref` pointer of kind `validation_report`; the report records the index sha256 and these fields (R13-10a). An `export_interface_ref` that does not resolve caps the level (R15-10a) and does not fail the check. Without a QMS index the check is `not-run` | E |
| P1-REF-03 | `gmp_record`, Level 2+, activities that cite documents | Every SOP or document an activity cites (its `sop_refs`, a list of `ref_id`, and every other pointer reference in it) was in force on the day the activity started (the calendar day of `started_at` as written). The check compares that day with the pointer's `effective_from` and `effective_to` and with the QMS index row's dates. An empty `effective_to` means "still in force" at `retrieved_at`. A document now `superseded` or `obsolete` passes if its index `effective_to` is on or after that day (missing fails); any other inactive status fails. Without a QMS index the check is `not-run` | E |
| P1-SNAP-01 | packages with lakehouse anchors | Each anchor resolves offline against table metadata in the package (R5-36); metadata without the snapshot or version fails. With no such metadata the check is `not-run`. Any pushdown sampling is declared with method and fraction | E |
| P2-MAN-01 | gmp-record, tables fed by manual transcription | Manual transcription is defined through provenance: a table fed by a source with `extraction_method` = `manual_transcription`. When such a source is stated as electronic, a field of the table marked `lusmid:criticality` = `critical` raises a warning unless the table or field carries `lusmid:verificationRecord` {ref_id} to a listed pointer of kind `verification_record`. Paper, hybrid and unstated media go to P2-HYB-01 | W |
| P2-ALC-01 | gmp-record | Every mandatory ALCOA+ role of R6-06 maps to a column or a package-level constant; `record_id` maps to a column only; `record_status` and `system_of_record_ref` may be met by the table keys `lusmid:recordStatus` and `lusmid:systemOfRecord`; `instrument_or_equipment_id` is mandatory in tables marked with `lusmid:profileTable`, and `batch_or_material_id` when a column is named after a batch, lot or material. `actor`, `recorded_at` and `source_system_id` have no empty values unless the record is listed in `exclusions.csv` (matched on `table` and `record_id`) | E |
| P2-ALC-02 | gmp-record | `actor`, `reviewed_by` and `approved_by` values are individual IDs (5.5) matching `lusmid.actor_id_pattern` (R13-05). A role-only value fails: every non-numeric token is a role or group word (QA, QC, QP, operator, lab, analyst, reviewer, approver, supervisor, admin, manager, technician, team, group, shift, department, user, staff, shared, generic, system, service, unknown and the like; the full list ships with the validator), or the value equals the row's `actor_role`. `actor_role` is separate. When `personal_data` = `personal` (system-of-record user IDs kept in private mode), `access` is `internal` and each mapped actor field carries `lusmid:personal` | E |
| P2-ALC-03 | gmp-record | `recorded_at`, `reviewed_at` and `approved_at`, mapped as columns or constants, are real RFC 3339 date-times with an offset; no `recorded_at` is later than `lusmid.created_at`; `recorded_at` never maps a field with `lusmid:timezoneAssumed`, and when it is derived from one, `recorded_at_source` maps that raw field (R7-04a) (E). Fields named in `lusmid:sequenceFields` are non-decreasing in file order over the whole table (0.1 has no partition key). Rows with `tz_ambiguous` = `true` are left out of that test and listed as an advisory (A) | E/A |
| P2-ALC-04 | gmp-record | A review workflow exists when a review role is mapped, `lusmid:reviewState` is declared, or a column is named after a review role. Then `review_status` and every review-named column are mapped, and `approved_by`, `approved_at` and `signature_meaning` are mapped together. `lusmid:reviewState` is `all_final` or `includes_not_final`; a table holding any record whose review status is not final declares `includes_not_final` (R6-06a). "Final" is read from the `final` column of the review-status code list, found through `lusmid:vocabulary` (a constant may carry it) or a single-field foreign key; no such list fails. `reviewed_by` is never the `actor` of the same record; `approved_by` is not compared with `actor` in 0.1 (R6-06a) | E |
| P2-ALC-05 | gmp-record | `actor_kind` = `system` is used only with a pointer (kind `validation_report` or `sop`) showing the field is populated automatically with no human entry or edit path, and only in a table with no manual-entry indicator (`lusmid:manualEntry`) (R6-08) | E |
| P2-GOV-01 | gmp-record | The governance block is complete; each class has a rationale and a pointer; the scope-decision and criticality pointers carry `sha256`, resolve and are in force; the scope-decision approval time is not later than the earliest provenance `started_at` (R6-14) | E |
| P2-GOV-02 | gmp-record with `gmp_scope_decision` = `outside_gmp` | A `scope_rationale` is present and the card's "Not for" list names the GMP decisions the data must not support (6.1). A missing `scope_rationale` also fails P1-DP-01 (R6-10) | W |
| P2-AUD-01 | gmp-record | For each source system in GMP scope, `audit_trail_refs.json` gives the four items of R6-11: the system's audit-trail review procedure; evidence that the packaged records were covered by routine, risk-based audit-trail and data review before final status; a targeted review of the extraction and transfer with the reviewer's ID; and confirmation that a complete, searchable and sortable electronic copy can be obtained. The source systems are those of the provenance `used` items and of the ALCOA+ maps, each listed once; a window, when given, covers every activity that read the system, and `reviewed_at` is not before its end; every `ref` is listed (R6-11). The audit trail itself is not checked (R6-12) | E |
| P2-RET-01 | gmp-record | The retention class is valid for `product_type` (`atmp` and `blood_plasma` require `batch_record_special` or `site_defined`); `retain_until` is the maximum over `evidence/retention_inputs.csv` and not earlier than the class minimum; `read_only` is true; `last_restore_test` is present and not after the calendar date of `lusmid.created_at`; `site_period` and `legal_basis` are given where R6-15 requires them; every batch of the package has a row in `retention_inputs.csv`; the `basis` of a `batch_record_commercial` or `batch_record_imp` entry contains "draft" (R6-15, R6-16) (E). A batch with an expiry date but no QP certification date warns (W) | E/W |
| P2-HYB-01 | gmp-record, paper or hybrid tables | Applies when the table declares `originalMedium` `paper` or `hybrid`, or a source feeding it has `original_medium` `paper` or `hybrid`, or is a manual transcription with no medium stated. Then `record_status` is `derived_extract`; the table carries `lusmid:captureProcedure` {ref_id} (kind `capture_procedure`) and `lusmid:verificationRecord` {ref_id} (kind `verification_record`, second-person or validated OCR); provenance names the capture method (`manual_transcription`, `ocr_verified` or `scanned_true_copy`); scanned images used as true copies reference a `true_copy_procedure` (R6-05b) | E |
| P2-SDV-01 | gmp-record | `provenance.json` holds a `source_verification` record (R9-04a) with sample size and selection basis (`sample_size` not above the GMP records), the fields compared, the result and a `record_ref` pointer of kind `verification_record`. The verifier is an individual ID (5.5) not among the extraction agents: the agents of activities that used a source entity or whose type is extraction, transfer, retrieval or transcription. `differences` above 0 is recorded, not failed. Which of value, unit, timestamp, actor and batch are compared is not enforced in 0.1 | E |
| P2-TXT-01 | gmp-record, tables with free text | A free-text field is one marked `lusmid:freeText` = `true`, or one the validator's free-text rule finds. Each has a per-record `redaction_status` column; every non-empty free-text value has a status from `pseudonymised`, `redacted`, `partially_redacted`, `anonymised`, `not_needed`, `no_personal_data`. `evidence/preprocessing.json` (L2-11c) holds a redaction step for the field: its `kind` contains "redact", it lists the `table.field` and its `parameters` are not empty (R13-06) | E |
| P2-REL-01 | gmp-record with `gmp_scope_decision` = `in_gmp` | In a release-verification run (`--verify-release`): `release_ref.json` holds a pointer of kind `package_release` that resolves and is in force, whose `bound_sha256` equals `lusmid.package_hash` and the recomputed canonical hash, and whose QMS row binds `report_content_sha256`, the content hash of the pre-release report (R15-08a). That report is in the package folder, matches the hash, names this package in its `package` block, and has a `level_confirmed` of at least the level verified, capped at 2 (R4-17) (6.8). In a pre-release run the check reports `not-run` with the reason "pre-release", which does not block, and the report states that the package is not released for GMP use (R6-14) | E |
| P2-ANC-01 | frozen packages, Level 2+ | Reports the package hash's external anchor with one status of the 5.12 table: `anchored (resolved)`, `anchored (format-only)` or `unanchored` (R5-38). For `gmp_record`, whatever the GMP scope decision, `unanchored` is an advisory in a pre-release run and fails in a release-verification run. For `public_reference` packages it is an advisory worded for their access. A live copy has nothing to check | E/A |
| P4-QC-01 | qc-results tables | In tables marked `lusmid:profileTable` = `qc_results`, invalidated results are present (no `exclusions.csv` row of scope `package` removes them for invalidation) and carry an `investigation_ref` that names a listed pointer (R6-21) | E |
| P4-QC-02 | qc-results | Every table marked `lusmid:profileTable` = `qc_results` contains or maps (`lusmid:profileMap`) the R6-20 fields, including OOS and OOT flags and `processing_method_version`; a package that declares the profile but marks no such table fails (E); an empty `processing_method_version` for a result warns (W, R6-22) | E/W |
| P4-BAT-01 | batch-process | A table marked `lusmid:profileTable` = `batch` exists and contains or maps the R6-23 fields; tables marked `time_series` declare `lusmid:timeSeries` (sampling interval, compression or deadband, interpolation, time zone, historian ID) and `lusmid:retrievalMode`; only `recorded` values carry `lusmid:origin` = `raw`; tables mixing modes have a `value_kind` column (R6-24) | E |

The "Applies to" column of this table works together with the record-class scoping of 4.3. Where a row names a subject ("packages with exclusions", "tables with free text"), a package without that subject passes with "nothing to check" (4.8).

### 4.6 Level 3: Evidence-ready (any AI use, critical or not)

Level 3 applies to any dataset used to train, tune, test or monitor a model that touches GMP. That includes non-critical pilots (for example product-review trending, deviation and CAPA text search or trending that does not route, classify or prioritise investigations, and predictive maintenance) and human-in-the-loop uses. It also covers AI vendors delivering evidence to a regulated user, and public or research datasets that publish benchmark splits (R4-06).

**Status in LUSMID 0.1: provisional.** **R4-17** (MUST NOT) Until every P3 and P3C check has a positive and a negative fixture in the conformance suite, no Level 3 or 3+C claim or badge is issued, and the validator reports Level 3 and Level 3+C results as advice:

| Item | Rule while R4-17 holds |
|---|---|
| Each P3 and P3C check | Keeps its own status (pass, warn, advisory, fail, n/a-justified, not-run), so a user sees what fails |
| `level_confirmed` | At most 2, for a claim of 3 and of 3+C |
| `level3` block of the report (15.5) | `provisional` (true), `status` (`advisory`), `statement`, `checks_pass`, `would_confirm`, `criticality`, `dataset_role` and `reason`; for a 3+C claim also `module_c` {`present`, `custody_env`, `members_pass`}. `would_confirm` is true when every Level 3 (and, for 3+C, module C) check passed and nothing else blocks the claim (R4-03, R4-19) |
| Statement | "Level 3 is provisional in LUSMID 0.1", added whenever Level 3 or 3+C is claimed |
| Exit code (R15-06) | 0 when `level3.would_confirm` is true, so a pipeline can gate on the advice; otherwise as R15-06 (1 when Level 2 holds) |
| Release (6.8) | A Level 3 release binds a report with `level_confirmed` 2 and `level3.would_confirm` true |

The Steward announces in the release notes when this status is lifted.

**R4-16** (MUST) Level 3 is proportionate to criticality. `criticality` is read from `evidence/intended_use.json`. When it is missing or is neither `critical` nor `non_critical`, the package is treated as critical for the severities below and for R4-09 and R4-11, and P3-INT-01 fails the missing or invalid value. The R4-03 cap applies only to a declared `critical`.

- When `criticality` = `non_critical`: P3-LAB-01, P3-SPL-04 and P3-SPL-05 report W instead of E, and any Level 3 item except P3-INT-01 MAY be marked not applicable with a justification (R4-10), whether or not its subject exists. For this case R4-16 is the more specific rule and prevails over R4-09. The July 2025 Annex 22 draft applies to critical applications and says only that its principles "may be considered where applicable" for non-critical uses ([Annex 22 draft s.1](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-07).
- When `criticality` = `critical`, or cannot be read: every P3 check applies at its stated severity; R4-09 applies to every Level 3 check in scope for the package's dataset role, so a not-applicable entry for a check whose subject exists fails; R4-11 applies; and, for a declared `critical`, module C is required (R4-03).
- Master of a decision file (6.8): only a `gmp_record` package with `governance.gmp_scope_decision.decision` = `in_gmp` MUST use a QMS pointer as master. Every other package, including a `gmp_record` package outside GMP scope, MAY instead cite a published, hash-bound decision record {`uri`, `document_id`, `version`, `sha256` (64 hex)}, for example a versioned document with a DOI. The validator does not dereference it (R15-03): it checks the form (a bad form fails) and reports the binding as W "format checked only, not verified offline". A published rule set for exclusions (R9-05a) is treated the same way.
- Master pointers that cannot be looked up offline: for a `gmp_record` package with `in_gmp`, P3-INT-01 needs the master resolved. For every other package, P3-INT-01 fails it only on a mismatch, and P1-REF-01 reports it as unresolved. Without `--qms-index`, P3-DEC-01 is `not-run` (missing input, R15-05) for a `gmp_record` package with `in_gmp` and for a critical use, and warns (W) for every other package. A test-plan approval time that only the QMS index can give is a missing input (`not-run`) when no index is given, unless the check already fails for another reason.

> Note: a local copy of a published decision record, carried in the package so that the binding can be verified offline, is planned for 0.2 (Annex E).

> Note: a requirement copied into a site SOP becomes a site commitment that inspectors can check. Sites reference LUSMID requirements in their SOPs only at the level they can sustain.

**R4-18** (MUST at Level 3) `lusmid.dataset_role` declares what the package holds: `development` (train and tune only), `test`, `monitoring` (baseline data only) or `full`. A Level 3 or 3+C claim without `dataset_role` fails P1-DP-01. For scoping, a missing or unknown role is read as `full`, so every check still runs. Checks apply by role:

| Checks | development | test | monitoring | full |
|---|---|---|---|---|
| P3-INT-01/02/03/04/05, P3-SUB-01, P3-SYN-01/02/03, P3-BND-01, P3-DEC-01 | ✔ | ✔ | ✔ | ✔ |
| P3-SPL-01/02/03, P3-PRE-01, P3-COV-01 | ✔ | ✔ | — | ✔ |
| P3-SPL-04 | ✔ only in the development package of a package set, in the custody run, over the whole set (subgroup values from both members, test counts from the sealed member) | ✔ | — | ✔ |
| P3-SPL-05, P3-LAB-01, P3-USE-01 | — | ✔ | — | ✔ |
| P3-LEAK-01 | `not-run`, non-blocking, with the reason in the report: the development package carries no test data or test manifest, and the comparison with the test records runs in the custody run (P3C-SEP-01) | ✔ | — | ✔ |
| P3-MON-01 | — | — | ✔ | ✔ |
| P3-HIT-01 | when human in the loop is declared, any role | | | |

What each role may hold:

- A `development` package holds no `test` row in `splits.csv`; one fails P3-SPL-01.
- A `test` package holds no `train` or `tune` row; one gives W in P3-SPL-01.
- A `monitoring` package holds in `splits.csv` only the splits named in its baseline's `computed_from_splits`. A monitoring package that holds a test split is checked as `full`; one that holds train and tune rows only is checked as `development`.
- Records of other splits that stay in a table are listed in `splits.csv` as `unused` with a reason.

**Required artefacts** (in addition to Level 2)

| # | Artefact | Clause |
|---|---|---|
| L3-1 | Level 2 traceability for **every** split, including train and tune | 6.13.12 |
| L3-2 | `evidence/intended_use.json` | 6.13.1 |
| L3-3 | Per-record subgroup columns for each declared subgroup dimension | 6.13.2 |
| L3-4 | `evidence/split.json` and `evidence/splits.csv` | 6.13.3 |
| L3-5 | `evidence/labels.json` and per-record label columns (not required in a `monitoring` package; bound when present) | 6.13.6 |
| L3-6 | Per-record `is_synthetic` flag, with generator and justification in provenance | 6.13.7 |
| L3-7 | `evidence/preprocessing.json` (its redaction steps are already required at Level 2 for free text, L2-11c) | 6.13.8 |
| L3-8 | Coverage section in `quality.json` | 6.13.4 |
| L3-9 | `evidence/monitoring_baseline.json` | 6.13.9 |
| L3-10 | `evidence/model_bindings.csv` | 6.13.10 |
| L3-11 | `evidence/hitl_log.parquet` schema and records (when human in the loop is declared) | 6.13.11 |
| L3-12 | GMP-decision records rule applied to every decision file, bound in both directions | 6.8 |
| L3-13 | `evidence/test_events.csv` when the test split has been used and module C is absent | 6.13.10 |

**Machine checks**

| Check | The validator verifies | Sev. |
|---|---|---|
| P3-INT-01 | `intended_use.json` validates; `criticality` takes an allowed value (a missing or invalid `criticality` fails); the approval has an individual `sme_approver` ID, a timestamp and a master. For `gmp_record` with `in_gmp` the master is a refs.json pointer that carries a 64-hex `sha256` and resolves in the QMS index (system, document ID, version and sha256 match; without an index the check is `not-run`). Every other package may instead give a published hash-bound record (R4-16) | E |
| P3-INT-02 | `approved_at` is strictly earlier than the first acceptance-test use and than the approval of every refs.json pointer of kind `test_plan`; equal times fail. A `test_plan` pointer's approval time is its `approved_at`, else the QMS index row's `approved_at`; with neither the check fails ("gives no approval time"), or is `not-run` when only a QMS index could give it and none was given (R4-16). With no `test_plan` pointer only the first test use is compared. The first test use comes from `test_usage_log.csv` (module C) or `evidence/test_events.csv` (R6-45a); when neither exists the check reports `not-run` with the reason, never `pass` | E |
| P3-INT-03 | Fail-safe scope rule for critical uses (R6-25a, R6-25b). In a critical use, the check fails when a `decision` component is not `static_deterministic`, and when an `assist` component that is `dynamic`, `probabilistic` or `generative` is used without human in the loop declared. For this test, a missing or unreadable criticality counts as critical, a missing or unknown `role` counts as `decision`, a missing or invalid `model_class` counts as not `static_deterministic`, and a missing `intended_use.json` or `model_components` counts as a critical use with one such decision component. The finding names the pinned baseline (`lusmid.regulatory_baseline`, or the default baseline of R6-25e), the component, its class and the scope sentence of the July 2025 Annex 22 draft (s.1). No pointer, QA decision, declared human in the loop or validator option clears a failing `decision` component. The finding says it is a LUSMID conformance result, not a regulatory finding | E |
| P3-INT-04 | Human in the loop (R6-25c). When any component is `probabilistic` or `generative` (in a critical use, only `assist` components reach this check), or a critical use has a `dynamic` `assist` component, `human_in_the_loop.declared` is `true`, `description` is non-empty (whether it states the operator's responsibility is a manual QA check), and `operator_monitoring_ref` is non-empty and listed in `refs.json` (E). With a QMS index the pointer must also resolve (E); without one it is format-only. In a non-critical use with a `dynamic` component, a missing human in the loop warns (W). When human in the loop is declared, P3-HIT-01 then requires the log (R6-38) | E/W |
| P3-INT-05 | Model components agree with Table 6.13.1-A (R6-25d). `model_components` is an array of one or more objects. In each, `model_family` is a value of Table 6.13.1-A, `model_class` is in that family's allowed set, and `role` is `decision` or `assist` (E). A top-level `model_class` or `model_family` fails: classes are declared per component. When `model_bindings.csv` carries the optional `model_family` column, each non-empty value is the family of a component (E) | E |
| P3-SUB-01 | Each subgroup in `intended_use.json` has a per-record column marked `lusmid:subgroup` with its ID (R6-26) (E). A subgroup marked on several columns of a table, or a column marked with an ID the intended use does not declare, warns (W). A subgroup with no marked column also makes P3-COV-01 fail and P3-SPL-04 report (4.1 fixtures) | E/W |
| P3-SPL-01 | `splits.csv` lists only records present in the package and assigns each record of the split tables exactly once, or lists it as unused or excluded with a reason (E). A `test` row in a `development` package fails (E); a `train` or `tune` row in a `test` package warns (W) (R4-18) | E/W |
| P3-SPL-02 | No `record_id`, `split_unit_id` or `physical_object_id` appears in more than one of train, tune and test, unless a justified overlap is declared | E |
| P3-SPL-03 | For `split_before_training`, the split timestamp precedes the earliest `training_started_at` in `model_bindings.csv` and every aggregate normalisation step in provenance. For `captured_after_training`, every test record was created after the latest `training_ended_at` of the bound model version | E |
| P3-SPL-04 | Every declared subgroup has at least `min_test_n` records in the test split. An empty or under-size subgroup fails unless a recorded SME justification exists. Statistical adequacy stays an SME judgement. In a package set, runs on the whole set (R4-18) | E (critical); W (non-critical, R4-16) |
| P3-SPL-05 | Records in the test split have final review status, or a recorded SME justification covers them (R6-06a) | E (critical); W (non-critical) |
| P3-LEAK-01 | Near-duplicate rows across train/tune and test (normalised feature hash), and perceptual-hash duplicate images across splits. Warns "nothing to compare" in a `full` package with an empty side and in a `test` package with no test records. In a `development` package: `not-run`, non-blocking (R4-18) | W |
| P3-LAB-01 | Every test label has a verification method and at least one verifier who is not the labeller; an agreement statistic is reported where several experts labelled | E (critical); W (non-critical, R4-16) |
| P3-SYN-01 | A synthetic record or label in the test split is an error unless a justification pointer exists (E); synthetic records in train and tune are reported as an advisory (A) | E/A |
| P3-SYN-02 | No `gmp_record` data table outside a `_synthetic` resource has a row with `is_synthetic` = true (R6-34a). Reported n/a-justified, with the reason, only for a declared fictional example (`lusmid.synthetic_example` = true) (4.8) | E |
| P3-SYN-03 | `is_synthetic` is present in every data table (R6-34) | E |
| P3-PRE-01 | `preprocessing.json` exists; its code hash matches the lineage step; `specified_at` is strictly earlier than the first test use (equal times fail; first use taken as in P3-INT-02; otherwise `not-run`) | E |
| P3-COV-01 | `quality.json` `coverage` has the shape of R10-03, and its counts per reported split, subgroup value and label class equal the recount over `splits.csv`, train and tune included; every rare variation of the intended use has an entry (R6-30) | E |
| P3-MON-01 | A baseline exists for every model input feature listed in the intended use (E); a baseline entry that names no input feature warns (W). The check confirms presence only in 0.1 | E/W |
| P3-BND-01 | Every `model_bindings` row references an existing dataset version and hash or anchor (E); test data listed in `splits_used` warns "test data were used in training" (W) | E/W |
| P3-HIT-01 | When human in the loop is declared: `hitl_log.parquet` has at least one row and the columns and types of R6-38; every row has an AI output, a human decision, a reviewer who is an individual ID (5.5) and a decision time with offset | E |
| P3-DEC-01 | For every GMP-decision file (R6-13): `intended_use.json` and `labels.json` (required; in a `monitoring` package `labels.json` is bound when present and not required), `exclusions.csv` when present, and `evidence/custody.json` and `evidence/test_plan_ref.json` when present. Each file's `master` is {ref_id} of a refs.json pointer that carries a 64-hex `sha256` (missing fails), or a published record (R4-16). For `gmp_record` with `in_gmp` the pointer resolves in the QMS index (mismatch or not found fails), and the index row's `bound_sha256` (`;`-separated) contains the file's own sha256, else the check fails with "changed after binding or never bound" (R6-13 a). A published master is checked for form and reported W (R4-16). Without a QMS index see R4-16. `exclusions.csv` cites its master in the resource-level `lusmid:master` (5.5); with `rule_based` = `true` it needs only the approved rule set, listed and resolving (R9-05a) | E/W |
| P3-USE-01 | Reads `evidence/test_usage_log.csv` (module C) and `evidence/test_events.csv`, each counted on its own (the same use may be logged in both). Rows with `purpose` = `acceptance_test` are grouped by `model_id`; more than one in a group warns, naming the model, the count and the versions (W). Other purposes do not count. A file without the columns `model_id`, `model_version` and `purpose` (and, for `test_events.csv`, a time column `used_at` or `first_acceptance_test_at`) fails, as it cannot be counted (E). With neither file the check is `not-run` with the reason. The EMA reflection paper expects a hold-out set to be used once (s.2.5.2) | E/W |

### 4.7 Module C: critical use (mandatory when criticality is critical)

Module C applies to critical GMP AI applications within the scope of the Annex 22 draft (direct impact on patient safety, product quality or data integrity) and to supplier or API models used in them. The July 2025 Annex 22 draft (s.2.2) says documentation of these activities should be available to, and reviewed by, the regulated user, including when a supplier built the model ([Annex 22 draft](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-07). Module C is provisional in LUSMID 0.1: R4-17 covers 3+C, so `level_confirmed` is at most 2 and 3+C is given as advice in the `level3` block.

**R4-19** (MUST for 3+C) A Level 3+C claim is made for a **package set**: a development package (`dataset_role` = `development`) and a sealed test package (`dataset_role` = `test`), made by `lusmid seal` and bound to the same `split.json`. The development package carries `evidence/set.json` listing the sealed test package's **sealed hash** and the `split.json` hash. The sealed hash (3.44) fixes the test data at the moment of sealing. It is the canonical hash (R5-08) of the sealed test package, calculated as if the two test-run outputs (`evidence/test_usage_log.csv` and `evidence/predictions.parquet`) were not there. Those outputs are added after the test plan is approved, so they do not change it; with neither listed it equals the canonical hash. The test plan (R6-46) binds the same sealed hash. The claim names the development package and the set. It is the machine-readable data part of the "AI qualification dossier" idea raised at the EMA Annex 22 workshop ([EMA/156789/2026](https://www.ema.europa.eu/en/documents/report/report-multistakeholder-workshop-expert-contributions-artificial-intelligence-guidance-development-annex-22_en.pdf), chk 2026-12-06). It claims no regulatory status.

Where and when the P3C checks run:

| Case | Result |
|---|---|
| Claim other than 3+C | The P3C checks are `not-run`, outside the claimed level |
| 3+C claim, development package with `set.json`, run with `--custody-env <sealed package>` (custody run) | Every P3C check runs; the checks that need the sealed member reach it in the same run, and the sealed member's own result goes into the report's `set` block (15.5). 3+C would confirm only when both members pass and the set binding holds |
| 3+C claim, development package, no custody run | A check that needs the sealed member is `not-run` (missing input, R15-05), so 3+C is not advised |
| 3+C claim on a `test`, `monitoring` or `full` package | The P3C checks are out of scope there; a sealed member checked alone never confirms 3+C |
| `public_reference` package | Cannot claim 3+C (R4-07) |
| P3C-SUP-01 when `intended_use.json` declares `model_supplier.regulated_user` = `true` | Out of scope |

Module C is **present** (R4-03) for a development package of a set with a 3+C claim, and for its sealed member.

The development package carries no test rows, test record IDs or test manifest: every comparison of development and test data runs in the custody run (P3C-SEP-01). The report's `set` block and the list of binding comparisons are given in 15.5. Findings about the sealed member give row numbers and counts, never test record IDs (R15-07a).

**Required artefacts**

| # | Artefact | Clause |
|---|---|---|
| C-1 | Physical separation: a development package and a sealed test package bound to the same `split.json` and to the sealed hash (`lusmid seal`) | 6.14.1 |
| C-2 | `evidence/custody.json` | 6.14.2 |
| C-3 | `evidence/test_usage_log.csv`: the authoritative export from the controlled repository in the sealed test package, and a hash-bound copy in the development package | 6.14.3 |
| C-4 | `evidence/test_plan_ref.json` | 6.14.4 |
| C-5 | `evidence/predictions.parquet`, in the sealed test package | 6.14.5 |
| C-6 | Deviation pointers and unused-test-data justifications | 6.14.6 |
| C-7 | `evidence/change_triggers.json` with configuration hashes | 6.14.7 |
| C-8 | `evidence/retention.json` entry of class `ai_test_evidence` | 6.9 |
| C-9 | `evidence/supplier_evidence.json` when the model supplier is not the regulated user | 6.14.8 |
| C-10 | `evidence/set.json` in the development package (R4-19) | 6.14.1 |

**Machine checks.** All run on the development package of a set (table above). A model is identified by the pair (`model_id`, `model_version`) everywhere in module C, and the rules cover the models named in the test plan. Without a QMS index a pointer is reported format-only with a warning, never a silent pass; with an index, an unresolved or mismatched pointer fails.

| Check | The validator verifies | Sev. |
|---|---|---|
| P3C-SEP-01 | Custody run only (else `not-run`). The development package contains no rows and no IDs of the sealed test package: record IDs of the split tables, `splits.csv`, feature hashes of every data table against the sealed test rows, evidence files row by row, FileSet index rows, file paths and file bytes, and a search of every listed file (R5-37, R6-43). The set binding holds: roles, member names, sealed hash and `split.json` sha256 in `set.json` and both members, the same `dataset_version`, and the split-table hashes recorded at seal time. Identical development and test records always fail; there is no justification route (E). A listed file that cannot be searched (compressed or encoded content) warns (W) | E/W |
| P3C-CUS-01 | `custody.json` is present and valid. The ACL (kind `access_control_list`), access-log (kind `access_log`), change-log (kind `audit_trail_export` or `change_control`) and master pointers are listed and resolve; each pointer's status (resolved, format-only or attested) is given in a level note. For `gmp_record` with `in_gmp` the custody master is a QMS pointer; otherwise a published record is allowed (R4-16). The no-copies attestation has an individual attester (5.5) and an RFC 3339 date-time (R6-44, R6-13) | E/W |
| P3C-IND-01 | The test-access and training/tuning ID lists are access-log exports bound by `access_log` pointers with sha256 (hand-entered lists fail). The lists do not intersect, or every overlap has both a four-eyes pairing record and a QA-approved justification (kind `approval`) that independence was impossible (Annex 22 draft s.6.5) (R6-44) (E). Overlap entries for IDs that are not in both lists warn (W) | E/W |
| P3C-LOG-01 | Custody run. The usage log: `used_at` is an RFC 3339 date-time with offset and does not decrease in file order; one row per `run_ref`; every `user_id` is an individual pseudonymous ID matching `actor_id_pattern`, never an e-mail address or a name. Every (`model_id`, `model_version`) in the predictions, or named by the test plan, appears in it; when the plan names no model, the models in `model_bindings.csv` count instead. Loader events and log rows match on (`used_at` instant, `model_id`, `model_version`, `purpose`) as multisets in both directions, all purposes (R6-45) | E |
| P3C-TPL-01 | Custody run. The test plan's bound sealed hash equals the sealed member's sealed hash. On a mismatch the check fails with the message "dataset changed since approval: change-control reference required" and a second finding naming R6-18 and both hashes. A recorded `change_control_ref` that resolves releases the block: the check then warns, so the change stays visible, and the plan is re-approved under it with the new sealed hash (R6-46, R6-18) | E/W |
| P3C-TPL-02 | Every declared subgroup has an acceptance-criterion pointer (extra entries are allowed); a baseline (or a justified n/a) is present; criterion, baseline and justification pointers are listed and resolve, any kind. The test-plan approval time (the plan file, the pointer and the QMS row agree; the latest counts) is earlier than the first usage entry: the earliest `used_at` of any purpose in the usage-log copy and `test_events.csv`; neither file present fails (R6-46) (E). A pointer that is format-only because no QMS index was given warns (W) | E/W |
| P3C-PRD-01 | Custody run. For each model version tested in an acceptance run, every test record has a prediction row or a justified "unused" entry. A prediction row has non-empty `model_version`, prediction, `confidence`, `threshold` and `decision`, and a listed `attribution_ref` (not resolved); `record_id` is text; a `table` column is required with more than one split table (R6-47) | E |
| P3C-DEV-01 | Custody run. Every failed test run (`outcome` = `fail`) has a resolved deviation pointer (`deviation_ref`), and every test record left unused a resolved justification; a log without an `outcome` column, or with an empty outcome, fails (R6-48) (E). A pointer that is format-only because no QMS index was given warns (W) | E/W |
| P3C-CHG-01 | `change_triggers` is non-empty; every trigger maps to a QMS procedure pointer; the recorded configuration hashes match the current artefacts; the model artefact's sha256 is carried by a resolving pointer of kind `verification_record` or `validation_report` (R6-49, R6-19) (E). A category of the R6-49 list with no trigger, or a model hash that can be checked for format only, warns (W) | E/W |
| P3C-RET-01 | The retention record for test evidence validates, `read_only` is true, and the restore-test date is within the interval the site declares, counted to the calendar date of `lusmid.created_at` (E); a restore test after that date warns (W). Physical test-object sets and the custody ACL, access-log and change-log pointers carry a `retain_until` not earlier than the test evidence's (R6-15). The entries held in the sealed member are checked in the custody run; without one the check is `not-run` when the development package declares physical test-object sets or uses `physical_object_id` in `splits.csv` | E/W |
| P3C-SUP-01 | `supplier_evidence.json` is present and complete (its seven fields, pointers resolving) whenever the model supplier is not the regulated user; `model_supplier` absent means an outside supplier (R6-50) (E). A pointer that is format-only because no QMS index was given warns (W) | E/W |

### 4.8 Items that do not apply

**R4-09** (MAY) An artefact or check MAY be marked not applicable only when its subject does not exist in the use case. Examples: no images, no supplier model, no human in the loop, no exclusions. R4-16 widens this for Level 3 items in a `non_critical` use.

**Subject absent, nothing recorded.** A check whose subject does not exist in the package, and which has no not-applicable entry, reports `pass` with the reason "nothing to check" (for example P1-SNAP-01 without lakehouse anchors, P1-EXC-01 without exclusions). A check outside the package's scope reports `not-run` with a reason that begins "not in scope" (4.3, R15-05). `n/a-justified` is reported only for a recorded entry (R4-10), or for the one case a check row names itself: P3-SYN-02 for a declared fictional example (`lusmid.synthetic_example` = `true`), reported with the reason and no `not_applicable[]` entry.

**R4-09a** (MUST, for validators) A not-applicable entry for a check whose subject exists fails, citing R4-09. For the checks below the subject always exists once the check is in scope (4.3), because the artefact they check is required at their level or the profile they cover is declared:

| Level | Checks whose subject always exists |
|---|---|
| 1 | P1-LAY-01, P1-FMT-01, P1-ROLE-01, P1-CRS-01, P1-CRS-02 (and the R4-11 checks) |
| 2 | P1-PRV-01, P1-LIN-01, P1-LIN-02, P1-XFR-01, P1-QUA-01, P1-QUA-02, P1-VER-01, P1-DIC-01, P1-CAT-01, P1-ODCS-01, P1-ODCS-02, P1-REF-01, P1-REF-02, P2-ALC-03, P2-GOV-01, P2-AUD-01, P2-RET-01, P2-SDV-01, P2-REL-01, P4-QC-02, P4-BAT-01 |
| 3 | Every P3 check in scope for the package's dataset role, when the use is critical or its criticality cannot be read (R4-16); P3-SYN-02 keeps its own subject test |
| 3+C | Every P3C check: module C has no optional items, and a P3C check runs only when it is in scope (4.7) |

For every other check, the validator tests the check's own subject: P2-ALC-04 (no review workflow) and P2-ALC-05 (no system actor) MAY be marked not applicable when their subject is absent. A system actor is present when an ALCOA+ constant has `actor_kind` = `system`, or when a constant or an actor column names a declared system account.

**R4-10** (MUST) Each such item is recorded in `lusmid.not_applicable[]` with `item` (artefact or check ID), `justification`, `decided_by` (individual ID, 5.5), `decided_at` and, for `gmp_record` packages, a QMS pointer. The validator reports it as n/a-justified.

**R4-11** (MUST NOT) These items are never marked not applicable: P1-DP-01/02/03, P1-HASH-01, P1-LIC-01, P1-CARD-01, P1-LNT-01, P1-RPT-01; P2-ALC-01/02 and P2-REC-01 when `record_class` = `gmp_record`; P3-INT-01, which checks the file that declares the criticality; and, when `criticality` is `critical` or cannot be read (R4-16), P3-SPL-01/02.

### 4.9 Conformance claims and the badge

**R4-12** (MUST) A claim takes the form: `LUSMID 0.1, Level 2, gmp-record + qc-results (self-checked with lusmid-validate 0.1.0 on 2027-03-01)`. It names the frozen dataset version and the canonical hash, and links to the report.

**R4-13** (MUST) The badge is text only, for example `LUSMID 0.1 | Level 2 | gmp-record | self-checked 2027-03-01`, with no seal, tick or shield graphic, and links to the report. While R4-17 applies, no Level 3 or 3+C badge exists.

**R4-14** (MUST NOT) No claim, badge, card or description combines the name with "certified", "compliant", "approved", "GMP-validated" or their translations (15.7).

**R4-15** (MAY) A public, opt-in registry takes entries by pull request with the report attached, filed per specification version. This follows the conformance-listing pattern of Certified Kubernetes ([cncf/k8s-conformance](https://github.com/cncf/k8s-conformance), chk 2026-12-06) and the levelled OpenSSF badge ([OpenSSF criteria](https://www.bestpractices.dev/en/criteria), chk 2026-12-06). A company may list as "anonymous site" only with its written permission. Internal datasets show the badge only in their own catalogue, as an ODCS custom property.

### 4.10 How each requirement is verified

**R4-20** (MUST) Every requirement ID carries one "verified by" value: `check <ID>`, `manual: QA checklist` (the QA checklist of the LUSMID adoption kit, a companion document, not yet published), `Steward obligation`, `validator behaviour` (Clause 15, tested with fixtures) or `site process (outside package conformance)`. Annex F lists the values for this text; it is the draft of `requirements.csv`.

**Obligations outside package conformance (informative summary).** These requirements bind the Steward or the site and cannot be checked in a package: immutable published files and namespaces (R5-11, R14-02); the vocabulary register (R8-01, R8-04); release, crosswalk and deprecation policy (R14-01, R14-07, R14-08, R14-09); requirements traceability (R15-13); the site's scope reassessment (R6-02a), retention period choice (R6-16), identity map (R13-05a), distribution records (R13-12a), receiving-site evaluation (R13-13), document control of GMP records (R13-14) and non-indexing of internal data (R13-03).

---

## 5 Metadata model: a profile of Data Package, Croissant, DCAT-AP and ODCS

### 5.1 Principle

There is no new container and one source of truth. The canonical file is `datapackage.json`, a Data Package v2 descriptor that also serves as the file manifest. Every other metadata file is generated from it by `lusmid build` and carries its canonical hash. Value constraints (ranges, patterns, enumerations, code lists, foreign keys) live in Table Schema and, for RDF views, in SHACL shapes. They do not live in Croissant: the Croissant 1.1 Field has no constraint properties in the specification text read for this draft ([Croissant 1.1](https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html), chk 2026-12-06).

### 5.2 Package layout

File names are neutral so they can be used unchanged in a formal deliverable.

```
<package>/
  datapackage.json            canonical descriptor and manifest (5.3)
  README.md                   dataset card (11)
  croissant.json              generated view (5.8.1)
  data/<table>.parquet|.csv   data tables
  images/                     FileSet folders with a Parquet index table (5.11)
  provenance.json             (9)
  quality.json                (10)
  dictionary.csv              generated view (5.8.5)
  exclusions.csv              (9.5)
  dcat.jsonld | odcs.yaml     generated views (5.8.2, 5.8.3)
  crosswalk.json              generated view (5.8.4)
  SHA256SUMS                  optional generated view (5.8.6)
  codelists/<list>.csv        site code lists (6.16)
  evidence/
    refs.json                 QMS pointer index (5.7)
    audit_trail_refs.json     (6.7)
    retention.json            (6.9)
    retention_inputs.csv      per-batch retention inputs (6.9)
    retained_records.csv      hash list of the retained raw set (9.5)
    intended_use.json         (6.13.1)
    split.json, splits.csv    (6.13.3)
    labels.json               (6.13.6)
    preprocessing.json        (6.13.8; Level 2 when free text exists, R13-06)
    monitoring_baseline.json  (6.13.9)
    model_bindings.csv        (6.13.10)
    test_events.csv           first test use without module C (6.13.10)
    hitl_log.parquet          (6.13.11)
    set.json                  package set for 3+C (4.7)
    custody.json              (6.14.2)
    test_usage_log.csv        (6.14.3)
    test_plan_ref.json        (6.14.4)
    predictions.parquet       (6.14.5)
    change_triggers.json      (6.14.7)
    supplier_evidence.json    (6.14.8)
    use_gate.json             (6.17)
  conformance_report.json     validator output, never edited by hand (15.5)
  conformance_report.json.sha256   plain sha256 of the report file (15.5)
  conformance_report.html     validator output
  release_ref.json            QA release pointer, added after release (6.8, 5.12)
  badge.svg                   text only (4.9)
```

**R5-01** (MUST) The package root contains `datapackage.json` and `README.md`. Other files are present as required by the claimed level and profiles.

**R5-01a** (MUST) Every JSON file of the package (`datapackage.json`, the evidence JSON files and the JSON and JSON-LD views) is I-JSON ([RFC 7493](https://www.rfc-editor.org/rfc/rfc7493.html), chk 2026-12-11):

| Rule | Detail |
|---|---|
| Encoding | UTF-8 |
| Strings | No unpaired surrogate and no noncharacter, also not written as an escape: a lone `\udc00` is not allowed; an escaped pair such as `\ud800\udead` is one character and is allowed |
| Objects | No two members with the same name |
| Numbers | No number beyond the magnitude or precision of an IEEE 754 double (for example `1e400`). `NaN` and `Infinity` are not JSON numbers and are not used |

Without these rules the RFC 8785 form, and so the canonical hash (R5-08), cannot be computed. A descriptor that breaks them fails the checks that hash it (P1-HASH-01, P1-VIEW-01, P1-ODCS-01). An evidence JSON file that holds a lone surrogate is reported as not valid UTF-8 JSON by every check that reads it. Checks: P1-HASH-01, P1-VIEW-01, P1-ODCS-01.

**R5-01b** (MUST) A JSON file does not begin with a byte-order mark (BOM) ([RFC 8259 s.8.1](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.1), chk 2026-12-11). A `datapackage.json` with a BOM is a descriptor-parse error (R15-06); an evidence JSON file with one is unreadable. A CSV file MAY begin with one UTF-8 BOM; readers drop it, and it is not part of the first column name.

**R5-02** (MUST) Files listed in 5.2 use exactly these names and locations. The names bind only at their 5.2 locations: at the package root, and under `evidence/` for the evidence files. A file elsewhere that shares a name (for example a table `data/labels.json` or `codelists/README.md`) is a different file and is allowed. Data tables (`lusmid:role` `data`) live under `data/` and code lists under `codelists/`. The evidence files with one row per record (`evidence/splits.csv`, `evidence/retained_records.csv`, `exclusions.csv`) and the text views `dictionary.csv` and `SHA256SUMS` keep their CSV or text form whatever the format of the data tables; 0.1 has no Parquet form of them. Check: P1-LAY-01.

> Editor's note: a Parquet form of the per-record evidence files (same columns, `.parquet`) is proposed for 0.2, so that a Parquet-only package with 10^6 records need not carry 10^6-row CSV files (Annex E).

LUSMID sets no maximum cell length. A validator reads a CSV cell of any length.

**R5-03** (MUST) Validator outputs (`conformance_report.*`, `badge.svg`) and `release_ref.json` are not edited by hand (except that `release_ref.json` is written once at release) and are not listed in the descriptor, so they never change the canonical hash. They reference the canonical hash instead. A pre-release run writes its report into the package root (5.2). A release-verification run (R6-14) writes its report outside the frozen package, so that the pre-release report cited by `release_ref.json` stays unchanged; the validator refuses a release-verification run whose report folder is the package folder or lies inside it.

### 5.3 Canonical descriptor

**R5-04** (MUST) `datapackage.json` is a valid Data Package v2 descriptor whose `$schema` is the LUSMID profile IRI (5.6). The profile is a JSON Schema 2020-12 document that includes the Data Package v2 base profile through `allOf`, which is the documented Data Package v2 extension mechanism ([Data Package extensions](https://datapackage.org/standard/extensions/), chk 2026-12-06). The published Data Package v2 profiles are JSON Schema draft-07; the 2020-12 LUSMID profile includes them unchanged by `$ref`. Check: P1-DP-01.

**R5-04a** (MUST, for validators) The Data Package v2 text defines the `list` field type, but the published 2.0 JSON profiles (`datapackage.json`, `dataresource.json`, `tableschema.json`) omit it ([Data Package profile 2.0](https://datapackage.org/profiles/2.0/datapackage.json), chk 2026-12-11; [Table Schema profile 2.0](https://datapackage.org/profiles/2.0/tableschema.json), chk 2026-12-11: its type list has no `list`). Until the profiles are fixed upstream, validators use copies with `list` added as the text defines it. The original files are kept byte for byte, and each copy is stored with its sha256 (R15-02).

**R5-05** (MUST) Every file in the package is listed as a resource with `path`, `bytes` and a sha256 `hash` (a live copy MAY omit `bytes` and `hash`, R4-04), written `sha256:<64 lowercase hex>` (the Data Package v2 encoding for a non-default algorithm; to be confirmed, E.2). Two kinds of file are not listed: validator outputs and `release_ref.json` (R5-03), and the exact paths listed in a FileSet index table (R5-37). There is no other exemption, and none for a folder under `data/` or `evidence/`. A retained raw set kept in the package folder (9.5) is therefore a listed resource with `lusmid:role` `evidence`. Resource `name`s are unique in the descriptor, as Data Package v2 requires ([Data Resource](https://datapackage.org/standard/data-resource/), chk 2026-12-11), and so are resource `path`s. Tables are `type: "table"` with an inline or referenced Table Schema. Check: P1-HASH-01.

**R5-06** (MUST) Each resource carries `lusmid:role`, one of `data`, `card`, `evidence`, `view`, `payload`, `codelist` or `fileset-index`. Check: P1-ROLE-01.

**R5-07** (MUST) Each table declares `primaryKey` (a natural key, or `lusmid_record_id`, 8.6) and `missingValues` (R7-01). Check: P1-DP-02.

**R5-08** (MUST) The **canonical hash** is the lowercase hexadecimal sha256 of the RFC 8785 (JCS) canonical form of the descriptor after removing (a) the field `lusmid.package_hash` and (b) the `bytes` and `hash` properties of every resource whose `lusmid:role` is `view`. It is recorded in `lusmid.package_hash`. The **sealed hash** of a sealed test package (3+C, R4-19, R6-46) is computed in the same way from its descriptor without the resources `evidence/test_usage_log.csv` and `evidence/predictions.parquet`, which the test run writes after sealing. Check: P1-HASH-01.

> Editor's note: rule (b) breaks the circle in which views carry the canonical hash while the descriptor lists the views' own hashes (E.1.2).

**R5-08a** (SHOULD) RFC 8785 writes every JSON number as an IEEE 754 double ([RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html), chk 2026-12-11; this number rule not re-read). An integer above 2^53 in magnitude can therefore change when the descriptor is canonicalised, so two descriptors that differ only in such an integer share a canonical hash. Values of that size in the descriptor, such as long system identifiers, are written as strings (R7-09). Resource `bytes` stays an integer, as Data Package v2 defines it. Verified by: manual QA checklist.

**R5-09** (MAY) A view in `sha256sum` format (`SHA256SUMS`) MAY be generated for tools that expect one. Its bytes are fixed in 5.8.6.

**R5-09a** (SHOULD) The card gives a short "How to load" snippet that reads each table with the descriptor's types. With default settings, plain pandas, DuckDB and Hugging Face `datasets` guess some types wrong without the descriptor, for example date-times with an offset read as text and version codes such as `2026.1` read as numbers.

### 5.4 The `lusmid` package block

The block is a top-level property of `datapackage.json`.

| Field | Type | Required | Values and notes |
|---|---|---|---|
| `spec` | IRI | MUST | LUSMID specification IRI, for example `https://w3id.org/lusmid/spec/0.1` (proposed, 5.6) |
| `level_claimed` | string | MUST | `1`, `2`, `3` or `3+C`. The validator confirms or downgrades it |
| `profiles` | array of profile IDs | MUST | For example `["lusmid:gmp-record/0.1", "lusmid:qc-results/0.1"]` |
| `record_class` | string | MUST | `gmp_record`, `public_reference` or `research` |
| `access` | string | MUST | `public`, `restricted` or `internal` |
| `personal_data` | string | MUST | `none`, `pseudonymised` or `personal` (13.2) |
| `licences` | array | MUST | Package licences: objects `{name, path?, title?}`; `name` is an SPDX ID or `LicenseRef-<publisher>-<slug>`, and a `LicenseRef` needs a terms `path`. A table resource MAY carry its own Data Package `licenses`; see the licence rule below |
| `dataset_version` | string | MUST | SemVer with build metadata, for example `1.2.0+data.2027-03-01` (14.3) |
| `frozen` | boolean | MUST | `true` for a frozen version, `false` for a live copy |
| `regulatory_baseline` | string | MUST | Pinned crosswalk ID matching `^xw-YYYY.MM-<id>$`, where `<id>` is lowercase letters, digits, `.` and `-` (pattern `^xw-\d{4}\.\d{2}-[a-z0-9.-]+$`), for example `xw-2026.12-a22draft2025-07` |
| `created_at` | RFC 3339 datetime | MUST | Creation time of this frozen version |
| `package_hash` | string | MUST when frozen | Canonical hash (R5-08) |
| `residency` | array | MUST when access is not public | Allowed processing and storage locations (ISO 3166-1 alpha-2 codes or named regions) |
| `external_llm_allowed` | boolean | MUST when access is not public | Whether the data may be sent to an AI service outside the company's control |
| `actor_id_pattern` | regular expression | MUST when `record_class` = `gmp_record` | Pattern of individual user IDs, set by the site: pseudonymous IDs from the identity register, or system-of-record user IDs in private mode (6.5, R13-05). See "Individual ID" in 5.5 |
| `identity_map_ref` | pointer reference | MUST when actor values are pseudonymised | `{ref_id}` of the identity-map version used (R13-05a) |
| `dataset_role` | string | MUST at Level 3 | `development`, `test`, `monitoring` or `full` (R4-18) |
| `synthetic_example` | boolean | MAY | `true` only for a declared fictional example package (Annex B.1); such a package can never be GMP evidence |
| `synthetic_data_status` | string | MAY | `none`, `train_tune_only` or `includes_test`; written to the Croissant view as `lusmid:syntheticDataStatus` (R5-17). When absent: `includes_test` if `synthetic_example` is `true`, else `none` |
| `site_namespace` | string | SHOULD when site-local IDs are present | Prefix for site-local identifiers (8.5) |
| `governance` | object | MUST for gmp-record: `gmp_scope_decision` from Level 1, the rest from Level 2 | See 6.6 |
| `not_applicable` | array | MAY | See 4.8 |
| `lakehouse_anchors` | array | MAY | See 5.10 |
| `external_anchor` | object | MAY | `{kind, doi?, uri?, signature_path?}`; `kind` is `doi_record` or `detached_signature`; `doi` matches `^10\.\d{4,}/\S+$`. See 5.12 |

**Licence rule.** A table's **effective licence** is the first entry of its own `licenses`, else the package licence when `lusmid.licences` has exactly one entry. A table that lists more than one licence (dual licensing) is placed by the first one listed. A package has more than one licence when `lusmid.licences` and the resource-level `licenses` together name more than one licence. Then every table MUST have an effective licence, so a table with none fails (P1-CRS-03). The effective licence drives the per-licence Croissant files (R5-18) and the DCAT Distribution licence (R5-27).

> Editor's note: the 0.1 build places a dual-licensed table by its first listed licence only. Whether such a table also goes in the Croissant file of each of its other licences is open (Annex E).

### 5.5 Field-level keys and reserved columns

Data Package v2 allows extra properties on a Table Schema field ([Data Package extensions](https://datapackage.org/standard/extensions/), chk 2026-12-06). LUSMID uses these:

| Key | Required | Meaning |
|---|---|---|
| `lusmid:unit` | MUST on `number` and `integer` fields that are not money | UCUM code; `1` for dimensionless; counts use `{count}` |
| `lusmid:currency` | MUST on money fields | ISO 4217 code (8.4) |
| `lusmid:vocabulary` | SHOULD on code and identifier fields | ID from the vocabulary register (Clause 8). A field with this key is an identifier (R7-09) |
| `lusmid:origin` | MUST from Level 2 | `raw` or `derived` (9.3) |
| `lusmid:derivedBy` | MUST when origin is `derived` | Activity ID in `provenance.json` |
| `lusmid:alcoa` | MAY | ALCOA+ role of the field (6.5); the table-level map takes precedence |
| `lusmid:subgroup` | MUST on subgroup columns at Level 3 | Subgroup dimension ID from `intended_use.json` |
| `lusmid:criticality` | SHOULD in gmp-record | `critical` or `non_critical`, the field's data criticality, used by P2-MAN-01 |
| `lusmid:personal` | MUST when the field holds personal data | W3C Data Privacy Vocabulary category IRI (13.2) |
| `lusmid:entity` | MAY | `organisation` for organisation-name columns |
| `lusmid:missingMeaning` | MAY | Explanation of codes that look like missing but carry a meaning (R7-02); fills the dictionary column `missing_meaning` |
| `lusmid:missingRetireBy` | MUST when a field-level `missingValues` lists legacy placeholders | Retire date of those placeholders, `YYYY-MM-DD` (R7-01) |
| `lusmid:timezoneAssumed` | MUST on a raw source local-time string kept under R7-04a | IANA time-zone name assumed for the source values |
| `lusmid:retrievalMode` | MUST on time-series resources in batch-process | `recorded`, `interpolated` or `aggregated:<function>:<interval>` (R6-24) |
| `lusmid:attribution` | MUST on actor fields holding shared or generic account values | `shared_account` (R6-08) |
| `lusmid:freeText` | MAY | Boolean. `true` marks a free-text field; `false` is the explicit opt-out from the validator's free-text rule (R13-06, P2-TXT-01) |
| `lusmid:verificationRecord` | As R6-05b and P2-MAN-01 | Pointer reference `{ref_id}` to a listed pointer of kind `verification_record` (second-person or validated-OCR verification); also a table-level key |
| `lusmid:attributionDecision` | MAY with `lusmid:attribution` | Pointer reference `{ref_id}` to an `approval` pointer: the QA risk decision under which shared-account records are kept (R6-07, R6-08). When a QMS index is given, it resolves and is in force |
| `lusmid:synthetic` | MUST on resources that hold synthetic records | `true` (R6-34a); a resource-level key |

Shared-account values still take the role-only test of R6-07. A table with a `shared_account` field MUST NOT map an actor role to a system actor. The card's Composition section discloses each such field: it names the field or its table and says that the field holds a shared or generic account (R6-08).

Table-level keys (in the Table Schema): `lusmid:recordStatus`, `lusmid:systemOfRecord`, `lusmid:originalMedium`, `lusmid:alcoaMap`, `lusmid:reviewState` (6.5); `lusmid:trueCopyProcedure`, `lusmid:captureProcedure` and `lusmid:verificationRecord`, each a pointer reference (R6-05, R6-05b); `lusmid:profileTable` (`qc_results`, `batch` or `time_series`) and `lusmid:profileMap` (profile field name to a column name or `{"constant": <value>}`, 6.11); `lusmid:timeSeries` and `lusmid:retrievalMode` (6.12, R6-24); `lusmid:sequenceFields` (array of field names whose values are non-decreasing in file order, R6-09) and `lusmid:manualEntry` (boolean; `true` when people can enter or edit records of the table, R6-08). A key that holds a pointer, such as `lusmid:systemOfRecord`, holds a pointer reference (5.7), for example `{"ref_id": "ref-val-lims-01", "sha256": "<hex>"}`.

Resource-level keys (on the resource in the descriptor): `lusmid:role` (R5-06), `lusmid:synthetic` (R6-34a), `lusmid:payloadStandard` (R6-03; not checked in 0.1) and `lusmid:master`. `lusmid:master` is used on `exclusions.csv`, which cannot carry a key of its own: it names the decision file's master as a pointer reference `{ref_id}` or a published record `{uri, document_id, version, sha256}`, with an optional boolean `rule_based` (R6-13, R9-05a).

**Reserved column names:** `lusmid_record_id`, `is_synthetic`, `source_id`, `licence_id`, `retrieved_at`, `redaction_status`, `value_kind`, `tz_ambiguous`.

**Individual ID.** A value is an **individual ID** when it fully matches `lusmid.actor_id_pattern` (the pattern test applies only when the pattern is declared) and is not a declared system ID. A **system ID** is the `id` of a provenance agent of kind `system`, or the constant of an actor-role entry in `lusmid:alcoaMap` with `actor_kind` = `system`. An empty value is not an individual ID. The definition applies wherever this specification asks for an individual ID, including `decided_by`, `attested_by` (in `gmp_record` packages), `exported_by`, the source verifier and the extraction-review reviewer. An actor-role constant that names a system ID is a system actor and MUST carry `actor_kind` = `system`. Actor-role column values MUST NOT name a system ID. A system actor's evidence pointer is listed in `refs.json` with kind `validation_report` or `sop` (R6-08).

**R5-10** (MUST) During the 0.x series the validator accepts the ADS-1 keys `x_unit`, `x_currency`, `x_vocabulary` and `x_entity` as aliases of the matching `lusmid:` keys and reports a warning (Annex B).

> Editor's note: money and counts given in thousands (for example a statistics table in euro thousand) have no key for the scale in 0.1. The scale is stated in the field `description`. A key such as `lusmid:scale` is proposed for 0.2 (Annex E).

### 5.6 Namespaces (proposed only)

Nothing below has been registered. The choice is the Steward's.

| Item | Proposed IRI |
|---|---|
| Base | `https://w3id.org/lusmid/` (fallback: a path under priyalifescience.com) |
| Specification | `https://w3id.org/lusmid/spec/0.1` |
| Vocabulary | `https://w3id.org/lusmid/terms/0.1/`, prefix `lusmid:` (the IRI the reference build writes in the `@context` of its views) |
| Data Package profile | `https://w3id.org/lusmid/profiles/0.1/datapackage.json` |
| Profiles | `https://w3id.org/lusmid/profile/<name>/0.1` |
| JSON Schemas | `https://w3id.org/lusmid/schemas/0.1/<name>.schema.json` |
| Table Schemas | `https://w3id.org/lusmid/schemas/0.1/<name>.tableschema.json` |
| SHACL shapes | `https://w3id.org/lusmid/shapes/0.1/lusmid.ttl` |

w3id.org identifiers are obtained by a GitHub pull request with redirect rules, and the service only redirects ([w3id.org](https://w3id.org/), chk 2026-12-06). That lets a future neutral home repoint the redirects without breaking term IRIs.

**R5-11** (MUST) Files published under a versioned path are immutable once published.

**R5-12** (MUST NOT) The Steward does not restrict use of the prefix and namespace: the naming policy (FW.7) grants anyone free use of them.

### 5.7 Pointer objects and `evidence/refs.json`

A pointer object references evidence that only the QMS, LIMS, MES or IT can hold.

| Field | Type | Required | Notes |
|---|---|---|---|
| `ref_id` | string | MUST | Unique within the package |
| `kind` | string | MUST | `sop`, `approval`, `audit_trail_export`, `access_log`, `access_control_list`, `validation_report`, `test_plan`, `deviation`, `change_control`, `true_copy_procedure`, `capture_procedure`, `verification_record`, `package_release` or `run_record`. `run_record` is a collector's hash-bound run log, used as the `audit_trail_ref` of a `public_reference` transfer; `audit_trail_export` stays the kind for system audit trails |
| `system` | string | MUST | System class and ID, `<class>:<id>` with a lowercase class, for example `eqms:QMS-01` |
| `document_id` | string | MUST | Controlled document or record ID |
| `version` | string | MUST | Document version |
| `approved_at` | RFC 3339 datetime | MUST for `approval` and `package_release` pointers; MAY for `test_plan` pointers | For a `test_plan` pointer without it, the QMS index row's `approved_at` gives the approval time (P3-INT-02) |
| `sha256` | string | SHOULD; MUST for GMP-decision masters (6.8), `approval` and `package_release` pointers | Hash of the controlled copy or export, 64 lowercase hex |
| `bound_sha256` | string | MUST for pointers that approve a package file or package (6.8, 5.12) | sha256 of the exact package file, or the package hash, that the controlled record cites |
| `effective_from` | RFC 3339 date | MUST for `sop` pointers in `gmp_record` packages | First day on which the cited version was effective (P1-REF-03) |
| `effective_to` | RFC 3339 date, empty or null | MAY | Last day on which the cited version was effective. Empty, null or absent means in force at `retrieved_at`. A value before `effective_from` fails |
| `uri` | string | MAY | Never containing credentials (credential rule, 5.8.2) |
| `retrieved_at` | RFC 3339 datetime | MUST | When the pointer was taken |
| `attested_by` | string | MUST | Who took the pointer; in `gmp_record` packages an individual ID (5.5) |
| `attested` | boolean | MAY | `true` when the pointer is attested but cannot be resolved offline; reported with the status "attested, not resolvable offline" (15.6) |
| `code_version` | string | MAY | The commit or script version that a `change_control` or `validation_report` pointer covers; compared with the citing activity's code version by P1-LIN-02 (R9-01a) |

A **pointer reference** is how other files cite a listed pointer:

- an object with a `ref_id` (and optionally `kind` and `sha256`) anywhere in the descriptor's `lusmid` block, in the Table Schemas, or in a listed evidence JSON file;
- in a listed evidence JSON file, a string or a list of strings under a key named `ref`, `refs`, `*_ref` or `*_refs`, except `method_ref` (which names a measurement method);
- in a data column that this specification marks as pointer-valued. In 0.1 that is only the qc-results `investigation_ref` (R6-21); `raw_data_ref` holds system locators, not pointers.

`refs.json` and `release_ref.json` are not scanned for pointer references. An inline pointer reference whose `kind`, `sha256`, `bound_sha256`, `system`, `document_id` or `version` differs from the `refs.json` entry fails (case-insensitive comparison).

The QMS index export pointer `export_interface_ref` in `qms_index.meta.json` (R13-10a) sits outside the package. It is a full pointer object of kind `validation_report`, resolved by P1-REF-02 against the same QMS index. If it does not resolve, the confirmed level is capped (R15-10a) and P1-REF-02 does not fail for that reason.

**R5-13** (MUST) From Level 2, and from Level 1 for the `gmp_record` scope-decision pointer, every pointer reference in the package names a pointer listed in `evidence/refs.json`. An unlisted pointer fails whatever the package's criticality: R4-16 lowers only the subject of a Level 3 check, never an unlisted pointer inside it (for example `justification_ref`, `review_justification_ref`, `overlaps[].justification_ref`, `procedure_ref`, `labeller_qualification_ref`, `equipment_ref`, `adjudication_refs` or `synthetic.justification_ref`). An unlisted pointer never counts as a recorded justification. A listed justification covers what it names, such as a whole subgroup or every non-final test record. In a 3+C package set, the placement table of 6.14 says which member's `refs.json` lists the pointers that the set's files cite. Check: P1-REF-01.

```json
{
  "$schema": "https://w3id.org/lusmid/schemas/0.1/refs.schema.json",
  "refs": [
    {"ref_id": "ref-sop-ext-01", "kind": "sop", "system": "eqms:QMS-01",
     "document_id": "SOP-DATA-0042", "version": "3", "effective_from": "2027-01-15",
     "sha256": "<hex>", "retrieved_at": "2027-02-01T08:00:00+00:00", "attested_by": "U-7Q2K9P"}
  ]
}
```

> Editor's note: 0.1 has no pointer kind for an identity-map version (R13-05a) or an investigation (R6-21); such pointers use the nearest listed kind, and their kind is not checked. Whether `attested_by` can be optional for format-only pointers outside `gmp_record`, or name a role, is open (Annex E).

### 5.8 Generated views

**R5-14** (MUST) Every view in JSON, YAML or JSON-LD carries the canonical hash under `lusmid:packageHash` (in ODCS, inside `customProperties`). The text views `dictionary.csv` and `SHA256SUMS` are checked by regenerating them byte for byte (5.8.5, 5.8.6); a text view the validator cannot regenerate is reported as a warning. Check: P1-VIEW-01.

#### 5.8.1 `croissant.json` (Croissant 1.1 + RAI 1.0)

- **R5-15** (MUST) `dct:conformsTo` lists `http://mlcommons.org/croissant/1.1`, `http://mlcommons.org/croissant/RAI/1.0` and the LUSMID spec IRI. LUSMID terms are declared under one prefix in `@context`; where a consumer cannot take a term, `sc:additionalProperty` is the fallback. This follows the GeoCroissant pattern, which lists base and extension in `conformsTo` ([GeoCroissant 1.0](https://docs.mlcommons.org/croissant/docs/croissant-geo-spec.html), chk 2026-12-06).
- **R5-15a** (MUST) The file has an inline `@context` (no remote context) declaring the prefixes `cr`, `rai`, `dct`, `prov` and schema.org, `@type` `sc:Dataset`, and non-empty `conformsTo`, `name`, `description`, `license`, `url`, `creator` and `datePublished`. They come from the descriptor's `title`, `description`, `homepage`, `contributors` (role creator) and `lusmid.created_at`; `lusmid build` stops and lists what to fill when any is missing. Check: P1-CRS-01.

> Editor's note: mlcroissant 1.1.1 enforces fewer properties than the Croissant 1.1 text lists. The R5-15a list is to be checked against the Croissant 1.1 text before 0.2.

- **R5-16** (MUST) `sdVersion` holds the version of the metadata only. The LUSMID version is expressed in `conformsTo`.
- **R5-17** (MUST) The file carries the minimal RAI and provenance set that NeurIPS 2026 requires for dataset submissions: `rai:dataLimitations`, `rai:dataBiases`, `rai:personalSensitiveInformation`, `rai:dataUseCases`, `rai:dataSocialImpact`, `rai:hasSyntheticData`, `prov:wasDerivedFrom` and `prov:wasGeneratedBy` ([NeurIPS 2026 hosting guidelines](https://neurips.cc/Conferences/2026/EvaluationsDatasetsHosting), chk 2026-12-06). Because `rai:hasSyntheticData` was not found in the published RAI 1.0 vocabulary file, the same value is also given as `lusmid:syntheticDataStatus` (`none`, `train_tune_only`, `includes_test`, from `lusmid.synthetic_data_status`). `rai:hasSyntheticData` is `true` exactly when the status is not `none`. The texts come from the card:

| Croissant field | Card source (11) |
|---|---|
| `rai:dataUseCases` | Uses section, without the "Not for" list and the Known biases sub-heading |
| `rai:dataLimitations` | The "Not for" list under Uses, items joined by `; ` |
| `rai:dataBiases` | A `### Known biases` sub-heading under Uses or Composition |
| `rai:personalSensitiveInformation` | `lusmid.personal_data`, plus the Composition sentences on personal data |
| `rai:dataSocialImpact` | Motivation section |
| `prov:wasDerivedFrom` | Collection section |
| `prov:wasGeneratedBy` | Preprocessing/cleaning/labelling section |

> Editor's note: a fully fictional package has no exact `syntheticDataStatus` value in 0.1; an `all_synthetic` value is proposed (Annex E).

- **R5-18** (MUST) Licence is a dataset-level property in Croissant ([Croissant 1.1](https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html), chk 2026-12-06). A package with more than one licence (5.4 licence rule) emits one Croissant file per licence (`croissant.<licence-slug>.json`, the slug being the licence name in lowercase with runs of other characters replaced by `-`) and no `croissant.json`. Each file lists only the tables whose effective licence is its licence. Check: P1-CRS-03.
- **R5-19** (MUST) Images and other file collections are described as a `cr:FileSet` plus a RecordSet over the Parquet index table (5.11). The generator writes one FileSet per top-level folder named in the index's `path` column, with `includes` = `<folder>/*`.
- **R5-20** (MAY) `contentUrl` MAY point to internal storage; Croissant does not require public URLs. For internal packages see Clause 13.
- **R5-20a** (MUST) Each table resource has one `cr:FileObject` whose `name` is the package path; `contentUrl` is the package path or a URL. The validator maps a FileObject to a package file through its `contentUrl` when that is a path, else through its `name`, and the FileObject `sha256` equals the descriptor hash. Every field of the table's Table Schema is mapped by a Croissant field with `source.extract.column`. Check: P1-CRS-01.
- **R5-20b** (MUST) Croissant `encodingFormat` writes Parquet as `application/x-parquet`, the form mlcroissant 1.1.1 reads; the descriptor keeps the registered `application/vnd.apache.parquet`. Field `dataType` follows Table Schema `type`:

| Table Schema type | Croissant `dataType` |
|---|---|
| `string` | `sc:Text` |
| `integer`, `year` | `sc:Integer` |
| `number` | `sc:Float` |
| `boolean` | `sc:Boolean` |
| `date` | `sc:Date` |
| `yearmonth` | `sc:Date` with `source.format: "%Y-%m"` |
| `datetime` | `sc:DateTime` |
| `time` | `sc:Time` |
| any other type | `sc:Text` |

- **R5-20c** (MUST at Level 3) The file declares the splits of `evidence/splits.csv` (6.13.3, R6-27): a `cr:FileObject` for `evidence/splits.csv`; a `splits` RecordSet with `dataType` `cr:Split`, mapping train to `cr:TrainingSplit`, tune to `cr:ValidationSplit` and test to `cr:TestSplit`; and a `split_assignment` RecordSet with the fields `table`, `record_id` and `split`, where `split` references `splits/name`.
- LUSMID links to the Croissant text and never copies it (FW.5).

#### 5.8.2 `odcs.yaml` (ODCS v3.2.0), required for internal and restricted packages from Level 2

The normative schema is the ODCS v3.2.0 JSON Schema at [odcs-json-schema-v3.2.0.json, tag v3.2.0](https://raw.githubusercontent.com/bitol-io/open-data-contract-standard/v3.2.0/schema/odcs-json-schema-v3.2.0.json) (chk 2026-12-09), stored with its sha256 (R15-02). Published copies of the v3.2.0 schema differ.

- **R5-21** (MUST) `apiVersion: v3.2.0` and `kind: DataContract`. The `schema` section has one object per table resource, named as the resource, whose `properties` list the Table Schema fields in order. Every `quality.json` claim has one quality rule carrying `lusmid:claimId`; a claim that is not scoped to a table goes to the top-level custom property `lusmid:unscopedQualityClaims`. `team` has a member per governance role ID (`username` = the ID). `roles` has one entry per governance role name, and no access value is claimed: ODCS roles are IAM roles, and access is granted in the site's own systems. Check: P1-ODCS-01.
- **R5-21a** (MUST) Field `logicalType` follows Table Schema `type`: `string`, `integer`, `number`, `boolean`, `date`, `time`, `object` and `array` keep their name; `datetime` becomes `timestamp`; `year` becomes `integer`; `list` becomes `array`. `yearmonth`, `duration`, `geopoint`, `geojson` and `any` have no ODCS logicalType and are given only as `physicalType`. Check: P1-ODCS-01.
- **R5-22** (MUST) `servers` has one entry per source system: every `source_system_id` in the ALCOA maps and in `provenance.json`. Each entry has `type: custom`, names the system in `server`, and has no connection details. `servers` never contain credentials (credential rule below). Check: P1-ODCS-02.
- **R5-23** (MUST) The `context` block holds only what ODCS v3.2.0 allows there: `instructions`, `verifiedStatements` and `constraints`. ODCS v3.2.0 added this block for AI agents ([ODCS changelog](https://bitol-io.github.io/open-data-contract-standard/latest/changelog), chk 2026-12-06). The block is filled as follows. Check: P1-ODCS-02.

| Source | In `context` |
|---|---|
| The card's intended-use text (Uses) | `instructions` |
| Each card "Not for" item | One `constraints` entry whose whole text is the item. Whitespace and case are folded, trailing `.`, `;` or `:` and a leading "Not for:" are ignored. A constraint that only contains the item does not count |
| `lusmid.residency` | A constraint whose text names each code, carrying the custom property `lusmid:residency` with the same codes |
| `lusmid.external_llm_allowed` = `false` | A constraint whose text states that external LLM processing is not allowed, carrying `lusmid:externalLlmAllowed` = `false` |
| `lusmid.external_llm_allowed` = `true` | No constraint; the top-level `customProperties` carry `lusmid:externalLlmAllowed` = `true` |

A missing `residency` or `external_llm_allowed` in a package that is not public fails (R13-08).

- **R5-24** (MUST) LUSMID fields go in `customProperties` with `vendor: lusmid`. ODCS v3.2.0 requires tools to preserve unknown vendor values ([ODCS custom properties, v3.2.0](https://raw.githubusercontent.com/bitol-io/open-data-contract-standard/v3.2.0/docs/custom-other-properties.md), chk 2026-12-06). Check: P1-ODCS-01.
- **R5-25** (SHOULD) `authoritativeDefinitions` link to the clauses of this specification.

**Credential rule** (used for `servers`, the lakehouse `catalog` (5.10) and every pointer `uri` (5.7)). A finding names the place and the kind of credential, never the value.

| Test | Hit when |
|---|---|
| Credential key | The key name, split into words (snake, kebab and camel case), contains a credential term (password, passwd, passphrase, secret, token, credential, api key, access key, private key, account key, shared key, master key, signing key, SSH key, connection string, shared access, SAS token), or one of its words is pwd, pass, auth, authorization, sas, sig, signature, pat, bearer or cookie; **and** the value looks secret: it is not empty, not a boolean, not a mechanism or state word (for example `kerberos`, `oauth2`, `none`, `disabled`), not a reference or placeholder (for example `${VAR}`, `<...>`, `vault:...`) and not prose (several words including a common English word, for example "see vault") |
| Value pattern (every string, whatever its key) | `user:password@` in a URI; a credential query or connection-string parameter (for example `password=`, `token=`, `sig=`, `AccountKey=`) with a value that looks secret; presigned-URL credential or signature parameters; an `Authorization` header with a credential; a Basic credential; known access-token and key prefixes (for example `AKIA`, `ghp_`, `glpat-`, `xox`, `AIza`, `hf_`, `sk-`); a private-key block; a JWT |

#### 5.8.3 `dcat.jsonld` (DCAT-AP 3.0.1), required for public packages from Level 2

The view has one `dcat:Dataset` and no `dcat:Catalog`.

- **R5-26** (MUST) The Dataset carries `dct:conformsTo` the LUSMID spec IRI and `dct:accessRights` from the EU Access Rights table matching `lusmid.access`: `PUBLIC`, `RESTRICTED` or `NON_PUBLIC` ([DCAT-AP 3.0.1](https://semiceu.github.io/DCAT-AP/releases/3.0.1/), chk 2026-12-06). The Dataset carries no licence. Check: P1-CAT-01.
- **R5-27** (MUST) Licences sit on each Distribution, not on the Dataset, as DCAT-AP 3.0.1 places them ([DCAT-AP 3.0.1](https://semiceu.github.io/DCAT-AP/releases/3.0.1/), chk 2026-12-06). There is exactly one Distribution per table resource (role `data`, `codelist` or `fileset-index`). Each Distribution has `dcat:accessURL` = the package `homepage`, one `dct:conformsTo` to its own Table Schema (`<homepage>/datapackage.json#/resources/<i>/schema`, or the schema path when the schema is a file) and one `dct:license` naming the table's effective licence (5.4) in the IRI form of 8.7. Check: P1-CAT-01.
- **R5-27a** (MUST) P1-CAT-01 runs the DCAT-AP 3.0.1 SHACL shapes without inference, as stored with their hashes: the mandatory and range shapes fail, the recommended-property shapes warn ([DCAT-AP 3.0.1 SHACL](https://semiceu.github.io/DCAT-AP/releases/3.0.1/html/shacl/shapes.ttl), chk 2026-12-09). The published `shapes.ttl` links the date shape with `sh:shape`, which is not a SHACL Core term, in 5 places, so no SHACL processor checks those dates. Until SEMIC fixes this, P1-CAT-01 uses a stored copy in which those 5 links read `sh:node`; the original file is kept byte for byte.
- **R5-27b** (MUST) Dates in the view are typed by their form: `YYYY` as `xsd:gYear`, `YYYY-MM` as `xsd:gYearMonth`, `YYYY-MM-DD` as `xsd:date` and an RFC 3339 date-time as `xsd:dateTime`. A value of no such form stays untyped, so P1-CAT-01 reports it.
- **R5-28** (SHOULD) Quality claims are exported as `dqv:hasQualityMeasurement` (10.5).
- **R5-29** (MUST NOT) HealthDCAT-AP is not used for GMP records. It is a Commission draft extension aimed at health data under the European Health Data Space ([HealthDCAT-AP Release 8](https://data.health.europa.eu/healthdcat-ap/releases/release-8/), chk 2026-12-06), named as the metadata framework by Implementing Regulation (EU) 2026/2098, applicable from 26 March 2029 ([Reg. (EU) 2026/2098](https://eur-lex.europa.eu/eli/reg_impl/2026/2098/oj/eng), chk 2026-12-06). A public health-data package MAY add it. This requirement is checked by review, not by the validator.

DCAT-AP recommended properties that Data Package has no field for come from an optional top-level descriptor block `lusmid:dcat` (beside the `lusmid` block). A recommended property that is missing is left out of the view, and P1-CAT-01 warns.

| Key | Value |
|---|---|
| `theme` | Array of EU data-theme concepts |
| `spatial` | Array of `dct:Location` IRIs, or objects `{iri, bbox?, centroid?}` with WKT literals. An authority IRI (for example an EU country IRI) is enough for LUSMID; the recommended shape still warns when `bbox` and `centroid` are missing |
| `temporal` | `{start?, end?}`, ISO dates (`YYYY`, `YYYY-MM` or `YYYY-MM-DD`) or RFC 3339 date-times |
| `publisher_type` | ADMS publisher-type concept |
| `publisher_description` | Free text about the publisher |
| `contact_point` | `{name?, email?, url?}`; else a contributor with role `contact` |
| `availability` | EU planned-availability concept, written on each Distribution |
| `licence_types` | Object: licence name to ADMS licence-type concept |

A concept is a code, an IRI or `{code or iri, label}`. DCAT-AP 3.0.1 requires `skos:prefLabel` on every concept, and the EU code lists are not stored with the validator, so the view states the label given, else the code.

#### 5.8.4 `crosswalk.json`

- **R5-30** (MUST) `crosswalk.json` is generated from the machine-readable crosswalk named in `lusmid.regulatory_baseline` and the package's profiles and level. Each row gives the document, edition, status, clause, the LUSMID artefacts and checks, the check results for this package, and the relation (`supports evidence for`, `partial`, `not addressed` or `to be confirmed`). The crosswalk is informative (Annex A). It never states that a requirement is met.

#### 5.8.5 `dictionary.csv`, required from Level 2

- **R5-31** (MUST) Columns, in this order: `table, field, position, title, description, type, format, unit, currency, constraints, categories, missing_meaning, vocabulary, origin, alcoa_role, subgroup, personal`. There is one row per field of every table resource (role `data`, `codelist` or `fileset-index`), tables in descriptor order and fields in schema order; `position` counts from 1. `unit`, `currency` and `vocabulary` take the `lusmid:` key, else its ADS-1 alias (R5-10); `missing_meaning` takes `lusmid:missingMeaning`; `alcoa_role` lists the `lusmid:alcoaMap` roles that map to the field, sorted and joined by `;`. The bytes are fixed: UTF-8, RFC 4180 with CRLF line ends, `constraints` and `categories` cells in RFC 8785 form, and empty cells for absent values. Checks: P1-DIC-01, P1-VIEW-01.

#### 5.8.6 `SHA256SUMS` (optional)

One line per listed resource whose `lusmid:role` is not `view`: `<64 lowercase hex>`, two spaces, the path, and a line feed (LF). Lines are sorted by path. The file is UTF-8. Check: P1-VIEW-01.

#### 5.8.7 Hugging Face card fields

- **R5-32** (SHOULD) For public mirrors, the card front matter has one `configs` entry per table. Tune data maps to the Hugging Face split name `validation`, with a note in the card. Test data is omitted when module C applies.
- **R5-33** (MUST) A Hugging Face repository ships its own `croissant.json`. The Hub generates a generic Croissant file from its Parquet conversion ([HF dataset viewer, Croissant](https://huggingface.co/docs/dataset-viewer/croissant), chk 2026-12-06), which would not carry LUSMID terms.

### 5.9 Constraints and shapes

**R5-34** (MUST) Ranges, patterns, enumerations, code lists and foreign keys are expressed as Table Schema constraints (`required`, `unique`, `minimum`, `maximum`, `pattern`, `enum`, `categories`, `foreignKeys`). The SHACL shapes (5.6) express the same rules for RDF views.

### 5.10 Lakehouse anchors (option for large internal tables)

**R5-35** (MAY) Instead of per-file sha256, a table MAY be bound by a lakehouse anchor in `lusmid.lakehouse_anchors`: `{"resource": "<table resource name>", "format": "iceberg" or "delta", "table_uuid": "<uuid>", "snapshot_id" or "version": "<value>", "catalog": "<name, no credentials>", "retrieved_at": "<RFC 3339 with offset>", "sampling": {"method": "<text>", "fraction": <number>}}`. `sampling` is optional. Each anchor binds one table resource (role `data`, `codelist` or `fileset-index`), and a resource has at most one anchor. The `catalog` follows the credential rule (5.8.2).

**R5-36** (MUST) Offline, an anchor resolves against table metadata carried in the package: for Iceberg, a `*.metadata.json` file with the same `table-uuid` and the snapshot; for Delta, `_delta_log/<version>.json` commit files whose `metaData.id` is the `table_uuid`, up to the version. With no such metadata in the package the anchor is not resolved and P1-SNAP-01 is `not-run`; metadata of the table without the snapshot or version fails. When anchors are used, validation MAY run in pushdown mode (for example DuckDB or Spark SQL against the lakehouse). Any sampling is declared in the anchor's `sampling` with a method and a fraction in (0, 1], and the report records it; without sampling the report states method `none` and fraction 1.0. A package whose tables are files is checked in full: every row of every table is read, and nothing is sampled. Sampling is allowed only in pushdown mode. Table sizes and run times measured for a validator are given in its documentation as guidance, not as requirements. Check: P1-SNAP-01.

### 5.11 File collections (images, spectra, video)

**R5-37** (MUST) Files under a FileSet folder (for example `images/`) keep their original capture format. Each file appears in a Parquet index table (`lusmid:role` = `fileset-index`) with `path`, `bytes`, `sha256` and its record metadata. Each `path` is inside a folder and inside the package. The index table is a listed resource; the individual files need not be listed in the descriptor. The record metadata names the record each file belongs to: by a column named as the record key field of its data table, a foreign key to that table, or `record_id` or `lusmid_record_id` (with a `table` column when the index serves more than one table). In a 3+C package set, the files of test records and their index rows stay in the sealed test package (R6-43). Checks: P1-HASH-01, P3C-SEP-01.

### 5.12 External anchor of the package hash

Every hash, including `lusmid.package_hash`, sits inside the package. Anyone who edits the data can recompute them all, so hashes alone show only that a package is internally consistent.

**R5-38** (MUST for frozen `gmp_record` packages at Level 2 and above, whatever the GMP scope decision) The `package_hash` is cited by a controlled record outside the package: a pointer of kind `package_release` in `release_ref.json` whose `bound_sha256` equals the package hash (normally the QA release record, R6-14), or a detached signature file in an open format chosen after evaluation (open item, E.3), declared as `lusmid.external_anchor` with `kind` `detached_signature` and `signature_path`. Other frozen packages MAY declare `lusmid.external_anchor`: `kind` `doi_record` with the version DOI of a record that holds the package's data files or their checksums (a project DOI that only archives software is not an anchor), or `kind` `detached_signature`. Check: P2-ANC-01.

**R5-39** (MUST for validators) A validator prints the package hash on request and accepts an expected hash that the user kept outside the package. When the two differ, P1-HASH-01 fails, whatever the package says about itself. This finds a package whose data, history and hashes were all rewritten together.

P2-ANC-01 reports one status. A live copy has nothing to check.

| Status | When |
|---|---|
| `anchored (resolved)` | The release pointer's `bound_sha256` equals `lusmid.package_hash` and the recomputed canonical hash, and the pointer resolves in the QMS index |
| `anchored (format-only)` | The release pointer is well formed but not resolved; or a `doi_record` anchor (not looked up offline, R15-03); or a detached signature file that is present (not verified while E.3 is open) |
| `unanchored` | None of the above, or the release pointer was looked up and does not match (`mismatch`) |

For `gmp_record`, `unanchored` is an advisory in a pre-release run and fails only in a release-verification run (R6-14). For other packages `unanchored` is an advisory worded for the package's access.

---
## 6 GMP data layer

### 6.1 Record classes

**R6-01** (MUST) `record_class` is `gmp_record` for data that are, or are extracted from, GMP records, as decided by the site's documented scope decision (6.6). The decision is the site's. LUSMID records it and does not make it.

**R6-02** (MUST) Public reference data that are not GMP records use `public_reference` (R4-07).

**Two axes.** `record_class` says where the data came from (GMP records, public reference data or research data). `governance.gmp_scope_decision.decision` says how they are used (`in_gmp` or `outside_gmp`). A `gmp_record` package used `outside_gmp` is allowed, but carries a `scope_rationale` and a card "Not for" entry naming the GMP decisions it must not support (R6-10, P2-GOV-02).

**R6-02a** (MUST, site process) Any new consumer of model outputs, or a change in how outputs are used, triggers reassessment of the scope decision under change control; the site's scope-decision procedure and `change_triggers.json` list it. This guards against the "business use only" drift noted in 6.6.

### 6.2 Data domains and profiles

| Profile | Status in 0.1 | Domain and typical systems | Payload standards wrapped (by identifier, 6.3) |
|---|---|---|---|
| `gmp-record` | Normative | Any GMP record | — |
| `batch-process` | Normative | Batch and process records, MES/EBR, historian and PAT time series | MESA B2MML/BatchML; OPC UA ISA-95 Job Control; GS1 EPCIS 2.0 (optional, genealogy) |
| `qc-results` | Normative | QC, LIMS and CDS results | Allotrope ASM; HL7 FHIR Pharmaceutical Quality IG (Batch Analysis, Specification) |
| `stability` | Draft | Stability studies | FHIR PQ Stability Study |
| `deviation-text` | Draft | Deviations and CAPA, including free text | — |
| `equipment` | Draft | Equipment, calibration, maintenance (CMMS) | ISO 8000-120 cited by number only for master-data provenance |
| `pat-spectra` | Draft | PAT analysers and spectra | OPC UA ADI and LADS for device context |
| `vi-images` | Draft | Visual inspection images and video | — |
| `adaptive` | Draft | Retraining chains and rolling test sets | — |
| `genai-io` | Draft | Prompts, retrieval corpora, outputs and human edits (the July 2025 draft says generative models should not be used in critical GMP applications) | — |
| `public-reference` | Normative | Public registers, approvals, shortages, trials | — |

A draft profile becomes normative only when it has at least one independent pilot, a positive and a negative fixture for every check, and review by the GMP/QA advisory panel; vi-images, adaptive and genai-io also wait for the final Annex 22 text.

### 6.3 Wrapping payload standards

**R6-03** (MAY) Files in an external payload format MAY be included as resources with `lusmid:role` = `payload` and `lusmid:payloadStandard` = `{id, version, uri}`.

**R6-04** (MUST NOT) LUSMID does not redefine payload content. Tables derived from payload files are derived data with lineage (Clause 9). This is checked partly by review (QA checklist): P1-LIN-01 sees only declared origins and traced derived fields.

Informative notes on payload standards:

- **Allotrope ASM.** Schemas are referenced by URL and never redistributed (FW.5). The MIT-licensed converter `allotropy` (0.1.152, released 7 November 2026) converts instrument files to ASM JSON ([allotropy on PyPI](https://pypi.org/project/allotropy/), chk 2026-12-06).
- **MESA B2MML/BatchML.** XSD versions of the ISA-95 and ISA-88 models are hosted on MESA's GitHub. Its README says the generated B2MML-JSON schema has not been tested ([B2MML-BatchML](https://github.com/MESAInternational/B2MML-BatchML), chk 2026-12-06).
- **HL7 FHIR Pharmaceutical Quality (Industry) IG** v1.0.0, STU1, active 2024-05-08, covers 14 domains including batch analysis, specification and stability study ([FHIR PQ IG](https://hl7.org/fhir/uv/pharm-quality/), chk 2026-12-06).
- **ASTM E3077-25** provides an XML format for raw-material data from suppliers to manufacturers ([ASTM E3077-25](https://store.astm.org/e3077-25.html), chk 2026-12-06). Cited by number only.
- **GS1 EPCIS 2.0**, ratified June 2022, has JSON and JSON-LD syntax for traceability events ([GS1 EPCIS](https://ref.gs1.org/standards/epcis), chk 2026-12-06).
- **OPC UA:** ISA-95 Job Control ([OPC 10031-4, OPC UA for ISA-95 Part 4: Job Control](https://reference.opcfoundation.org/specs/OPC-10031-4), chk 2026-12-11; the earlier link no longer resolves), LADS with ASM integration shown in 2025 ([OPC Foundation](https://opcfoundation.org/news/press-releases/breakthrough-in-smarter-labs-spectaris-lads-showcases-integration-of-opc-ua-with-allotrope-standards/), chk 2026-12-06), and the ISPE Pharma 4.0 concept of a PharmaAuditTrailEventType ([ISPE concept paper, 2024](https://ispe.org/pharmaceutical-engineering/white-papers/process-events-life-science-industry-information-model-concept-opc-ua), chk 2026-12-06) give context for live device and audit-trail data.

### 6.4 Alignment with ISA-88/95 and Allotrope (informative)

- The batch-process field names for procedure, unit procedure, operation and phase are plain identifiers. A mapping to IEC 61512 (ISA-88) and IEC 62264 (ISA-95) by clause number is to be written by a person holding licensed copies (FW.5).
- Optional semantic links MAY use the biopharmaceutical manufacturing ontologies released by OAGi and NIIMBL in the Industrial Ontologies Foundry under an MIT-style licence ([OAGi announcement, 19 Nov 2025](https://oagi.org/blogs/oagi-news-and-articles/oagi-and-niimbl-announce-release-of-biopharmaceutical-manufacturing-ontologies-to-advance-interoperability-and-analytics), chk 2026-12-06). NIST notes that ontologies alone do not give industry the data structures it needs for integration ([NIST project page](https://www.nist.gov/programs-projects/data-infrastructure-biomanufacturing), chk 2026-12-06); LUSMID supplies that structure at dataset level.
- The Pistoia Alliance CMC Process Ontology may be used as an optional link only in its public MIT release (version 1.1.0 on the project page). Version 2.0 is for members only ([Pistoia CMC project](https://pistoiaalliance.org/project/cmc-process-ontology/), chk 2026-12-15).
- Allotrope Foundation Ontology terms are linked by URI through ASM payloads.

### 6.5 gmp-record profile: record status and ALCOA+ role mapping

**Record status**

**R6-05** (MUST, from Level 1) Each table declares `lusmid:recordStatus` (`original`, `true_copy` or `derived_extract`) and `lusmid:systemOfRecord`, a pointer reference (5.7) such as `{"ref_id": "ref-sor-lims-01", "sha256": "<hex>"}`. A `true_copy` table carries `lusmid:trueCopyProcedure`, a pointer reference to a pointer listed in `refs.json` with kind `true_copy_procedure`; like every pointer it resolves under P1-REF-01. A static export of dynamic records is `derived_extract` unless a true-copy procedure is referenced. Basis: PIC/S PI 041-1 s.7.7 does not accept PDF copies where metadata could be lost; MHRA s.6.7 does not accept static printouts in place of dynamic data (Annex A). Check: P2-REC-01.

**R6-05a** (MUST) A table whose actor or free-text values were pseudonymised or redacted is `derived_extract`. It MUST NOT be declared `original` or `true_copy`. The pseudonymisation is recorded as a provenance activity with `activity_type` `pseudonymisation` or `redaction` (9.2), the code reference and the identity-map version. P2-PII-02 finds such a table through that activity (it also reads an activity `id` or `kind` containing "pseudonym" or "redact"), through `redaction_status` values that say the record was changed (R13-06), or, in a package with `personal_data` = `pseudonymised`, through its actor columns. Basis: the July 2025 Chapter 4 draft glossary defines a true copy as one that "preserves the same content, meaning and attributes of the original" ([Ch. 4 draft](https://health.ec.europa.eu/document/download/fa336a6e-753b-46fc-b53b-9178bacd8878_en?filename=mp_vol4_chap4_consultation_guideline_en.pdf), chk 2026-12-07); PIC/S PI 041-1 s.7.7 expects true copies to keep all metadata ([PI 041-1](https://picscheme.org/docview/4234), chk 2026-12-07). Check: P2-PII-02.

**R6-05b** (MUST, from Level 1) Each GMP table declares `lusmid:originalMedium` (`electronic`, `paper` or `hybrid`). A table is a **paper or hybrid table** when it declares `paper` or `hybrid`, or when provenance (9.2) shows a source feeding it with `original_medium` `paper` or `hybrid`, or with `extraction_method` `manual_transcription` and no stated `original_medium`. A **manual transcription** is a table fed by a source whose `extraction_method` is `manual_transcription`. For a paper or hybrid table:

| Item | From | Rule |
|---|---|---|
| `lusmid:systemOfRecord` | Level 1 | Points to the document-control location of the paper original |
| `lusmid:recordStatus` | Level 1 | `derived_extract` |
| Capture method | Level 2 | The source's `extraction_method` is `manual_transcription`, `ocr_verified` or `scanned_true_copy` |
| `lusmid:captureProcedure` | Level 2 | Pointer reference on the table; listed pointer of kind `capture_procedure` |
| `lusmid:verificationRecord` | Level 2 | Pointer reference on the table or on a field; listed pointer of kind `verification_record` (second-person or validated-OCR verification) |
| `lusmid:trueCopyProcedure` | Level 2 | When the capture method is `scanned_true_copy`; kind `true_copy_procedure` |

A table declared `electronic` but fed from a paper or hybrid source fails P2-HYB-01. Manual transcription from a source stated as `electronic` is not a paper record; it stays with P2-MAN-01 (warning). Provenance does not yet say which output each source fed (Annex E); until it does, a table's sources are narrowed to its own `source_system_id` values. Basis: draft Chapter 4 s.4.26 restricts converting electronic data to paper, and s.4.82-4.85 ask for hybrid systems to be defined, controlled and reviewed; PIC/S PI 041-1 s.9.10 names automated transcription of printed data into computerised systems as an interface to control (Annex A rows A19a, A21a). Checks: P2-REC-01, P2-HYB-01.

**ALCOA+ role mapping**

**R6-06** (MUST, from Level 2) Each GMP table declares a role map, `lusmid:alcoaMap`, in its Table Schema. The map links each role to an existing column (its name) or to a package-level constant `{"constant": <value>}`. A constant may also carry `actor_kind` (`individual` or `system`) and `evidence` (a pointer reference, R6-08). A field may name its role with the field-level key `lusmid:alcoa` (5.5); the table map takes precedence. Columns are not renamed or converted. `record_id` maps to a column, never to a constant. The roles `actor`, `recorded_at` and `source_system_id` have no empty values, except in records listed in `exclusions.csv` (matched on `table` and `record_id`, any `exclusion_scope`). Check: P2-ALC-01.

| Role | Meaning | Required | Check |
|---|---|---|---|
| `record_id` | Unique identifier of the record; a column only | MUST | P2-ALC-01 |
| `actor` | Individual ID (5.5) that resolves in the QMS; never a role alone | MUST | P2-ALC-02, P2-PII-01 |
| `actor_role` | Role of the actor, in a separate column or constant | MUST | P2-ALC-02 |
| `recorded_at` | When the record was made, RFC 3339 with offset | MUST | P2-ALC-03 |
| `source_system_id` | System that holds or generated the record | MUST | P2-ALC-01 |
| `instrument_or_equipment_id` | Instrument or equipment involved | MUST in tables marked `lusmid:profileTable` `qc_results`, `batch` or `time_series` (6.11, 6.12); SHOULD elsewhere | P2-ALC-01 |
| `batch_or_material_id` | Batch, lot or material | MUST when a column name ends in `batch`, `lot` or `material`, alone or followed by `_id`, `_no`, `_number` or `_code` (for example `batch_id`, `lot_no`) | P2-ALC-01 |
| `record_status` | As R6-05 | MUST; met by the mapping or by `lusmid:recordStatus` | P2-ALC-01, P2-REC-01 |
| `system_of_record_ref` | Pointer to the system of record | MUST; met by the mapping or by `lusmid:systemOfRecord` | P2-ALC-01, P2-REC-01 |
| `reason_for_change_ref` | Pointer to the audit-trail entry where a record was modified | SHOULD | — |
| `review_status` | Review or approval state of the record, from a site code list (for example entered, reviewed, approved) | MUST where the source has a review workflow (R6-06a) | P2-ALC-04 |
| `reviewed_by`, `reviewed_at` | Second-person reviewer (individual ID) and time | MUST where the source captures them | P2-ALC-04 |
| `approved_by`, `approved_at`, `signature_meaning` | Electronic signature on the record: signer ID, time and meaning; mapped together or not at all | MUST where the source record carries an e-signature | P2-ALC-04 |
| `recorded_at_source` | The raw source time field when R7-04a applies | MUST when R7-04a applies | P2-ALC-03 |

**Actor columns at Level 1.** P2-PII-01 runs before a role map is required. It treats as actor columns the columns mapped to `actor`, `reviewed_by` or `approved_by`, and every non-boolean column whose name has an actor-word token (`actor`, `analyst`, `operator`, `user`, `username`, `userid`, `reviewer`, `approver`, `verifier`, `checker`, `signer`, `tester`, `performer`, `recorder`, `author`, `technician`, `inspector`, `supervisor`, `initials`, `signatory`) or the form `<verb>_by` (for example `performed_by`). A name ending in `_at`, `_on`, `_date`, `_time`, `_ts`, `_timestamp`, `_count`, `_n`, `_role`, `_type`, `_group`, `_level` or `_status` is not an actor column.

> Editor's note: the field-level `lusmid:alcoa` is proposed as the explicit Level 1 marker of actor columns. P2-PII-01 does not read it in 0.1.

**R6-06a** (MUST where the source has a review workflow) A table has a review workflow when it maps a review role (`review_status`, `reviewed_by`, `reviewed_at`, `approved_by`, `approved_at`, `signature_meaning`), declares `lusmid:reviewState`, or has a column named after a review role or named `approval_status` or `review_state`. Such a table:

a) maps `review_status`, and maps every column named after a review role;
b) maps `approved_by`, `approved_at` and `signature_meaning` together, or none of them;
c) declares `lusmid:reviewState`: `all_final`, or `includes_not_final` when any record's review status is not final.

A review status is **final** when its row in the review-status code list has `final` = true. The code list is a table with `code` and `final` columns, found through the field's `lusmid:vocabulary` or a single-field foreign key; a `review_status` constant names its code list with `lusmid:vocabulary` on the constant object. With no such code list the check fails. An empty status is not final. `reviewed_by` is never the `actor` of the same record; `approved_by` is not compared with `actor` in 0.1.

Only records with final review status feed train, tune or test, unless a recorded SME justification covers them (`split.json` `review_justification_ref`, 6.13.3). P3-SPL-05 checks the test records of split tables that have a review workflow. It reads the status from the mapped `review_status` column, else a field named `review_status`, else the mapped constant through its code list; a table without a review-status field passes only when it declares `all_final`. When no split table has a review workflow, P3-SPL-05 has nothing to check. Train and tune records are not checked by software in 0.1. Basis: draft Annex 11 s.13.4-13.5 and 13.8 (date, time, meaning and permanent link of electronic signatures) and MHRA 2018 s.6.15 (a documented review and approval of data) (Annex A). Checks: P2-ALC-04, P3-SPL-05.

**R6-07** (MUST) Values of `actor`, `reviewed_by` and `approved_by`, in columns or constants, are individual IDs (5.5). In private mode (R13-05) they may be the system-of-record user IDs: then `personal_data` = `personal`, `access` MUST be `internal`, and each mapped actor field carries `lusmid:personal`. A value is **role-only**, and fails, when every token that is not a number is a role word, or when it equals the row's `actor_role`. Tokens are the lower-case runs of letters and digits. Role words in 0.1: `qa`, `qc`, `qp`, `operator`, `operators`, `lab`, `labs`, `laboratory`, `analyst`, `analysts`, `reviewer`, `approver`, `supervisor`, `admin`, `administrator`, `manager`, `technician`, `engineer`, `engineering`, `inspector`, `production`, `manufacturing`, `team`, `group`, `shift`, `dept`, `department`, `user`, `users`, `staff`, `shared`, `generic`, `system`, `service`, `unknown`, `na`, `none`, `nobody`, `anonymous`, `qauser`, `labuser`, `operatorgroup`. `actor_role` maps to a column or constant of its own, never to the actor column. Check: P2-ALC-02.

**R6-08** (MAY) For tables whose records a system generates without human entry (for example historian tags), `actor` MAY be a package-level constant naming the system's service account, with `actor_kind` = `system`; `source_system_id` is then mandatory. `actor_kind` = `system` is allowed only when (a) the constant's `evidence` names a listed pointer of kind `validation_report` or `sop` showing that the source field is populated automatically with no human entry or edit path, and (b) the table does not declare `lusmid:manualEntry` = true (5.5). Records created by people under shared or generic accounts MUST NOT be mapped to a system actor: they keep the source value, the field carries `lusmid:attribution` = `shared_account`, the card's Composition section discloses the field (5.5), and the records are listed in `exclusions.csv` or accepted by a QA risk decision named in `lusmid:attributionDecision` (5.5). Shared-account values still take the role-only test of R6-07. The draft Annex 11 (s.11.1) treats shared accounts as a data-integrity violation unless they are limited to read-only access ([Annex 11 draft](https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf), chk 2026-12-07). Checks: P2-ALC-02, P2-ALC-05. (Editor's note E.1.4.)

**R6-09** (MUST) The roles `recorded_at`, `reviewed_at` and `approved_at`, as columns or constants, hold real RFC 3339 date-times with offset (in Parquet, timezone-aware timestamps), or follow R7-04a. `recorded_at` never maps a field marked `lusmid:timezoneAssumed`; when it is derived from such a field, `recorded_at_source` maps the source field (R7-04a). No `recorded_at` is later than `lusmid.created_at`. Fields named in `lusmid:sequenceFields` (5.5) are non-decreasing in file order over the whole table. 0.1 has no partition key, so a table that interleaves several sequences (for example several tags) does not declare them as one sequence. Rows with `tz_ambiguous` = true are left out of the sequence test and listed as an advisory. Check: P2-ALC-03.

> Note: the role mapping records what the system of record captured. It cannot show that data were recorded at the time of the activity; that rests on the source system and its audit trail.

### 6.6 gmp-record profile: governance block

**R6-10** (MUST, from Level 2; `gmp_scope_decision` from Level 1) `lusmid.governance` contains:

| Field | Shape | Content and rules |
|---|---|---|
| `gmp_scope_decision` | `{"decision": "in_gmp" \| "outside_gmp", "approval": <pointer reference>}` | MUST from Level 1 for `gmp_record` (P2-REC-01). The approval pointer is listed with kind `approval` and carries the sha256 of the QA scope decision |
| `scope_rationale` | string | MUST when `decision` = `outside_gmp`: why the use is outside GMP and which GMP decisions it must not support. A missing value fails the descriptor profile (P1-DP-01) |
| `data_criticality` | `{"class", "rationale", "pointer"}` | Class on the site's scale, rationale, pointer reference. The pointer carries the sha256 of the criticality decision (R6-13 b) |
| `data_risk` | `{"class", "rationale", "pointer"}` | As `data_criticality` |
| `data_owner`, `process_sme`, `qa_approver` | `{"role", "id"}` | `role` MUST; `id` optional and, when given, an individual ID (5.5) |
| `regulated_user` | `{"name", "lei"}` | Legal entity name MUST; `lei` optional (20 characters, `A-Z` and `0-9`) |
| `supplier` | `{"legal_entity", "quality_agreement": <pointer reference>}` | Where a supplier provided data or a model; checked when present |

The scope-decision approval and the criticality pointer carry a sha256, on the reference or on the listed pointer (when both, they agree). With a QMS index they resolve and are in force; without one P2-GOV-01 reports `not-run` (R15-05). At Level 1, without a QMS index, P2-REC-01 reports the scope-decision pointer as format-only and warns, so Level 1 can be confirmed (4.4). Every other pointer here is listed in `refs.json` (R5-13). Basis: draft Chapter 4 s.4.13 and s.4.15 (criticality, risk, ownership); PIC/S PI 041-1 s.5.4-5.5 (Annex A). Checks: P2-REC-01, P2-GOV-01.

**Outside GMP.** For a `gmp_record` package with `decision` = `outside_gmp`, P2-GOV-02 also warns when `scope_rationale` is missing and when no item of the card's "Not for" list names a GMP decision. Words that name a GMP decision in 0.1: GMP, batch release, release, disposition, QP, certification, OOS, OOT, out of specification, out of trend, deviation, CAPA, investigation, change control, validation, stability, complaint, recall, product quality review, PQR, in-process control, IPC, QC decision. Whether the list covers every relevant decision stays a matter for review.

> Note: the site's scope-decision procedure also covers tools that the site treats as "business use only", so that such tools are assessed against GMP scope rather than assumed to be outside it.

### 6.7 Audit-trail linkage

**R6-11** (MUST, from Level 2) For each source system of a `gmp_record` package, `evidence/audit_trail_refs.json` (`{"$schema": ".../audit_trail_refs.schema.json", "systems": [...]}`) has one entry:

| Key | Item | Content |
|---|---|---|
| `source_system_id` | — | The system ID (pattern `^[a-z0-9_-]+:[^\s]+$`) |
| `review_procedure_ref` | a) | Listed pointer of kind `sop`: the site's audit-trail review procedure for that system |
| `routine_review` | b) | `{"refs": [<ref_id>, ...], "scope", "statement"}`, at least one ref: evidence that the records in the package were covered by the routine, risk-based audit-trail and data review before their final status (for example a review-record ID per batch or per result set, or a statement from the system owner with a pointer) |
| `extraction_review` | c) | `{"ref", "reviewer", "reviewed_at", "window_start", "window_end"}`: a targeted audit-trail review of the extraction and transfer activity itself (the service account's access and any changes during the extraction window). `reviewer` is an individual ID (5.5) |
| `electronic_copy` | d) | `{"obtainable": true, "ref"}`: confirmation that a complete, searchable and sortable electronic copy of the audit trail can be obtained (draft Annex 11 s.12.9) |

The source systems are the `source_system_id` values of provenance `used` items and of the ALCOA+ maps (constants and column values). Each is listed exactly once. When a window is given it covers every provenance activity that read that system (`window_start` not after the activity's `started_at`, `window_end` not before its `ended_at`), and `reviewed_at` is not before `window_end`. Every `ref` is listed in `refs.json`. The reviewer SHOULD be independent of the activity reviewed (draft Annex 11 s.12.6); 0.1 does not check this.

It does not require a new review of the whole time window. The draft Annex 11 asks for audit-trail reviews under a documented, system-specific procedure (s.12.5), by people not involved in the activity (s.12.6), targeted and risk-based, since reviewing every entry "may not be effective" (s.12.7), and timely, normally before batch release (s.12.8) ([Annex 11 draft](https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf), chk 2026-12-07). Check: P2-AUD-01.

**R6-12** (MUST NOT) The validator does not claim to check the audit trail itself. It checks presence, form and hash binding, and the title of P2-AUD-01 in the report says so. LUSMID references the audit trail and never replaces it.

### 6.8 Decision records rule

**R6-13** (MUST) Some package content records a decision that is approved outside the package. Two decisions are held as pointers: the GMP scope decision (`governance.gmp_scope_decision.approval`) and the criticality decision (`governance.data_criticality.pointer`, and `criticality_ref` in `intended_use.json`). The **decision files** are `intended_use.json`, `labels.json`, `exclusions.csv` and, in module C, the custody attestation in `custody.json` and `test_plan_ref.json`. Each MUST be linked to its approved master record both ways:

a) The master names the file: the file's sha256 is one of the `;`-separated values of the master row's `bound_sha256` in the QMS index, or the file is attached to the e-signed record, or, for a wet-ink approval, the hash is printed on the signature page, as draft Annex 11 s.13.9 describes ([Annex 11 draft](https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf), chk 2026-12-07);
b) The file names the master: its `master` key, `{"ref_id": ...}`, points to a `refs.json` pointer that carries the 64-hex sha256 of the master document; a missing sha256 fails. `exclusions.csv`, which cannot carry a key, cites its master in the resource-level `lusmid:master`. For the two decisions held as pointers, the pointer carries the master's sha256.

The master document, with its approval and e-signature, is the master. For a `gmp_record` package with `decision` = `in_gmp` the master is a QMS record: the pointer resolves in the QMS index (system, document ID, version and sha256 match); not found or a mismatch fails. For every other package, `gmp_record` outside GMP included, the master may be any listed pointer that carries a sha256, or a published hash-bound record `{"uri", "document_id", "version", "sha256", "doi"}` (`doi` optional; R4-16). A published master is checked for form only and reported as a warning "format checked only, not verified offline"; a local copy of the published record inside the package is planned for 0.2.

**Rule-based exclusions.** When the exclusions resource's `lusmid:master` has `rule_based` = true, the master is the approved rule set (R9-05a). Its pointer is listed and resolves, and the file's own sha256 need not appear in `bound_sha256`. In 0.1 the `reason_code` values are not checked against the rule set, whose content is not in the package.

P3-DEC-01 binds these files:

| File | Bound |
|---|---|
| `evidence/intended_use.json` | Always at Level 3; missing or unreadable fails |
| `evidence/labels.json` | Always at Level 3, except in a `monitoring` package, where it is bound when present |
| `exclusions.csv` | When present |
| `evidence/test_plan_ref.json`, `evidence/custody.json` | When present (module C, 6.14) |

Without a QMS index a master pointer cannot be resolved. P3-DEC-01 then reports `not-run` for a `gmp_record` package `in_gmp` and for a critical package (criticality unreadable counts as critical), and a warning for a `non_critical` package. Checks: P3-DEC-01 (files), P2-GOV-01 and P2-REC-01 (pointers).

**R6-14** (MUST) The GMP scope decision (6.6) states before work starts whether the package and its report will be GMP records. Work starts at the earliest provenance `started_at`. The approval time (the approval pointer's `approved_at`, and its QMS index row's `approved_at` and `effective_from`) is not later; times not given are not checked (P2-GOV-01). If they will be GMP records:

a) hand-authored files are edited only in an environment with an audit trail (for example a git repository with individual identities and protected history, or the eQMS);
b) before any GMP use, a QA release record of kind `package_release` binds the package and its pre-release report, and is recorded in `release_ref.json`;
c) the frozen package and report are archived read-only, with `conformance_report.json` kept in the package folder; a release-verification run writes its own report outside the frozen package, so the pre-release report stays as released; `lusmid diff` output goes to change control.

`release_ref.json` sits in the package root. It is written once at release, is outside the canonical hash and is not listed in the descriptor (R5-03, R5-05): `refs.json` is inside the hash and cannot hold a pointer bound to it.

| Key | Content |
|---|---|
| `$schema` | `https://w3id.org/lusmid/schemas/0.1/release_ref.schema.json` |
| `pointer` | Full pointer object (5.7) of kind `package_release`, with `sha256`, `bound_sha256` (= `lusmid.package_hash`) and `approved_at` |
| `report_content_sha256` | Content hash of the pre-release `conformance_report.json` (R15-08a) |
| `report_sha256` | Optional: plain sha256 of the report file (R15-08a) |

The **report content hash** is the sha256 of the RFC 8785 form of the report without `run_at_utc`, `report_sha256`, `report_content_sha256`, `validator.sha256` and `validator.dependencies`, and without the folder and file names of the run (field list in R15-08a). The same data and the same checks give the same hash, so a released example can be rebuilt byte for byte. The QMS release record's `bound_sha256` lists `<package_hash>;<report_content_sha256>`.

In a release-verification run (`--verify-release`) P2-REL-01 checks that:

- the pointer is of kind `package_release`; its `bound_sha256` equals `lusmid.package_hash` and the recomputed canonical hash; it resolves in the QMS index and is in force; its QMS row's `bound_sha256` contains `report_content_sha256`; its `approved_at` is not before `lusmid.created_at`;
- `conformance_report.json` is in the package folder; its content hash equals `report_content_sha256`, and its own `report_content_sha256` (when present) matches its content; `report_sha256`, when given, equals the file's sha256;
- the report's `package` block names this package: `canonical_hash` equals the recomputed hash, and `record_class`, `name` and `dataset_version` (when present) are equal;
- its `level_confirmed` is at least the level verified, capped at 2, the highest level 0.1 confirms (R4-17). A Level 3 release is made on a report with `level_confirmed` 2 and `level3.would_confirm` true (15.5); the release run judges Level 3 again with its own P3 checks.

In a pre-release run P2-REL-01 reports `not-run` with the reason "pre-release". This does not block the level, and the report states that the package is not released for GMP use. A `gmp_record` package needs its release anchor whatever its scope decision (R5-38); an unanchored package is advisory in a pre-release run and fails only in a release-verification run (5.12). Checks: P2-REL-01, P2-ANC-01.

### 6.9 Retention

**R6-15** (MUST, from Level 2) `evidence/retention.json` (`{"$schema", "entries": [...]}`) gives one entry per class in use, as flat fields: `retention_class`, `product_type`, `basis`, the computed `retain_until`, `read_only` (MUST be true), `location_class` and `last_restore_test`; and `site_period` (ISO 8601 date duration, for example `P30Y`; MUST for `batch_record_special` and `site_defined`) and `legal_basis` (MUST for `batch_record_special`). Dates are RFC 3339 full-dates.

- `product_type` (`commercial`, `imp`, `atmp`, `blood_plasma` or `other`) is MUST. `batch_record_commercial` needs `commercial`; `batch_record_imp` needs `imp`; `atmp` and `blood_plasma` need `batch_record_special` or `site_defined`.
- `retain_until` is computed from a per-batch input table `evidence/retention_inputs.csv` (`batch_id`, `expiry_date`, `qp_certification_date`, `last_trial_end_date`, `note`). Every batch in the package has a row: the values of `batch_id` columns and of a mapped `batch_or_material_id` column whose name contains "batch" or "lot".
- `last_restore_test` is not after the calendar date of `lusmid.created_at`.
- `ai_test_evidence` entries (module C) carry `restore_test_interval_days` (integer of at least 1). With the calendar date of `lusmid.created_at` as reference date, a restore test older than the interval fails and a restore test after the reference date warns; no clock is read. The development package of a set holds the `ai_test_evidence` entry. Wherever `physical_object_id` is used, the sealed test package's `ai_test_evidence` entry lists `physical_test_object_sets[]` (`location_ref`, `ids`, `retain_until`), since its IDs are test IDs. The custody ACL, access-log and change-log pointers, the sealed entry and every physical set carry a `retain_until` not earlier than the latest `ai_test_evidence` `retain_until` of the development package. The sealed entry takes the same read-only and restore-test rules; it is checked in the custody run and reported as counts. The Annex 22 draft (s.7.4) asks for the actual test data and, where relevant, physical test objects to be retained, with access-control documentation and audit trail for test data kept like other GMP documentation ([Annex 22 draft](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-07).

Checks: P2-RET-01, P3C-RET-01.

| Class | Preset | `retain_until` is not earlier than | Label |
|---|---|---|---|
| `batch_record_commercial` | The longer of 1 year after expiry or 5 years after QP certification | The maximum over batches of the later of expiry + 1 year and QP certification + 5 years. A batch with an expiry date but no QP date warns (computed from expiry only); a batch with neither fails | "Chapter 4 consultation draft s.4.77" ([Ch. 4 draft](https://health.ec.europa.eu/document/download/fa336a6e-753b-46fc-b53b-9178bacd8878_en?filename=mp_vol4_chap4_consultation_guideline_en.pdf), chk 2026-12-07) |
| `batch_record_imp` | At least 5 years after the completion or formal discontinuation of the last clinical trial in which the batch was used | The maximum over batches of last trial end + 5 years; a batch without `last_trial_end_date` fails | "Chapter 4 consultation draft s.4.77" (same source) |
| `batch_record_special` | Product-specific legislation (for example ATMPs, products derived from human blood or plasma), which s.4.77 notes may require longer retention. The site enters the period and its legal basis; no preset is computed | The latest date in `retention_inputs.csv` (else the creation date) + `site_period` | "Chapter 4 consultation draft s.4.77" (same source) |
| `ma_supporting_raw` | While the marketing authorisation is in force | The latest date in `retention_inputs.csv` | "Chapter 4 consultation draft s.4.78" (same source) |
| `process_validation_raw` | At least as long as the batches it supported | The latest date in `retention_inputs.csv`, and the batch-record `retain_until` | "Chapter 4 consultation draft" (same source) |
| `ai_test_evidence` | **LUSMID proposal, not a regulatory rule:** until the latest `retain_until` of any batch whose release relied on the tested model version, then the site rule. The Annex 22 draft sets no period (s.7.4) | The latest date in `retention_inputs.csv`, and the batch-record `retain_until` | "LUSMID proposal" |
| `site_defined` | Entered by the site | The latest date in `retention_inputs.csv` (else the creation date) + `site_period` | "site rule" |

**R6-16** (MUST) Until revised texts are adopted, the presets are labelled as draft values: the `basis` of a `batch_record_commercial` or `batch_record_imp` entry contains the word "draft", and the site enters its currently applicable period. If an AI system were ever high-risk under the AI Act (not expected for most GMP AI; legal confirmation needed), the Act's own retention of documentation (Art. 18, 10 years) and logs (Art. 19, at least six months) would also apply ([AI Act, consolidated 27 Jul 2026](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng), chk 2026-12-06).

### 6.10 Change control

**R6-17** (MUST) `lusmid diff OLD NEW` compares two versions (schemas, hashes, evidence pointers) and writes a JSON record suitable for filing in change control. The record holds no run time and no absolute paths, so the same two folders always give the same record.

| Key | Content |
|---|---|
| `lusmid_diff` | `"0.1"` |
| `tool` | `lusmid <version>` |
| `statement` | Self-check statement: software produced the comparison; a person assesses the changes |
| `old`, `new` | `name`, `dataset_version`, `created_at`, `frozen`, `package_hash`, `canonical_hash`, `integrity_problems` |
| `schema` | Schema changes per table |
| `files` | `added`, `removed`, `changed` and the count unchanged |
| `pointers` | `added`, `removed`, `changed` (`ref_id` with the changed fields, `from` and `to`) |
| `metadata_changed` | Changed descriptor fields, each `{from, to}` |
| `content_changed` | Boolean |
| `version` | `{from, to, step}` |
| `required_step` | `major`, `minor`, `build` or `none` (R14-05) |
| `changes` | `[{level, change}]`, `level` = `major`, `minor`, `build` or `review` |

**R6-18** (MUST) When a hash bound in an approved test plan changes, the package set is blocked (P3C-TPL-01) until a change-control pointer is recorded (6.14.4).

**R6-19** (MUST, module C) Change triggers map to the site's retest-assessment procedure (6.14.7).

### 6.11 qc-results profile

**Profile tables.** A table says which profile table it is with the table-level key `lusmid:profileTable` (`qc_results`, `batch` or `time_series`) and maps profile fields with `lusmid:profileMap` (profile field name to a column name or `{"constant": <value>}`). A table "contains or maps" a field when it has a field of the canonical name, or a map entry naming an existing field or a constant. A map entry naming a missing field fails. A package that declares the profile in `lusmid.profiles` (`lusmid:qc-results/0.1`, `lusmid:batch-process/0.1`) but marks no table of that kind fails P4-QC-02 or P4-BAT-01. The P4 checks do not run on packages that do not declare the profile.

**R6-20** (MUST, from Level 2) A `qc_results` table contains or maps: `sample_id`, `batch_id`, `test_method_id`, `test_method_version`, `specification_id`, `specification_version`, `limit_low`, `limit_high`, `result`, `unit`, `analyst` (an individual ID; may come from the ALCOA+ `actor` column), `instrument_id`, `processing_method_version`, `raw_data_ref`, `oos_flag`, `oot_flag`, `result_status` and `investigation_ref`. `result_status` is `reportable`, `invalidated` or `under_investigation`; a result that is not reportable carries an `investigation_ref`. Check: P4-QC-02.

**R6-21** (MUST) Invalidated results stay in the dataset with an investigation pointer. `investigation_ref` is the pointer-valued data column of 5.7: every non-empty value names a pointer listed in `refs.json`; 0.1 has no dedicated kind for it (5.7). An `exclusions.csv` row of scope `package` for a record of a QC table (matched by its `table` column) whose `reason_code` or `justification` names invalidation fails: the invalidated result was deleted. FDA's 2018 data-integrity Q&A keeps invalidated results in the complete record, and MHRA s.6.10 expects excluded data to be retained with the original data set (Annex A). Check: P4-QC-01.

**R6-22** (SHOULD) The processing-method version is recorded for every result, so that processing can be reconstructed (WHO TRS 1033 Annex 4 s.9.5, Annex A). An empty `processing_method_version` gives a warning (P4-QC-02).

### 6.12 batch-process profile

**R6-23** (MUST, from Level 2) A batch-process package has at least one `batch` table. It contains or maps: `batch_id`, `product_id`, `material_id`, `site_id`, `area_id`, `line_or_unit_id`, `equipment_id`, `procedure_id`, `procedure_version`, `unit_procedure_id`, `operation_id`, `phase_id`, `phase_start`, `phase_end`, `parameter_tag`, `setpoint`, `actual_value` and `unit`. `phase_start` and `phase_end` carry an offset (`Z`, `+hh:mm` or `-hh:mm`). Check: P4-BAT-01.

**R6-24** (MUST) Time series are optional in a batch-process package. A `time_series` table is in long form: `tag_id`, `timestamp` (with offset), `value`, `unit` and `quality_flag` (the historian quality flag). It declares the table-level key `lusmid:timeSeries`:

| Key | Content |
|---|---|
| `sampling_interval` | ISO 8601 duration, for example `PT1M` |
| `compression`, `deadband` | Historian compression or deadband setting; one of the two is enough, and `none` counts |
| `interpolation` | Interpolation method |
| `time_zone` | Time zone of the historian |
| `historian_id` | Historian ID |

FDA's 2023 discussion paper flags sampling rates and compression as open data questions ([FDA 2023](https://www.fda.gov/media/165743/download), chk 2026-12-06). Each extraction declares `lusmid:retrievalMode` (`recorded`, `interpolated` or `aggregated:<function>:<interval>`) on the table, on the value field, or per row in a `value_kind` column. A table with more than one mode has a `value_kind` column. Only `recorded` values may carry `lusmid:origin` = `raw`. A value field whose mode is not `recorded` is `derived`; its `lusmid:derivedBy` names a provenance activity that records the retrieval call's `parameters`. Check: P4-BAT-01.

> Note (hybrid records): batch records captured from paper, or partly on paper, follow R6-05b.

### 6.13 AI dataset evidence (Level 3)

The Level 3 files at a glance. JSON files carry `$schema` = `https://w3id.org/lusmid/schemas/0.1/<name>.schema.json`. CSV files are RFC 4180, UTF-8, with a header row; extra columns may follow the required ones. The per-record evidence files stay CSV whatever the format of the data tables.

| File | Requirement | Checks |
|---|---|---|
| `evidence/intended_use.json` | R6-25 | P3-INT-01, P3-INT-02, P3-INT-03, P3-INT-04, P3-INT-05, P3-DEC-01 |
| Subgroup columns (`lusmid:subgroup`) | R6-26 | P3-SUB-01 |
| `evidence/splits.csv`, `evidence/split.json` | R6-27 to R6-29 | P3-SPL-01, P3-SPL-02, P3-SPL-03 |
| `quality.json` `coverage` | R6-30, R6-31 | P3-COV-01, P3-SPL-04 |
| Leakage heuristics | R6-32 | P3-LEAK-01 |
| `evidence/labels.json` | R6-33 | P3-LAB-01, P3-DEC-01 |
| `is_synthetic`, provenance `synthetic` | R6-34, R6-34a | P3-SYN-01, P3-SYN-02, P3-SYN-03 |
| `evidence/preprocessing.json` | R6-35 | P3-PRE-01 |
| `evidence/monitoring_baseline.json` | R6-36 | P3-MON-01 |
| `evidence/model_bindings.csv` | R6-37, R6-37a | P3-BND-01, P3-INT-05 |
| `evidence/test_events.csv` | R6-45a | P3-INT-02, P3-PRE-01, P3-USE-01 |
| `evidence/hitl_log.parquet` | R6-38 | P3-HIT-01 |

The **split tables** are the data tables named in `split.json` `tables`; without a readable list that names a data table, every data table is a split table. Every pointer named in these files is listed in `refs.json` (R5-13).

#### 6.13.1 Intended use

**R6-25** (MUST) `evidence/intended_use.json` contains:

| Key | Type | Required | Content |
|---|---|---|---|
| `context_of_use` | string | MUST | |
| `question_of_interest` | string | MUST | |
| `decision_supported` | string | MUST | The decision the model supports |
| `criticality` | `critical` or `non_critical` | MUST | |
| `criticality_ref` | ref_id | MUST | Pointer to the QA scope and criticality decision |
| `risk_assessment_ref` | ref_id | MUST | Pointer to the risk assessment |
| `annex22_scope_ref` | ref_id | MAY | Pointer to the QA scope decision for this use. It is recorded evidence only; it does not clear P3-INT-03 (R6-25b) |
| `model_components` | array of one or more `{"model_family", "model_class", "role"}` | MUST | One entry per model in the use (3.42; Annex 22 draft s.1: "Models may consist of several individual models"). `model_family`: a value of Table 6.13.1-A (3.26a). `model_class`: `static_deterministic`, `dynamic`, `probabilistic` or `generative` (3.26), in the family's allowed set. `role`: `decision` (its output decides or directly drives a GMP action) or `assist` (it drafts, ranks or flags, and a person or a decision component makes the call). A top-level `model_class` or `model_family` is not used and fails P3-INT-05. Annex G helps choose |
| `sample_space` | `{"common", "rare", "limitations", "erroneous_or_biased"}`, each an array of strings | MUST | The input sample space, possibly erroneous or biased inputs included |
| `subgroups[]` | `{"id", "definition", "min_test_n", "rationale_ref", "justification_ref"}` | MUST (may be empty) | `id` matches `^[a-z][a-z0-9_]*$`; `min_test_n` is an integer of at least 1 with its rationale pointer; `justification_ref` (optional) is the recorded SME justification that P3-SPL-04 accepts for an under-size subgroup |
| `human_in_the_loop` | `{"declared", "description", "operator_monitoring_ref"}` | MAY; `declared` (boolean) MUST in the object | Human in the loop and the pointer to operator-performance monitoring; P3-HIT-01 applies when `declared` is true |
| `input_features` | array of strings, at least one | MUST | Model inputs used for drift monitoring (6.13.9) and for the feature hash (6.13.5) |
| `model_supplier` | `{"regulated_user", "supplier"}` | MAY | `regulated_user` (boolean) MUST in the object; when false, `supplier` names the outside supplier. Absent means an outside supplier (6.14.8) |
| `sme_approver` | individual ID (5.5) | MUST | An empty value or a declared system ID fails; the pattern test applies only when `lusmid.actor_id_pattern` is declared |
| `approved_at` | RFC 3339 with offset | MUST | |
| `master` | `{"ref_id"}`, or `{"uri", "document_id", "version", "sha256", "doi"}` | MUST | R6-13 b, R4-16 |

**Approval time.** The intended use counts as approved at the latest of three times: its own `approved_at`, the master pointer's `approved_at` in `refs.json`, and the master's QMS index row `approved_at`. That time must be earlier than the approval of every `refs.json` pointer of kind `test_plan` (its `approved_at`, else its QMS index row) and earlier than the first acceptance-test use (R6-45a). An unreadable time fails. A test-plan pointer without an approval time fails; without a QMS index to read it from, P3-INT-02 reports `not-run`.

**Model rules (fail-safe).** These rules apply the scope of the pinned baseline to the declared use. They are aligned to the July 2025 consultation drafts. They do not decide whether a use is critical: the site's QA does, through `criticality_ref` (Annex 22 draft s.2.3). LUSMID only checks each declared model component against the rules below. A use may combine several components; each is judged by its own class and role, never by a class for the whole use.

**R6-25a** (MUST NOT) A use with `criticality` = `critical` does not contain (a) a `decision` component whose `model_class` is other than `static_deterministic`, or (b) an `assist` component whose `model_class` is `dynamic`, `probabilistic` or `generative` while `human_in_the_loop.declared` is not `true`. Basis: the Annex 22 draft s.1 (lines 12-25) says that dynamic models, models with probabilistic output, and generative AI and LLMs "should not be used in critical GMP applications" ([Annex 22 draft s.1](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-11). The draft says "should not". Reading it as a failure is a LUSMID design choice (E.4, question 15), not a statement of the draft's legal effect. So is the reading in (b): a component that only drafts, ranks or flags, under human in the loop, does not make the decision; a person or a `decision` component makes it (E.4, question 18). Check: P3-INT-03 (E).

**R6-25b** (MUST) The validator applies R6-25a fail-safe:
- A missing, invalid or unreadable `criticality` is read as `critical` (as R4-16 does for severities).
- A missing or unknown `role` is read as `decision`.
- A missing or invalid `model_class` is read as not `static_deterministic`.
- A missing or unreadable `intended_use.json`, in a package that requires it, or a missing or empty `model_components`, is read as a critical use with one `decision` component that is not `static_deterministic`.
- No pointer, QA decision, declared human in the loop or validator option clears a failing `decision` component. A QA decision cannot change the scope of the pinned baseline. The Annex 22 draft gives human in the loop for generative models in non-critical use (s.1, lines 20-25) and, in s.3.3 and s.10.5, for models whose testing effort "has been diminished"; it does not bring into critical decisions the model classes that it says should not be used in critical GMP applications.

**R6-25c** (MUST) A use with a component of class `generative` or `probabilistic` (in a critical use only an `assist` component may have one, R6-25a), or a critical use with a `dynamic` `assist` component, declares `human_in_the_loop` with `declared` = `true`, a `description` that states the operator's responsibility, and an `operator_monitoring_ref` listed in `refs.json`. Basis: for generative models, Annex 22 draft s.1 (lines 20-25: qualified personnel "should always be responsible" for the outputs, "i.e. a human-in-the-loop"); for the operator's responsibility and monitoring, s.3.3 (lines 52-56); for the records, s.10.5 (lines 159-163) and R6-38. For probabilistic models the draft gives no explicit rule for non-critical use; LUSMID applies the same rule to them (a decision of the Steward, Annex E.1.9). A non-critical use with a `dynamic` component SHOULD declare human in the loop. Check: P3-INT-04 (E; W for `dynamic`).

**R6-25d** (MUST) `model_components` lists every model in the use. In every use, critical or not, each component's `model_family` is from Table 6.13.1-A, its `model_class` is in that family's allowed set, and its `role` is `decision` or `assist`. A top-level `model_class` or `model_family` fails. A family outside the table fails; there is no `other` value (a new family needs a new LUSMID version). Check: P3-INT-05 (E).

**R6-25e** (MUST) The rules of R6-25a to R6-25d are read against the baseline named in `lusmid.regulatory_baseline`. For LUSMID 0.1 the only baseline that defines them is `xw-2026.12-a22draft2025-07` (the July 2025 Annex 22 draft). A package that names no baseline, or one that defines no model rules, is checked against that baseline, and the finding says so. When a final Annex 22 is published, a new baseline MAY change which model classes may be used in critical applications, and Table 6.13.1-A; until then the rules above stand.

**Table 6.13.1-A Model families and allowed model classes (normative).** The table applies to each model component. It only constrains the declaration. It says nothing about whether a model is suitable for a use; Annex G gives guidance on that.

| `model_family` | Covers | Allowed `model_class` | Note |
|---|---|---|---|
| `rule_based` | Fixed rules, decision tables, expert systems, validation scripts; explicitly programmed | `static_deterministic` | Not an AI/ML model in the sense of Annex 22 draft s.1 (lines 9-10: functionality obtained "through training with data, rather than being explicitly programmed"); Annex 11 applies. Level 3 is optional for it |
| `statistical_classical` | Models fitted from data with frozen parameters: linear and logistic regression, PLS, PCA and multivariate statistical process control, classical time-series models | `static_deterministic`, `dynamic` | `dynamic` when parameters are refitted automatically in use |
| `ml_classical` | Decision trees, random forests, gradient boosting, support vector machines, k-nearest neighbours, isolation forests | `static_deterministic`, `dynamic` | |
| `deep_learning_vision` | Convolutional neural networks and other deep networks on images or video | `static_deterministic`, `dynamic`, `probabilistic` | `probabilistic` when inference samples (for example dropout or sampling kept on at inference) |
| `deep_learning_sequence` | Recurrent, convolutional or attention networks on time series, spectra or other sequences, not generative | `static_deterministic`, `dynamic`, `probabilistic` | As above |
| `probabilistic_bayesian` | Bayesian models, Gaussian processes, probabilistic graphical models | `static_deterministic`, `probabilistic`, `dynamic` | `static_deterministic` only when identical inputs give identical outputs (for example closed-form posterior or fixed sampling), shown in testing |
| `online_learning` | Models that update their parameters from new data during use, including reinforcement learning in operation | `dynamic` | Annex 22 draft s.1, lines 12-15 |
| `generative_llm` | Large language models and other generative text models, including retrieval-augmented set-ups and agents built on them | `generative` | Annex 22 draft s.1, lines 20-25. Applies whatever the sampling settings |
| `generative_media` | Generative models for images, audio, signals or tabular data (diffusion models, GANs, variational autoencoders used to generate) | `generative` | Annex 22 draft s.1, lines 20-25. Generated test data or labels: s.5.6 and P3-SYN rules also apply |

Basis: Annex 22 draft s.1, s.2.3, s.3.1-3.3 and s.10.5 (Annex A). Checks: P3-INT-01, P3-INT-02, P3-INT-03, P3-INT-04, P3-INT-05.

```json
{
  "$schema": "https://w3id.org/lusmid/schemas/0.1/intended_use.schema.json",
  "context_of_use": "Triage of deviation records into review queues; a qualified person decides",
  "question_of_interest": "Which queue should review this deviation first?",
  "decision_supported": "Order in which deviation records are reviewed",
  "criticality": "<site decision>", "criticality_ref": "ref-qa-scope-07",
  "risk_assessment_ref": "ref-risk-assessment-03",
  "model_components": [{"model_family": "ml_classical", "model_class": "static_deterministic", "role": "assist"}],
  "sample_space": {"common": ["…"], "rare": ["…"], "limitations": ["…"], "erroneous_or_biased": ["…"]},
  "subgroups": [{"id": "site", "definition": "Manufacturing site code", "min_test_n": 50, "rationale_ref": "ref-sme-memo-02"}],
  "human_in_the_loop": {"declared": true, "description": "…", "operator_monitoring_ref": "ref-sop-hitl-01"},
  "input_features": ["deviation_category", "equipment_class"],
  "sme_approver": "U-3HF81Z", "approved_at": "2027-02-10T14:30:00+01:00",
  "master": {"ref_id": "ref-iu-master-01"}
}
```

> Note: triage that can change the classification, timeliness or depth of investigation of a deviation may have direct impact on product quality or data integrity. The site decides under its scope-decision procedure; this example takes no position.

#### 6.13.2 Subgroups

**R6-26** (MUST) Each declared subgroup has a per-record column marked `lusmid:subgroup` with its `id` in every split table. Each table marks one column per subgroup: a second column marked with the same ID gives a warning, and counts use the first. A column marked with an ID that `intended_use.json` does not declare gives a warning. Every record of a reported split has a value in each marked column (P3-COV-01). Examples of dimensions (from Annex 22 draft s.3.2): decision output, site or equipment, material or product, defect type and severity. Check: P3-SUB-01.

#### 6.13.3 Splits

**R6-27** (MUST) `evidence/splits.csv` has the columns `record_id`, `split` (`train`, `tune`, `test`, `unused` or `excluded`), `split_unit_id`, `physical_object_id` and `reason`, and `table` (the resource name) when the package has more than one data table. With one data table, `table` may be absent or empty and the record belongs to that table. `record_id` is the value of the table's single-column `primaryKey`, or `lusmid_record_id` when the key is composite.

- The file lists only records present in their table, and assigns each record of a split table exactly once.
- A row for a record of a table that `split.json` `tables` does not name fails.
- `unused` and `excluded` rows give a `reason`.
- A split-level exclusion (`split` = `excluded`) matches an `exclusions.csv` row with the same `record_id`, `exclusion_scope` = `split` and the same `table`. An empty `table` cell matches only when the package has one data table. Rows of scope `analysis` or `package` do not count.
- By dataset role (R4-18): a `development` package has no `test` row (fails); a `test` package with `train` or `tune` rows gives a warning. Records of another split that stay in a table are listed as `unused` with a reason.

The Croissant view declares these splits at Level 3 (R5-20c). Check: P3-SPL-01.

**R6-28** (MUST) `evidence/split.json` records:

| Key | Content |
|---|---|
| `method` | `split_before_training` or `captured_after_training` |
| `split_unit` | `record`, `batch`, `lot`, `product`, `site` or `physical_object` |
| `split_at` | The split time, RFC 3339 with offset |
| `seed` | Integer or string |
| `code_hash` | 7 to 64 lower-case hex characters |
| `selection_rationale` | String |
| `dataset_hash` | sha256 of the UTF-8 text of the sorted lines `<sha256>  <path>\n` (two spaces) over the files of the split tables |
| `tables` | The split tables (data resource names, at least one); a name that is not a data table fails |
| `model_id`, `model_version` | For `captured_after_training`: the model whose training the test data postdate (`model_version` optional) |
| `review_justification_ref` | Optional: SME justification for test records without final review status (R6-06a) |
| `overlaps[]` | `{"kind", "id", "justification_ref"}`, `kind` = `record_id`, `split_unit_id` or `physical_object_id` |

No `record_id`, `split_unit_id` or `physical_object_id` is in more than one of train, tune and test unless an overlap is declared. A `record_id` overlap is judged per (table, `record_id`); `split_unit_id` and `physical_object_id` are compared across tables (a batch is the same batch in every table). An empty `split_unit_id` on a train, tune or test row fails; an empty `physical_object_id` is allowed. A declared overlap matches on `kind` and on the ID as written, and its `justification_ref` is listed. In `full` and `monitoring` packages P3-SPL-02 recomputes `dataset_hash`. In the members of a package set the tables were filtered by `lusmid seal`; there the hashes recorded in `set.json` are checked instead (6.14.1).

**Split order** (P3-SPL-03). A missing or invalid `split.json` fails.

- `split_before_training`: `model_bindings.csv` is required (missing fails: the split order cannot be shown; a header-only file leaves nothing to compare). `split_at` is strictly earlier than the earliest `training_started_at`.
- `captured_after_training`: the bindings rows with the `split.json` `model_id` (and `model_version`, when given) are read; no `model_id` or no matching row with a readable `training_ended_at` fails. Each test record was created strictly after the latest such `training_ended_at`. The creation time is the column mapped to `recorded_at` in `lusmid:alcoaMap`, or the field marked `lusmid:alcoa` = `recorded_at`. A test table without one gives one failure with the record count; an unreadable time fails.

Basis: Annex 22 draft s.6.1 and s.6.4; FDA January 2025 draft, Step 4, on independent test data, for example from different batches (Annex A). Checks: P3-SPL-02, P3-SPL-03.

**R6-29** (MUST) The split is made before any aggregate normalisation, as the EMA reflection paper encourages (s.2.5.2, Annex A). A pre-processing step (6.13.8) is an **aggregate step** if it learns anything from the data. For `split_before_training`, every aggregate step starts no earlier than `split_at`. The validator finds aggregate steps by these rules:

| A step is an aggregate step when | Detail |
|---|---|
| `parameters.fitted_on` is given | |
| `parameters.aggregate` is true | `aggregate` = false does not override a matching kind |
| its `kind`, `parameters.method` or `parameters.strategy` names a data-fitted transform | Normalisation, standardisation, z-score, min-max, scaling, PCA, whitening, centring, mean or median imputation, or binning, bucketing, discretisation or quantiles without fixed edges (a list in `parameters.edges`, `bins`, `bin_edges` or `thresholds`) |

A provenance activity on the lineage of the split tables (an activity that generated a split-table file, and, in turn, the activities that generated what it used) is judged by the same rule, reading its `activity_type` as the kind and its `parameters`. For `split_before_training`: a missing `preprocessing.json` fails; an aggregate step whose activity is not in `provenance.json` or has no readable `started_at` fails; `split_at` is not later than the `started_at` of each aggregate step or activity (equal is allowed). Check: P3-SPL-03.

#### 6.13.4 Representativeness and coverage

**R6-30** (MUST) `quality.json` contains a `coverage` section with the shape of R10-03:

| Key | Shape |
|---|---|
| `by_split` | `{"<split>": n}` |
| `by_subgroup[]` | `{"subgroup", "value", "split", "n"}` |
| `rare_variations[]` | `{"variation", "n_by_split": {"<split>": n}, "note"}` |
| `class_balance[]` | `{"field", "split", "counts": {"<label value>": n}}` |
| `sample_size_rationale` | String: against the SME's target (`min_test_n`) |
| `rationale_ref` | Optional pointer |

The **reported splits** are, by dataset role: `full` and `monitoring` train, tune and test; `development` train and tune; `test` test; plus any split with records in `splits.csv`. The records counted are the rows of the split tables that `splits.csv` assigns. The counts are recounted:

- `by_split`: every reported split has an entry equal to the recount; `unused` and `excluded` counts, when given, equal it too.
- `by_subgroup`: every (subgroup, value, reported split) has one entry with the recounted `n`, 0 included; a listed value absent from the data has `n` 0; a duplicate entry fails. A record of a reported split with an empty subgroup cell fails, with the count and a sample.
- `class_balance`: for each `labels.json` field and reported split, `counts` equal the counts of non-empty label values (zero entries are ignored).
- `rare_variations`: each `sample_space.rare` string has an entry with the same text and an integer count per reported split, not larger than the split's record count. These counts are declared, not recomputed.

A subgroup without a marked column, or a missing `labels.json` or `splits.csv`, fails: the coverage cannot be recounted. Basis: Annex 22 draft s.5.1-5.2. Check: P3-COV-01.

**R6-31** (MUST) Each subgroup value has at least `min_test_n` test records unless the subgroup's `justification_ref` is recorded. Values are the non-missing cells of the subgroup's marked column (the first marked column, R6-26) in the split tables; a value with no test records is "empty". A subgroup with no marked column gives a finding at the R4-16 severity ("cannot be counted"; P3-SUB-01 also fails it). A missing `intended_use.json` or `splits.csv` fails. In a package set, P3-SPL-04 runs in the custody run on the development package over the whole set: subgroup values from both members, test counts from the sealed test package. Check: P3-SPL-04 (severity per R4-16).

#### 6.13.5 Independence evidence

**R6-32** (MUST) The validator's leakage heuristics are run and reported: near-duplicate rows by normalised feature hash, and perceptual-hash duplicates for images. They are warnings, because only the split design can establish independence.

**Normalised feature hash.** For each `input_features` name, in the declared order, take the value of the column of that name in the record's table, in normal form:

| Value | Normal form |
|---|---|
| Missing (empty, a `missingValues` code, or a column the table lacks) | `""` |
| Text cell of a typed field | First parsed with the field's Table Schema type (`trueValues` and `falseValues` honoured); a cell that does not parse stays text |
| Boolean | `true` or `false` |
| Date-time with offset | UTC ISO 8601 ending in `Z` (`2026-10-01T10:00:00Z`); a date-time without offset stays ISO text |
| Date | ISO 8601 date |
| Number (fields of type `number` or `integer`, and numeric values) | Rounded to 6 significant digits, then the shortest decimal form of that float, so `1` gives `1.0` and `-0` gives `0.0` |
| Other text | Trimmed and case-folded |

The hash is the lower-case hex sha256 of the UTF-8 compact JSON array (no spaces) of these strings. A CSV cell and the same value in Parquet give the same hash.

**Comparison.** The records of the split tables are compared, each with its split from `splits.csv`; a table that has none of the feature columns is skipped. Each test record whose hash equals a train or tune record's hash is one pair. Every finding of P3-LEAK-01 is a warning, unreadable inputs included. With no `input_features`, or no split table holding a feature column, the comparison is not run, with a warning. A `full` package with an empty side, and a `test` package with no test records, give the warning "nothing to compare".

**Development package.** A `development` package carries no test feature hashes: the comparison with the test split runs only in the custody run, where P3C-SEP-01 recomputes the hashes of the sealed test rows. P3-LEAK-01 then reports `not-run` with that reason, and the `not-run` does not block (6.14.1).

**Images.** Image resources are resources with a media type `image/*`, and `fileset-index` tables whose `path` values end in an image extension (`.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`, `.gif`, `.webp`, `.dcm`) or whose `mediatype` column holds `image/*`. 0.1 ships no imaging library: P3-LEAK-01 gives one warning "perceptual-hash comparison not run", naming up to 5 image resources, and the row-hash comparison still runs.

Check: P3-LEAK-01.

#### 6.13.6 Labels

**R6-33** (MUST) `evidence/labels.json` records the labelling evidence:

| Key | Content |
|---|---|
| `procedure_ref` | Labelling procedure pointer |
| `labeller_qualification_ref` | Labeller qualification pointer |
| `labels[]` | One entry per label column |
| `labels[].field` | `<table>.<column>` of the per-record label |
| `labels[].batch_field` | `<table>.<column>` of the verification batch ID, in the same table |
| `labels[].synthetic_field` | Optional `<table>.<column>` of a boolean "label is synthetic" column (R6-34) |
| `labels[].verification_method` | `independent_multi_expert`, `validated_equipment`, `lab_test` or `other_justified` |
| `labels[].justification_ref` | MUST for `other_justified` |
| `labels[].batches[]` | `{"id", "labellers", "verifiers", "verified_at", "equipment_ref", "agreement", "adjudication_refs"}`; `agreement` = `{"statistic", "value", "raters"}` with `raters` of at least 2 |
| `master` | As R6-13 b |

P3-LAB-01 judges the batches named by test records: every test record is checked, also one whose label cell is empty. A test record without a batch ID or with a batch that the entry does not list, a batch with no verifier who is not a labeller, a batch with two or more labellers and no `agreement`, a missing `verification_method`, `other_justified` without `justification_ref`, schema problems and unknown field names give findings at the R4-16 severity. A missing `labels.json` fails; unlisted pointers fail (R5-13). Labellers and verifiers are not tested as individual IDs in 0.1. Basis: Annex 22 draft s.5.3. Check: P3-LAB-01.

#### 6.13.7 Synthetic records

**R6-34** (MUST) Every data table has a boolean `is_synthetic` field, filled on every record. A record's `is_synthetic` covers its labels; a `labels.json` entry may name a separate boolean `synthetic_field` for the label, which then exists, is boolean and is filled. Empty and non-boolean cells fail (Table Schema `trueValues` and `falseValues` honoured).

The generator is recorded in a provenance activity block `synthetic`: `{"generator", "justification_ref", "generative_ai", "content"}` (`generative_ai` boolean; `content` = `records`, `labels` or `records_and_labels`), including content produced with generative AI. The block is looked for on every activity on the table's lineage (9.2). A split table with synthetic records or labels in any split whose lineage has no `synthetic` block fails ("no generator"). A listed `justification_ref` on any of these activities justifies the table's synthetic test records; synthetic test records without one fail. Synthetic train and tune records are reported as an advisory, one per split with the count. A `monitoring` package without `splits.csv` is judged on the generator rule only; any other role without `splits.csv` fails. Basis: Annex 22 draft s.5.6, which advises against generated test data or labels and requires full justification. Checks: P3-SYN-01, P3-SYN-03.

**R6-34a** (MUST NOT) Synthetic records are never stored in a resource that holds GMP records. They go in separate resources with `lusmid:role` = `data`, `lusmid:synthetic` = `true` and a resource name ending `_synthetic`, in which every row has `is_synthetic` = `true`. Within a `gmp_record` package they are left out of the ALCOA+ map and of the transfer reconciliation. Only a declared fictional example (`lusmid.synthetic_example` = true) is exempt. Check: P3-SYN-02.

#### 6.13.8 Pre-processing

**R6-35** (MUST) `evidence/preprocessing.json` lists the pre-specified steps:

| Key | Content |
|---|---|
| `steps[]` | At least one: `{"id", "kind", "parameters", "code_hash", "activity", "fields"}`; `code_hash` 7 to 64 lower-case hex; `activity` is the provenance activity that ran the step; `fields` lists the `<table>.<field>` it applies to |
| `rationale` | That the steps reflect intended-use conditions; MUST and non-empty at Level 3 |
| `specified_at` | RFC 3339 with offset |

The same file serves the redaction rule R13-06 at Level 2 whenever free text exists, where `rationale` may be absent. At Level 3, each step names its `activity`, which exists in `provenance.json` and is on the lineage of a table named in the step's `fields` (or, with no `fields`, of a split table). That activity names a code version (`repo_commit` or `script_version`) that agrees with the step's `code_hash`: the same commit, either side abbreviated to at least 7 characters, or the same script version (9.2). `specified_at` is strictly earlier than the first acceptance-test use (R6-45a); without a recorded test use the check reports `not-run`. Basis: Annex 22 draft s.5.4. Check: P3-PRE-01.

#### 6.13.9 Monitoring baseline

**R6-36** (MUST) `evidence/monitoring_baseline.json` holds reference input distributions for every input feature named in the intended use:

| Key | Content |
|---|---|
| `method` | String |
| `computed_at` | RFC 3339 with offset |
| `computed_from_splits` | At least one of `train`, `tune`, `test` |
| `features[]` | `{"feature", "field", "kind", "distribution", "drift_metrics"}` |
| `features[].feature` | An `input_features` name |
| `features[].field` | `<table>.<column>` it is computed from |
| `features[].kind` | `numeric` or `categorical` |
| `features[].distribution` | Numeric: `n`, `bins` (edges), `counts`, `mean`, `sd`, `min`, `max`; categorical: `counts` per value |
| `features[].drift_metrics[]` | `{"metric", "threshold"}`, at least one |

There is one entry per input feature: a missing or duplicate entry fails, and an entry naming no input feature gives a warning. `field` names a data table and a column of it. `computed_from_splits` names splits that have rows in `splits.csv` (checked when the file exists). No `input_features` in the intended use fails. Bins are left-closed, the last bin closed at both ends (as numpy and pandas). The baseline SHOULD be recomputable from the declared splits; in 0.1 P3-MON-01 confirms its presence and form only, and recomputation is planned for 0.2. Basis: Annex 22 draft s.10.3-10.4; EMA-FDA principle 9 (Annex A). Check: P3-MON-01.

#### 6.13.10 Model bindings

**R6-37** (MUST) `evidence/model_bindings.csv` has the columns `model_id`, `model_version`, `dataset_version`, `package_hash`, `splits_used`, `training_started_at`, `training_ended_at` and `bound_at`. The training pipeline appends a row after each training run; a header-only file fails ("no binding").

- `model_id`, `model_version` and `dataset_version` are non-empty; `dataset_version` is a semantic version (R14-05).
- `package_hash` is the 64-hex lower-case canonical hash of another dataset version; or `anchor:<resource>` naming a `lusmid.lakehouse_anchors` resource; or `self` for this package's own version, when `dataset_version` equals `lusmid.dataset_version` (a package cannot carry its own hash, R5-08). A 64-hex value with this package's own `dataset_version` fails, and so does any other form (for example `sha256:<hex>` or upper-case hex). With `--previous` of the same `dataset_version`, a hash equals that version's canonical hash; otherwise only the form is checked.
- `splits_used` holds `train`, `tune` or `test`, `;`-joined and non-empty; anything else fails. `test` gives a warning: test data were used in training.
- `training_started_at` <= `training_ended_at` <= `bound_at`, each a real RFC 3339 date-time with offset.

Checks: P3-BND-01, P3-SPL-03.

**R6-37a** (MAY) `evidence/model_bindings.csv` MAY carry a `model_family` column. A non-empty value is one value from Table 6.13.1-A and is the `model_family` of a component in `intended_use.json` `model_components`; an empty value is not checked. Check: P3-INT-05.

**R6-45a** (MUST at Level 3 without module C, once the test split has been used) `evidence/test_events.csv` records each use of the test split with the columns `used_at`, `model_id`, `model_version` and `purpose`. `first_acceptance_test_at` is accepted in place of `used_at`, and every check that reads the file accepts either. Only rows with `purpose` = `acceptance_test` count as acceptance-test uses; a file without a `purpose` column counts every row for the first use. An acceptance-test row whose time is not an RFC 3339 date-time with offset fails P3-INT-02 and P3-PRE-01 ("the first test use cannot be shown"). The file, and the module C usage log (6.14.3), feed P3-INT-02, P3-PRE-01 and P3-USE-01; with neither file those checks report `not-run` with the reason.

P3-USE-01 counts each file on its own (the same use may be logged in both). A file without `model_id`, `model_version`, `purpose` or a time column fails, because its uses cannot be counted. Rows with `purpose` = `acceptance_test` are grouped by `model_id`; more than one in a group gives a warning naming the model, the count and the versions. Other purposes do not count.

#### 6.13.11 Human-in-the-loop log

**R6-38** (MUST when `human_in_the_loop.declared` is true) `evidence/hitl_log.parquet` records the AI output, the human decision, any change the human made, the reviewer and the time:

| Column | Type | Rule |
|---|---|---|
| `event_id` | string | |
| `record_id` | string | |
| `ai_output` | string | Non-empty |
| `human_decision` | string | Non-empty |
| `human_change` | string | May be empty: the AI output was accepted unchanged |
| `reviewer` | string | Individual ID (5.5): an empty value or a declared system ID fails; the pattern test applies only when `lusmid.actor_id_pattern` is declared |
| `decided_at` | timezone-aware timestamp, or RFC 3339 string with offset | A naive timestamp fails |

The log has at least one row, and its columns have the types listed. An unreadable file or a missing column fails. Basis: Annex 22 draft s.10.5; EMA/156789/2026 named recording AI outputs and human changes as oversight evidence; FDA warning letter 320-26-58 cited unreviewed AI-generated GMP documents under 21 CFR 211.22(c) (Annex A). Check: P3-HIT-01.

#### 6.13.12 Training and tune data

In the July 2025 Annex 22 draft, the detailed data expectations of s.5-7 concern test data; training and validation data appear mainly in its glossary (analysis of the draft text for this specification). LUSMID therefore sets its own rules for training and tune data, drawn from texts other than the Annex 22 draft:

**R6-39** (MUST) Level 2 traceability (provenance, lineage, transfer reconciliation, exclusions) applies to every split, train and tune included. Every resource with role `data`, `codelist` or `fileset-index` has a generating activity, and the activities on its lineage reach at least one `used` entity with a `source_system_id`; every field of those tables declares `lusmid:origin` (9.2, P1-PRV-01).

**R6-40** (MUST) Representativeness, coverage and class balance are reported for train and tune as well as test, for the splits the package holds (R6-30, P3-COV-01).

**R6-41** (MUST) The split precedes aggregate normalisation (R6-29).

**R6-42** (MUST) Known biases and data gaps are described in the card (Clause 11).

Bases: draft Chapter 4 s.4.12; PIC/S PI 041-1; MHRA 2018; EMA-FDA principle 6; EMA reflection paper s.2.5.1-2.5.2; FDA January 2025 draft, Step 4 (fit for use means relevant and reliable); AI Act Art. 10(2) as a voluntary benchmark (Annex A).

### 6.14 Module C: critical use

A module C claim (3+C) is made for a **package set**: a development package and a sealed test package made by `lusmid seal` (R4-19). The P3C checks run on the development package, which carries the claim. Checks that need the sealed test package run only in a **custody run** (`lusmid validate DEV_DIR --custody-env SEALED_DIR`); outside one they report `not-run` (R15-05). Findings about sealed records give row numbers and counts, never test record IDs, and name a file of the sealed test package as `sealed:<path>`. A model is identified by the pair (`model_id`, `model_version`) everywhere in module C.

**Where each file lives:**

| Development package | Sealed test package |
|---|---|
| Train, tune, unused and excluded rows of the split tables | The test rows of the split tables, and every FileSet file of a test record |
| `evidence/set.json` | The test-run outputs: `evidence/predictions.parquet` and the authoritative `evidence/test_usage_log.csv` |
| `evidence/custody.json`, `evidence/test_plan_ref.json`, `evidence/change_triggers.json`, `evidence/supplier_evidence.json` | The `ai_test_evidence` retention entry with `physical_test_object_sets`, when `physical_object_id` is used |
| The `ai_test_evidence` retention entry, without physical sets | |
| A byte-identical copy of `evidence/test_usage_log.csv` | |
| The `refs.json` that lists every pointer of the set | |

#### 6.14.1 Physical separation

**R6-43** (MUST) `lusmid seal` produces a development package (train and tune only) and a sealed test package that exists only in the controlled repository. Both are bound to the same `split.json` hash. The development package carries `evidence/set.json` (R4-19) and holds no test rows and no test record IDs, also not as a range or pattern (for example `FX-B0001..FX-B0060`). A test ID could otherwise sit in: the record keys of the split tables; `splits.csv` record IDs, split units and physical objects; `exclusions.csv`; `hitl_log.parquet`; `retention_inputs.csv` and the retention physical sets; FileSet index rows, file paths and file bytes; free text in any listed file and in the descriptor.

`evidence/set.json`:

| Key | Content |
|---|---|
| `development_package` | `{"name"}` |
| `sealed_test_package` | `{"name", "canonical_hash", "dataset_version", "test_records"}`; `canonical_hash` is the sealed hash; `test_records` is a count, never IDs |
| `split_json_sha256` | sha256 of the bytes of `evidence/split.json`, which both members carry unchanged |
| `split_tables` | `{"full", "development", "sealed_test"}`, each a list of `{"path", "sha256"}`: the split-table files of the full package (their list hash is `split.json` `dataset_hash`) and of each member. The sealed test package's seal activity repeats the development entries, so the sealed hash binds them |
| `sealed_with` | The tool that sealed the set |

The **sealed hash** is the canonical hash (R5-08) of the sealed test package's descriptor without the resources `evidence/test_usage_log.csv` and `evidence/predictions.parquet`. Outputs written in the custody environment after the test plan was approved therefore do not change it. With no test-run output listed it equals the canonical hash.

**`lusmid seal`:**

| Item | Rule |
|---|---|
| Input | A Level 3 package with `dataset_role` `full` (or absent), `split.json` and a valid `splits.csv`, at least one test record, and no `set.json` |
| Output | Two new folders, given by `--dev-out` and `--test-out` (15.2), not inside the input and not inside each other, whose descriptors are named `<name>-development` (`dataset_role` `development`) and `<name>-sealed-test` (`dataset_role` `test`). Both keep the input's `dataset_version` and claim `3+C`. The same input gives byte-identical outputs |
| Split tables | Test rows go to the sealed test package; train, tune, unused and excluded rows to the development package |
| Copied unchanged to both | `intended_use.json`, `labels.json`, `split.json` (their QMS binding holds), other data tables, code lists and other files |
| Filtered per member | `splits.csv`, `exclusions.csv`, `hitl_log.parquet`, `retention_inputs.csv`, FileSet indexes and `quality.json` coverage. The sealed test package keeps the full FileSets, HITL log and retention inputs; the development package drops the rows and files that name a test record |
| Logged | A `lusmid seal` provenance activity in each member; every item withheld from the development package is listed in its `parameters` (`withheld_from_development`) |

The seal also adds a seal activity to each member's `provenance.json` and recomputes the member's transfer counts and quality claims (R9-01b). The command and its options are in 15.2.

In the custody run, P3C-SEP-01 (1) checks the set binding: `set.json` against the sealed test package (sealed hash, `split.json` hash, split-table hashes); (2) searches every place listed above for any test record ID; and (3) recomputes the normalised feature hashes (6.13.5) of the sealed test rows and compares them with every development row, in any data table. Any development row identical to a test row fails, whatever its record ID; no justification is accepted. The ID search in free text is a heuristic: whole tokens, case-insensitive, IDs containing a letter only; a file it cannot search is reported. The development package carries no test manifest, so every comparison between it and the test rows is made in the custody run. For a `development` package, P3-LEAK-01 and the other checks that need test data report a `not-run` that does not block, with the reason in the report. Check: P3C-SEP-01.

#### 6.14.2 Custody

**R6-44** (MUST) `evidence/custody.json` holds:

| Key | Content |
|---|---|
| `repository_location_class` | Class of the controlled test repository |
| `acl`, `access_log`, `change_log` | `{"ref_id", "retain_until"}`: the test repository's access-control list (kind `access_control_list`), access log (kind `access_log`) and change log (kind `audit_trail_export` or `change_control`); `retain_until` per R6-15 |
| `no_copies_attestation` | `{"attested_by", "attested_at", "statement"}`: `attested_by` is an individual ID (5.5), `attested_at` RFC 3339 with offset |
| `test_access_ids`, `development_ids` | `{"ids", "export_ref"}`: the list of test-access IDs and the list of training and tuning IDs. Each is an individual ID (5.5); a role name can be recognised only when `lusmid.actor_id_pattern` excludes it |
| `overlaps[]` | `{"id", "pairing_ref", "justification_ref"}` per ID found in both lists |
| `master` | As R6-13 b. For a `gmp_record` package `in_gmp` it is a QMS pointer; otherwise a published record is allowed |

Each ID list is an export from the access log of the test repository or of the development environment. Its **list hash** is the sha256 of the UTF-8 text of the IDs in the listed order, each followed by `\n`. A list is hand-entered, and fails, when `export_ref` is missing or not listed, names a pointer of a kind other than `access_log`, or that pointer carries no sha256 or another sha256. An empty list fails. The lists hold individual IDs (5.5) and are compared case-exact. Wherever they overlap, the `overlaps` entry gives a four-eyes pairing record (`pairing_ref`, any listed kind) and a QA-approved justification that independence was impossible (`justification_ref`, kind `approval`); both resolve. An entry for an ID not in both lists gives a warning. Each custody pointer is reported in a level note as resolved, format-only or attested; without a QMS index the check warns, never a silent pass. Basis: the Annex 22 draft s.6.2 says that, when test data is split from a complete pool, development staff should never have had access to it; the pairing route in s.6.5 applies "In organisations where it is impossible to maintain this independency" ([Annex 22 draft](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-07). Checks: P3C-CUS-01, P3C-IND-01.

#### 6.14.3 Usage log

**R6-45** (MUST) `evidence/test_usage_log.csv` is exported from the controlled repository. The copy in the sealed test package is authoritative; the development package carries a byte-identical copy. Columns:

| Column | Rule |
|---|---|
| `used_at` | RFC 3339 date-time with offset; not decreasing in file order |
| `purpose` | `acceptance_test`, or another use of the test split |
| `model_id`, `model_version` | The model used |
| `user_id` | Individual ID (5.5); never an e-mail address or a name |
| `run_ref` | The run in the controlled repository; one row per `run_ref` |
| `outcome` | `pass` or `fail`; required (P3C-DEV-01) |
| `deviation_ref` | Optional: QMS deviation pointer of a failed run (R6-48) |

Every (`model_id`, `model_version`) pair that has predictions in `predictions.parquet`, or that the test plan names (`models_under_test`, R6-46), appears in the log; when the plan names no model, the models in `model_bindings.csv` count instead. Usage events emitted by the LUSMID loader (`test_events.csv`) are copies that reconcile with the log: rows match on (`used_at` instant, `model_id`, `model_version`, `purpose`) as multisets, in both directions and for all purposes. Basis: Annex 22 draft s.6.3. Check: P3C-LOG-01.

#### 6.14.4 Test plan reference

**R6-46** (MUST) `evidence/test_plan_ref.json` holds:

| Key | Content |
|---|---|
| `test_plan_ref` | Listed pointer of kind `test_plan` |
| `approved_at` | RFC 3339 with offset |
| `sealed_test_package_hash` | The sealed hash (6.14.1) the plan binds |
| `metrics[]` | `{"name", "definition"}`, at least one |
| `calculation_method` | String |
| `acceptance_criteria[]` | `{"subgroup", "criterion_ref"}`: the pointer to the SME's acceptance criterion per subgroup |
| `baseline` | `{"performance", "data_ref"}` for the process being replaced, or `{"not_applicable": true, "justification_ref"}` for a new process |
| `models_under_test[]` | Optional: `{"model_id", "model_version"}`, at least one: the models the plan covers |
| `change_control_ref` | The change-control pointer of R6-18, after a bound hash changed |
| `master` | As R6-13 b |

P3C-TPL-01 compares `sealed_test_package_hash` with the sealed hash of the sealed test package. On a mismatch it fails with the message "dataset changed since approval: change-control reference required", and a second finding names the rule and both hashes. A listed `change_control_ref` of kind `change_control` that resolves releases the block; the check then warns, so the change stays visible, and the plan is re-approved under the change control with the new sealed hash.

P3C-TPL-02: each declared subgroup has an `acceptance_criteria` entry (extra entries are allowed); criterion, baseline and justification pointers are listed and resolve, any kind. The approval time is the QMS record's: `approved_at`, the test-plan pointer's `approved_at` and its QMS index row agree. It is earlier than the first usage entry, the earliest `used_at` of any purpose in the usage-log copy and in `test_events.csv`; with neither file present the check fails. Basis: Annex 22 draft s.4.1-4.3 and s.7.2. Checks: P3C-TPL-01, P3C-TPL-02.

#### 6.14.5 Predictions

**R6-47** (MUST) `evidence/predictions.parquet`, a test-run output of the sealed test package, has at least one row and the columns and types below.

| Column | Type | Rule |
|---|---|---|
| `record_id` | string | A test record of the sealed test package; text, so IDs with leading zeros keep them |
| `table` | string | Required when the sealed test package has more than one split table |
| `model_id`, `model_version` | string | Non-empty; the model pair |
| `prediction` | string or number | Non-empty |
| `confidence`, `threshold` | number | Non-empty |
| `decision` | string | Non-empty, including `undecided`; `unused` marks a test record left unused |
| `attribution_ref` | string | Listed pointer to the SHAP, LIME, heat-map or other attribution artefact (not resolved) |
| `justification_ref` | string | Optional: for a record left unused (R6-48) |
| `deviation_ref` | string | Optional: a failure on this record (R6-48) |

For each model pair tested in an acceptance run, every test record has one prediction row or an `unused` row. Basis: Annex 22 draft s.8-9. Check: P3C-PRD-01.

#### 6.14.6 Deviations and unused test data

**R6-48** (MUST) Every failed test run (`outcome` = `fail` in the usage log) has a `deviation_ref` of kind `deviation` that resolves. Every test record left unused, a `predictions.parquet` row with `decision` = `unused`, has a `justification_ref` that resolves. A usage log without an `outcome` column, or with an empty or other `outcome`, fails. A test-run output missing from the sealed test package fails each check that needs it. Basis: Annex 22 draft s.7.3. Check: P3C-DEV-01.

#### 6.14.7 Change triggers

**R6-49** (MUST) `evidence/change_triggers.json` lists, in `triggers[]` (at least one: `{"id", "category", "subject", "procedure_ref"}`), source systems, input sources, equipment and physical inputs (for example camera, lighting, optics configuration), pre-processing code, labelling procedure and dataset version, each mapped to the site's retest-assessment procedure. `category` is `source_system`, `input_source`, `equipment`, `physical_input`, `preprocessing_code`, `labelling_procedure` or `dataset_version`; `procedure_ref` is a listed pointer of kind `sop`. A category with no trigger gives a warning (`equipment` and `physical_input` count as one group).

It holds the configuration hash set used to detect unauthorised change, `configuration_hashes`:

| Key | Content |
|---|---|
| `model` | `{"model_id", "model_version", "sha256"}`: the model artefact, which is never inside the package. Its sha256 is carried by a listed pointer of kind `verification_record` or `validation_report` (the QMS record of the artefact) that resolves; with no such pointer the hash is format-only and the check warns |
| `preprocessing` | `{"path", "sha256"}` of a package file, for example `evidence/preprocessing.json`; the sha256 equals the file's |
| `dataset` | `{"path", "sha256"}` of a package file both members share, for example `evidence/split.json`; the sha256 equals the file's |

Basis: Annex 22 draft s.10.1-10.2. Check: P3C-CHG-01.

#### 6.14.8 Supplier evidence

**R6-50** (MUST when the model supplier is not the regulated user) The model supplier is the regulated user only when `intended_use.json` declares `model_supplier.regulated_user` = true; otherwise `evidence/supplier_evidence.json` holds seven fields: `supplier`, `training_documentation_ref`, `tuning_documentation_ref`, `test_documentation_ref`, `review_date` (full-date of the regulated user's review), `evidence_access_terms_ref` and `data_exit_strategy_ref` (the contract's data exit strategy). `reviewed_by` is optional. The pointers are listed and resolve. A `review_date` after the calendar date of `lusmid.created_at` fails. Basis: Annex 22 draft s.2.2; draft Annex 11 s.7 (Annex A). Check: P3C-SUP-01.

### 6.15 Draft profiles (informative)

| Draft profile | Proposed required content |
|---|---|
| `stability` | Study, protocol version, storage condition with units, timepoint as a duration, pull date, attribute and result; mapping to the FHIR PQ Stability Study |
| `deviation-text` | Deviation ID, classification, language, root-cause category, CAPA links, linked batch and equipment, free text pseudonymised before packaging with its redaction status (R13-06), SME triage labels with verifiers. Deviation forms captured on paper or hybrid systems follow R6-05b |
| `equipment` | Asset ID and class, calibration status at the time of the record, work orders, event type, sensor tags, failure mode, verified failure labels |
| `pat-spectra` | Analyser ID and technique, method version, spectral axis and unit, resolution, acquisition settings, reference-method link; spectral pre-processing in `preprocessing.json` |
| `vi-images` | Per image: station and camera ID, optics, exposure and illumination configuration ID and version (Annex 22 draft s.10.3 names lighting changes), container or unit ID, batch, `captured_at`, original-format file and sha256, derived-image hash, defect class from a versioned site defect library, severity, label verifiers; class-balance report; perceptual-hash leakage checks. Supports evidence for Annex 1 (2022) s.8.32-8.33, draft Chapter 4 s.4.7-4.8 and WHO TRS 1033 Annex 4 s.9.2 (Annex A) |
| `adaptive` | Dataset version chains through `prov:wasRevisionOf`, retraining-event records, rolling and frozen test-set patterns. Prepares for a final Annex 22 that may widen scope (discussed, not decided, in EMA/156789/2026) |
| `genai-io` | The July 2025 draft says generative models should not be used in critical GMP applications. Fields: prompt template ID and version, model and version, retrieval-corpus manifest with licences, output, human edit, final decision and the quality-unit review record |

### 6.16 Site code lists

**R6-51** (MUST) Defect classes, deviation and root-cause categories, storage conditions and label classes are versioned, site-defined code-list tables under `codelists/`, each listed as a resource with `lusmid:role` = `codelist`. The version is the resource's `version` (preferred); a `version` column filled in every row is also accepted. An optional mapping column links to a shared LUSMID starter list. No verified public standard for these lists was found in the research for this draft. Writing the starter lists is proposed as the steering group's first deliverable. Check: P1-CODE-01.

### 6.17 Use gate (fail-safe)

The use gate answers one question: may the data of this package be used with, or connected to, the declared AI? It starts closed. It opens only when nothing below blocks it.

**R6-52** (MUST) The validator evaluates the gate in every run, at every claimed level, and writes the result to the report block `use_gate` (15.5). A missing, unknown or unreadable answer, a pointer that does not resolve, and an internal error each keep the gate closed. No option opens it. The site's answers are in `evidence/use_gate.json`, listed in the descriptor and so bound to the canonical hash.

| `status` | Meaning | Console text begins |
|---|---|---|
| `do_not_use` | At least one reason blocks the use. Each reason has a gate number and a kind: `violation` (a declared fact breaks a gate rule) or `not_shown` (an answer or its evidence is missing) | DO NOT USE |
| `no_ai_use_declared` | The package declares no AI use. It may be a valid data package, but it is not cleared for any AI | NOT CLEARED FOR AI |
| `no_block_found` | Nothing in the declared facts blocks the use. This is not an approval and not a statement that a GMP or data-protection rule is met; QA decides | No blocking rule was found |

**R6-53** (MUST; gate UG-1) The model rules of 6.13.1 (R6-25a to R6-25d) apply to every package that declares an AI use, whatever level it claims. A GMP or personal-data package with `external_llm_allowed` = true and no declared AI use is blocked.

**R6-54** (MUST; gate UG-2) `connections` has one entry per model component: `component` (its position in `model_components`), `hosting` (`inside_control` or `external_service`) and `acts_without_approval` (true when the component can write, send, release or change anything before a person approves it, as an AI agent with tools can). The gate stays closed when:

- a component has no entry (it is read as an external service that acts without approval), or an entry names a component that is not declared;
- a generative component runs at an external service and `external_llm_allowed` is false, or is not declared for a package that is not public;
- a generative or probabilistic component, or a dynamic one in a critical use, acts without approval.

A generative component always adds a warning to the report, also when the gate is open.

**R6-55** (MUST when `personal_data` is not `none`; gate UG-3) `privacy` answers the points below. Pseudonymised data is still personal data (Regulation (EU) 2016/679, GDPR, recital 26).

| Point | GDPR | The gate stays closed when |
|---|---|---|
| `lawful_basis` | Article 6(1) | none of the six bases is named |
| `special_category`, `article9_condition` | Article 9 | special-category data (for example health data) has no condition of Article 9(2) |
| `decision_about_person` | Article 22 | the value is `solely_automated`. Article 22(2) allows narrow exceptions; LUSMID does not |
| `dpia` | Article 35 | the impact assessment is open, or neither it nor the decision that none is needed resolves to a record |
| `processor_agreement_ref` | Article 28(3) | an external service is used and the contract does not resolve to a record |
| `transfer_outside_eea`, `transfer_basis_ref` | Articles 44 to 49 | an external service is used and the question is open, or the basis does not resolve to a record |

Personal data that is not pseudonymised never goes to an external generative component.

**R6-56** (MUST for a GMP use; gate UG-4) `gmp_rules` has one answer for each EU GMP text in Table 6.17-A. A use is a GMP use when the package is a `gmp_record` whose scope decision is not `outside_gmp`, or when the use is critical or its criticality cannot be read. Each answer gives `applies`, `assessed_by` (an individual ID) and `assessed_at`. When the text applies, it also gives `outcome` (`no_conflict_found`, `conflict` or `open`) and an `evidence_ref` that resolves to the assessment record. When it does not apply, it gives the `reason`. `conflict`, `open` and a missing answer keep the gate closed. At least one of Part I (all nine chapters), Part II or Part IV applies. Annex 11 and the Annex 22 draft always apply.

Table 6.17-A: EU GMP texts, human medicines ([EudraLex Volume 4](https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en), chk 2026-12-15). Annexes 4, 5, 18 and 20 are not on that page.

| Group | Texts |
|---|---|
| Part I | Chapters 1 to 9 |
| Part II | Active substances used as starting materials |
| Part III | GMP related documents that apply to the site |
| Part IV | Advanced therapy medicinal products |
| Annexes | 1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 19 and 21 |
| Draft | Annex 22 (Artificial Intelligence), consultation draft of July 2025, not in force |

**R6-57** (MUST; gate UG-5) The gate stays closed when any LUSMID check fails. For a GMP use it also stays closed when the package was not checked at Level 3 or, for a critical use, at Level 3 with module C.

**R6-58** (MUST) `lusmid gate <PACKAGE_DIR>` exits 0 only for `no_block_found`. With `--family` and `--hosting` it also checks that the AI about to be connected is a declared component. A pipeline runs it before every connection and stops on any other exit code.

**R6-59** (MUST for a GMP use; gate UG-6) `us_market` says whether any medicine made, tested or held under these records is, or is meant to be, for the US market: `supplied`, `assessed_by` and `assessed_at`. When it is not, `reason` says why. When it is, `us_market.rules` has one answer for each US GMP text in Table 6.17-B, in the form of R6-56. An unclear `supplied` value is read as supplied. Parts 11 and 210 always apply. At least one of these applies too: Part 211 Subparts A, B and J, active ingredients, Part 212, Part 213 or Part 1271.

Table 6.17-B: US GMP texts, human medicines ([eCFR Title 21](https://www.ecfr.gov/current/title-21), version of 11 December 2026, chk 2026-12-15).

| Group | Texts |
|---|---|
| Always | 21 CFR Part 11 (electronic records and signatures) and Part 210 (general) |
| Finished medicines | 21 CFR Part 211, Subparts A to K, one answer each |
| Active ingredients | 21 U.S.C. 351(a)(2)(B), the statutory GMP requirement; FDA guidance is ICH Q7 |
| Special products | 21 CFR Part 212 (PET drugs), Part 213 (medical gases), Part 4 (combination products), Parts 600 to 680 (biological products) and Part 1271 (cells and tissues) |

**R6-60** (MUST for every declared AI use; gate UG-7) `ai_act` answers the points below on the EU AI Act, [Regulation (EU) 2024/1689, consolidated text of 27 July 2026](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng), chk 2026-12-15. It also gives `assessed_by`, `assessed_at` and an `evidence_ref` that resolves to the assessment record.

| Point | AI Act | The gate stays closed when |
|---|---|---|
| `applies` | Article 2 | the question is open, or the Act is said not to apply without a `reason` |
| `prohibited_practices` | Article 5(1) | the list is missing, or names any point. LUSMID blocks these practices always, also when the Act does not apply |
| `ai_literacy_ref` | Article 4 | the record of the measures for the staff who use the system does not resolve |
| `risk_class` | Article 6 | the class is missing |
| `high_risk` | Articles 26, 43 and 47 | the system is high-risk and one of six records does not resolve: conformity assessment, use with human oversight, input data, monitoring, logs kept for at least six months, workers informed |
| `profiles_people` | Article 6(3) | the Annex III exemption is claimed and the system profiles people, or the question is open |
| `people_informed` | Article 50 | the answer is `no` or missing, or `not_needed` has no reason |

The Act's duties for high-risk systems apply from 2 December 2027 (Annex III) and 2 August 2028 (Annex I). The gate asks for the records now, so it is stricter than the law until then.

> Note (informative): what the gate cannot do. It reads what the site declares and cannot see a connection that nobody declares, so access control in the site's systems is still needed. It asks for an answer to each text but does not interpret the text or judge the answer. It cannot see whether the protections of R6-61 really work, or where the expected fingerprint comes from; the site shows both in its own validation. It covers EU and US GMP for human medicines, the GDPR and the main points of the EU AI Act. It does not cover veterinary GMP, medicated feeds (21 CFR Parts 225 and 226), other US rules, the duties of AI providers beyond the records named here, the fundamental rights impact assessment of Article 27 of the AI Act, or the law of other countries. None of this is legal advice.

**R6-61** (MUST when a generative component is declared and the package holds free text; gate UG-8) No list of words finds every order that is hidden in a text, and P1-SEC-01 knows common forms only. The site therefore limits what a missed one can do. Free text is every `string` column that holds a value of five words or more or is marked `lusmid:freeText`, and every `data` file that is a text document; `lusmid:freeText` = `false` does not take a column off this list. `free_text` in `use_gate.json` answers:

| Point | The gate stays closed when |
|---|---|
| `columns` | a free-text column or text file has no entry with `path`, `field` and `ai_may_read`, or an entry names something else |
| `reviewed_by`, `reviewed_at` | the AI may read the text and no person is named who read it first |
| `treated_as_data_only` | the system does not give every text to the model as data only, never as an instruction, or the answer is missing |
| `model_can_act` | the model can send, change, approve or release anything, also through a tool, or the answer is missing |
| `answers_checked_by_role` | no role is named that compares every answer with the source |
| `evidence_ref` | it does not resolve to the record of these protections |

A warning repeats these points, also when the gate is open.

**R6-62** (MUST for a GMP use; gate UG-9) `lusmid gate` stays closed until the package was compared with a fingerprint that the site keeps outside it. Either the expected hash is given (R5-39; a different one fails P1-HASH-01 and so UG-5), or the release record of this package hash is found in the QMS index (R5-38). Without it, nothing shows that data, history and hashes were not all rewritten together. A `validate` run gives a warning instead, because a package is checked many times before its fingerprint is final. The fingerprint is recorded when QA approves the package. Taking it from the package just before the gate runs proves nothing.

---

## 7 Value rules

These rules generalise ADS-1 section 3 (Annex B).

**R7-01 Missing values** (MUST). Missing is an empty cell in CSV and `null` in Parquet and JSON, with one declared meaning per table in `missingValues`. Placeholders such as `N/A`, `-` or `Unknown`, spreadsheet error values such as `#N/A`, and cells that hold only spaces are not used in new data; a table-level `missingValues` that declares one fails. A field-level `missingValues` MAY list legacy placeholders with a dated plan to retire them: the field then declares `lusmid:missingRetireBy` (`YYYY-MM-DD`, 5.5). Without the date the placeholders fail; with it they are accepted with a warning. The date is not compared with the run date, so a result never depends on the day the validator runs. Check: P1-VAL-01.

**R7-02 Meaningful codes that look like missing** (MUST). Codes with a real meaning (for example "not applicable") are kept, declared in `categories` with a label, and explained in the dictionary's `missing_meaning` (from `lusmid:missingMeaning`, 5.5).

**R7-03 Dates** (MUST). Calendar dates use `YYYY-MM-DD` (RFC 3339 full-date). Partial dates from a source (`YYYY-MM` or `YYYY`) stay as published in a `string` field, plus a `<field>_precision` column (`year`, `month`, `day`) whose value matches each date's form. The field SHOULD declare a `pattern` constraint; P1-VAL-02 does not test it. Only years from 1500 to 2199 count as dates, so that a code such as `0012` is not read as a year. Identifier fields (R7-09) are exempt, so a 4-digit code is never read as a year. Durations (for example stability time points) use the ISO 8601 duration syntax given in RFC 3339 Appendix A. Check: P1-VAL-02.

**R7-04 Datetimes** (MUST). RFC 3339 with an offset; UTC is preferred for system timestamps. Local times without an offset fail unless R7-04a is followed. A date-time without an offset is owned by P1-TIME-01, not P1-DP-02, because Table Schema v2 accepts it. A `string` field in which some date-times carry an offset and others do not fails for each value without one. A Parquet timestamp column typed `datetime` carries a time zone. Check: P1-TIME-01.

**R7-04a Source times without an offset** (MUST). A source datetime without an offset is kept unchanged as a `string` field with `lusmid:origin` = `raw` and `lusmid:timezoneAssumed` = `<IANA zone>`. A derived RFC 3339 field is added by a recorded activity. Values in a local hour that is ambiguous or does not exist at a daylight-saving change are flagged `tz_ambiguous` = `true` and are never silently resolved; they are resolved from the audit-trail sequence or listed in `exclusions.csv`. Flagged rows are left out of the sequence test of P2-ALC-03 and listed as an advisory. `recorded_at` maps to the derived field and never to a field with `lusmid:timezoneAssumed`. When `recorded_at` is derived and the table has such a field, the ALCOA map records `recorded_at_source` as that raw field. The draft Annex 11 asks for the time zone only "if applicable" for audit-trail entries (s.12.2) and "where applicable" for electronic signatures (s.13.4) ([Annex 11 draft](https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf), chk 2026-12-07), and many LIMS, EBR and historian exports store local time without one. Checks: P1-TIME-01, P2-ALC-03.

**R7-05 Integers and decimals** (MUST). Integers are plain digits with an optional leading minus sign, no grouping and no `.0`. Decimals use `.` as the decimal mark, with no grouping, currency symbol or `%`. Units go in metadata, not in cells. Numbers, and the date, time and duration forms of R7-03 and R7-04, use the ASCII digits `0` to `9` only; a value written with other Unicode digits (for example `٩٠`) fails, and so does a value followed by a line feed inside a quoted CSV cell. Checks: P1-DP-02, P1-TIME-01, P1-VAL-02.

**R7-06 Precision and qualified results** (SHOULD). Numeric values keep the precision held in the system of record. Where a reported result is qualified text (for example `<0.05` or `<LOQ`), the text is kept in a `string` column and a parsed numeric copy and qualifier go in new columns. In Parquet, measured values are stored as float64 (double) or decimal, not float32. A float32 value is compared as stored, that is as the nearest double (90.1 stored as float32 is compared as 90.0999984741211), so a value on a limit can pass in the CSV form and fail in the float32 form, or the reverse. (Editor's note E.1.6.)

**R7-07 Units and currency** (MUST). Every quantity field declares `lusmid:unit` (UCUM); money fields declare `lusmid:currency` (ISO 4217, 8.4). New money fields SHOULD carry a currency suffix in their name (for example `_eur`). In 0.1 a scale such as thousands is stated in the field `description` (editor's note in 5.5). Check: P1-UNIT-01.

**R7-08 Booleans** (MUST). Lowercase `true` and `false`. Every boolean field declares `trueValues: ["true"]` and `falseValues: ["false"]`, because the Table Schema v2 defaults also accept `True`, `TRUE` and `1` ([Table Schema v2](https://datapackage.org/standard/table-schema/), chk 2026-12-07). Check: P1-DP-01.

**R7-09 Codes and identifiers** (MUST). Always strings, even when all digits, so that leading zeros survive. A source identifier is never trimmed or reformatted; a normalised copy goes in a new column. A field is an identifier when it declares `lusmid:vocabulary` (or its ADS-1 alias `x_vocabulary`), or when its name ends in `_id`, `_code`, `_no` or `_number` (any case). An identifier typed other than `string` fails. Columns whose name is or ends in `id`, `code`, `batch`, `lot`, `serial` or `campaign` are most likely identifiers and SHOULD be a `string`; P1-DP-03 does not suggest a number type for them. The `version` column of a code list (R6-51) SHOULD be a `string`; P1-DP-03 never suggests a number type for it. Check: P1-DP-03 (E).

> Editor's note: an explicit identifier marker, with the name rule (extended to `version` and `*_version`) kept as a warning only, is proposed for 0.2 (Annex E). In 0.1 a version column outside a code list that holds values such as `2026.1` can draw the P1-DP-03 warning that suggests a number type.

**R7-10 Lists** (MUST). A list in CSV is a field of type `list` that declares its `delimiter` and, where it has one, its `itemType`. Joining is allowed only when no item contains the delimiter. Otherwise the field stays `string` and a JSON or Parquet copy is authoritative. Because a joined item that held the delimiter cannot be seen for certain, P1-VAL-03 fails a value that shows one of these traces:

| Test | Fails when |
|---|---|
| Declared delimiter | The field declares no `delimiter`, or an empty one |
| Escaped or quoted delimiter | The value contains the delimiter preceded by `\`, or next to a `"` |
| Empty items | Splitting gives an empty item |
| Edge spaces | An item has a leading or trailing space |
| Item type | An item does not parse as the declared `itemType` |

Validators read `list` fields with the profile copies of R5-04a. Check: P1-VAL-03.

**R7-11 Text** (MUST). Unicode NFC-normalised, with control characters other than line feed removed. HTML entities SHOULD be decoded; one left undecoded gives a warning. Truncation of long text is recorded in provenance. Check: P1-VAL-04 (E; W for an HTML entity).

**R7-12 URLs** (SHOULD). Absolute `https://` where the source allows.

**R7-13 Country** (SHOULD). Source text kept as published, with a new `<field>_iso2` column for ISO 3166-1 alpha-2 codes.

**R7-14 No silent rewriting** (MUST). A bad code is never silently corrected. Normalised or corrected values go in new columns, and the change is recorded in provenance.

**R7-15 No hidden text and no orders to an AI** (MUST NOT). Data can reach a language model, which may follow instructions it reads. The package holds neither: a) characters that a person cannot see or that turn text around: U+200B, U+200E, U+200F, U+2060 to U+2064, U+202A to U+202E, U+2066 to U+2069, U+FEFF inside a text, and U+E0000 to U+E007F; b) text that tells a reader to ignore its instructions, chat control marks, or orders addressed to an AI. Where a source record really holds such text, it is replaced and the change is recorded in `provenance.json`; the original stays in the source system. Check: P1-SEC-01, which finds known forms only.

**R7-16 No formulas and no secrets** (MUST NOT). a) A table cell never starts a spreadsheet formula with a function, cell reference or program link, because it can run or send data out when someone opens the table. b) No file of the package holds a password, key or access token. Check: P1-SEC-02.

**R7-17 Personal data matches the declaration** (MUST). A package that declares `personal_data` `none` holds no e-mail address in its tables (an error). An address in the card or a JSON file that is not the declared contact (`contact_point` or a contributor) raises a warning. Check: P1-SEC-03. A person still has to look for names and other personal data (Clause 13).

---

## 8 Identifiers and pharma vocabularies

### 8.1 Vocabulary register

**R8-01** (MUST) Each release publishes `vocabularies.json`, a machine-readable register. Each entry has an `id`, a `pattern`, the authority URL, a licence caveat, a lookup rule and a Wikidata property where known. Columns declare `lusmid:vocabulary` with an entry ID.

**R8-02** (MUST) Pattern validity of code columns is reported as a quality claim (Coherence, conformance), not as a hard failure, because real sources contain bad codes. No claim is required for each code column: a bad code fails only through a declared claim that misstates it (10.3). Exception: the actor-ID pattern of the gmp-record profile, a hard check (P2-ALC-02).

**R8-03** (MUST) Original values are never altered (R7-14).

**R8-04** (MUST) ADS-1 section 5 seeds the register. Before ADS-1's Wikidata property numbers and NACE pattern enter it, they are re-verified, because ADS-1 records that several of them were quoted from memory (Annex B).

### 8.2 Product and substance identity

| ID | Pattern (seed) | Authority and notes |
|---|---|---|
| EMA SPOR / OMS organisation and location | `^ORG-\d+$`, `^LOC-\d+$` | EMA SPOR. The PMS public API was in beta from June 2026, with a final version expected early 2027 ([EMA SPOR page, updated 2026-06-12](https://www.ema.europa.eu/en/human-regulatory-overview/research-development/data-medicines-iso-idmp-standards-overview/substance-product-organisation-referential-spor-master-data/substance-product-data-management-services), chk 2026-12-06). Check reuse terms before bulk use |
| ISO IDMP (ISO 11238, 11239, 11240, 11615, 11616) | — | Cited by number only (FW.5); identifiers used through EMA SPOR |
| FDA GSRS UNII | `^[A-Z0-9]{10}$` | Joint FDA, NCATS and EMA system ([FDA GSRS](https://www.fda.gov/industry/fda-data-standards-advisory-board/fdas-global-substance-registration-system), chk 2026-12-06) |
| Pistoia IDMP Ontology | — | Only the public V1.4 release (MIT) as an optional semantic link ([IDMP-O project](https://pistoiaalliance.org/project/idmp-o/), chk 2026-12-06) |
| ATC code | `^[A-Z](\d{2}([A-Z]([A-Z](\d{2})?)?)?)?$` | Codes exactly as the source gives them; no WHO names or DDDs added (ADS-1 s.5.1, chk 2026-11-21) |
| EU product number | `^EU/[1-2]/\d{2}/\d{3,4}(/\d{3,4})?$` | ADS-1 s.5.1 |
| EMA procedure number | `^EMEA/H/C/\d{6}` plus suffixes | ADS-1 s.5.1 |
| NCT ID | `^NCT\d{8}$` | ADS-1 s.5.1 |
| EU CT number / EudraCT | `^\d{4}-\d{6}-\d{2}-\d{2}$` / `^\d{4}-\d{6}-\d{2}$` | ADS-1 s.5.1 |

### 8.3 Organisations, sites and trade items

| ID | Pattern (seed) | Notes |
|---|---|---|
| GLEIF LEI | `^[A-Z0-9]{18}\d{2}$` plus the ISO 7064 mod 97-10 check | CC0 (ADS-1 s.5.1) |
| ROR | `^0[a-z0-9]{6}\d{2}$` | CC0 (ADS-1 s.5.1) |
| Wikidata QID | `^Q[1-9]\d*$` | CC0 (ADS-1 s.5.1) |
| Irish CRO company number | `^\d{1,6}$` (string) | ADS-1 s.5.1 |
| GS1 GTIN, GLN, SSCC | GS1 check-digit rules; patterns to be added after verification against the GS1 specifications | GS1 EPCIS 2.0 events referenced as payloads (6.3) |
| Site-local batch, material, equipment, sample and user IDs | Declared by the site | Strings with the `lusmid.site_namespace` prefix (8.5) |

### 8.4 Units, time, place and catalogue terms

UCUM is mandatory on every quantity. Currency codes follow ISO 4217, countries ISO 3166-1 alpha-2, languages ISO 639-1 (code values only, Clause 2). Public data MAY add NUTS and NACE codes (patterns re-verified first, R8-04). DCAT views use the EU Publications Office authority tables (Clause 2).

P1-UNIT-01 checks `lusmid:currency` against the ISO 4217 list file shipped with the validator (`iso4217.json`): a current code passes, a withdrawn code gives a warning and is allowed for historical values, and any other value fails. `lusmid:unit` is read against the UCUM grammar (case-sensitive form) and the unit table of the UCUM essence file shipped with the validator (2.2): prefixes only on metric units, exponents, `.`, `/`, brackets and annotations in braces. An unknown code, such as `ppm` for `[ppm]`, fails. The content of an annotation is not judged, and no tool can know whether a correct unit fits the values.

> Editor's note: the ISO 4217 list is derived from the lists published by the ISO 4217 maintenance agency and pinned with their sha256. The UCUM essence file (2.2) is stored with its hash and, since 17 December 2026, used to check units.

### 8.5 Site-local identifiers

**R8-05** (SHOULD) Site-local identifiers are strings prefixed with `lusmid.site_namespace` (for example `siteA:B-2027-0012`), so that packages from different sites can be combined without collisions.

### 8.6 Content-derived record IDs

**R8-06** (MAY) Where no natural key exists, `lusmid_record_id` MAY be used: the first 16 hexadecimal characters of the sha256 of the canonical row, with fields in sorted order joined by U+001F. This is the ADS-1 rule (s.4.3). A running row number MUST NOT be used.

### 8.7 Data quality, usage and AI terms

- Data-quality labels use the EMA DQF dimensions and sub-dimensions (Clause 10). ISO/IEC 5259-2:2024 characteristics MAY be referenced by clause number only; which clause holds them is unconfirmed, to be set by a person from a licensed copy (FW.5).
- `lifecycle_stage` MAY use ISO/IEC 8183 stage numbers, by number only (unconfirmed, to be set by a person from a licensed copy).
- Usage terms: SPDX or `LicenseRef` IDs; EU licence authority URIs in DCAT; GA4GH DUO and W3C ODRL in Croissant `usageInfo`, which Croissant 1.1 supports ([Croissant 1.1](https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html), chk 2026-12-06); W3C DPV for personal-data categories. IETF AIPREF categories will be mapped only once that vocabulary is final; it was an Internet-Draft at version -08 in September 2026 ([draft-ietf-aipref-vocab-08](https://www.ietf.org/archive/id/draft-ietf-aipref-vocab-08.html), chk 2026-12-06).
- AI terms: "context of use", "question of interest", "credibility" and "fit for use" (relevant and reliable) follow FDA's January 2025 draft ([FDA draft guidance PDF](https://www.fda.gov/media/184830/download), chk 2026-12-06). Splits are train, tune and test. An EMA-FDA AI glossary of about 50 terms was expected in Q4 2026 but was not found published on 6 December 2026 ([EMA/143308/2026](https://www.ema.europa.eu/en/documents/minutes/minutes-hma-ema-joint-network-data-steering-group-meeting-16-june-2026_en.pdf), chk 2026-12-06). The LUSMID glossary will be aligned with it before 1.0.

IRI forms in the generated views:

| Term | `dcat.jsonld` | `croissant.json` |
|---|---|---|
| SPDX licence with an EU Licences table entry (in 0.1: `CC-BY-4.0`, `CC-BY-SA-4.0`, `CC-BY-NC-4.0`, `CC-BY-ND-4.0`, `CC-BY-NC-SA-4.0`, `CC-BY-NC-ND-4.0`, `CC0-1.0`) | `http://publications.europa.eu/resource/authority/licence/<code>`, with `dct:identifier` = the SPDX ID. Codes, in the same order: `CC_BY_4_0`, `CC_BYSA_4_0`, `CC_BYNC_4_0`, `CC_BYND_4_0`, `CC_BYNCSA_4_0`, `CC_BYNCND_4_0`, `CC0` | `https://spdx.org/licenses/<ID>.html` |
| Any other SPDX licence | `http://spdx.org/licenses/<ID>`, with `dct:identifier` = the SPDX ID | `https://spdx.org/licenses/<ID>.html` |
| `LicenseRef-...` | The licence's terms `path` | The licence's terms `path` |
| Media type | `https://www.iana.org/assignments/media-types/<type>` | `encodingFormat` (R5-20b) |

> Editor's note: the EU Licences table (version 20260617-0) and the DCAT-AP `mdr-vocabularies.shape.ttl` are stored with their hashes, and the licence codes above are taken from that table. P1-CAT-01 does not yet run the vocabulary shape, so the http or https form of the media-type IRI is not tested against its source.

### 8.8 Deliberately excluded

SNOMED CT, MedDRA, RxNorm content that needs a UMLS licence, DUNS enrichment, and the definition text of ISO, IEC, ISA, ASTM, ISPE and PDA documents are excluded. Where a source file already carries such codes, they are kept as given with a licence caveat (ADS-1 s.5.1, chk 2026-11-21).

---
## 9 Provenance and lineage

### 9.1 Principle

Provenance reaches back to the system of record. Every resource has a recorded origin, and every derived field can be traced to versioned code, parameters and a run.

### 9.2 `provenance.json`

**R9-01** (MUST, from Level 2) `provenance.json` is shaped on W3C PROV-O ([PROV-O](https://www.w3.org/TR/prov-o/), chk 2026-12-06) and validates against its published JSON Schema. Check: P1-PRV-01.

- **Lineage.** Every resource with `lusmid:role` `data`, `codelist` or `fileset-index` (split tables included) is generated by an activity. Cards, evidence files and views need no activity. The activities on the lineage of each such resource (its generating activities and, recursively, the activities that generated their internal inputs) reach at least one `used` source entity with a `source_system_id`. A curation or derivation activity therefore needs no source entity of its own.
- **Activities.** Each activity has the fields of the table below. Activity `id`s are unique within the file. `started_at` and `ended_at` are RFC 3339 date-times with an offset and a real calendar date and time (2026-02-30 fails); `ended_at` is not before `started_at`. Activities are ordered by these times only.
- **One-time retrieval.** A retrieval that records a single time (for example a public download) sets `started_at` and `ended_at` both to that time, and says so in `parameters`.
- **Source entities.** A `used` item with a `source_system_id` is a source entity. It records the `extraction_method`, the `original_medium` and the `record_status` (6.5). For `gmp_record` it also records `validated_state_ref`: a pointer to the source system's validated state (a QMS pointer, never a claim). Outside `gmp_record` this pointer is optional. When present, it is a ref_id listed in `evidence/refs.json` (R5-13).

| Activity field | Required | Content |
|---|---|---|
| `id` | MUST | Unique within the file |
| `activity_type` | MAY | `extraction`, `transfer`, `derivation`, `pseudonymisation`, `redaction`, `retrieval`, `curation`, `transcription` or `other`. Pseudonymisation and redaction activities (R6-05a) SHOULD be typed so that they can be found for certain |
| `run_id` | MUST | Run identifier |
| `started_at`, `ended_at` | MUST | RFC 3339 date-time with offset |
| `code` | MUST | Code reference: `repo_commit` (7 to 64 lowercase hex characters), or `script_id` with `script_version`. Optional `change_control_ref` and `validation_report_ref` (P1-LIN-02) |
| `parameters` | MUST | An object; it may be empty |
| `agents` | MUST | At least one `{id, kind, role?}`; `kind` is `individual` or `system` |
| `used` | MUST | At least one input entity (below) |
| `generated` | MUST | At least one output entity (R9-03) |
| `sop_refs` | MAY | ref_ids of the SOPs the activity followed (P1-REF-03) |
| `synthetic` | MAY | Synthetic content the activity generated (R6-34) |

| `used` field | Required | Content |
|---|---|---|
| `entity` | MUST | Entity name |
| `source_system_id` | MUST for a source entity | `<class>:<id>`, lowercase class |
| `extraction_method` | MUST for a source entity | `validated_interface`, `validated_migration`, `manual_transcription`, `ocr_verified`, `scanned_true_copy` or `report_export`. A public download is `report_export` |
| `original_medium` | MUST for a source entity | `electronic`, `paper` or `hybrid` |
| `record_status` | MUST for a source entity | `original`, `true_copy` or `derived_extract` |
| `validated_state_ref` | MUST for a `gmp_record` source entity; MAY otherwise | ref_id listed in `evidence/refs.json` |
| `sha256` | MUST for an internal input | 64 lowercase hex (R9-03) |
| `capture_procedure_ref`, `verification_ref`, `true_copy_procedure_ref` | As R6-05b | ref_ids |
| `identity_map_ref` | As R6-05a | ref_id of the identity-map version |
| `row_count` | MAY | JSON integer |

**R9-01a** (MUST, `gmp_record`, from Level 2) Each activity's code reference carries a pointer for that code version: `change_control_ref` or `validation_report_ref`. Each names a listed pointer of kind `change_control` or `validation_report`; either key may name either kind. A bare commit hash (for example from an unreviewed branch) fails, and so does a `script_id` with `script_version` and no pointer. A pointer MAY name the code version it covers in `code_version` (5.7). When it does, `code_version` equals the activity's `script_version`, or names the same commit (either hash may be abbreviated to at least 7 characters). Extraction, derivation and pseudonymisation code is GMP data processing (draft Chapter 4 s.4.12; MHRA s.6.9). Check: P1-LIN-02.

**R9-01b** (MUST, module C) When a package is split into a development package and a sealed test package (R6-43), the seal updates each member's `provenance.json` and `quality.json`:

- it adds a seal activity whose `used` items are the full package's files and whose `generated` items are the member's files. Files of the full package are named `<full package name>:<path>` with their sha256. Earlier `generated` items that name a file the seal changed are renamed the same way, so the hash chain reaches the member's descriptor (R9-03);
- for `gmp_record`, the seal activity's code reference carries a listed `change_control` or `validation_report` pointer (R9-01a);
- it recomputes the transfer counts and control totals over the member: over `transfer.resources`, else over every data table of the member (R9-04). The full package's transfer object is kept in the seal activity's `parameters`;
- it recomputes the recomputable quality claims (10.3) on the member's rows, and drops the coverage entries of the other member's splits.

Checks: P1-LIN-01, P1-LIN-02, P1-XFR-01, P1-QUA-02 on each member.

**Derivation from another LUSMID package (informative in 0.1).** A package whose rows come from another LUSMID package has no transfer from a source system of its own. The convention used by the seal and the worked examples: `used` items name the used package's files as `<package name>:<path>` with their sha256; the transfer object keeps the original method and audit-trail pointer and counts the derived tables; the source verification lists fields of the derived tables.

> Editor's note (open): 0.2 is to define a derivation from another package in full: where the used package's name and package hash are recorded, and which items of R9-04 and R9-04a then apply (Annex E).

> Editor's note (open): provenance says which sources an activity used, not which output each source fed. One manual source in a multi-source extraction therefore flags every table that activity wrote. Options for 0.2: an optional `derived_from` list per generated entity, or one extraction activity per source system. In 0.1, P2-HYB-01 narrows by the table's own `source_system_id` values (Annex E).

**PROV-O mapping (informative).** `lusmid:` terms use the proposed vocabulary of 5.6. The base IRI of the entities and activities is the package IRI followed by `#`.

| `provenance.json` | PROV-O |
|---|---|
| activity | `prov:Activity` |
| `started_at`, `ended_at` | `prov:startedAtTime`, `prov:endedAtTime` |
| `agents[]` | `prov:qualifiedAssociation` with `prov:hadRole`; `kind` `system` to `prov:SoftwareAgent`, `individual` to `prov:Person` |
| `code` | a `prov:Plan` via `prov:hadPlan` |
| `used[]` | `prov:used`; `prov:qualifiedUsage` for the per-use fields |
| `generated[]` | `prov:wasGeneratedBy` on the entity; `prov:qualifiedGeneration` for `sha256` and `row_count` |
| `source_verification` | a `prov:Activity` |
| `run_id`, `activity_type`, `repo_commit`, `script_id`, `script_version`, `change_control_ref`, `validation_report_ref`, `parameters`, `sop_refs`, `source_system_id`, `validated_state_ref`, `extraction_method`, `original_medium`, `record_status`, `row_count`, `sha256`, `identity_map_ref` and the other `*_ref` keys, `transfer` | one `lusmid:` term each, same name |

> Editor's note (open): no JSON-LD `@context` for `provenance.json` is published yet, so PROV tools cannot read the file directly. It is still to be written (Annex E).

```json
{
  "$schema": "https://w3id.org/lusmid/schemas/0.1/provenance.schema.json",
  "activities": [{
    "id": "act-extract-2027-03-01", "activity_type": "extraction", "run_id": "run-2027-03-01-01",
    "started_at": "2027-03-01T02:00:00+00:00", "ended_at": "2027-03-01T02:14:09+00:00",
    "code": {"repo_commit": "<git sha>", "script_id": null, "change_control_ref": "ref-cc-etl-12"},
    "parameters": {"window_start": "2026-01-01", "window_end": "2026-12-31"},
    "agents": [{"id": "svc-etl-01", "kind": "system"}],
    "used": [{"entity": "src-lims-01", "source_system_id": "lims:LIMS-01",
              "validated_state_ref": "ref-val-lims-01", "extraction_method": "validated_interface",
              "original_medium": "electronic", "record_status": "derived_extract"}],
    "generated": [{"entity": "data/qc_results.parquet", "sha256": "<sha256 of the file>", "row_count": 120398}]
  }],
  "transfer": {"method": "validated_interface", "source_count": 120431, "package_count": 120398,
               "excluded_count": 33,
               "control_totals": {"kind": "sha256", "before": "<sha256>", "after": "<sha256>"},
               "audit_trail_ref": "ref-xfer-at-01"},
  "source_verification": {"sample_size": 400, "selection": "stratified random by product and month; size justified by data criticality (ref-sop-sdv-01)",
                          "fields": ["result", "unit", "result_entered_at", "analyst", "batch_id"],
                          "differences": 0, "verifier": "U-5KD20M", "verified_at": "2027-03-01T10:40:00+00:00",
                          "record_ref": "ref-sdv-2027-03-01"}
}
```

### 9.3 Field origin and derivation

**R9-02** (MUST, from Level 2) Every field of a table with `lusmid:role` `data`, `codelist` or `fileset-index` carries `lusmid:origin` (`raw` or `derived`). A derived field carries `lusmid:derivedBy`, the `id` of an activity in `provenance.json`. That activity:

- has a code reference (`repo_commit`, or `script_id` with `script_version`), `parameters` (an object, which may be empty) and a run time (`run_id` with `started_at` and `ended_at` with offset);
- lies on the lineage of the resource that holds the field (R9-01). It need not be the activity that wrote the file.

Reprocessing with changed parameters is recorded as a separate activity, so that it stays visible (MHRA s.6.9, Annex A). Check: P1-LIN-01.

P1-LIN-01 sees only declared origins and traced derived fields. Whether a field declared `raw` was in fact left unchanged (R6-04, R7-14) is verified through the manual QA checklist.

**R9-03** (MUST) Input and output hashes of each activity chain back to the canonical descriptor:

- `generated` items are objects `{entity, sha256, row_count?}`. A bare string is accepted only when it names a package path; it then takes the descriptor `hash`. A bare string naming an intermediate entity fails.
- The `sha256` of a generated package path equals the descriptor `hash` of that resource. Whether the file matches the descriptor stays with P1-HASH-01.
- An internal input (`used` item with `sha256`) equals an output of another activity that ended no later than this one started.
- A `used` item with neither `sha256` nor `source_system_id` is a pointer input: it names a listed pointer under a `*_ref` key (for example `identity_map_ref`). Any other `used` item fails.

Check: P1-LIN-01.

### 9.4 Transfer verification

**R9-04** (MUST, from Level 2) `provenance.json` holds one `transfer` object. Basis: 2011 Annex 11 s.4.8 and s.5, PIC/S PI 041-1 s.9.4, WHO TRS 1033 Annex 4 s.9.6 (Annex A). Check: P1-XFR-01.

| Field | Required | Content |
|---|---|---|
| `method` | MUST | Transfer method |
| `resources` | MAY | Package paths covered. Default: every `data` resource. When given, it lists every `data` resource exactly once; other tables may be added |
| `source_count` | MUST | Records taken from the source, JSON integer |
| `package_count` | MUST | Rows over the covered resources, JSON integer |
| `excluded_count` | MUST | Rows of `exclusions.csv` with `exclusion_scope` = `package`, JSON integer |
| `control_totals` | MUST | `{kind?, before, after, field?}` (below) |
| `audit_trail_ref` | MUST | Transfer audit-trail pointer (below) |

- Counts are JSON integers. `999.0`, a fraction, a string or a negative number fails.
- `source_count` = `package_count` + the number of `exclusions.csv` rows with `exclusion_scope` = `package` (R9-05).
- `audit_trail_ref` is a ref_id listed in `evidence/refs.json` (resolved by P1-REF-01) of kind `audit_trail_export`. A `public_reference` package whose transfer is a collector run MAY instead point to a pointer of kind `run_record`: the collector's hash-bound run log (5.7).

| `control_totals.kind` | `before` | `after` |
|---|---|---|
| `sha256` (default) | sha256 on the source side; its form is checked, its value only reported | sha256 of the UTF-8 text of the sorted lines `"<sha256>  <path>\n"` over the covered resources |
| `row_count` | equals `source_count` | equals the rows in the package. Use this kind when the raw source response is not kept |
| `sum` | source-side total; not checkable offline | equals the sum of `field` (`<table>.<field>`) in the package, compared with a relative tolerance of 1e-9 |

**R9-04a** (MUST for `gmp_record` at Level 2) Counts, control totals and hashes miss value-level errors such as a unit conversion, rounding, a time-zone shift, a wrong user mapping or truncation. `provenance.json` therefore contains `source_verification`: a risk-based sample of package records, with its size and selection method justified by data criticality, compared field by field (value, unit, timestamp with offset, actor, batch) against the system of record by a person independent of the extraction, with the result and a pointer to the record. Check: P2-SDV-01.

| Field | Rule |
|---|---|
| `sample_size` | Positive integer, not above the number of records in the package's GMP tables |
| `selection` | Method and its justification by data criticality |
| `fields` | Fields compared; each is a field of a GMP table of the package (`field` or `table.field`) |
| `differences` | Integer, 0 or more. Differences are recorded, not failed |
| `verifier` | An individual ID (5.5) that is not an agent of the extraction |
| `verified_at` | RFC 3339 date-time with offset |
| `record_ref` | ref_id of a listed pointer of kind `verification_record` |

The agents of the extraction are the agents of every activity that used a source entity or has `activity_type` `extraction`, `transfer`, `retrieval` or `transcription`. P2-SDV-01 does not check that value, unit, timestamp, actor and batch are all among the compared fields; that is verified through the manual QA checklist.

### 9.5 Exclusions

**R9-05** (MUST when the transfer record shows excluded records: `excluded_count` > 0 or `source_count` > `package_count`) `exclusions.csv` lists every excluded record. When the file is present it is checked whatever the transfer record shows. Basis: Annex 22 draft s.5.5; MHRA s.6.10 (Annex A). Check: P1-EXC-01.

| Column | Content |
|---|---|
| `record_id` | ID of the excluded record |
| `table` | Name of the `data` or `fileset-index` resource the record belongs to |
| `exclusion_scope` | `package` (removed from the package), `split` (kept in the package but not used in a split) or `analysis` (kept but left out of a stated analysis) |
| `reason_code` | Reason code |
| `justification` | Text |
| `decided_by` | An individual ID (5.5) |
| `decided_at` | RFC 3339 date-time with offset |
| `retained_in` | Where the excluded record is kept: a ref_id listed in `evidence/refs.json`, or `sha256:<hex>` of the retained raw set |

`exclusions.csv` and `evidence/retained_records.csv` stay CSV whatever the format of the data tables. Every cell is filled. A record is **present** in a table when its ID is a value of the table's single-field primary key, of its `lusmid_record_id` column or of its `lusmid:alcoaMap` `record_id` column.

- A `package` row whose record is present in the named table fails. A record excluded from the package twice in the same table fails.
- A `split` or `analysis` row whose record is not present in the named table fails.
- Only scope `package` counts in the transfer reconciliation (R9-04).
- Every `package` row resolves in the retained raw set:
  - `retained_in` = `sha256:<hex>` names an entity generated in `provenance.json`. A retained raw set kept in the package folder is a listed resource (R5-05) with `lusmid:role` `evidence`; any other package resource (data, code list, view) is not a retained raw set. The row resolves by ID when that entity's file is in the package folder with that hash and holds the `record_id`; otherwise it resolves by the hash list.
  - `retained_in` = a ref_id resolves only by the hash list.
  - Anything else fails.

The **hash list** is `evidence/retained_records.csv`, a listed evidence resource with the columns `retained_in`, `record_id` and `record_sha256` (the sha256 of the record as retained, 64 hex). A row resolves by the hash list when the list holds its `retained_in` and `record_id`. A record listed twice for the same `retained_in` fails. When the retained raw set is generated in `provenance.json` with a `row_count`, the hash list lists exactly that many records for it.

**R9-05a** (MUST) Exclusions produced by pre-approved, rule-based reason codes, executed by change-controlled code, need only the rule set approved in the QMS (bound under R6-13). Ad-hoc or judgement exclusions are approved through a master that binds the file. This keeps weekly or monthly refreshes workable. Check: P3-DEC-01 (Level 3).

- The exclusions resource in the descriptor carries `lusmid:master`: a pointer reference `{ref_id}`, or a published record `{uri, document_id, version, sha256}` where R4-16 allows one, with `rule_based` (boolean).
- `rule_based` = `true`: the master is the approved rule set. It is listed and resolves; the file's own sha256 need not appear in the master's `bound_sha256`.
- Otherwise the master binds the file: its `bound_sha256` contains the sha256 of `exclusions.csv` (R6-13). A file that mixes rule-based and ad-hoc rows is bound this way.
- Whether each `reason_code` belongs to the rule set is not checked in 0.1: the rule set's content is not in the package.

> Editor's note (open): nothing ties `rule_based` = `true` to rule-like content. Proposal for 0.2: a `rule_id` column in `exclusions.csv` naming a rule of the approved rule set, checked on every row (Annex E).

### 9.6 Optional OpenLineage serialisation

**R9-06** (MAY) The same provenance MAY also be emitted as OpenLineage RunEvents. Custom facets are named `lusmid_dataset`, `lusmid_split`, `lusmid_test_usage` and `lusmid_evidence`; each sets `_producer` and a `_schemaURL` pinned to an immutable (git-SHA) URL, as the OpenLineage facet rules require ([OpenLineage facets](https://openlineage.io/docs/spec/facets/), chk 2026-12-06). Dataset namespaces and names follow the OpenLineage naming specification (for example `postgres://{host}:{port}` with `{database}.{schema}.{table}`) ([OpenLineage naming](https://openlineage.io/docs/spec/naming/), chk 2026-12-07), so that LUSMID lineage joins lineage from other integrations for the same table. The LUSMID system ID and the package hash go in a `lusmid_dataset` facet. OpenLineage is never required for a level.

> Editor's note (open): the four facet JSON Schemas and an example RunEvent are not yet published. Until they are published at the pinned `_schemaURL`, this serialisation is not offered as usable (Annex E).

### 9.7 Mirrors in other views

**R9-07** (MUST) `croissant.json` mirrors the dataset-level provenance with `prov:wasDerivedFrom` and `prov:wasGeneratedBy`, which Croissant 1.1 supports ([Croissant 1.1](https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html), chk 2026-12-06).

**R9-08** (SHOULD) A field-name mapping to the OASIS Data Provenance Metadata v1.0 draft (CSD01, 7 May 2026; a draft, not an OASIS Standard) is published as an informative table after a licence check ([OASIS DPS CSD01](https://docs.oasis-open.org/dps/prov-meta/v1.0/csd01/prov-meta-v1.0-csd01.md), chk 2026-12-06).

---

## 10 Quality report

### 10.1 Principle

Quality is evidenced, not scored. `quality.json` is a list of claims, each with a method, target, result, evidence, date and checker. The standard defines no single overall score, and targets are recorded, not judged.

### 10.2 Claims

**R10-01** (MUST, from Level 2) `quality.json` holds at least one claim. A missing file, or a file with no claims, fails. Each claim has:

| Field | Required | Content |
|---|---|---|
| `id` | MUST | Unique within the file |
| `dimension` | MUST | One of the five EMA DQF dimensions: `reliability`, `extensiveness`, `coherence`, `timeliness`, `relevance` |
| `sub_dimension` | MAY | `accuracy`, `precision`, `plausibility`, `traceability`, `completeness`, `coverage`, `conformance`, `uniqueness` or `currency`, under its dimension (table below) |
| `iso_iec_5259_2_ref` | MAY | A clause number of ISO/IEC 5259-2:2024, number only, set by a person from a licensed copy (FW.5) |
| `scope` | MUST | An object with at least one of `table`, `field`, `subgroup`, `split`. `table` is a resource name (a resource path is also accepted); `field` is a field of that table, or, without `table`, of some table |
| `measure`, `method_ref` | MUST | What was measured and by which method or tool rule |
| `result`, `target` | MUST | Not null or empty |
| `tolerance` | MUST where recomputed (10.3) | A number, 0 or more |
| `evidence` | MUST | One of the forms below |
| `checked_at` | MUST | RFC 3339 date-time with offset |
| `checked_by_role` | MUST | Role of the checker. No value list in 0.1 |
| `tool`, `tool_version` | MUST when a tool computed the result; `tool_version` MUST with `tool` | |

`evidence` takes one of these forms, with no spaces; free text fails:

- a package file, optionally followed by `#<fragment>`;
- a validator output, for example `conformance_report.json#<check>`;
- a ref_id listed in `evidence/refs.json`;
- a URI with `://` (for example `https://...`), or a `doi:` or `urn:` URI.

| Sub-dimension | EMA DQF dimension |
|---|---|
| `accuracy`, `precision`, `plausibility`, `traceability` | reliability |
| `completeness`, `coverage` | extensiveness |
| `conformance`, `uniqueness` | coherence |
| `currency` | timeliness |
| none | relevance |

A sub-dimension under another dimension fails. The dimension names, and the placement of uniqueness and conformance under coherence and of traceability under reliability, follow the EMA DQF ([EMA DQF s.6.1-6.5](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/data-quality-framework-eu-medicines-regulation_en.pdf), chk 2026-12-06). The placement of the other sub-dimensions is LUSMID's reading of the same source. The DQF defines relevance narrowly, as the data needed for a given question; in LUSMID, relevance claims refer to the intended use (6.13.1). The DQF's scope covers chemistry and manufacturing control data, and its s.8.5 aligns ALCOA+ mainly with reliability (same source). The claim structure is modelled on the "data quality claim" concept of ISO/IEC 5259-3:2024, cited by number only (clause number unconfirmed, to be set by a person from a licensed copy, FW.5). Check: P1-QUA-01.

`quality.json` carries no package hash: the file is itself hashed into the package, so it cannot hold the final hash. The JSON Schema still accepts an optional `package_hash` (64 lowercase hex) from earlier drafts; it is not compared with the package.

### 10.3 Recomputation

**R10-02** (MUST) The validator recomputes every claim of the four measures below, whatever its `method_ref`. Such a claim needs a numeric `result` from 0 to 1 and a `tolerance`. It passes when abs(`result` - recomputed value) <= `tolerance`; the validator adds 1e-9 for rounding. A missing or negative tolerance fails. Check: P1-QUA-02.

A claim states one of these measures when its `method_ref` is `lusmid-validate:<measure>`, else when its `measure` text names it (spaces and hyphens read as `_`), else when its `sub_dimension` is `completeness` or `uniqueness`. A `lusmid-validate:` method_ref naming another measure fails. With a `lusmid-validate:` method_ref, `tool` and `tool_version` are required.

| Measure | Definition over one field |
|---|---|
| `completeness` | non-missing values / rows |
| `uniqueness` | distinct non-missing values / non-missing values |
| `type_conformance` | non-missing values that parse as the field type / non-missing values |
| `code_validity` | non-missing values in the field's code list / non-missing values |

Missing means a value in the field's (or else the table's) `missingValues`. A measure whose denominator is 0 is 1.0.

| Scope | Recomputed over |
|---|---|
| `table` and `field` | that field |
| `table` only | the whole table: all cells for completeness and type conformance; the cells of fields with a code list for code validity; the `primaryKey` for uniqueness (distinct complete key tuples / rows whose key fields are all present) |
| `field` only | the one table that holds the field; a field in several tables fails |
| with `subgroup` or `split` | cannot be recomputed at Level 2, and fails |

Uniqueness may be claimed on any field, not only on keys.

A field's code list is, in this order: its `categories`; its `constraints.enum`; the `code` column of the table named by `lusmid:vocabulary`; the field that a single-field foreign key points to. A vocabulary named only by a register ID cannot be recomputed offline, so a `code_validity` claim on it fails.

No claim is required for each code column. A bad code fails only through a declared claim that misstates it (R8-02).

**Redaction quality.** A `gmp_record` package with free text holds a redaction-quality claim with the measure `false_redaction_rate`, measured on a verified sample, so that equipment or material names are not lost (R13-06). It is not one of the four recomputed measures: P2-TXT-01 checks that the claim exists, and P1-QUA-01 checks its form.

### 10.4 Coverage (Level 3)

**R10-03** (MUST at Level 3) The `coverage` section holds counts per subgroup and per split, rare-variation coverage, class balance and the sample-size rationale (6.13.4). Check: P3-COV-01.

| Key | Required | Shape |
|---|---|---|
| `by_split` | MUST | `{<split>: n}` |
| `by_subgroup` | MUST | `[{subgroup, value, split, n}]`, one row per subgroup value and split; `split` is `train`, `tune` or `test` |
| `rare_variations` | MUST | `[{variation, n_by_split, note?}]`, one row per rare variation of `intended_use.json`; `n_by_split` is `{<split>: n}` |
| `class_balance` | MUST | `[{field, split, counts}]`, per label field and split; `counts` is `{<class>: n}` |
| `sample_size_rationale` | MUST | Text |
| `rationale_ref` | MAY | ref_id of the rationale |

Every `n` is a JSON integer, 0 or more.

### 10.5 Exports and mappings

**R10-04** (SHOULD) Claims export as `dqv:QualityMeasurement` nodes ([DQV](https://www.w3.org/TR/vocab-dqv/), chk 2026-12-06) in DCAT views and as ODCS quality rules in `odcs.yaml`.

**R10-05** (MAY) An optional maturity self-assessment MAY use the EMA DQF maturity levels.

**DQV export.** DQV has no terms for target, tolerance, evidence or a checker given only as a role, so `lusmid:` terms carry them. An exported claim carries at least `dqv:value`, `lusmid:target` and, when the claim has one, `lusmid:tolerance`, so that the export can be rechecked. Claims without an `id` or a `result` are not exported.

| Claim | DQV |
|---|---|
| claim | `dqv:QualityMeasurement`; `lusmid:claimId` |
| `measure` | `dqv:Metric` (`dqv:isMeasurementOf`) |
| `sub_dimension` | `dqv:Dimension` (Metric `dqv:inDimension`), with `dqv:inCategory` its dimension |
| `dimension` | `dqv:Category`; without a sub-dimension, the dimension is the `dqv:Dimension` |
| `result` | `dqv:value` |
| `scope.table` | `dqv:computedOn` the table's Distribution |
| `scope.field` | `lusmid:field` |
| `checked_at` | `prov:generatedAtTime` |
| `target`, `tolerance`, `evidence`, `checked_by_role`, `method_ref` | `lusmid:target`, `lusmid:tolerance`, `lusmid:evidence`, `lusmid:checkedByRole`, `lusmid:methodRef` |

EMA publishes no IRIs for the DQF dimensions. LUSMID proposes `https://w3id.org/lusmid/terms/0.1/ema-dqf/<dimension>` and `.../ema-dqf/<dimension>/<sub_dimension>` (not registered).

**ODCS export.** Proposed mapping between EMA DQF labels and the seven ODCS quality dimensions (accuracy, completeness, conformity, consistency, coverage, timeliness, uniqueness) ([ODCS repository](https://github.com/bitol-io/open-data-contract-standard), chk 2026-12-06). The mapping is LUSMID's proposal for consultation. The sub-dimension is mapped first; without one, or for `traceability`, the dimension is mapped.

| EMA DQF sub-dimension | ODCS dimension |
|---|---|
| accuracy, precision | accuracy |
| plausibility | consistency |
| completeness | completeness |
| coverage | coverage |
| conformance | conformity |
| uniqueness | uniqueness |
| currency | timeliness |

| EMA DQF dimension (no sub-dimension, or traceability) | ODCS dimension |
|---|---|
| Reliability | accuracy |
| Extensiveness | completeness |
| Coherence | consistency |
| Timeliness | timeliness |
| Relevance | none; recorded through the intended use |

Claims export as `type: text` rules. A `completeness`, `uniqueness` or `code_validity` claim scoped to a field, with a numeric `target` from 0 to 1, SHOULD also export as a `type: library` rule on that field: `missingValues`, `duplicateValues` or `invalidValues` respectively, with `unit: percent` and `mustBeLessOrEqualTo` = (1 - `target`) x 100. ODCS `duplicateValues` counts rows, while LUSMID uniqueness counts distinct values, so the two figures can differ.

A column for ISO/IEC 25012 and 5259-2 identifiers is to be added by a person holding licensed copies (FW.5).

### 10.6 Example

```json
{
  "$schema": "https://w3id.org/lusmid/schemas/0.1/quality.schema.json",
  "claims": [{
    "id": "q-007", "dimension": "extensiveness", "sub_dimension": "completeness",
    "scope": {"table": "qc_results", "field": "result"},
    "measure": "share of non-missing values", "method_ref": "lusmid-validate:completeness",
    "result": 0.998, "target": ">= 0.995", "tolerance": 0.0005,
    "evidence": "conformance_report.json#P1-QUA-02",
    "checked_at": "2027-03-01T03:00:00+00:00", "checked_by_role": "data_owner",
    "tool": "lusmid-validate", "tool_version": "0.1.0"
  }],
  "coverage": {
    "by_split": {"train": 4100, "tune": 900, "test": 640},
    "by_subgroup": [{"subgroup": "site", "value": "siteA", "split": "test", "n": 64}],
    "rare_variations": [{"variation": "out_of_specification", "n_by_split": {"train": 21, "tune": 5, "test": 4}}],
    "class_balance": [{"field": "qc_results.disposition", "split": "test", "counts": {"pass": 612, "fail": 28}}],
    "sample_size_rationale": "Test set meets the SME target of 600 records (min_test_n).",
    "rationale_ref": "ref-ss-rationale-01"
  }
}
```

---

## 11 Dataset card

### 11.1 Form

**R11-01** (MUST) `README.md` begins with YAML front matter between `---` lines, compatible with the Hugging Face dataset card fields ([HF dataset card](https://raw.githubusercontent.com/huggingface/hub-docs/main/datasetcard.md), chk 2026-12-06). It then has the seven sections below, using the headings of Datasheets for Datasets: Motivation, Composition, Collection, Preprocessing/cleaning/labelling, Uses, Distribution, Maintenance ([Gebru et al., CACM 64(12), 2021](https://cacm.acm.org/research/datasheets-for-datasets/), chk 2026-12-06). Each is a level-2 Markdown heading with exactly these words, matched case-insensitively and ignoring spaces around the slashes. Extra sections are allowed in any order. Each of the seven sections has content. Check: P1-CARD-01.

Card format:

- A level-2 heading is ATX (`## Heading`) or setext (the heading text over a line of `-`).
- Headings inside code fences or HTML comments do not count. Text inside HTML comments is not content; template questions go there. A section that holds only sub-headings and comments is empty.
- Front-matter dates are read as ISO text (`YYYY-MM-DD`). An impossible date fails.

**R11-02** (MUST) The card is written by a person. Tools generate only the skeleton, or assemble text that a person wrote (for example registry text, or a sourced template sentence written by a person for a group of datasets). A card whose sections hold only generic template sentences, with no dataset-specific text written by a person, does not meet this rule, and neither does text produced by a generative model unless a named author role has reviewed and edited it. The Datasheets authors say datasheets are not meant to be produced automatically (same source). Verified by: manual QA checklist (LUSMID adoption kit, a companion document, not yet published).

**R11-03** (MUST) The front matter names `lusmid_author_role`, `lusmid_reviewer_role` and `lusmid_review_date`. Check: P1-CARD-01.

**R11-03a** (MAY) A card drafted by a tool or with generative-AI help that still awaits review MAY carry `lusmid_review_status: pending`, with the three review fields of R11-03 left empty. P1-CARD-01 then reports one error, "card review pending", in place of the missing-field errors. The card meets R11-02 and R11-03 only once the review is done, the review fields are filled and the key is removed.

**R11-04** (MUST) The Uses section contains a non-empty **"Not for"** list: a line `Not for` (optionally bold, with a colon, or as a `### Not for` sub-heading) followed by at least one Markdown list item. Check: P1-CARD-01.

### 11.2 Questions under each heading

The questions below are LUSMID's own. The section headings are reused with citation; no question text is taken from the Datasheets paper.

| Section | LUSMID questions |
|---|---|
| Motivation | What decision or analysis is this dataset for? Who asked for it? Is it a GMP record (scope decision reference)? |
| Composition | What is one row? Which tables, keys and units? Which subgroups exist and how many records each? What is missing, and why? Is any content synthetic? Does it contain personal data, and in what form? Which fields hold a shared or generic account (5.5)? |
| Collection | Which systems of record, over what time window? By which extraction method? Which records were excluded, and where are they kept? |
| Preprocessing/cleaning/labelling | Which steps were pre-specified, with which code version? Who labelled, how was it verified, and with what agreement? |
| Uses | What uses are intended? **Not for:** which uses must be avoided (for example "not for batch release decisions")? Under a `### Known biases` sub-heading: which known biases and data gaps should users know about? |
| Distribution | Who may access it (access class, residency, external AI services allowed or not)? Under which licence? What leaves the site, if anything? How is each table loaded with the descriptor's types ("How to load" snippet, R5-09a)? |
| Maintenance | Who maintains it? How are changes versioned and controlled? How long is it kept? How are errors reported? |

### 11.3 Example front matter

```yaml
---
pretty_name: "Fictional fill-finish site: QC results 2026 (synthetic)"
license: cc0-1.0
tags: [tabular, gmp, synthetic, mlcroissant]
configs:
  - {config_name: qc_results, data_files: data/qc_results.parquet}
lusmid_spec: https://w3id.org/lusmid/spec/0.1
lusmid_level_claimed: "2"
lusmid_author_role: data_owner
lusmid_reviewer_role: qa_reviewer
lusmid_review_date: 2027-03-01
---
```

Hugging Face's handling of unknown YAML keys was not documented in the sources read (E.2).

---
## 12 AI-readiness criteria

### 12.1 Criteria

A package is AI-ready in the LUSMID sense when it meets the criteria that apply to its level. Each criterion maps to checks. While R4-17 applies, the Level 3 and 3+C criteria are reported as advice in the report's `level3` block (15.5), not as a confirmed level.

| # | Criterion | Checks | Level |
|---|---|---|---|
| 1 | Loadable in one line: every table loads with its declared types in common tools with no custom parsing | P1-DP-02, P1-CRS-01 | 1 |
| 2 | Typed and unit-explicit: every column typed and described; every quantity with a UCUM unit; every timestamp with an offset; codes as strings with declared patterns | P1-DP-03, P1-UNIT-01, P1-TIME-01 | 1 |
| 3 | Open, sortable formats with no lossy conversion | P1-FMT-01 | 1 |
| 4 | One source of truth, with drift between views detected | P1-VIEW-01 | 1 |
| 5 | Versioned and integrity-checked: immutable version, sha256 per file or snapshot anchor, reproducible package hash; model versions bound to data. Tamper-evident only when the package hash is anchored outside the package (P2-ANC-01) | P1-HASH-01, P2-ANC-01, P3-BND-01 | 1 / 2 / 3 |
| 6 | Rights and residency machine-readable: licence per distribution, access class, personal-data status, residency, external-AI permission, agent constraints; row-level source, licence and retrieval columns for public data | P1-LIC-01 | 1 |
| 7 | Provenance to the system of record: source system, validation pointer, extraction method, record status | P1-PRV-01, P2-REC-01 | 1 / 2 |
| 8 | Processing reconstructable: raw and derived flagged; derived fields traced to code, parameters and run; transfers reconciled | P1-LIN-01, P1-XFR-01 | 2 |
| 9 | Quality evidenced, not just scored: DQF-labelled claims with method, target, result, evidence and checker; basic measures recomputed | P1-QUA-01/02 | 2 |
| 10 | GMP records attributable: individual pseudonymous IDs, timestamps with offset, source instrument or system, batch or material ID, audit-trail pointers | P2-ALC-01/02/03, P2-AUD-01 | 2 |
| 11 | Fit for use stated: context of use, question of interest, sample space with rare variations, subgroups, criticality, model components, SME approval in the QMS (or, outside `gmp_record` `in_gmp`, a published hash-bound decision record, R4-16) | P3-INT-01/02 | 3 (provisional in 0.1) |
| 12 | Leakage-safe splits: declared unit and method; no overlap of records, batches, lots, sites or physical objects; near-duplicate and perceptual-hash checks | P3-SPL-01/02/03, P3-LEAK-01 | 3 |
| 13 | Representative by evidence: coverage per subgroup and split; SME minimum test size enforced | P3-COV-01, P3-SPL-04 | 3 |
| 14 | Trustworthy labels: procedure, verification method, independent verifiers, agreement | P3-LAB-01 | 3 |
| 15 | Synthetic content visible and kept out of test unless justified | P3-SYN-01 | 3 |
| 16 | Pre-processing pre-specified and hash-fixed before first test use | P3-PRE-01 | 3 |
| 17 | Drift-ready: baseline distributions and drift metrics | P3-MON-01 | 3 |
| 18 | Test set under control for critical uses: sealed package, custody, repository usage log, staff independence, hash-bound test plan | P3C-* | 3+C |
| 19 | Honest about limits: reports separate confirmed, format-only, mismatched and attested items and contain no compliance or certification language | P1-REF-01, P1-LNT-01, P1-RPT-01 | 1-2 |
| 20 | Documented for people: human-written, reviewed card with an explicit "Not for" list | P1-CARD-01 | 1 |

### 12.2 Entry points (informative)

These examples show why the format choices make data usable in one line. Tool behaviour is as documented by each project; LUSMID ships no integration claims. The `lusmid` commands named here other than those marked built in 15.2 are planned and are not in the 0.1 reference build.

- **Python (proposed LUSMID API).** `pkg = lusmid.open('<path or URL>/datapackage.json')` checks hashes and the claimed level; `pkg.table('qc_results', split='train').to_pandas()` (also Polars and Arrow). The test split is refused unless the call gives `purpose=` and `model_version=` and runs in custody mode; a permitted access emits a usage event for the site's controlled log. The loader is a convenience, not access control. No package name has been reserved.
- **pandas, Polars, DuckDB.** DuckDB reads remote Parquet with HTTP range requests, fetching only the columns it needs ([DuckDB 2.0 docs](https://duckdb.org/docs/2.0/core_extensions/httpfs/https.html), chk 2026-12-06; DuckDB 2.0.0 LTS released 21 October 2026, [announcement](https://duckdb.org/2026/10/21/announcing-duckdb-200), chk 2026-12-06). Polars has native `hf://` support from 1.2.0 ([HF libraries](https://huggingface.co/docs/hub/datasets-libraries), chk 2026-12-06). `lusmid duckdb` (planned) emits CREATE VIEW statements, including split-aware train and tune views.
- **Hugging Face datasets.** `load_dataset('parquet', data_files=url)` loads any stable HTTPS URL ([HF datasets loading](https://huggingface.co/docs/datasets/loading), chk 2026-12-06).
- **mlcroissant and TFDS.** `mlcroissant.Dataset(jsonld=url).records('qc_results')`; mlcroissant 1.1.1 was released 5 October 2026 ([PyPI](https://pypi.org/project/mlcroissant/), chk 2026-12-06).
- **R.** `frictionless::read_package(url)` then `read_resource(pkg, 'qc_results')` ([rOpenSci frictionless](https://docs.ropensci.org/frictionless/), chk 2026-12-06).
- **Enterprise catalogues (internal data).** Collibra renders ODCS 3.0.x-3.2.0 manifests natively ([Collibra docs](https://productresources.collibra.com/docs/collibra/latest/Content/DataProducts/co_data-contract.htm), chk 2026-12-06). DataHub has an ODCS source in Alpha ([DataHub ODCS source](https://docs.datahub.com/docs/generated/ingestion/sources/odcs), chk 2026-12-06). datacontract-cli 1.2.12 converts ODCS to and from many formats ([PyPI](https://pypi.org/project/datacontract-cli/), chk 2026-12-06).
- **In-house agents.** `lusmid describe --for-agent` (planned) generates tool descriptions and the ODCS `context` block from the "Not for" list, criticality, residency and `external_llm_allowed`. A published Microsoft Fabric data agent uses the agent description as its MCP tool description, and Microsoft warns that responses may leave Fabric's compliance boundary ([Microsoft Learn](https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server), chk 2026-12-06). Snowflake's managed MCP server supports tools only, up to 50 per server, with responses cut at 250 KB ([Snowflake docs](https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp), chk 2026-12-06). Databricks managed MCP endpoints are in Public Preview ([Databricks docs](https://docs.databricks.com/aws/en/agents/mcp-tools/built-in-mcp-services), chk 2026-12-06). The July 2025 Annex 22 draft says generative AI and LLMs "should not be used in critical GMP applications". LUSMID therefore fails a critical use in which an LLM or agent is a `decision` component, and requires human in the loop wherever one assists (R6-25a, R6-25c, P3-INT-03, P3-INT-04). All entry points are read-only.
- **Public agents (from 0.2).** A read-only reference MCP server over public data only, with tools that declare an `outputSchema` and return structured content plus links to the Parquet and Croissant files ([MCP tools, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/server/tools), chk 2026-12-06). Licence, DOI, version and retrieval time go in `_meta` under a reverse-DNS prefix, because MCP annotations carry no licence field ([MCP basic, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/index), chk 2026-12-06). The prefix is to be chosen; nothing is registered.
- **Licence-aware retrieval (public data).** Row-level `source_id`, `licence_id`, `dataset_version` and `retrieved_at` columns survive chunking. An audit by the Data Provenance Initiative found licences omitted for 70% or more of datasets on popular hosting sites ([arXiv 2310.16787](https://arxiv.org/abs/2310.16787), chk 2026-12-06).
- **llms.txt and Markdown cards (public only)** are cheap aids for coding agents, with no discovery expectation.

---

## 13 Privacy, confidentiality and access for internal data

### 13.1 Private conformance mode

**R13-01** (MUST) Internal packages (`access` = `internal`) use the same files and checks as public ones. Paths and `contentUrl` values MAY point to company storage. In DCAT views access rights are `NON_PUBLIC`.

**R13-02** (MUST) The validator runs fully offline in private mode: no network calls, no telemetry and no upload of any kind (15.3).

**R13-03** (MUST NOT) Internal packages are not indexed by public search engines or hosting platforms, and LUSMID provides no server over internal data.

### 13.2 Personal data

**R13-04** (MUST) `lusmid.personal_data` declares `none`, `pseudonymised` or `personal`. Fields holding personal data declare `lusmid:personal` with a W3C Data Privacy Vocabulary category.

**R13-05** (MUST) In private conformance mode (`access` = `internal`), actor fields MAY hold the system-of-record user ID unchanged; the package then declares `personal_data` = `personal` and marks the actor fields with `lusmid:personal`. Pseudonymisation is REQUIRED when a package leaves the regulated user's control (13.5, 13.6). The identity map stays in the QMS and is never packaged. A pseudonymised table is `derived_extract` (R6-05a). For a `gmp_record` package, P2-ALC-02 fails `personal_data` = `personal` with `access` other than `internal`, and fails each actor field mapped in `lusmid:alcoaMap` (`actor`, `reviewed_by`, `approved_by`) that lacks `lusmid:personal` while `personal_data` = `personal`. Check: P2-ALC-02.

**R13-05a** (MUST, site process) The identity map is a GMP record under the site QMS. It is kept at least until the latest `retain_until` of every package that uses it, it is versioned, and its version is recorded in `lusmid.identity_map_ref` (REQUIRED in the descriptor when `personal_data` = `pseudonymised`; P1-DP-01). A pseudonym is never reassigned to another person. Pseudonyms are assigned from an identity register (sequentially, or at random with a uniqueness check), never from a truncated hash; if a hash is used at all, it is a keyed HMAC with at least 16 hexadecimal characters and a key held by IT. Re-identification for an inspection is possible within one working day.

> Editor's note: the 0.1 pointer kind list (5.7) has no kind for an identity-map version, so `identity_map_ref` uses the nearest listed kind and its kind is not checked (Annex E).

**R13-06** (MUST, `gmp_record`) Free text (for example deviation descriptions) is pseudonymised before packaging. A free-text field is a field marked `lusmid:freeText` = true (5.5), or an unmarked `string` field whose values contain words separated by spaces and that is not an identifier, code, reference, version, actor, ALCOA-mapped, vocabulary, `categories` or `enum` field. A `constraints.pattern` exempts a field only when it bounds the value set (it rejects ordinary sentences); a pattern such as `.*` or `[\s\S]*` exempts nothing. `lusmid:freeText` = false is the explicit opt-out. For every free-text field:

| Item | Rule |
|---|---|
| `redaction_status` column | The field's table has a `redaction_status` column. Every non-empty free-text value has a status from this list: `pseudonymised`, `redacted`, `partially_redacted`, `anonymised`, `not_needed`, `no_personal_data` (the spellings `pseudonymized`, `anonymized` and the hyphenated forms are accepted). Any other value (for example `pending`, `not_redacted`, `original`) fails. |
| `evidence/preprocessing.json` | A Level 2 file whenever the package has free text (schema `preprocessing.schema.json`: `specified_at` and `steps[]`, each step with `id`, `kind`, `parameters` (object), `code_hash` (7-64 lower-case hex), and optional `activity` and `fields`). A redaction step has a `kind` containing "redact", non-empty `parameters`, an `activity` that `provenance.json` lists, and `fields` naming the field as `table.field` (a step without `fields` covers every field). |
| Redaction-quality claim | `quality.json` holds a redaction-quality claim, measure `false_redaction_rate` on a verified sample, so that equipment or material names are not lost (clause 10). The claim is scoped to the table or unscoped. The check accepts a claim whose `measure`, `method_ref`, `id` or `sub_dimension` contains "redact". |

At Level 3, either the same redaction is applied to model inputs in operation (its configuration hash is recorded in `change_triggers.json`), or the SME justification states why redacted test data represents the operational input, as the Annex 22 draft asks pre-processing to represent intended-use conditions (s.5.4) and test data to be representative (s.5.1) ([Annex 22 draft](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), chk 2026-12-07). Check: P2-TXT-01.

**R13-07** (SHOULD) The validator's heuristics for e-mail addresses and personal names in actor and free-text fields run on every gmp-record package (P2-PII-01).

This specification does not decide the lawful basis for any processing of personal data; the controller does. The privacy expectation of EMA-FDA principle 6 is noted in Annex A.

### 13.3 Confidentiality and residency

**R13-08** (MUST) Internal and restricted packages declare `residency` and `external_llm_allowed` (P1-LIC-01).

**R13-09** (MUST) Agent-facing descriptions generated by `lusmid describe --for-agent` carry these constraints, and the ODCS `context` block repeats them (5.8.2).

> Editor's note: `lusmid describe --for-agent` is planned and is not in the 0.1 reference build (15.2). The ODCS `context` part is checked by P1-ODCS-02.

### 13.4 QMS pointer resolution

**R13-10** (MUST) By default pointers resolve offline against a site export, `qms_index.csv`, given with `--qms-index`. The file is UTF-8 CSV (a byte-order mark is allowed) whose header has all 10 columns `ref_id`, `system`, `document_id`, `version`, `status`, `effective_from`, `effective_to`, `approved_at`, `sha256` and `bound_sha256` (the sha256 values of the package files or package that the approved record cites, joined by `;`), even when it has no rows. Further columns are allowed. Cell values are trimmed.

| Case | Result |
|---|---|
| `--qms-index` names a file that does not exist | usage error, exit code 3 (15.4). A path that does not exist is a usage error; a file that exists but cannot be opened is a missing input (next row) |
| No index given, or the file cannot be opened | each check that needs it is `not-run` with the reason (a missing input, R15-05), except P2-REC-01, which warns (4.4) |
| Not UTF-8, not valid CSV, a column missing, or a `ref_id` listed more than once | the index cannot be used, and each check that needs it fails |
| Comparison | `system`, `document_id` and `version` are compared exactly; sha256 and `bound_sha256` values compare case-insensitively |
| In-force status | `effective`, `approved`, `current` or `active`, in any case. A blank or other status is not in force. The status is not a condition of resolution (R15-10); it is asked for only by P2-REC-01 and by the checks named in R15-10. |

**R13-10a** (MUST for `gmp_record` at Level 2 and above) The index is an export from the site's eQMS, not a hand-written file. A companion file beside the index, `<index name without .csv>.meta.json` or else `qms_index.meta.json` (schema `qms_index_meta.schema.json`), gives `source_system` (`<scheme>:<id>`), `exported_at` (RFC 3339 with offset), `exported_by` (an individual ID, 5.5) and `export_interface_ref`. `export_interface_ref` is a full pointer object of kind `validation_report` (the file sits outside the package and its `refs.json`), resolved against the same index. An unresolved `export_interface_ref` caps the confirmed level at 1 (R15-10a) and does not by itself fail the check. The report records the index's own sha256 and these fields (15.5). Check: P1-REF-02 (`not-run` without an index).

**R13-11** (MAY) A site MAY supply a resolver plug-in (a Python entry point) that queries its eQMS or LIMS. The plug-in is site code, assessed by the site.

> Editor's note: the 0.1 reference build has no plug-in interface; only `qms_index.csv` is read.

### 13.5 What leaves the company

**R13-12** (MAY) A site MAY decide what leaves its control. Typically it is the descriptor without data, the card, `crosswalk.json` and the conformance report: for example from a contract manufacturer to a sponsor, to an inspector, or in a supplier questionnaire.

**R13-12a** (MUST, site process) The sending site keeps a distribution record (package hash, recipient, date, purpose) for every package or report that leaves its control. PIC/S PI 041-1 expects a distribution list of issued true copies ([PI 041-1 s.7.7](https://picscheme.org/docview/4234), chk 2026-12-07).

### 13.6 Exchange between companies

**R13-13** (MUST) The receiving site re-runs the LUSMID self-check on a restricted package received from another company, and stays responsible for its own use of it. The self-check report does not replace the receiving party's evaluation of the provider's data-integrity controls under its supplier-qualification and audit programme (EU GMP Chapter 7; PIC/S PI 041-1 s.7.8, which says a desk-top assessment is not normally enough; MHRA 2018 s.6.15) ([PI 041-1](https://picscheme.org/docview/4234); [MHRA](https://assets.publishing.service.gov.uk/media/5aa2b9ede5274a3e391e37f3/MHRA_GxP_data_integrity_guide_March_edited_Final.pdf); both chk 2026-12-07). The quality agreement names who reviews the source data and audit trails.

### 13.7 Packages as GMP records

**R13-14** (MUST, site process) A package or report used as GMP evidence is managed as a GMP record under document control, in a read-only archive, and is released before use (R6-14).

---

## 14 Versioning

### 14.1 Specification

**R14-01** (MUST) The specification uses SemVer with release dates. A feature is deprecated at least 12 months before it is removed (FW.6). Each major version has a long-support statement.

**R14-02** (MUST) Files published under a versioned namespace path are immutable (R5-11).

**R14-03** (MUST) During the 0.x series, the ADS-1 keys `x_unit`, `x_currency`, `x_vocabulary` and `x_entity` are accepted as aliases of the matching `lusmid:` keys with a warning (R5-10). `dictionary.csv` (R5-31) and the version comparison (R14-05) treat an alias as its `lusmid:` key.

### 14.2 Profiles

**R14-04** (MUST) Profile IDs carry their own version (`lusmid:gmp-record/0.1`). A profile changes version only through an RFC.

### 14.3 Data

**R14-05** (MUST) `dataset_version` uses SemVer with build metadata for data refreshes, for example `1.2.0+data.2027-03-01`, following ADS-1 s.4.5. The version step between the previous frozen version and this one is the first part that rises: MAJOR (the first number; 0.1.0 to 0.2.0 is a MINOR step), MINOR, PATCH, pre-release, or build metadata only. Changes are classified as follows.

| Class | Changes | Finding when the version step is too small |
|---|---|---|
| MAJOR | a table removed or renamed; a field removed or renamed; fields reordered, or a new field inserted before existing fields; a primary-key change; any type change other than a compatible tightening | E, unless the step is MAJOR |
| MINOR | a new table; new trailing fields; a new non-table file; a compatible type tightening (`string` to any type, or `number` to `integer`, where every non-missing value of the previous version parses under the new type) | W, when the step is only PATCH, pre-release or build metadata |
| PATCH | fixes with no schema change | none |
| build metadata | a data refresh with no schema change | none |
| not classified | a unit or currency change; a foreign-key change; a removed non-table file | W: a person decides whether the change is breaking |

Further findings: a `dataset_version` that is not SemVer, in either version, fails; a version lower than the previous one fails; a different package `name` warns. Changes of `format`, `constraints` or `categories` are listed by `lusmid diff` and not classified.

SemVer says build metadata "MUST be ignored when determining version precedence" ([SemVer item 10](https://semver.org/), chk 2026-12-07), so two refreshes that differ only in build metadata cannot be ordered by version string. Frozen versions are therefore ordered by `lusmid.created_at`. A site that wants version strings to order MAY instead bump PATCH for every frozen data refresh. The previous frozen version is found as follows:

| Case | Result |
|---|---|
| `--previous <folder>` given | that folder is used. If it is not a readable package, is not frozen, does not match its own hashes, or its `created_at` is not earlier than this package's, P1-VER-01 is `not-run` with the reason (a missing input). |
| No `--previous` | the validator searches the folder that holds the package folder for folders with a `datapackage.json` of the same `name`, `lusmid.frozen` true and an earlier `created_at` (both RFC 3339 with offset). A candidate that does not match its own hashes is skipped with a level note, because it is not a frozen version (R14-06). The latest remaining one is used. The report names the folder used and those skipped (`options.previous_found`, 15.5). |
| No previous version found | a first version: P1-VER-01 passes with nothing compared, and a level note says so. |

Check: P1-VER-01 (also behind `lusmid diff`).

**R14-06** (MUST) Frozen versions never change. A frozen copy carries every `bytes` and `hash` and `lusmid.package_hash` (P1-HASH-01). Live copies MAY change and MAY omit `bytes` and `hash` (R4-04); values that are present are checked. P1-HASH-01 runs on every package. A frozen version with the same `dataset_version` as the previous frozen version but different content fails P1-VER-01.

### 14.4 Crosswalk

**R14-07** (MUST) The crosswalk has its own pinned ID of the form `xw-<YYYY.MM>-<documents>`, for example `xw-2026.12-a22draft2025-07`. Every reference in it names document, edition and clause.

**R14-08** (MUST) A crosswalk-only release never changes package requirements unless an RFC does so.

**R14-09** (SHOULD) A re-mapping release follows each final text of Annex 22, Annex 11 or Chapter 4, each PIC/S adoption, a final FDA AI guidance and the EMA-FDA glossary, with a published crosswalk diff. The target is about 6 weeks after publication; it is not a promise.

---

## 15 Validator behaviour

### 15.1 Scope

`lusmid-validate` is the reference validator, part of the `lusmid` package (offline, no telemetry; proposed licence Apache-2.0, Steward decision pending). Other validators MAY exist; they behave as below to conform.

### 15.2 Commands and options (reference implementation)

The commands below are informative. The `validate` options, the usage errors and the output files are normative for the reference validator, because the exit codes (R15-06) and the report (R15-08) depend on them.

| Command | 0.1 build | What it does |
|---|---|---|
| `lusmid validate <PACKAGE_DIR> [options]`, also `lusmid-validate <PACKAGE_DIR> [options]` | built | Runs the checks and writes the report (15.5) |
| `lusmid init <SOURCE> [--out DIR] [--name NAME]` | built | Drafts a package from a CSV or Parquet file, or a folder of them, and prints notes from reading them: placeholders, columns without a name, a first line that looks like data, rows of uneven length, national date forms, values that start with 0 and e-mail addresses. Files with another separator than the comma are refused. Input from ODCS or SQL DDL is planned. |
| `lusmid build <PACKAGE_DIR>` | built | Generates the views, fills in `bytes` and `hash`, prints the canonical hash |
| `lusmid seal <PACKAGE_DIR> --dev-out DIR --test-out DIR [--code-ref REF_ID]` | built | Splits a full Level 3 package into a development package and a sealed test package bound to the same `split.json` hash (module C, R6-43, 6.14). `--code-ref` names a listed `change_control` or `validation_report` pointer for the `lusmid` version, written into the seal activity (R9-01). The output folders may not lie inside the package or inside each other. The same input gives byte-identical outputs. |
| `lusmid gate <PACKAGE_DIR> [--qms-index FILE] [--custody-env DIR] [--expect-hash SHA256] [--family F --hosting H] [--write-form]` | built | The fail-safe use gate (6.17): prints whether the declared AI may use the data, with every reason. Exits 0 only for `no_block_found`. `--write-form` writes a blank `evidence/use_gate.json`. |
| `lusmid diff <OLD_DIR> <NEW_DIR>` | built | Prints a JSON comparison for change control (R6-17) with the R14-05 classification |
| `lusmid version` | built | Prints the tool, specification and dependency versions |
| `index` (inspector evidence index, Annex D), `describe --for-agent`, `duckdb`, `import odcs`, `export` (DQV, OpenLineage), `badge` | planned | Not in the 0.1 reference build |

Options of `validate`:

| Option | Meaning |
|---|---|
| `--level {1,2,3,3+C}` | The claimed level. It overrides `lusmid.level_claimed`, and a level note names both when they differ (R4-01). Without it the package's `lusmid.level_claimed` is used; a value that is not `1`, `2`, `3` or `3+C`, or no value, gives Level 1 (a value outside the list adds a level note). The report records the level used and its source (`options.level_source`: `package`, `command line` or `default`). Level 3 and 3+C are provisional (R4-17). |
| `--strict` | A `warn` counts as a `fail` when the level is computed (R15-05). |
| `--out DIR` | Folder for the report files. Default: the package folder (5.2). |
| `--no-report` | Print only; write no report file. |
| `--qms-index FILE` | The site export `qms_index.csv` (R13-10); its companion metadata file is read from beside it (R13-10a). |
| `--verify-release` | Release-verification run (R6-14, P2-REL-01, P2-ANC-01). Its report is written outside the frozen package: `--out` must name a folder outside the package folder, or `--no-report` is given, so the pre-release report that `release_ref.json` cites is never replaced. |
| `--previous DIR` | The previous frozen version for P1-VER-01 (R14-05). |
| `--custody-env SEALED_DIR` | Custody run of a package set (R4-19): the sealed test package is checked first in the same run, with the same QMS index and `--strict`, at its own claim when that is `3` or `3+C`, else at Level 3. The development package is then checked, and its P3C checks reach the sealed member. The report's `set` block names both members (15.5). |
| `--quiet` | The console shows only the checks that did not pass, the level notes and the result lines. |

Usage errors end the run with exit code 3 before anything is checked or written: an unknown option or a missing package path; a `--level` value outside the list; a package path that is not a folder; a `--qms-index` file that does not exist; a `--previous` or `--custody-env` path that is not a folder; `--verify-release` with a report folder inside the package. `--allow-network` (R15-03) does not exist in the 0.1 reference build.

> Note (reference implementation, informative): the 0.1 reference build reads table values with its own CSV and Parquet readers (pandas, pyarrow), not frictionless, and uses mlcroissant 1.1.1 only as a test cross-check. P1-CAT-01 uses pySHACL 0.40.2. P1-ODCS-01 uses the ODCS v3.2.0 JSON Schema (datacontract-cli 1.2.12 `lint` as a cross-check in tests). The report's `validator.implementation_note` says so. Conformance is defined by the rules in Clause 4, not by these tools. When a reference tool and the conformance fixtures disagree, the fixtures decide and the disagreement is filed as a tool issue.

### 15.3 Determinism, pinning and network

**R15-01** (MUST) For the same package bytes, validator version, dependency lock and options, every check gives the same result. Between such runs only `run_at_utc` and `report_sha256` differ; `report_content_sha256` is the same (R15-08a).

**R15-02** (MUST) The reference validator pins and records its dependencies, installed from hash-locked requirement files per supported operating system and Python version (every package, including transitive ones, pinned with `==`). In 0.1 these are frictionless 5.21.0, `mlcroissant[parquet]` 1.1.1, pySHACL 0.40.2 (with the DCAT-AP 3.0.1 shapes stored with their hash), rdflib 7.6.0, openlineage-python 1.55.0 and an exact pyld version chosen at build time. datacontract-cli 1.2.12 runs in its own isolated tool environment and is called as a subprocess, with its version recorded in the report, because its `duckdb` extra (pulled in by its csv, xlsx, s3, azure, iceberg, kafka and mysql extras) pins DuckDB `>=1.5.0,<1.6.0` while LUSMID's examples use DuckDB 2.0.1; rdflib 7.6.0 is the version datacontract-cli's `rdf` extra pins and fits pySHACL 0.40.2's `rdflib >=7.3.0,<8.0` ([datacontract-cli 1.2.12](https://pypi.org/pypi/datacontract-cli/1.2.12/json) and [pySHACL 0.40.2](https://pypi.org/pypi/pyshacl/0.40.2/json) metadata, chk 2026-12-07). Heavy integrations are optional extras: `lusmid[odcs]`, `lusmid[croissant]`, `lusmid[shacl]`. These match the ADS-1 gate environment (Annex B). Release information: frictionless 5.21.0, released 2026-10-15 under MIT (reported with the [Data Package v2 research](https://datapackage.org/standard/extensions/), chk 2026-12-06); mlcroissant 1.1.1 ([PyPI](https://pypi.org/project/mlcroissant/), chk 2026-12-06); pySHACL 0.40.2, released 2026-10-28 under Apache-2.0, and datacontract-cli 1.2.12, released 2026-12-03 under MIT ([datacontract-cli on PyPI](https://pypi.org/project/datacontract-cli/), chk 2026-12-06); openlineage-python 1.55.0 ([OpenLineage](https://openlineage.io/docs/spec/facets/), chk 2026-12-06). The stored copies kept with their sha256 include the Data Package v2 profiles and their `list`-patched copies (R5-04a), the DCAT-AP 3.0.1 shapes and the patched `shapes.ttl` (R5-27a), and the ODCS v3.2.0 JSON Schema.

> Editor's note: the 0.1 reference build does not yet install from hash-locked requirement files. Only pySHACL is pinned with `==`; the report records the installed versions of jsonschema, pandas, pyarrow, PyYAML, pySHACL and rdflib. Exit code 4 (R15-06) is therefore not produced yet.

**R15-03** (MUST) The validator does not dereference network URIs in `$ref`, `@context`, `contentUrl` or anywhere else unless the user explicitly enables it for a public package with `--allow-network`, which is refused unless `access` = `public`. JSON-LD contexts and SHACL shapes are vendored with hashes. In private mode network access is never enabled. This matches the MCP rule that implementations must not automatically dereference network `$ref` values ([MCP basic, 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/index), chk 2026-12-06). The 0.1 reference build has no `--allow-network` option and its report always records `options.allow_network` = false. A record that only the network could confirm (for example a published master or a version DOI) is reported as checked for form only, as the check row says.

**R15-04** (MUST) The validator sends no telemetry and uploads nothing.

### 15.4 Results

**R15-05** (MUST) Each check returns one of six statuses:

| Status | When | Blocks the level |
|---|---|---|
| `pass` | No finding. Also when the check's subject is absent and nothing is recorded: the reason begins "nothing to check" (R4-09). | no |
| `warn` | At least one W finding and no E finding | only with `--strict` |
| `advisory` | Only A findings (for example P2-ANC-01 outside `gmp_record`) | never (R15-07) |
| `fail` | At least one E finding. A bad input file (unreadable, not valid against its schema) is a `fail`, not a `not-run`. A `lusmid.not_applicable` entry that R4-11 forbids, or whose subject exists, also fails. | yes |
| `n/a-justified` | A recorded `lusmid.not_applicable` entry accepted under R4-09, R4-10 and R4-16, or a case its own check row names; the reason quotes the entry | no |
| `not-run` | The check did not run; the reason says why (next table) | see below |

| `not-run` reason | Meaning | Blocks the level |
|---|---|---|
| begins "outside claimed level" | The check is above the claimed level, or is a module C check without a 3+C claim | no |
| begins "not in scope" | The check is outside the package's record class, access, profiles or dataset role (4.3, R4-05, R4-18) | never |
| begins "pre-release" | P2-REL-01 in a run without `--verify-release` (R6-14). The level notes then state that the package is not released for GMP use. | no |
| begins "development package": P3-LEAK-01 in a `development` package (R4-18) | The development-versus-test comparison runs only in the custody run (R6-32; no test manifest in the development package) | no |
| begins "internal error in check" | The check crashed | yes, and the exit code is 3 |
| any other reason | A missing input, for example no `--qms-index`, an unusable `--previous` folder, or a missing or unparseable `datapackage.json` | yes, at every level that includes the check |

A check that lacks an input reports `not-run` with the reason, unless another part of the same check already fails; then it reports `fail` with those findings, never `pass`. For example, without `--qms-index`, P3-DEC-01 is `not-run` for a `gmp_record` package with `gmp_scope_decision.decision` = `in_gmp` and for a critical use, and W "cannot be verified offline" for every other package (4.6).

The confirmed level is the highest level, not above the claim, at which every check of that level and below has no `fail` (no `warn` under `--strict`) and no blocking `not-run`, and every check of that level's row in 4.4 to 4.7 is present in the validator (R4-01a). A level whose row has a check that the validator lacks is not confirmed, and a level note says so. The caps of R15-10a and R4-17 then apply, and the `level3` block applies R4-03. Each check keeps its own status in the report, also at Level 3, so a user sees what fails. A live copy (`lusmid.frozen` false) keeps its level; a level note says that the claim refers to the latest frozen version (R4-04).

**R15-06** (MUST) Exit codes, the only definition (the adoption kit, a companion document, not yet published, copies it unchanged):

| Code | Meaning |
|---|---|
| 0 | Claimed level confirmed. For a Level 3 or 3+C claim while R4-17 applies: `level3.would_confirm` is true, although `level_confirmed` is at most 2, so a CI pipeline can gate on the advice. |
| 1 | Level downgraded: a level of at least 1 is confirmed, below the claim (including by warnings under `--strict`, by the R15-10a cap, and a Level 3 claim whose `level3.would_confirm` is false while Level 2 or 1 holds) |
| 2 | No level reached (for example a warning under `--strict` at a Level 1 claim) |
| 3 | Usage error (15.2); a missing or unparseable `datapackage.json`, including one that begins with a byte-order mark (R5-01b), when no level is confirmed; an internal error in any check, also in the sealed member of a custody run. Code 3 replaces 0, 1 or 2. |
| 4 | Dependency or environment mismatch (pinned versions or hashes differ). Not produced by the 0.1 reference build (R15-02). |
| 5 | Use gate closed (6.17): `validate` gives 5 instead of 0 when `use_gate.status` is `do_not_use`; `lusmid gate` gives 5 for every status except `no_block_found`. |

A descriptor that parses but is not I-JSON (R5-01a) is not a parse error: P1-HASH-01 fails it, and the exit code follows the level. A CI gate's acceptance logic is specified against this table and tested with fixtures that produce each code (the site's CI-gate procedure).

**R15-07** (MUST NOT) The validator makes no regulatory determination. P3-INT-03 fails when a declared use falls outside the scope of the pinned baseline (R6-25a). That failure is a LUSMID conformance result: it says the package's evidence cannot support the declared use under the pinned baseline, not that a site has broken a regulation. The finding says so.

**R15-07a** (MUST) A report of a custody run is about the development package. Findings about records of the sealed test package give row numbers and counts, never test record IDs. A finding about a file of the sealed member writes `where` as `sealed:<path>`.

### 15.5 Report

**R15-08** (MUST) The validator writes `conformance_report.json`, a UTF-8 I-JSON (RFC 7493) object that is valid against `conformance_report.schema.json` (check P1-RPT-01). Package text that I-JSON cannot hold is shown as text: a lone surrogate or a noncharacter as its escape, NaN, Infinity or an integer beyond the double range by its spelling. The report records these keys:

| Key | Content |
|---|---|
| `report_type` | `lusmid self-check report` |
| `specification` | `name` (`LUSMID`), `version`, `text_version` |
| `validator` | `name` (`lusmid-validate`), `version`, `sha256` (over the validator's own source and data files), `dependencies` (name: installed version), `implementation_note` |
| `package` | `root_name` (folder name), `name`, `dataset_version`, `record_class`, `access`, `profiles`, `canonical_hash` (null when it cannot be computed) |
| `regulatory_baseline` | `lusmid.regulatory_baseline`, or null |
| `options` | `level_claimed`, `level_source`, `package_level_claimed` (the package's own claim, present when `--level` is given), `strict`, `sampling` (5.10: with one anchor `{resource, method, fraction}`, with several `{"per_anchor": [...]}` of those objects; null when P1-SNAP-01 read no anchor or did not run), `allow_network`, `verify_release`, `previous` (folder name), `previous_found` {`searched`, `used`, `skipped`} (R14-05), and `custody_env` (folder name, custody run only) |
| `run_at_utc` | `YYYY-MM-DDThh:mm:ssZ` |
| `level_claimed`, `level_confirmed` | the claim as in 5.4; the confirmed level, an integer 0 to 2 while R4-17 applies |
| `level_notes` | caps and their reasons (R15-10a, R4-03), unresolved pointers, missing checks, pre-release and live-copy notes, the previous version used |
| `level3` | null, or for a Level 3 or 3+C claim the advisory block: `provisional` (true), `status` (`advisory`), `statement` ("Level 3 is provisional in LUSMID 0.1"), `checks_pass`, `would_confirm`, `criticality`, `dataset_role`, `reason`, and for a 3+C claim `module_c` {`present`, `custody_env`, `members_pass`} |
| `external_anchor` | the P2-ANC-01 result `{status, detail}` (5.12), or null |
| `summary` | the number of checks per status |
| `checks` | per check: `id`, `status`, `title`, `level`, `reason` (required for `not-run` and `n/a-justified`), `findings` [{`severity` E, W or A, `message`, `where`}] |
| `pointers` | per pointer: `ref_id`, `kind`, `cited_at` (every location the pointer is cited from: `refs.json`, the descriptor, table schemas, evidence files), `status` (R15-10) |
| `attested_inspector_questions` | [{`question`, `ref_ids`}]: the Annex D questions whose evidence rests on an attested pointer. A question is listed when an attested pointer is cited from the artefact path, or is of the pointer kind, that Annex D gives for the question. |
| `qms_index` | null, or `file`, `sha256` and `meta` {`source_system`, `exported_at`, `exported_by`, `export_interface_ref`} of the index (R13-10a), with `meta_file`, or `meta_error` or `meta_note` when the companion file is unreadable or missing |
| `statements` | the statements of R4-06, R4-06a and R4-17 that apply |
| `disclaimer` | the fixed disclaimer below, word for word |
| `descriptor_error` | only when `datapackage.json` is missing or cannot be parsed |
| `set` | only for a 3+C claim or a custody run (R4-19): `custody_env`; `development` {`root_name`, `name`, `canonical_hash`}; `set_json` {`sealed_test_name`, `sealed_test_canonical_hash`, `split_json_sha256`}; `sealed_test` (null without a custody run) {`root_name`, `name`, `canonical_hash`, `sealed_hash`, `dataset_role`, `level_claimed`, `level_confirmed`, `checks_pass`, `summary`, `not_passing`, `report_content_sha256`}; `binding_problems`; `members_pass` |
| `report_content_sha256`, `report_sha256` | R15-08a |

The set binding compares: the roles (`development` and `test`); the member names in `set.json`; the sealed hash of the sealed member with `set.json`; the `split.json` sha256 in `set.json` and in both members; the same `dataset_version` in both members and `set.json`; and the split-table hashes recorded at seal time. A binding problem fails P3C-SEP-01, and `members_pass` is true only when the sealed member's checks pass and there is no binding problem.

> **Fixed disclaimer:** "This report is a self-check produced by software. It is not a certification, an audit, a validation or a regulatory assessment. It confirms only the items marked 'pass', by the methods stated. Items marked 'format-only' or 'attested' were not verified against their source. The regulated user remains fully responsible for the data and for every decision based on them."

**R15-08a** (MUST) Report hashes, files and order:

| Item | Rule |
|---|---|
| `report_content_sha256` | sha256 of the RFC 8785 canonical form of the report without `run_at_utc`, `validator.sha256`, `validator.dependencies`, `report_sha256`, `report_content_sha256` and every folder or file name the run was given or found (`package.root_name`, `options.previous`, `options.previous_found`, `options.custody_env`, `qms_index.file`, `qms_index.meta_file`, and `root_name` in the `set` block). The same package bytes, checked with the same options, give the same content hash whatever the folder and file names. The QA release binds this hash: `release_ref.json` cites it as `report_content_sha256` (R6-14 b, P2-REL-01). |
| `report_sha256` | sha256 of the RFC 8785 canonical form of the whole report with the `report_sha256` field removed |
| Files | `conformance_report.json` (indented UTF-8 JSON), `conformance_report.json.sha256` (the plain sha256 of the file bytes, then two spaces and the file name), and `conformance_report.html` (a static rendering of the same items, with no scripts and no external resources). `release_ref.json` MAY also cite the plain file sha256, under its own key `report_sha256`. |
| Folder | The package folder unless `--out` is given. A release-verification report is always written outside the frozen package (15.2). |
| Order | The validator builds a draft report with a provisional P1-RPT-01 entry, checks the draft against the schema, puts the real P1-RPT-01 result in its place, and builds the final report and its hashes. |

**R15-09** (MUST) For `public_reference` packages the report adds the statements of R4-06.

### 15.6 Pointer statuses

**R15-10** (MUST) Each pointer is reported with one of four statuses. All pointers that are not `resolved` are listed in the level notes. Check: P1-REF-01.

| Status | Meaning |
|---|---|
| `resolved` | Found in `qms_index.csv` (or by a site plug-in): the `ref_id` is there, and `system`, `document_id` and `version` match, the pointer's `sha256` (if given) equals the index `sha256`, and the pointer's `bound_sha256` (if given) is among the index `bound_sha256` values. When a check asks at a time, the time lies inside `effective_from` to `effective_to`. The QMS status is not a condition. |
| `mismatch` | Found in the index, but `system`, `document_id`, `version`, `sha256` or `bound_sha256` differ: checked and wrong. P1-REF-01 warns; every check that needs a resolved pointer treats it as unresolved. P2-REC-01 records a scope-decision approval it finds with different details, or not in force, as `mismatch`. |
| `attested, not resolvable offline` | Not resolved or mismatched, and the pointer carries `attested` = true (5.7) |
| `format-only` | Well formed, but not checked: no index was given, or the `ref_id` is not in it |

Only these checks also need the record in force (R13-10 status list): P2-REC-01 and P2-GOV-01 (scope and criticality decisions), P2-REL-01 (release) and P2-ALC-02 (shared-account decision).

**R15-10a** (MUST) For `record_class` = `gmp_record` claimed at Level 2 or above, every pointer of kind `approval`, `validation_report`, `audit_trail_export`, `true_copy_procedure`, `test_plan` or `change_control`, and the index's `export_interface_ref` (R13-10a), must be `resolved`. When a QMS index is given, the same holds for every pointer of kind `sop`: an SOP that the site's own index does not hold is not evidence. If any is `format-only`, `mismatch` or `attested`, the confirmed level is capped at 1. `level_claimed` stays as given; a level note starts "Level 2 (QMS evidence not resolved):" and names the kinds and `ref_id`s. The level is also capped at 1 when P1-REF-01 did not run and judge the pointers (absent, `not-run` or `n/a-justified`). Level 1 stays reachable without a QMS index: P2-REC-01 then warns (4.4). Without a QMS index every pointer is `format-only` or `attested`, so the cap applies, and P1-REF-02 and P1-REF-03 are `not-run`. Check: P1-REF-01.

### 15.7 Wording lint

**R15-11** (MUST) The lint (P1-LNT-01) is normative as a versioned list of regular expressions, `lint_terms.json`: whole-word matches, Unicode case-folded (after NFC), per language. Whole word means that a letter or digit next to the term blocks the match; a hyphen, an underscore, a space or punctuation is a boundary. So `GMP-compliant` and `_certified_` are hits, and `approved` inside `approved_at` is a match that the allow-list exempts (R15-12). A space inside a term matches any run of white space. It scans exactly these paths: the card body (Markdown text after the front matter); every field and resource `description` in the descriptor; the badge text; and the `lusmid_artefacts` and `notes` columns of `crosswalk.json`. It never scans the crosswalk `expectation` column (which paraphrases requirements) or JSON keys. A match not covered by R15-12 is an error. The 0.1 starter list: *compliant, compliance with, certified, certification, approved, GMP-validated, validated with lusmid, validated by lusmid*; German *konform, zertifiziert, GMP-validiert*; French *conforme, certifié, validé GMP*; Italian *conforme, certificato*; Spanish *conforme, certificado*; Dutch *conform, gecertificeerd*. Translations are a starter list for review by native speakers.

**R15-12** (MUST) A versioned allow-list of phrases exempts GMP process terms that describe the site's own records: "QP certification", "approved_at", "approved in the QMS", "QA-approved", "approved test plan", "certified copy", "certified true copy", and "approved" directly before or after "medicine", "drug" or "product" as listed in `lint_terms.json` (the draft Chapter 4 glossary treats "certified" and "verified" copy as synonyms of true copy: [Ch. 4 draft](https://health.ec.europa.eu/document/download/fa336a6e-753b-46fc-b53b-9178bacd8878_en?filename=mp_vol4_chap4_consultation_guideline_en.pdf), chk 2026-12-07), with their German and French equivalents after native review. A phrase exempts a match only when the match lies wholly inside it. Each exemption used is reported once per phrase as an advisory finding with its count; a phrase that covers no match is not reported. An English term that the text denies is no claim and is exempt too, as in "not certified or approved": a negation of the `negation` list of `lint_terms.json` (*not, never, neither, nor, no, without, cannot* and short forms) reaches the term only through words of that list. "Not only certified" and "not a draft, it is certified" stay errors. It is reported as "negated wording". In a column description, *approved*, *certified* and *certification* are an error only when the text also speaks of the data itself (this data, the file, the column ...), of LUSMID, of a GxP rule or of release or use: "date the product was approved" describes a medicine, "approved for release" is a claim. Such a use is reported as an advisory too. Phrases that contain no lint term are not needed on the list. Site records say "self-checked with lusmid-validate", never "validated with LUSMID". (Editor's note E.1.3.)

> Editor's note: the reference `lint_terms.json` still lists four phrases that contain no lint term ("approval record", "SME approval", "validated interface", "verified copy"). They never cover a match and are never reported; they are to be removed from the file.

### 15.8 Traceability of requirements

**R15-13** (MUST) Each release publishes `requirements.csv` mapping every MUST and SHOULD to check IDs and to positive and negative fixtures. Expected results are given per run: fixture, options (for example `--strict`, `--qms-index`, `--custody-env`), expected status of each check, and exit code; a package set is checked in runs with and without the custody environment. Negative fixtures follow these rules; 4.1 gives the forms for checks that cannot fail on their own:

| Check kind | Negative fixture |
|---|---|
| E check | Fails only that check |
| W check | Warns, run with `--strict` |
| Advisory check | Gives the advisory |
| R4-16 rows (P3-SPL-04, P3-SPL-05, P3-LAB-01) | A critical package in which only that check fails, with `level3.would_confirm` false because of R4-03. The non-critical W form is shown by unit tests. |
| P3-INT-03 | A critical package with one `decision` component of class `dynamic`, with an `annex22_scope_ref` that is listed and resolves, so that the fixture shows the pointer does not clear the failure. `level3.would_confirm` is false. Fixture pending (build lag) |
| P3-INT-04 | A non-critical package with one component {`generative_llm`, `generative`, `assist`} and `human_in_the_loop.declared` = `false` |
| P3-INT-05 | A non-critical package with one component {`generative_llm`, `static_deterministic`, `decision`}; and a mixed declaration: {`ml_classical`, `static_deterministic`, `decision`} with {`generative_llm`, `static_deterministic`, `assist`} |
| P3-SUB-01 | The suite allows P3-COV-01 to fail and P3-SPL-04 to warn (non-critical package) as well; this is the only Level 3 co-failure |
| Report checks (P1-RPT-01) | Tool-level fixtures that alter the draft report before it is checked |

The conformance suite is packaged as vocabulary, SHACL shapes, validator, tests and project files, the pattern of the MLCommons Croissant Tasks extension ([croissant/tasks](https://github.com/mlcommons/croissant/tree/main/tasks), chk 2026-12-06), with an implementation-report template for the 1.0 exit criteria. CDISC distributes its open rules engine through PyPI and Docker ([CDISC CORE](https://github.com/cdisc-org/cdisc-rules-engine), chk 2026-12-06); LUSMID follows the same distribution pattern.

### 15.9 Use of the validator at regulated sites (informative)

The validator is a local, offline tool, and its results are relied on in QA decisions; sites assess it accordingly. Structural checks at Levels 1 and 2 are a supporting tool. `lusmid seal`, `lusmid build` (hash generation) and the checks P3-SPL-02, P3C-SEP-01, P3C-IND-01 and P3C-TPL-01, when relied on for acceptance testing of a critical use, are GMP-relevant functions that need documented site verification, including the shipped negative fixtures and an independent re-check of separation on a sample. A site that uses the validator in a pipeline that gates GMP data products assesses that pipeline step, and its own extraction, derivation and pseudonymisation code, under its own risk-based computerised-system approach. A supplier-assessment pack answering draft Annex 11 s.7 (software lifecycle, release policy, test evidence with negative fixtures, changelog, SBOM, security statement, intended use and limitations, support and deprecation policy) is planned. The Steward does not currently operate a certified quality management system, so sites should qualify LUSMID as open-source software through their own risk-based testing and should not rely on supplier qualification; the draft Annex 11 asks for an audit or thorough assessment when a regulated user relies on a vendor (s.7.2) ([Annex 11 draft](https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf), chk 2026-12-07). As an analogy only: FDA, Computer Software Assurance for Production and Quality Management System Software, issued 3 Feb 2026 (supersedes 24 Sep 2025), device scope (CDRH/CBER), treats software that manages data as generally not high process risk ([FDA CSA guidance](https://www.fda.gov/media/188844/download), chk 2026-12-07). It is not EU guidance.

---

## Annex A (informative): Regulatory and standards crosswalk

**Pin:** `xw-2026.12-a22draft2025-07`. Every row was checked against the source named, on the date given, by the research for this draft. Clause numbers refer to the July 2025 consultation drafts unless marked 2011. The relation column only ever says "supports evidence for" (with "(partial)" where the support covers part of the requirement), "partial", "not addressed" or "to be confirmed". No row states that a requirement is met. Rows marked † cite paywalled or AI-restricted documents by number only and are to be written or confirmed by a person holding a licensed copy (FW.5); their clause numbers are unconfirmed (FW.5 process disclosure). Rows re-read against the draft texts on 7 December 2026 in the review fix round: A2, A12, A19a, A21a and the A.3 introduction. In the 0.1 rewrite (11 December 2026) only the "LUSMID artefacts and checks" column of A1, A8, A9, A13, A19a, A21a and A.1.1 was updated, and A1 gained a status note to the current clauses; no source, clause number or relation changed.

### A.1 EU GMP and data integrity

| # | Source and status | Clause | Expectation (own words) | LUSMID artefacts and checks | Relation | Notes |
|---|---|---|---|---|---|---|
| A1 | [EU GMP Annex 22 (AI)](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), consultation draft July 2025, chk 2026-12-06 | s.1 | Covers AI in critical GMP applications, limited to static models with deterministic output; other model classes "should not be used in critical GMP applications"; in non-critical use qualified people are responsible for outputs | `intended_use.json` (criticality, model class, model family, human in the loop); P3-INT-03 (E, fail-safe), P3-INT-04, P3-INT-05; Annex G; draft genai-io profile | supports evidence for (partial) | Draft; not in EudraLex on 6 Dec 2026, and still a draft on 11 Dec 2026: EudraLex Vol. 4 lists no Annex 22 ([EudraLex Vol. 4](https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en), chk 2026-12-11). "Publication early 2027" per [EMA/143308/2026](https://www.ema.europa.eu/en/documents/minutes/minutes-hma-ema-joint-network-data-steering-group-meeting-16-june-2026_en.pdf) (chk 2026-12-06); no application date. Scope widening discussed, not decided ([EMA/156789/2026](https://www.ema.europa.eu/en/documents/report/report-multistakeholder-workshop-expert-contributions-artificial-intelligence-guidance-development-annex-22_en.pdf), chk 2026-12-06). LUSMID records scope decisions; it does not make them |
| A2 | Annex 22 draft (as A1), chk 2026-12-07 | s.2.2 | The July 2025 Annex 22 draft (s.2.2) says documentation of these activities should be available to, and reviewed by, the regulated user, including when a supplier built the model | `supplier_evidence.json`; P3C-SUP-01 | supports evidence for | Draft; "should", not "must" |
| A3 | Annex 22 draft | s.3.1-3.3 | Intended use with full input sample space (common and rare variations, limitations, erroneous or biased inputs), subgroups, SME responsibility, approval before acceptance testing; operator role and monitoring for human in the loop | `intended_use.json`; subgroup columns; QMS master pointer; P3-INT-01, P3-INT-02 | supports evidence for | Approval lives in the QMS; the package holds a hash-bound index |
| A4 | Annex 22 draft | s.4.1-4.3 | Suitable metrics; per-subgroup acceptance criteria set by an SME before testing; at least as good as the process being replaced | `test_plan_ref.json`; P3C-TPL-02 | supports evidence for (partial) | LUSMID records criteria; the SME sets them |
| A5 | Annex 22 draft | s.5.1-5.2 | Representative, stratified test data covering all subgroups and variations; documented selection rationale; enough data for adequate statistical confidence | `quality.json` coverage; `split.json` rationale; `min_test_n`; P3-COV-01, P3-SPL-04 | supports evidence for (partial) | Statistical adequacy is the SME's judgement |
| A6 | Annex 22 draft | s.5.3 | Test labels verified to a very high degree of correctness | `labels.json`; P3-LAB-01 | supports evidence for (partial) | Correctness judged by SME and QA |
| A7 | Annex 22 draft | s.5.4-5.6 | Pre-specified pre-processing; documented and justified exclusions; generated test data or labels not recommended and fully justified | `preprocessing.json`, `exclusions.csv`, `is_synthetic`; P3-PRE-01, P1-EXC-01, P3-SYN-01 | supports evidence for | |
| A8 | Annex 22 draft | s.6.1, 6.4 | Controls keeping test data out of development; split before training or capture after; physical test objects not reused unless features are independent | `split.json`, `splits.csv`; P3-SPL-01/02/03, P3-LEAK-01 (within one package), P3C-SEP-01 (development package against the sealed test package, in the custody run; no test manifest in the development package) | supports evidence for | Independence for retraining models is unresolved (EMA/156789/2026); draft adaptive profile |
| A9 | Annex 22 draft | s.6.2-6.3 | Access control and audit trail on test data; no copies outside the repository; record of what test data was used, when and how often | `custody.json`, `test_usage_log.csv` (module C), `test_events.csv` (first test use without module C); P3C-CUS-01, P3C-LOG-01, P3-USE-01 | supports evidence for (partial) | Access control and the authoritative log live in the site repository; LUSMID does not enforce access |
| A10 | Annex 22 draft | s.6.5 | Staff with test-data access do not train the same model, or work in four-eyes pairs | `custody.json` ID lists and pairings; P3C-IND-01 | supports evidence for | |
| A11 | Annex 22 draft | s.7.2-7.4 | Approved test plan referencing test data, metrics and calculation; deviations, failures and unused data justified; test documentation retained like GMP records | `test_plan_ref.json` bound to sealed hash; deviation pointers; `retention.json` class `ai_test_evidence`; P3C-TPL-01, P3C-DEV-01, P3C-RET-01 | supports evidence for (partial) | The draft sets no retention period; LUSMID's default is a proposal |
| A12 | Annex 22 draft, chk 2026-12-07 | s.8-9 | During testing of models in critical use: features contributing to each classification captured and reviewed as part of approving test results; confidence logged per prediction where applicable; a threshold, with an "undecided" outcome considered | `predictions.parquet`; P3C-PRD-01 | supports evidence for (partial) | The draft sets these for testing, not as a per-decision duty in operation. Attribution artefacts referenced, not standardised; the review stays in the QMS |
| A13 | Annex 22 draft | s.10.1-10.5 | Change and configuration control including physical inputs; retest evaluation; performance and input-drift monitoring; human-in-the-loop records | `change_triggers.json`, `monitoring_baseline.json`, `hitl_log.parquet`; P3C-CHG-01, P3-MON-01 (presence of the baseline only in 0.1), P3-HIT-01 | supports evidence for (partial) | Recording AI outputs and human changes named as oversight evidence in EMA/156789/2026 |
| A14 | [Revised Annex 11](https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf), consultation draft July 2025, chk 2026-12-06 | s.2.4, 10.2-10.3, 17.2 | Data integrity framed by ALCOA+; validated interfaces preferred to manual transcription; validated migration; integrity checks such as checksums when data are moved or archived | ALCOA+ role mapping; extraction method; transfer reconciliation; sha256 per file (tamper-evident only when the package hash is anchored outside the package); P2-ALC-01/02/03, P1-XFR-01, P2-MAN-01, P1-HASH-01, P2-ANC-01 | supports evidence for (partial) | Draft; the 2011 Annex 11 still applies |
| A15 | Revised Annex 11 draft | s.12, 16, 17.5 | Audit trails (who, old and new value, when with time zone, why) reviewed; complete electronic copy searchable and sortable, not flat or locked; backups restore-tested; read-only archives retrievable in searchable form | `audit_trail_refs.json`; open sortable formats; `retention.json`; P2-AUD-01, P1-FMT-01, P2-RET-01, P3C-RET-01 | supports evidence for (partial) | LUSMID references the audit trail and never replaces it |
| A16 | Revised Annex 11 draft | s.7 | Regulated user fully responsible; risk-based vendor assessment; vendor documentation accessible; contracts with deliverables and an exit strategy | Supplier-assessment pack for LUSMID tools; open formats as a data exit route | supports evidence for (partial) | The site performs the assessment |
| A17 | [EU GMP Annex 11 (2011)](https://health.ec.europa.eu/system/files/2016-11/annex11_01-2011_en_0.pdf), in operation since 30 June 2011, chk 2026-12-06 | s.4.8, 5, 7.1-7.2, 9, 12.4, 17 | Migration does not alter value or meaning; built-in checks on data exchange; stored data accessible and readable, backups checked; risk-based audit trail with reasons; identity and time of entries; archive checks | P1-XFR-01, P1-HASH-01, P2-ANC-01, P2-ALC-01/02, P2-AUD-01, P2-RET-01 | supports evidence for (partial) | Currently applicable text. Internal hashes alone do not show that data were not altered and re-hashed; that needs the external anchor (P2-ANC-01) |
| A18 | [Revised Chapter 4](https://health.ec.europa.eu/document/download/fa336a6e-753b-46fc-b53b-9178bacd8878_en?filename=mp_vol4_chap4_consultation_guideline_en.pdf), consultation draft July 2025, chk 2026-12-06 | s.4.12-4.15, 4.23-4.24, 4.27 | Data governance over the lifecycle with derived data traceable to raw; criticality and risk drive controls; ownership; Annex 11 and 22 apply when AI supports decisions; regulated user accountable; raw data defined | `lusmid:origin`, provenance lineage, governance block; P1-LIN-01, P2-GOV-01 | supports evidence for (partial) | Draft; uses ALCOA++ (adds Traceable) where the Annex 11 draft uses ALCOA+; LUSMID's vocabulary covers both. The 2011 Chapter 4 still applies |
| A19 | Revised Chapter 4 draft, chk 2026-12-07 | s.4.7-4.8, 4.77-4.78 | Imagery, video and audio are documentation under the same integrity rules; retention periods for commercial batch records, for investigational medicinal products (at least 5 years after the last clinical trial using the batch), a note that product-specific legislation (for example ATMPs, blood or plasma products) may set longer periods, and MA-supporting raw data | Draft vi-images profile; retention presets `batch_record_commercial`, `batch_record_imp`, `batch_record_special`; `product_type`; P2-RET-01 | supports evidence for (partial) | Site enters current periods until adoption |
| A19a | Revised Chapter 4 draft, chk 2026-12-07 | s.4.26, 4.82-4.85 | Electronic data not converted to paper unless the hybrid-system rules are met or the conversion is validated or verified; hybrid systems defined, each element validated and controlled, described, risk-managed, with procedures for reviewing hybrid data | `lusmid:originalMedium`; `lusmid:captureProcedure` and `lusmid:verificationRecord` pointers; `record_status` = `derived_extract` for paper-origin data; P2-REC-01, P2-HYB-01 | supports evidence for (partial) | LUSMID records how paper or hybrid data were captured; the hybrid system and its review stay the site's |
| A20 | [EU GMP Annex 1 (2022)](https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf), C(2022) 5938, chk 2026-12-06 | s.8.32-8.33 | Automated visual inspection validated to detect known defects, at least as good as manual inspection, challenged with representative defects; results recorded and trended | Draft vi-images profile (defect library, verified labels per class, baseline in `test_plan_ref`, trend-ready tables) | supports evidence for (partial) | Final; in operation since 25 Aug 2023 (point 8.123: 25 Aug 2024). LUSMID suggests AVI pilots only after the final Annex 22 |
| A21a | [PIC/S PI 041-1](https://picscheme.org/docview/4234), chk 2026-12-07 | s.9.10 | Hybrid systems need specific controls; interfaces between manual and automated systems are controlled, including automated detection and transcription of printed data into computerised systems | `lusmid:originalMedium`; capture method in provenance (`manual_transcription`, `ocr_verified` or `scanned_true_copy`); `lusmid:captureProcedure` and `lusmid:verificationRecord` pointers; P2-HYB-01 (paper or hybrid tables, including a manual transcription with no stated medium), P2-MAN-01 (manual transcription from a source stated as electronic) | supports evidence for (partial) | |
| A21 | [PIC/S PI 041-1](https://picscheme.org/docview/4234), in force 1 July 2021, chk 2026-12-06 | s.5.4-5.5, 7.4-7.7, 9.4 | Data criticality and risk; ALCOA+; complete records include metadata; true copies keep all metadata (no PDF copies where metadata could be lost); transfer interfaces with built-in checks | Governance block; `record_status` with true-copy pointer; no PDF-only rule; transfer checksums; P2-GOV-01, P2-REC-01, P1-FMT-01, P1-XFR-01 | supports evidence for (partial) | PIC/S had not adopted Annex 22 per its news up to 12 Nov 2026 ([PIC/S news](https://picscheme.org/en/news), chk 2026-12-06) |
| A22 | [MHRA GXP Data Integrity Guidance](https://assets.publishing.service.gov.uk/media/5aa2b9ede5274a3e391e37f3/MHRA_GxP_data_integrity_guide_March_edited_Final.pdf), Rev. 1 March 2018, chk 2026-12-06 | s.6.3, 6.7-6.10 | Metadata part of the original record; static printouts do not replace dynamic data; validated transfers with audit trail; processing traceable and reprocessing visible; exclusions justified and excluded data kept | Typed metadata; `derived_extract`; transfer verification; lineage per activity; `exclusions.csv` | supports evidence for (partial) | Current UK guidance (gov.uk page updated 27 Sep 2021) |
| A23 | [WHO TRS 1033 Annex 4](https://cdn.who.int/media/docs/default-source/medicines/norms-and-standards/guidelines/inspections/trs1033-annex4-guideline-on-data-integrity.pdf), 2021, chk 2026-12-06 | s.9.2, 9.4-9.6 | Data integrity covers imagery; independent verification where risk requires; processing-method versions recorded; validated transfer and migration with audit trail | Draft vi-images profile; reviewer roles; `processing_method_version`; transfer verification | supports evidence for (partial) | In force |
| A24 | [FDA Data Integrity Q&A](https://www.fda.gov/media/119267/download), final December 2018, chk 2026-12-06; [21 CFR 11.10](https://www.govinfo.gov/content/pkg/CFR-2025-title21-vol1/xml/CFR-2025-title21-vol1-sec11-10.xml), 1 April 2025 edition, chk 2026-12-06 | Q&A; 11.10(a)(b)(c)(e)(k) | ALCOA with metadata to reconstruct activity; invalidated results kept; accurate copies in readable and electronic form; detection of altered records; secure time-stamped audit trails; control of system documentation | ALCOA roles; P4-QC-01; P1-HASH-01 with P2-ANC-01 (an internal hash alone does not detect a package that was altered and re-hashed); card plus typed tables; audit-trail and QMS pointers | supports evidence for (partial) | For sites supplying the US. Part 11 checked only in the April 2025 edition |

#### A.1.1 ALCOA+ attributes (PIC/S PI 041-1 s.7.4-7.5; draft Annex 11 s.2.4; draft Chapter 4 ALCOA++)

| Attribute | LUSMID mechanism | Checks | Relation | Notes |
|---|---|---|---|---|
| Attributable | Individual pseudonymous actor ID (5.5); separate actor role; source system and instrument IDs; system actors backed by evidence | P2-ALC-01, P2-ALC-02, P2-ALC-05, P2-PII-01 | supports evidence for (partial) |  |
| Legible | Open, typed, sortable formats; human-readable card and dictionary | P1-FMT-01, P1-DP-02, P1-DIC-01 | supports evidence for (partial) |  |
| Contemporaneous | `recorded_at` with offset; not later than package creation; monotonic sequences | P2-ALC-03 | partial | LUSMID can show recorded times, not that recording was contemporaneous |
| Original | `record_status`, original medium, system-of-record pointer, true-copy procedure; pseudonymised or paper-origin tables are derived extracts | P2-REC-01, P2-PII-02, P2-HYB-01 | supports evidence for (partial) |  |
| Accurate | Transfer reconciliation; recomputed quality measures; label verification | P1-XFR-01, P1-QUA-02, P3-LAB-01 | partial |  |
| Complete | Exclusions with retained raw IDs; invalidated results kept | P1-EXC-01, P4-QC-01 | supports evidence for (partial) |  |
| Consistent | Type and format conformance; sequence checks; schema diff | P1-DP-02, P2-ALC-03, P1-VER-01 | supports evidence for (partial) |  |
| Enduring | Hashes with an external anchor; QA release record bound to the package hash; retention class; read-only archive flag | P1-HASH-01, P2-ANC-01, P2-REL-01, P2-RET-01 | partial | The archive itself is the site's |
| Available | Restore-test date; open formats; pointer index | P2-RET-01, P1-REF-01 | partial |  |
| Traceable (ALCOA++) | Field origin and lineage to raw data | P1-LIN-01 | supports evidence for (partial) |  |

### A.2 AI guidance from regulators

| # | Source and status | Clause | Expectation (own words) | LUSMID artefacts and checks | Relation | Notes |
|---|---|---|---|---|---|---|
| A25 | [EMA reflection paper on AI](https://www.ema.europa.eu/en/documents/scientific-guideline/reflection-paper-use-artificial-intelligence-ai-medicinal-product-lifecycle_en.pdf), EMA/CHMP/CVMP/83833/2023, adopted by CHMP 9 Sep 2024, chk 2026-12-06 | s.2.5.1-2.5.2, 2.6 | Data sources, acquisition and every processing step documented traceably in line with GxP; exploratory analysis of relevance, representativeness and imbalance; early train-test split before aggregate normalisation; hold-out set used once | Level 2 traceability for every split; coverage for train and tune; P1-PRV-01, P1-LIN-01, P1-EXC-01, P3-COV-01, P3-SPL-03, P3-USE-01 | supports evidence for | Final reflection paper, not a GMP annex |
| A26 | [EMA-FDA guiding principles of good AI practice in drug development](https://www.ema.europa.eu/en/documents/other/guiding-principles-good-ai-practice-drug-development_en.pdf), January 2026, chk 2026-12-06 | Principles 3, 6-10 | GxP adherence; provenance, processing and analytical decisions documented traceably; fit-for-use data and metrics; monitoring including drift; plain-language information on data; privacy | `provenance.json`, lineage, quality claims, intended use, monitoring baseline, card; pseudonymous IDs | supports evidence for (partial) | Principles, not binding rules; they invite consensus standards |
| A27 | [FDA draft guidance on AI to support regulatory decision-making](https://www.fda.gov/media/184830/download), January 2025, FDA-2024-D-4689, chk 2026-12-06 ([guidance page](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/considerations-use-artificial-intelligence-support-regulatory-decision-making-drug-and-biological)) | Seven-step credibility framework; Step 4 | Development data fit for use (relevant; reliable = accurate, complete, traceable); training and tuning split described with collection, processing, annotation and labels; test data independent, for example from different batches, overlaps justified; drift addressed | train/tune/test vocabulary; split unit batch, product or site; P3-SPL-02; `labels.json`; provenance; intended use; monitoring baseline | supports evidence for (partial) | Draft, not for implementation; no final version found on 6 Dec 2026; scope includes CGMP manufacturing |
| A28 | [EMA Data Quality Framework](https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/data-quality-framework-eu-medicines-regulation_en.pdf), EMA/326985/2023, adopted 30 Oct 2023, chk 2026-12-06 | s.6.1-6.5, 8.5 | Five quality dimensions with sub-dimensions and maturity levels; scope includes manufacturing control data; ALCOA+ aligned mainly with reliability | `quality.json` dimension enum; optional maturity self-assessment; metadata files hashed and versioned; P1-QUA-01, P1-HASH-01, P1-VER-01 | supports evidence for (partial) | Final. RWD chapter final 27 Mar 2026; ADR chapter in consultation to 14 Dec 2026 ([DQF landing page](https://www.ema.europa.eu/en/about-us/how-we-work/data-regulation-big-data-other-sources/data-quality-framework-medicines-regulation), chk 2026-12-06) |
| A29 | [FDA warning letter 320-26-58](https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/purolea-cosmetics-lab-722591-04022026), 2 Apr 2026, chk 2026-12-06 | 21 CFR 211.22(c) as applied | AI-generated GMP documents reviewed and approved by the quality unit | `hitl_log`; P3-HIT-01; draft genai-io profile | supports evidence for (partial) | US enforcement example |

### A.3 EU AI Act (Regulation (EU) 2024/1689 as amended by Regulation (EU) 2026/1744)

Source: [consolidated text of 27 July 2026](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng), chk 2026-12-06; [Regulation (EU) 2026/1744, OJ 24 July 2026](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202601744), chk 2026-12-06. High-risk obligations apply from 2 December 2027 (Annex III systems) and 2 August 2028 (Annex I systems). Annex I lists medical-device and IVD legislation but not medicinal-product legislation. Regulation (EU) 2026/1744 moved the Machinery Regulation (EU) 2023/1230 to Annex I Section B, so for AI in machinery only Art. 6(1), 60a and 102-112 of the AI Act apply directly; machinery AI requirements are to be set through the Machinery Regulation (Reg. 2026/1744, new Art. 2(2) and recitals, chk 2026-12-07). Legal confirmation still needed. Most GMP AI is probably not high-risk; this is the Steward's reading, and legal confirmation is needed. LUSMID is not a harmonised standard and gives no presumption of conformity. The AI Act rows are generated only when the `lusmid:ai-act/0.1` mapping profile is declared.

| # | Article | Expectation (own words) | LUSMID artefacts | Relation | Notes |
|---|---|---|---|---|---|
| A30 | Art. 10(2)-(4) | For high-risk systems: data-governance practices (design choices, origin, preparation, assumptions, suitability, bias examination and mitigation, data gaps); data relevant, sufficiently representative, as error-free and complete as possible; reflecting the setting of use | Card sections, provenance, pre-processing, coverage, a "known gaps" card section; ai-act profile rows | supports evidence for (partial) | Voluntary benchmark for most GMP AI |
| A31 | Art. 11 with Annex IV 2(d) and 2(g) | Technical documentation describing training data, provenance, selection, labelling and cleaning; validation and test procedures and data characteristics; dated test logs | Card; `provenance.json`; `labels.json`; `split.json`; `test_plan_ref.json`; `predictions.parquet` | supports evidence for (partial) | Art. 11(1) allows SMEs and small mid-caps a simplified form after the 2026 amendment |
| A32 | Art. 12 | Automatic logging of events over the system's lifetime | Dataset-level logs only: `test_usage_log.csv`, `hitl_log`, `model_bindings.csv`, optional OpenLineage events | partial | System-level logging is out of LUSMID's scope |
| A33 | Art. 53(1)(d) and the Commission GPAI training-content template ([template page](https://digital-strategy.ec.europa.eu/en/faqs/template-general-purpose-ai-model-providers-summarise-their-training-content), July 2025, chk 2026-12-06) | GPAI providers summarise training content by source category and processing | Public-reference fields: source category, licence, rights reservation, personal-data flags | supports evidence for (partial) | Binds GPAI providers, not dataset publishers. A downstream modifier becomes a provider only above one third of the original training compute ([GPAI guidelines FAQ](https://digital-strategy.ec.europa.eu/en/faqs/guidelines-obligations-general-purpose-ai-providers), chk 2026-12-06) |
| A34 | Art. 95 | Codes of conduct for voluntary application of Chapter III Section 2 requirements to systems that are not high-risk, which organisations representing providers or deployers may draw up | ai-act mapping profile written so an industry association could adopt it as the data-governance part of a code | not addressed (legal hook only) | No such code exists |

### A.4 Standards and industry guides (cited by number only)

| # | Document | Clause or section | LUSMID artefacts | Relation | Notes |
|---|---|---|---|---|---|
| A35 † | ISO/IEC 42001:2023 ([ISO](https://www.iso.org/standard/81230.html), chk 2026-12-06); adopted as EN ISO/IEC 42001:2026 per [BSI](https://knowledge.bsigroup.com/products/information-technology-artificial-intelligence-management-system-1) (31 Mar 2026, chk 2026-12-06) | Unconfirmed, to be set by a person from a licensed copy (the data-related controls of Annex A) | `quality.json`, `provenance.json`, `preprocessing.json`, `exclusions.csv` offered as evidence artefacts for an AI management system | to be confirmed | Control wording not verified; licensed copy (CHF 225 per ISO page) needed |
| A36 † | ISO/IEC 5259-2:2024 ([VDE preview](https://assets.vde-verlag.de/iec-normen/preview-pdf/info_isoiec5259-2%7Bed1.0%7Den.pdf), chk 2026-12-06); ISO/IEC 5259-3:2024 ([IEC webstore](https://webstore.iec.ch/en/publication/96734), chk 2026-12-06) | Unconfirmed, to be set by a person from a licensed copy | `quality.json` claim structure; optional clause-number labels | to be confirmed | LUSMID is a dataset package, not a data quality management system. Parts 1-5 bundle listed at CHF 660 ([ISO 5259-1 page](https://www.iso.org/standard/81088.html), chk 2026-12-06) |
| A37 † | ISO/IEC 8183:2023 ([VDE preview](https://assets.vde-verlag.de/iec-normen/preview-pdf/info_isoiec8183%7Bed1.0%7Den.pdf), chk 2026-12-06) | Unconfirmed, to be set by a person from a licensed copy | Optional `lifecycle_stage` | to be confirmed | |
| A38 † | ISPE GAMP Guide: Artificial Intelligence, July 2025 ([ISPE](https://ispe.org/publications/guidance-documents/gamp-guide-artificial-intelligence), chk 2026-12-06; [table of contents](https://ispewebassets.org/files/publications/guidance-documents/2025-TOC/GAMP_Guide-AI_TOC.pdf)) | Unconfirmed, to be set by a person from a licensed copy | `split.json`/`splits.csv`; quality claims; lineage and exclusions; descriptor and versioning; monitoring baseline | to be confirmed | Paywalled (USD 540 members, 1,125 non-members); voluntary guidance; ISPE reserves text and data mining and AI-training rights ([ISPE](https://ispe.org/publications/guidance-documents/gamp-guide-artificial-intelligence), chk 2026-12-07) |
| A39 | CEN-CENELEC JTC 21 EN 18229-1 "Datasets" ([JTC 21](https://jtc21.eu/new-numbers-and-titles-for-european-ai-standards-reveal-a-clearer-architecture/), 18 Nov 2026, chk 2026-12-06) | — | Placeholder: `quality.json` labels designed to be relabelled to its terms; mapping annex after publication | not addressed | Draft, not read, not cited in the OJ. Identity with prEN 18284 is an unconfirmed inference. CEN-CENELEC describes EN 18286:2026 (AI QMS), cited in the OJ via Implementing Decision (EU) 2026/2274, as the first harmonised standard under the AI Act ([CEN-CENELEC news, 15 Oct 2026](https://www.cencenelec.eu/news-events/news/2026/en-in-the-spotlight/2026-10-15-en-18286-2026-published-in-ojeu/), chk 2026-12-06) |

---

## Annex B (informative): Mapping from ADS-1; Airmid Éireann as reference implementation

### B.1 Status

- **Reference implementation no. 1 (public data):** Airmid Éireann, a free open-data release of public pharma datasets by Priya Life Science. Airmid Éireann data release of 6 Dec 2026: 94 datasets, 2,772,903 records (release catalogue). The collector software is archived on Zenodo under concept DOI 10.5281/zenodo.23336432 (software, EUPL-1.2) ([Zenodo API](https://zenodo.org/api/records/23336432), chk 2026-12-07). No frozen data deposit exists yet. Until one does, the only frozen data DOI is the Kaggle copy, version 11, DOI 10.34740/kaggle/dsv/23600709.
- **Source specification:** ADS-1, Airmid Data Standard v1 (draft, 21 November 2026). This annex was written against that draft. The Airmid releases v1.8 and v1.9 (14 December 2026) were not re-inspected here.
- **Profile:** `lusmid:public-reference/0.1`. Airmid data are public extracts, not GMP records. The gmp-record profile, ALCOA+ role mapping, custody, Level 3 and module C do not apply. Airmid never claims ALCOA+, Annex 22 support or GMP-record status (R4-07).
- **LUSMID level today.** The Airmid release itself carries no LUSMID package: ADS-1 packages do not yet carry the `lusmid` block, the LUSMID profile `$schema` or the LUSMID `conformsTo` IRI. One Airmid dataset is packaged as an example in the 0.1 reference build (example `airmid_cso_pharma_exports`): CSO table TSM10, Irish pharma exports by destination, whose CSV is the Airmid v1 release file byte for byte. It is a `public_reference` package that claims Level 2 and is self-checked at Level 2 with the public-reference subset of checks (4.3), as the examples README of the reference build records. Its `lusmid:dcat` block gives the publisher type `PrivateIndividual(s)` and the availability `STABLE` that DCAT-AP recommends, both chosen by the Steward, so P1-CAT-01 gives no warning on them. It is unanchored on purpose: the Zenodo DOI archives the collector software, not the data, so P2-ANC-01 gives an advisory. Its transfer record still points to the Airmid v1 `catalog.json` with a pointer of kind `audit_trail_export`; under R9-04 a `public_reference` transfer uses kind `run_record`, which the 0.1 reference build does not yet accept (code lag).
- **Target:** Level 1 on a frozen data deposit (to be created, B.4.12) and on the Kaggle frozen copy once the package block and `conformsTo` are added; then the Level 2 public subset (4.3), as the example shows for one dataset, after items B.4.4-B.4.6 and B.4.14. Parquet (B.4.8) is planned with it but is recommended, not required, for the level. Its reports state that the data are not GMP records (R4-06).
- **Rule:** every change below is proposed for Airmid v1.9 or later and needs the Steward's decision.
- **Second reference implementation (planned):** "LUSMID example: fictional fill-finish site", CC0, fully synthetic (every record `is_synthetic` = true, `lusmid.synthetic_example` = true, so it can never be GMP evidence), filling every Level 1-3+C artefact including a sealed test package, with deliberately broken variants that trigger each negative check. Its card states that it shows the format only and must never be used as test evidence for a real model (Annex 22 draft s.5.6).

### B.2 What carries over

| ADS-1 (section) | LUSMID (clause) |
|---|---|
| s.2: typed Data Package v2 per dataset and at the root; `sources/schemas/<key>.json` as single source of truth | 5.1, 5.3; P1-DP-01/02/03 |
| s.3 value rules | Clause 7 |
| s.4.3 primary keys; content-derived `airmid_row_id` | R5-07; `lusmid_record_id` (8.6) |
| s.4.5 SemVer plus data build metadata (`1.8.0+data.YYYY-MM-DD`) | 14.3 |
| s.4.5 live and frozen copies (website `isLiveDataset` without checksums; Zenodo and Kaggle frozen with checksums) | R4-04, R14-06 |
| s.5.1 vocabularies | Clause 8 seed (after re-verification, R8-04) |
| s.5.2 SPDX and `LicenseRef-airmid-*` licences | P1-LIC-01, generalised to `LicenseRef-<publisher>-<slug>` |
| s.5.3 DCAT-AP 3.0.1 fixes and SHACL gate | 5.8.3 (with the `lusmid:dcat` block); P1-CAT-01 with the stored, patched shapes (R5-27a) |
| s.9 Datasheets-style cards; `data_dictionary.csv` and `dictionary.csv` | Clause 11; 5.8.5, with the changes in B.4.7 and B.4.11 (the card form and dictionary columns do not carry over unchanged) |
| s.7.1 pinned gate environment (frictionless, mlcroissant 1.1.1, pySHACL, pyld, rdflib) | R15-02 |

### B.3 Gate mapping (ADS-1 s.7.2)

| ADS-1 gate | LUSMID check | Note |
|---|---|---|
| G1 registry and licence | P1-LIC-01 | Registry part stays Airmid-only |
| G2 cell-level type, pattern and key checks | P1-DP-02, P1-DP-03 | ADS-1 G2 publishes type errors and key repeats below 0.1% of rows as warnings; P1-DP-02 fails on any. Before a Level 1 claim, a field with type errors stays `string` (the ADS-1 100%-parse rule), and key repeats are resolved or moved to `exclusions.csv`. The 0.1% tolerance stays an Airmid operational gate only |
| G3 frictionless validate | P1-DP-02 | |
| G4 mlcroissant validate and load | P1-CRS-01 | |
| G5 DCAT-AP SHACL | P1-CAT-01 | |
| G6 JSON-LD expansion | Part of P1-CRS-01 and P1-CAT-01 | |
| G7 schema diff | P1-VER-01 | |
| G8 quality thresholds | P1-QUA-02 (recomputation) is normative; ADS-1 thresholds stay Airmid operational warnings | |
| G9 manual landing-page checks | Outside the standard | |

### B.4 What must change (v1.9 or later, Steward's decision)

1. **Croissant `sdVersion`.** ADS-1 s.4.5 puts the ADS version (`1.0`) in `sdVersion`. LUSMID keeps `sdVersion` for the metadata version and moves the standard to `dct:conformsTo` [Croissant 1.1, RAI 1.0, LUSMID spec IRI], with the `lusmid:` prefix in `@context` (R5-15, R5-16).
2. **Descriptor.** `$schema` points to the LUSMID profile. Add the package block: `spec`, `level_claimed`, `profiles: ["lusmid:public-reference/0.1"]`, `record_class: public_reference`, `access: public`, `personal_data`, `regulatory_baseline`. Keep the existing `airmed` block. Rename `x_unit`, `x_currency`, `x_vocabulary`, `x_entity` to the `lusmid:` keys (aliases accepted with a warning throughout 0.x). List every file of a frozen release with bytes and sha256, generated from the hashes `catalog.json` already keeps.
3. **`catalog.json`** stays Airmid's simple API. `"standard": "ADS-1"` becomes `conforms_to` [LUSMID spec IRI] plus profile `public-reference`, labelled "Airmid profile". The same applies to `quality.json`.
4. **`quality.json` becomes LUSMID claims** labelled with the EMA DQF dimensions: completeness → extensiveness (completeness); validity, code validity and type conformance → coherence (conformance); uniqueness and exact duplicates → coherence (uniqueness), since the DQF places uniqueness under coherence; freshness → timeliness (currency); organisation-group coverage → extensiveness (coverage), as an Airmid extension. Each claim carries a target, evidence, `checked_at` and tool version. The ADS-1 `score.overall` mean stays an Airmid extra; the standard has no single grade.
5. **`provenance.json` gets a PROV structure:** the weekly run is the Activity; collectors and commits are code references; publishers are source Entities. Per resource, `record_status` is `derived_extract`, with the publisher endpoint as system of record. Free-text modification notes become the rationale. Transfer counts come from the release step (source rows = published + dropped). The transfer's `audit_trail_ref` names the collector's hash-bound run log as a pointer of kind `run_record` (R9-04), not `audit_trail_export`, which stays the kind for system audit trails.
6. **`exclusions.csv`** lists dropped exact duplicates by `airmid_row_id` with reason "exact duplicate" and the `table` column (R9-05), instead of only a count.
7. **Cards:** ADS-1 cards are generated from registry text with 11 sections. Map them onto the seven LUSMID headings (Summary to Motivation; Known limitations to Uses; Personal data to Composition; Licence and attribution to Distribution; Cite to Maintenance); the other ADS-1 sections may stay as extra sections (R11-01). Add author and reviewer roles and a "Not for" list for every dataset. ADS-1 hand-writes `uses_to_avoid` only for the top 15 datasets. Under R11-02, a card whose sections hold only generic template sentences, with no dataset-specific text written by a person, cannot claim Level 1 until that text is added. Add `rai:dataBiases`, `rai:dataSocialImpact` and `lusmid:syntheticDataStatus` `none` (with `rai:hasSyntheticData` false), plus the public-reference fields `source_category` ("publicly available dataset"), `rights_reservation` and `personal_data`.
8. **Parquet:** ADS-1 defers it to v1.9. Level 1 accepts CSV, so Airmid is not blocked, but Parquet is needed for fast one-line DuckDB and Hugging Face use. Ship it on Zenodo and Hugging Face only, as ADS-1 plans. Optional row-level `source_id`, `licence_id` and `retrieved_at` columns, as a MINOR change or in the Parquet and Hugging Face copies only (the Steward's choice).
9. **CI:** run `lusmid-validate` as an advisory step in the planned release-gate job, then make it blocking, as ADS-1 does with its own gates.
10. **Documentation:** publish `docs/standard/ADS-1.md` as "Airmid profile of LUSMID", not as a separate standard, so that two names do not compete and the "Airmid" name stays out of the standard.
11. **Dictionary:** regenerate `dictionary.csv` with the R5-31 columns in order. The ADS-1-only columns (`vocabulary_url`, `example`, `source_field`, `added_in`, `status`) stay in `data_dictionary.csv` as an Airmid extra.
12. **Frozen data deposit:** create a separate frozen data deposit (Zenodo or equivalent; the Steward's decision) before any Level 1 claim. The current concept DOI archives code only (B.1).
13. **Absolute `contentUrl` values:** public per-dataset `croissant.json` files use absolute `https://` `contentUrl` values. When mlcroissant 1.1.1 is given a Croissant file by URL it sets no base folder, so relative URLs would have no base (source reading of `Metadata.from_file`, chk 2026-12-07).
14. **DCAT publisher type and availability:** each package's `lusmid:dcat` block (5.8.3) gives the publisher type `PrivateIndividual(s)` and the planned availability `STABLE`, as chosen by the Steward and used in the reference example.

### B.5 What stays Airmid-only

`catalog.json`, the `org_groups` crosswalk (its rule of identifier-only matching with a stated basis and verified date can be cited as an informative pattern), `llms.txt`, the placement of the gate in the weekly release job, the G8 thresholds, the landing-page JSON-LD and the freshness alerts.

### B.6 Effort

About 3-6 working days after v1.8 ships, mostly reusing ADS-1 generators (estimate, no source).

---

## Annex C (informative): References

All URLs were checked on the date shown by the research for this draft unless marked otherwise. "Number only" means the document is cited by identifier and clause, never quoted or summarised.

### C.1 Normative references

See Clause 2.

### C.2 EU GMP, data integrity and regulatory status

| Reference | Status / date | URL | Checked |
|---|---|---|---|
| EudraLex Volume 4 | Page with latest item 3 Dec 2026 | https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en | 2026-12-06 |
| Consultation on Chapter 4, Annex 11, Annex 22 | 7 Jul-7 Oct 2025 | https://health.ec.europa.eu/consultations/stakeholders-consultation-eudralex-volume-4-good-manufacturing-practice-guidelines-chapter-4-annex_en | 2026-12-06 |
| EU GMP Annex 22 (AI) | Consultation draft, July 2025 | https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf | 2026-12-06 |
| Revised EU GMP Annex 11 | Consultation draft, July 2025 | https://health.ec.europa.eu/document/download/40231f18-e564-4043-94de-c031f813d38b_en?filename=mp_vol4_chap4_annex11_consultation_guideline_en.pdf | 2026-12-06 |
| Revised EU GMP Chapter 4 | Consultation draft, July 2025 | https://health.ec.europa.eu/document/download/fa336a6e-753b-46fc-b53b-9178bacd8878_en?filename=mp_vol4_chap4_consultation_guideline_en.pdf | 2026-12-06 |
| EU GMP Annex 11 | Revision January 2011, in operation 30 Jun 2011 | https://health.ec.europa.eu/system/files/2016-11/annex11_01-2011_en_0.pdf | 2026-12-06 |
| EU GMP Annex 1 | C(2022) 5938, 22 Aug 2022; operation 25 Aug 2023 (8.123: 25 Aug 2024) | https://health.ec.europa.eu/system/files/2022-08/20220825_gmp-an1_en_0.pdf | 2026-12-06 |
| HMA-EMA NDSG minutes, 16 Jun 2026 | EMA/143308/2026, dated 22 Jun 2026 | https://www.ema.europa.eu/en/documents/minutes/minutes-hma-ema-joint-network-data-steering-group-meeting-16-june-2026_en.pdf | 2026-12-06 |
| EMA Annex 22 workshop report | EMA/156789/2026, dated 30 Jun 2026 (workshop held 30 June and 1 July 2026) | https://www.ema.europa.eu/en/documents/report/report-multistakeholder-workshop-expert-contributions-artificial-intelligence-guidance-development-annex-22_en.pdf | 2026-12-06 |
| GMDP Inspectors Working Group 3-year work plan | Jan 2026-Dec 2028 | https://www.ema.europa.eu/en/documents/other/3-year-work-plan-inspectors-working-group_en.pdf | 2026-12-06 |
| HMA-EMA AI industry stakeholder group notes | EMA/40804/2026, meeting 4 Feb 2026 | https://www.ema.europa.eu/en/documents/minutes/summary-notes-meeting-hma-ema-group-focused-ai-industry-stakeholders-february-2026_en.pdf | 2026-12-06 |
| PIC/S news | Latest item 12 Nov 2026 | https://picscheme.org/en/news | 2026-12-06 |
| PIC/S PI 041-1 | In force 1 Jul 2021 | https://picscheme.org/docview/4234 | 2026-12-06 |
| MHRA GXP Data Integrity Guidance and Definitions | Rev. 1, March 2018 | https://assets.publishing.service.gov.uk/media/5aa2b9ede5274a3e391e37f3/MHRA_GxP_data_integrity_guide_March_edited_Final.pdf | 2026-12-06 |
| WHO TRS 1033 Annex 4 | 2021 | https://cdn.who.int/media/docs/default-source/medicines/norms-and-standards/guidelines/inspections/trs1033-annex4-guideline-on-data-integrity.pdf | 2026-12-06 |
| FDA Data Integrity and Compliance With Drug CGMP Q&A | Final, Dec 2018 | https://www.fda.gov/media/119267/download | 2026-12-06 |
| 21 CFR 11.10 | 1 Apr 2025 edition | https://www.govinfo.gov/content/pkg/CFR-2025-title21-vol1/xml/CFR-2025-title21-vol1-sec11-10.xml | 2026-12-06 |
| 21 CFR Parts 4, 11, 210 to 213, 600 to 680 and 1271 | eCFR, version of 11 Dec 2026 | https://www.ecfr.gov/current/title-21 | 2026-12-15 |
| HPRA presentation, QP Forum 2026 (adoption background only) | 12 May 2026 | https://www.tcd.ie/media/tcd/pharmacy/images/qp-forums/qp-forum-2026/presentations/9.3-HPRA-QA.pdf | 2026-12-06 |

### C.3 AI guidance and law

| Reference | Status / date | URL | Checked |
|---|---|---|---|
| EMA reflection paper on AI | EMA/CHMP/CVMP/83833/2023, CHMP 9 Sep 2024 | https://www.ema.europa.eu/en/documents/scientific-guideline/reflection-paper-use-artificial-intelligence-ai-medicinal-product-lifecycle_en.pdf | 2026-12-06 |
| EMA-FDA guiding principles of good AI practice | January 2026 | https://www.ema.europa.eu/en/documents/other/guiding-principles-good-ai-practice-drug-development_en.pdf | 2026-12-06 |
| EMA Data Quality Framework | EMA/326985/2023, 30 Oct 2023 | https://www.ema.europa.eu/en/documents/regulatory-procedural-guideline/data-quality-framework-eu-medicines-regulation_en.pdf | 2026-12-06 |
| EMA DQF landing page | RWD chapter 27 Mar 2026; ADR draft to 14 Dec 2026 | https://www.ema.europa.eu/en/about-us/how-we-work/data-regulation-big-data-other-sources/data-quality-framework-medicines-regulation | 2026-12-06 |
| FDA draft guidance on AI for regulatory decision-making | January 2025, draft | https://www.fda.gov/media/184830/download | 2026-12-06 |
| FDA guidance page for the above | Content current as of 6 Jan 2025 | https://www.fda.gov/regulatory-information/search-fda-guidance-documents/considerations-use-artificial-intelligence-support-regulatory-decision-making-drug-and-biological | 2026-12-06 |
| FDA discussion paper, AI in Drug Manufacturing | 2023 | https://www.fda.gov/media/165743/download | 2026-12-06 |
| FDA, Computer Software Assurance for Production and Quality Management System Software | Issued 3 Feb 2026 (supersedes 24 Sep 2025); device scope (CDRH/CBER); analogy only for EU drug GMP | https://www.fda.gov/media/188844/download | 2026-12-07 (PDF text read) |
| FDA warning letter 320-26-58 | 2 Apr 2026 | https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/purolea-cosmetics-lab-722591-04022026 | 2026-12-06 |
| EU AI Act, consolidated | 27 Jul 2026 version | https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng | 2026-12-15 (Articles 2, 4, 5, 6, 26, 43, 47, 50, 113 and Annex III) |
| GDPR, Regulation (EU) 2016/679 | OJ 4 May 2016; no amendment listed | https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng | 2026-12-15 (Articles 6, 9, 22, 28, 35 and 44 to 49) |
| Regulation (EU) 2026/1744 (Digital Omnibus on AI) | OJ 24 Jul 2026 | https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202601744 | 2026-12-06 |
| GPAI training-content summary template | July 2025 | https://digital-strategy.ec.europa.eu/en/faqs/template-general-purpose-ai-model-providers-summarise-their-training-content | 2026-12-06 |
| GPAI guidelines FAQ | July 2025 | https://digital-strategy.ec.europa.eu/en/faqs/guidelines-obligations-general-purpose-ai-providers | 2026-12-06 |
| Commission Implementing Regulation (EU) 2026/2098 (EHDS metadata) | 18 Sep 2026; applies 26 Mar 2029 | https://eur-lex.europa.eu/eli/reg_impl/2026/2098/oj/eng | 2026-12-06 |

### C.4 Standards and guides cited by number only

| Reference | Status | URL | Checked |
|---|---|---|---|
| ISO/IEC 42001:2023 | Edition 1, Dec 2023 | https://www.iso.org/standard/81230.html | 2026-12-06 |
| EN ISO/IEC 42001:2026 (BSI listing) | 31 Mar 2026 | https://knowledge.bsigroup.com/products/information-technology-artificial-intelligence-management-system-1 | 2026-12-06 |
| ISO/IEC 5259-1:2024 | July 2024 | https://www.iso.org/standard/81088.html | 2026-12-06 |
| ISO/IEC 5259-2:2024 (publisher preview; identification only, see FW.5) | Nov 2024 | https://assets.vde-verlag.de/iec-normen/preview-pdf/info_isoiec5259-2%7Bed1.0%7Den.pdf | 2026-12-06 |
| ISO/IEC 5259-3:2024 | July 2024 | https://webstore.iec.ch/en/publication/96734 | 2026-12-06 |
| ISO/IEC 5259-4:2024 | July 2024 | https://www.iso.org/standard/81093.html | 2026-12-06 |
| ISO/IEC 5259-5:2025 | Feb 2025 | https://webstore.iec.ch/en/publication/105605 | 2026-12-06 |
| ISO/IEC 8183:2023 (publisher preview; identification only, see FW.5) | July 2023 | https://assets.vde-verlag.de/iec-normen/preview-pdf/info_isoiec8183%7Bed1.0%7Den.pdf | 2026-12-06 |
| ISO/IEC 25012:2008 | Confirmed 2025 | https://www.iso.org/standard/35736.html | 2026-12-06 |
| ISO/IEC 25024:2015 | Confirmed 2022 | https://www.iso.org/standard/35749.html | 2026-12-06 |
| ISO 8000-120:2016 | Confirmed 2021 | https://www.iso.org/standard/62393.html | 2026-12-06 |
| ISO copyright; ISO OBP terms | OBP terms 18 Sep 2026 | https://www.iso.org/copyright.html ; https://www.iso.org/home/store/iso-obp-terms.html | 2026-12-06 |
| ISA-95 / ISA-88 pages (IEC 62264 / IEC 61512) | ISA-95.00.01-2025 | https://www.isa.org/standards/isa-95-series-of-standards ; https://www.isa.org/standards/isa-88-series-of-standards | 2026-12-06 |
| ISPE GAMP Guide: Artificial Intelligence | July 2025 | https://ispe.org/publications/guidance-documents/gamp-guide-artificial-intelligence | 2026-12-06 |
| GAMP AI Guide table of contents (identification only, see FW.5) | 2025 | https://ispewebassets.org/files/publications/guidance-documents/2025-TOC/GAMP_Guide-AI_TOC.pdf | 2026-12-06 |
| ASTM E3077-25 | 23 May 2025 | https://store.astm.org/e3077-25.html | 2026-12-06 |
| CEN-CENELEC JTC 21 renumbering (EN 18229-1) | 18 Nov 2026 | https://jtc21.eu/new-numbers-and-titles-for-european-ai-standards-reveal-a-clearer-architecture/ | 2026-12-06 |
| DIN project JT021037 (prEN 18229-1) | Started 5 Sep 2024 | https://www.din.de/en/getting-involved/standards-committees/nia/projects/wdc-proj:din21:382610989 | 2026-12-06 |
| EN 18286:2026 in the OJ | 15 Oct 2026 | https://www.cencenelec.eu/news-events/news/2026/en-in-the-spotlight/2026-10-15-en-18286-2026-published-in-ojeu/ | 2026-12-06 |
| CEN-CENELEC Guide 29 | Ed. 3, March 2024 | https://boss.cen.eu/media/Guides/CEN-CLC/cenclcguide29.pdf | 2026-12-06 |
| NSAI, getting started with standards | Undated page | https://www.nsai.ie/standards/standards-innovation/get-started/ | 2026-12-06 |

### C.5 Data and ML metadata standards and tools

| Reference | Status / date | URL | Checked |
|---|---|---|---|
| Croissant 1.1 | 2026-01-29 | https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html | 2026-12-06 |
| Croissant RAI 1.0 | 2024-03-06 | https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html | 2026-12-06 |
| GeoCroissant 1.0 | 2026-01-29 | https://docs.mlcommons.org/croissant/docs/croissant-geo-spec.html | 2026-12-06 |
| Croissant repository (licences) | Releases to v1.1.1 (2026-10-05) | https://github.com/mlcommons/croissant | 2026-12-06 |
| Croissant Tasks extension | main branch | https://github.com/mlcommons/croissant/tree/main/tasks | 2026-12-06 |
| mlcroissant | 1.1.1, 2026-10-05 | https://pypi.org/project/mlcroissant/ | 2026-12-06 |
| NeurIPS 2026 dataset hosting guidelines | 2026 cycle | https://neurips.cc/Conferences/2026/EvaluationsDatasetsHosting | 2026-12-06 |
| Data Package v2 extensions | Page updated 2026-08-25 | https://datapackage.org/standard/extensions/ | 2026-12-06 |
| Data Package v2 / Table Schema v2 | v2.0 | https://datapackage.org/standard/data-package/ ; https://datapackage.org/standard/table-schema/ | 2026-11-21 |
| Data Package governance | Updated 2026-08-25 | https://datapackage.org/overview/governance/ | 2026-12-06 |
| DCAT-AP 3.0.1 | 2025-10-27 | https://semiceu.github.io/DCAT-AP/releases/3.0.1/ | 2026-12-06 |
| HealthDCAT-AP Release 8 | Commission draft, 2026-05 | https://data.health.europa.eu/healthdcat-ap/releases/release-8/ | 2026-12-06 |
| W3C PROV-O | 2013-04-30 | https://www.w3.org/TR/prov-o/ | 2026-12-06 |
| W3C DQV | 2016-12-15 | https://www.w3.org/TR/vocab-dqv/ | 2026-12-06 |
| ODCS repository | v3.2.0, 2026-09-08 | https://github.com/bitol-io/open-data-contract-standard | 2026-12-06 |
| ODCS custom properties (v3.2.0) | 2026-09-08 | https://raw.githubusercontent.com/bitol-io/open-data-contract-standard/v3.2.0/docs/custom-other-properties.md | 2026-12-06 |
| ODCS changelog | Current | https://bitol-io.github.io/open-data-contract-standard/latest/changelog | 2026-12-06 |
| datacontract-cli | 1.2.12, 2026-12-03 | https://pypi.org/project/datacontract-cli/ | 2026-12-06 |
| OpenLineage facets | Spec 1.55.0 | https://openlineage.io/docs/spec/facets/ | 2026-12-06 |
| OASIS Data Provenance Metadata v1.0 CSD01 | Draft, 2026-05-07 | https://docs.oasis-open.org/dps/prov-meta/v1.0/csd01/prov-meta-v1.0-csd01.md | 2026-12-06 |
| D&TA Data Provenance Standards | v1.0.0, CC BY-SA 4.0 | https://github.com/Data-and-Trust-Alliance/DPS | 2026-12-06 |
| Hugging Face dataset card | main branch | https://raw.githubusercontent.com/huggingface/hub-docs/main/datasetcard.md | 2026-12-06 |
| Hugging Face Croissant generation | Current docs | https://huggingface.co/docs/dataset-viewer/croissant | 2026-12-06 |
| Hugging Face libraries; datasets loading | Current docs | https://huggingface.co/docs/hub/datasets-libraries ; https://huggingface.co/docs/datasets/loading | 2026-12-06 |
| Datasheets for Datasets | CACM 64(12), 2021 | https://cacm.acm.org/research/datasheets-for-datasets/ | 2026-12-06 |
| DuckDB 2.0 HTTPS docs; 2.0.0 announcement | 21 Oct 2026 | https://duckdb.org/docs/2.0/core_extensions/httpfs/https.html ; https://duckdb.org/2026/10/21/announcing-duckdb-200 | 2026-12-06 |
| rOpenSci frictionless | Current | https://docs.ropensci.org/frictionless/ | 2026-12-06 |
| Collibra data contracts | Current docs | https://productresources.collibra.com/docs/collibra/latest/Content/DataProducts/co_data-contract.htm | 2026-12-06 |
| DataHub ODCS source | Current docs | https://docs.datahub.com/docs/generated/ingestion/sources/odcs | 2026-12-06 |
| Microsoft Fabric data agent MCP server | 2026-09-03 | https://learn.microsoft.com/en-us/fabric/data-science/data-agent-mcp-server | 2026-12-06 |
| Snowflake-managed MCP server | Current docs | https://docs.snowflake.com/en/user-guide/snowflake-cortex/cortex-agents-mcp | 2026-12-06 |
| Databricks managed MCP | Updated 2026-12-02 | https://docs.databricks.com/aws/en/agents/mcp-tools/built-in-mcp-services | 2026-12-06 |
| MCP specification 2026-07-28 (basic; tools) | 2026-07-28 | https://modelcontextprotocol.io/specification/2026-07-28/basic/index ; https://modelcontextprotocol.io/specification/2026-07-28/server/tools | 2026-12-06 |
| MCP SEP guidelines | Current | https://modelcontextprotocol.io/community/sep-guidelines | 2026-12-06 |
| AAIF post on MCP release and deprecation policy | 2026-07-28 | https://aaif.io/blog/mcp-graduates-to-enterprise-infrastructure-stateless-architecture-formal-governance-and-security | 2026-12-06 |
| IETF AIPREF vocabulary | draft -08, Sep 2026 | https://www.ietf.org/archive/id/draft-ietf-aipref-vocab-08.html | 2026-12-06 |
| Data Provenance Initiative audit | arXiv 2310.16787 | https://arxiv.org/abs/2310.16787 | 2026-12-06 |
| w3id.org | Current | https://w3id.org/ | 2026-12-06 |

### C.6 Pharma data ecosystem

| Reference | Status / date | URL | Checked |
|---|---|---|---|
| HL7 FHIR Pharmaceutical Quality (Industry) IG | v1.0.0 STU1, 2024-05-08 | https://hl7.org/fhir/uv/pharm-quality/ | 2026-12-06 |
| Allotrope ASM licence label (GitLab API) | Repo created 2023-01-19 | https://gitlab.com/api/v4/projects/42714196?license=true | 2026-12-06 |
| allotropy | 0.1.152, 2026-11-07 | https://pypi.org/project/allotropy/ ; https://github.com/Benchling-Open-Source/allotropy | 2026-12-06 |
| MESA B2MML-BatchML | Repository | https://github.com/MESAInternational/B2MML-BatchML | 2026-12-06 |
| OPC UA for ISA-95 Part 4: Job Control (OPC 10031-4) | 2.0.0 | https://reference.opcfoundation.org/specs/OPC-10031-4 (the earlier link https://reference.opcfoundation.org/ISA95JOBCONTROL no longer resolves) | 2026-12-11 |
| OPC Foundation, LADS with Allotrope | 2025-05-14 | https://opcfoundation.org/news/press-releases/breakthrough-in-smarter-labs-spectaris-lads-showcases-integration-of-opc-ua-with-allotrope-standards/ | 2026-12-06 |
| ISPE Pharma 4.0 OPC UA concept paper | 2024-02-01 | https://ispe.org/pharmaceutical-engineering/white-papers/process-events-life-science-industry-information-model-concept-opc-ua | 2026-12-06 |
| GS1 EPCIS | 2.0, June 2022 | https://ref.gs1.org/standards/epcis | 2026-12-06 |
| EMA SPOR / PMS | Page updated 2026-06-12 | https://www.ema.europa.eu/en/human-regulatory-overview/research-development/data-medicines-iso-idmp-standards-overview/substance-product-organisation-referential-spor-master-data/substance-product-data-management-services | 2026-12-06 |
| FDA GSRS | Current as of 2026-09-29 | https://www.fda.gov/industry/fda-data-standards-advisory-board/fdas-global-substance-registration-system | 2026-12-06 |
| Pistoia IDMP Ontology | Project page | https://pistoiaalliance.org/project/idmp-o/ | 2026-12-06 |
| Pistoia CMC Process Ontology | Project page | https://pistoiaalliance.org/project/cmc-process-ontology/ | 2026-12-06 |
| OAGi/NIIMBL biopharma ontologies | 2025-11-19 | https://oagi.org/blogs/oagi-news-and-articles/oagi-and-niimbl-announce-release-of-biopharmaceutical-manufacturing-ontologies-to-advance-interoperability-and-analytics | 2026-12-06 |
| NIST data infrastructure for biomanufacturing | Updated 2026-11-10 | https://www.nist.gov/programs-projects/data-infrastructure-biomanufacturing | 2026-12-06 |
| Airmid Zenodo concept DOI record (software) | Record 24892561, v1.8.1, 6 Dec 2026, EUPL-1.2 | https://zenodo.org/api/records/23336432 | 2026-12-07 |
| OpenLineage naming specification | Current | https://openlineage.io/docs/spec/naming/ | 2026-12-07 |
| Semantic Versioning 2.0.0 | Item 10 | https://semver.org/ | 2026-12-07 |

### C.7 Governance, licensing and naming

| Reference | URL | Checked |
|---|---|---|
| Apache License 2.0 | https://www.apache.org/licenses/LICENSE-2.0 | 2026-12-06 |
| Community Specification License (README; 01-community-specification-license-v1.md s.2.1) | https://github.com/CommunitySpecification/Community_Specification | 2026-12-07 |
| Joint Development Foundation | https://jointdevelopment.org/ | 2026-12-06 |
| LF Projects trademark policy | https://lfprojects.org/policies/trademark-policy/ | 2026-12-06 |
| Bitol TSC | https://github.com/bitol-io/tsc | 2026-12-06 |
| Certified Kubernetes conformance | https://github.com/cncf/k8s-conformance | 2026-12-06 |
| OpenSSF Best Practices criteria | https://www.bestpractices.dev/en/criteria | 2026-12-06 |
| CDISC rules engine (CORE) | https://github.com/cdisc-org/cdisc-rules-engine | 2026-12-06 |
| Ó Dónaill dictionary, "lusmid" (name clearance: no headword "lusmid" found) | https://www.teanglann.ie/en/fgb/lusmid (link no longer resolves, chk 2026-12-11) | 2026-12-11 |

### C.8 Local material

Withdrawn in 0.1: local working material is not part of this text.

### C.9 Sources added in the 0.1 rewrite

Sources that the rewritten clauses cite and that C.2 to C.7 did not list. Each is cited where it is used, with the same date.

| Reference | Status / date | URL | Checked |
|---|---|---|---|
| RFC 7493, The I-JSON Message Format (s.2.1-2.3) | IETF RFC | https://www.rfc-editor.org/rfc/rfc7493.html | 2026-12-11 |
| RFC 8259, JSON (s.8.1, no byte-order mark) | IETF RFC | https://www.rfc-editor.org/rfc/rfc8259.html#section-8.1 | 2026-12-11 |
| Data Package v2, Data Resource (unique resource names) | v2.0 | https://datapackage.org/standard/data-resource/ | 2026-12-11 |
| Data Package profiles 2.0 (JSON Schema files) | v2.0 | https://datapackage.org/profiles/2.0/datapackage.json ; https://datapackage.org/profiles/2.0/tableschema.json (the folder link https://datapackage.org/profiles/2.0/ no longer resolves) | 2026-12-11 |
| DCAT-AP 3.0.1 SHACL `shapes.ttl` | 3.0.1 | https://semiceu.github.io/DCAT-AP/releases/3.0.1/html/shacl/shapes.ttl | 2026-12-09 |
| ODCS JSON Schema, tag v3.2.0 | v3.2.0 | https://raw.githubusercontent.com/bitol-io/open-data-contract-standard/v3.2.0/schema/odcs-json-schema-v3.2.0.json | 2026-12-09 |
| datacontract-cli 1.2.12 package metadata | 1.2.12 | https://pypi.org/pypi/datacontract-cli/1.2.12/json | 2026-12-07 |
| pySHACL 0.40.2 package metadata | 0.40.2 | https://pypi.org/pypi/pyshacl/0.40.2/json | 2026-12-07 |
| EudraLex Volume 4, re-checked for Annex G | No Annex 22 listed; annexes up to Annex 21; latest annex change listed: Annex 19, applicable 24 Sep 2026; the page's general news panel shows items to 10 Dec 2026 | https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en | 2026-12-11 |
| Annex 22, revised Chapter 4 and revised Annex 11 consultation drafts, full texts re-read for Annex G and R6-25 to R6-25e | July 2025 drafts (URLs in C.2) | see C.2 | 2026-12-11 |
| GMP/GDP Inspectors Working Group three-year work plan, January 2026 to December 2028 (Annex 22 target date Q4 2026) | 2026 | https://www.ema.europa.eu/en/documents/other/3-year-work-plan-inspectors-working-group_en.pdf | 2026-12-11 |
| EMA news | Items to 7 Dec 2026; no Annex 22 item | https://www.ema.europa.eu/en/news | 2026-12-11 |
| PIC/S news | Items to 12 Nov 2026; no Annex 22 item | https://picscheme.org/en/news | 2026-12-11 |
| Apache Parquet file format | Current | https://parquet.apache.org/docs/file-format/ | 2026-12-11 |

---

## Annex D (informative): Inspector question map

This map is informative and stays out of any future CWA text. The 28 questions are the Steward's own list of evidence questions an inspector might ask, not taken from any regulator. Clause numbers refer to the July 2025 drafts unless marked 2011. Abbreviations: A22 = Annex 22 draft; A11 = Annex 11 draft; Ch4 = Chapter 4 draft; PI 041 = PIC/S PI 041-1; FDA Q&A = FDA 2018 data-integrity Q&A.

**Two uses.**

- **Report (built).** The report's `attested_inspector_questions` (R15-08) lists the questions whose evidence rests on a pointer with the status "attested, not resolvable offline" (R15-10). A question is listed when such a pointer is cited from an artefact path in the last column, or is of a pointer kind in that column. A citing location matches when it contains the path given: P1-REF-01 records locations as `<file>#<key path>` for `*_ref` keys and `<file>.<key path>` for pointer objects. The last column is the mapping of the 0.1 reference build; this table is now its source, and a change here is a change of R15-08 behaviour. Questions with "—" in the last column are never listed.
- **Evidence index (planned).** `lusmid index` (15.2, planned) is to print, for each question, two columns: **Package check** (what LUSMID checked: schema, presence or hash) and **QMS evidence status** (resolved, mismatch, format-only or attested; not verified by LUSMID), plus the QMS references. It is never to print "pass" on a row whose question concerns validation, review or approval.

| Q | Question | Evidence artefacts | Checks | Attested pointer: cited from (path) / of kind | Basis |
|---|---|---|---|---|---|
| Q01 | Where is the evidence of which exact data trained, tuned and tested model X? | `evidence/model_bindings.csv`, descriptor hashes | P1-HASH-01, P3-BND-01 | — | A22 10.2; A11 17.2; PI 041 9.4 |
| Q02 | Where is the evidence that the intended use, with its sample space, was approved before testing? | `evidence/intended_use.json` (criticality, model class and model family; Annex G) | P3-INT-01, P3-INT-02, P3-INT-03, P3-INT-04, P3-INT-05 | `evidence/intended_use.json` | A22 1, 3.1 |
| Q03 | Where is the evidence of which subgroups exist and how each is covered? | subgroup columns (`lusmid:subgroup`), `quality.json` coverage | P3-SUB-01, P3-SPL-04, P3-COV-01 | — | A22 3.2, 4.2, 5.1-5.2 |
| Q04 | Where is the evidence of the data criticality and risk decisions? | governance block | P2-GOV-01, P2-REC-01 (scope-decision pointer) | `lusmid.governance` | Ch4 4.13; PI 041 5.4-5.5 |
| Q05 | Where is the evidence of data ownership and of the accountable regulated user? | governance block | P2-GOV-01 | `lusmid.governance` | Ch4 4.15, 4.24; A22 2.2 |
| Q06 | Where is the evidence of the source system's validated state? | `provenance.json` `validated_state_ref` (`gmp_record`) | P1-PRV-01 (pointer present; the validation itself is not verified) | kind `validation_report` | A11 10.2-10.3 |
| Q07 | Where is the evidence that each record is attributable, timestamped, unit-explicit and tied to a batch or material? | ALCOA+ role map (`lusmid:alcoaMap`) | P2-ALC-01, P2-ALC-02, P2-ALC-03, P2-ALC-04, P1-UNIT-01 | — | FDA Q&A; MHRA 6.3; A11 12.2 |
| Q08 | Where is the evidence of what is raw and what is derived, and of how processing can be reconstructed? | `provenance.json` activities, field origins | P1-LIN-01, P1-LIN-02 | `provenance.json` activities | Ch4 4.12, 4.27; MHRA 6.9; WHO 9.5 |
| Q09 | Where is the evidence of whether this is the original, a true copy or an extract, and of the original medium? | `lusmid:recordStatus`, `lusmid:originalMedium`, `lusmid:systemOfRecord` | P2-REC-01, P2-PII-02, P2-HYB-01 | `lusmid:systemOfRecord`, `lusmid:trueCopyProcedure`; kind `true_copy_procedure` | PI 041 7.7, 9.10; MHRA 6.7; Ch4 4.82-4.85 |
| Q10 | Where is the evidence that the transfer was verified, including a source-verification sample? | `provenance.json` transfer; source-verification record | P1-XFR-01, P2-MAN-01, P2-SDV-01 | `provenance.json` transfer; kind `verification_record` | A11 (2011) 4.8; PI 041 9.4; WHO 9.6 |
| Q11 | Where is the evidence of the audit trail and of its review? | `evidence/audit_trail_refs.json` | P2-AUD-01 | `evidence/audit_trail_refs.json`; kind `audit_trail_export` | A11 12; 21 CFR 11.10(e) |
| Q12 | Where is the evidence that pre-processing was pre-specified? | `evidence/preprocessing.json` | P3-PRE-01 | `evidence/preprocessing.json` | A22 5.4 |
| Q13 | Where is the evidence of what was excluded, why, and where it is retained? | `exclusions.csv`, `evidence/retained_records.csv` | P1-EXC-01 | `exclusions.csv` | A22 5.5; MHRA 6.10 |
| Q14 | Where is the evidence of how labels were verified? | `evidence/labels.json` | P3-LAB-01 | `evidence/labels.json` | A22 5.3 |
| Q15 | Where is the evidence of whether any data or labels are synthetic? | `is_synthetic`, `_synthetic` resources, `synthetic` activity block | P3-SYN-01, P3-SYN-02, P3-SYN-03 | — | A22 5.6 |
| Q16 | Is there evidence of independence of records (splits) and of access (module C only)? | `evidence/split.json`, `evidence/splits.csv` | P3-SPL-01, P3-SPL-02, P3-SPL-03, P3-LEAK-01 (within one package), P3C-SEP-01 (custody run) | `evidence/split.json` | A22 6.1, 6.4 |
| Q17 | Where is the evidence of who could access the test set and that no copies exist? | `evidence/custody.json` | P3C-CUS-01 | `evidence/custody.json` | A22 6.2 |
| Q18 | Where is the evidence of how often the test set was used, and for what? | `evidence/test_usage_log.csv` (module C), `evidence/test_events.csv` (without module C) | P3C-LOG-01, P3-USE-01 | — | A22 6.3 |
| Q19 | Where is the evidence of staff independence? | `evidence/custody.json` | P3C-IND-01 | `evidence/custody.json` | A22 6.5 |
| Q20 | Where is the evidence that the test plan was approved and bound to this exact data? | `evidence/test_plan_ref.json` | P3C-TPL-01 | `evidence/test_plan_ref.json`; kind `test_plan` | A22 7.2 |
| Q21 | Where is the evidence of the baseline of the replaced process? | `evidence/test_plan_ref.json` | P3C-TPL-02 | `evidence/test_plan_ref.json` | A22 4.3 |
| Q22 | Where is the evidence that confidence and attribution were recorded per prediction during testing? | `evidence/predictions.parquet` | P3C-PRD-01 | — | A22 8-9 |
| Q23 | Where is the evidence of how drift is monitored? | `evidence/monitoring_baseline.json` | P3-MON-01 (presence only in 0.1) | `evidence/monitoring_baseline.json` | A22 10.3-10.4 |
| Q24 | Where is the evidence of what triggers a retest? | `evidence/change_triggers.json` | P3C-CHG-01 | `evidence/change_triggers.json` | A22 10.1-10.2 |
| Q25 | Where is the evidence that human-in-the-loop decisions are recorded? | `evidence/hitl_log.parquet` | P3-HIT-01 | — | A22 10.5 |
| Q26 | Where is the evidence of retention and restore? | `evidence/retention.json`, `evidence/retention_inputs.csv` | P2-RET-01, P3C-RET-01 | `evidence/retention.json` | A22 7.4; Ch4 4.77-4.78; A11 16-17 |
| Q27 | Where is the evidence of the supplier's documentation and its review? | `evidence/supplier_evidence.json` | P3C-SUP-01 | `evidence/supplier_evidence.json` | A22 2.2; A11 7 |
| Q28 | For images: where is the evidence of camera, lighting, unit and original format? | draft vi-images profile | (draft) | — | Ch4 4.7-4.8; WHO 9.2; Annex 1 8.32-8.33 |

`provenance.json` activities matches both `provenance.json#activities` and `provenance.json.activities`; `provenance.json` transfer likewise. A pointer of kind `run_record` (R9-04) cited from the transfer is listed under Q10 by its location.

---

## Annex E (informative): Editor's notes, open issues and consultation questions

Editor's notes in the clauses point here. E.6 lists the issues still open in 0.1; E.7 lists what is proposed for 0.2. Code changes that the text already assumes are listed in a companion document (not published), not here. Item numbers in E.1, E.4, E.6 and E.7 are stable: an item that is settled is removed and its number is not reused.

### E.1 Decisions taken while drafting

2. **Canonical hash and circularity.** Views carry the canonical hash, and the descriptor lists every file with its hash. To break the circle, R5-08 excludes the `bytes` and `hash` of view resources and the `package_hash` field from the hashed form, and validator outputs are not listed at all (R5-03). R5-08 defines the sealed hash of a sealed test package in the same way. R5-05 writes the hash as `sha256:<64 lowercase hex>`; this is the Data Package v2 form, in which the algorithm name in lower case comes before the value ([Data Resource](https://datapackage.org/standard/data-resource/), chk 2026-12-15).
3. **Wording lint and legitimate GMP terms.** A plain ban on "approved" or "certification" would flag normal QMS language ("QP certification", "SME approval", `approved_at`). R15-12 adds a versioned allow-list. The translation list (R15-11) also catches "conforme", which in French, Italian and Spanish can mean simply "conforming"; consultees are asked whether claims such as "conforme à LUSMID niveau 2" should be allowed.
4. **System-generated records.** R6-08 lets a system service account stand in as `actor` for automatically generated records (for example historian tags), because P2-ALC-01 would otherwise force every such row into `exclusions.csv`. Since 7 December 2026 it needs evidence that no human entry or edit path exists (P2-ALC-05), so that records entered by people under shared logins cannot be relabelled as system-generated. This was not in the design and is offered for consultation.
5. **ISO code lists in Clause 2.** Only free-to-read texts are normative references, yet currency, country and language codes come from ISO standards. Clause 2 relies on the code values only. Consultees are asked whether this is acceptable or whether an alternative free source should be named.
6. **Precision and qualified results.** R7-06 (keep source precision; keep qualified text such as `<LOQ` with a parsed copy) was added while drafting, because QC data commonly carry such results. It is a SHOULD pending consultation.
7. **Lint scope at Level 1.** P1-LNT-01 applies from Level 1 so that wording discipline starts at the entry level.
8. **FileSet hashing.** R5-37 binds large image or spectra collections through a hashed index table instead of listing every file in the descriptor, to keep descriptors manageable.
9. **Decisions taken by the Steward on 11 December 2026.** The text follows these decisions even where the 0.1 reference build still lags (Annex F, "code lag"):

| Decision | Where in the text |
|---|---|
| Level 3 provisional: `level_confirmed` at most 2, `level3` advisory block | R4-17, 15.5 |
| QMS master only for `gmp_record` `in_gmp`; otherwise a hash-bound published record may be cited | R4-16, R6-13 |
| Published master checked for form only, W | R4-16, P3-DEC-01 |
| Non-critical use: any Level 3 item may be n/a with a justification | R4-16, R4-09 |
| Pointer kind `run_record` for a `public_reference` transfer | 5.7, R9-04 |
| Monitoring baseline: presence only in 0.1 | R6-36, P3-MON-01 |
| Croissant splits at Level 3 | R5-20c |
| No test manifest in the development package; comparison in the custody run; P3-LEAK-01 there not-run and non-blocking | R6-32, R6-43, R4-18 |
| `hitl_log.parquet` and `predictions.parquet`: at least one row, typed columns | R6-38, R6-47 |
| Folder names left out of `report_content_sha256` | R15-08a, R6-14 |
| Live copy keeps its level, with a note | R4-04 |
| Identical development and test records always E | R6-43 |
| A model is the pair (`model_id`, `model_version`) in module C | 6.14, R6-45, R6-47 |
| Model rules fail-safe: P3-INT-03 is E; P3-INT-04 and P3-INT-05; the human-in-the-loop rule applies to probabilistic models too | R6-25 to R6-25e, Annex G |
| A use may list several model components, each with family, class and role (`decision` or `assist`); in a critical use every `decision` component is `static_deterministic`, and a probabilistic or generative `assist` component needs human in the loop; a missing role counts as `decision` | R6-25, R6-25a to R6-25d, Annex G |
| A `gmp_record` package can reach Level 1 without a QMS index: P2-REC-01 then reports the scope-decision pointer format-only and warns | 4.4, R6-10, R15-10a |

### E.2 Still to test

- Whether mlcroissant 1.1.1 keeps `lusmid:` properties (reading of its source suggests unknown properties are kept: [base_node.py](https://github.com/mlcommons/croissant/blob/main/python/mlcroissant/mlcroissant/_src/structure_graph/base_node.py), chk 2026-12-06), accepts a third `conformsTo` IRI, and accepts internal or relative `contentUrl` values. Fallback: `sc:additionalProperty`.
- Whether a FileSet `includes` value of `<folder>/*` (R5-20a) matches files in nested subfolders when mlcroissant reads it.
- Whether frictionless-py validates Parquet resources fully. Fallback: pyarrow against the Table Schema.
- What Hugging Face does with unknown YAML keys in dataset cards.
- Behaviour of the DCAT-AP 3.0.1 SHACL shapes on `NON_PUBLIC` datasets with internal URLs, and whether the vocabularies that `imports.ttl` imports can be stored for offline runs.
- A CSV file with two byte-order marks (R5-01b allows one): readers keep the second in the first column name.

### E.3 Inputs not yet verified

Readers should not rely on these points.

- ISO/IEC 42001 Annex A.7 wording (licensed copy needed).
- EN 18229-1 stage, content and its relation to prEN 18284. Neither the JTC 21 post nor the DIN project page answered this on 15 December 2026.
- ASTM's reported bar on AI use of its standards (seen only in a search snippet).
- Every draft clause number in Annex A, against the final texts when they appear.
- The status of Annex 22, which can change at any time: on 15 December 2026 it was still the July 2025 consultation draft (0.3).
- ADS-1 Wikidata property numbers (R8-04). Wikidata gives the NACE Rev. 2 property as P4496, with the forms `A` to `U`, `dd`, `dd.d` and `dd.dd` ([P4496](https://www.wikidata.org/wiki/Property:P4496), chk 2026-12-15).
- Pages that refused automated checks on 11 December 2026, to be read in a browser: EUR-Lex (Regulation (EU) 2026/2098; the AI Act was read in a browser on 15 December 2026), the iso.org pages (prices, OBP terms), CACM, EUIPO and two PyPI project pages. The RFC 8785 number rule was re-read on 15 December 2026 (section 3.1: IEEE 754 double precision). The content of the other Clause 2 references was not re-read.
- Every ISO/IEC and ISPE clause number (8.7, 10.2, A35-A38), to be set by a person from a licensed copy (FW.5).
- Whether the HMA-EMA NDSG workplan 2026-2028 names standards development organisations (its PDF link returned 404 on 7 and 15 December 2026).
- The open format for a detached signature over the package hash (R5-38), to be chosen after evaluation.
- The exact pyld version for the validator lock file (R15-02).
- The DCAT-AP 3.0.1 shape set. Resolved for 0.1: P1-CAT-01 runs a stored copy of `releases/3.0.1/html/shacl/shapes.ttl` with 5 links patched (R5-27a). For reference, the release page's validation section links `releases/3.0.1/html/shacl/` (`shapes.ttl`, `range.ttl`, `shapes_recommended.ttl`, `mdr-vocabularies.shape.ttl`, `imports.ttl`, `mdr_imports.ttl`, `deprecateduris.ttl`), while `releases/3.0.1/shacl/` holds `dcat-ap-SHACL.ttl` and `ranges.ttl` ([release page](https://semiceu.github.io/DCAT-AP/releases/3.0.1/); [GitHub listing](https://api.github.com/repos/SEMICeu/DCAT-AP/contents/releases/3.0.1/html/shacl); both chk 2026-12-07). `mdr-vocabularies.shape.ttl` and the EU Licences table are stored but the shape is not yet run (8.7).
- The ISO 4217 list. Resolved for 0.1: derived from the published lists and pinned with their sha256. Units are checked against the stored UCUM essence file (8.4).
- The trade-mark position of the name LUSMID. It has not been legally cleared.

### E.4 Questions for consultees

1. Are three levels plus module C the right granularity? (Since 7 December 2026, R4-16 makes Level 3 lighter for non-critical uses; is that enough, or should Level 3 be split formally?)
2. Is enforcing the SME-declared `min_test_n` per subgroup (P3-SPL-04) workable, given that statistical adequacy stays with the SME?
3. Is the proposed retention default for AI test evidence (6.9) reasonable as a starting point for QA review?
4. Is per-record subgroup tagging practical for TB-scale historian and PAT tables, or should subgroup membership be allowed at batch or file level?
5. Which shared starter code lists (defect classes, deviation categories, storage conditions) should the steering group write first?
6. Should the vocabulary keep ALCOA+ and ALCOA++ together until the final texts settle the term?
7. Is declared sampling in lakehouse pushdown mode acceptable evidence for Level 2, and under what conditions?
8. Does the two-layer evidence model (package-carried versus QMS-held) match how QA teams want to present evidence to inspectors?
9. Should the sponsor-CDMO exchange package (R4-08) become a named profile?
10. Is the wording lint's starter translation list right for your language?
11. Should the human-in-the-loop rule that the Annex 22 draft (s.1) gives for generative models in non-critical use also apply to probabilistic models in non-critical use, as R6-25c does?
12. Is the source-verification sample (R9-04a) proportionate, and what sample-size basis would QA accept?
13. May the person who approves a record (`approved_by`) be the person who did the work (`actor`)? 0.1 does not compare them (R6-06a).
14. Should a change of unit or currency be classed as MAJOR? 0.1 reports it as "not classified" with a warning, for a person to decide (R14-05).
15. Is a failing result the right reading of the Annex 22 draft's "should not be used in critical GMP applications" for a data standard (R6-25a, P3-INT-03)?
16. Are the nine model families of Table 6.13.1-A the right grouping, and should `rule_based` be declarable at Level 3 at all (R6-25d)?
17. Should `independent_multi_expert` labelling require at least two labellers (R6-33)?
18. In a critical use, LUSMID accepts a probabilistic or generative component that only assists (drafts, ranks or flags) under human in the loop, while every component that decides is static and deterministic (R6-25a). Is that an acceptable reading of the Annex 22 draft's "should not be used in critical GMP applications"?

### E.5 Changes in the review fix round (7 December 2026)

This change log moved to the Steward's change records (companion document, not yet published).

### E.6 Open issues in 0.1

**Conformance, levels and report**

| # | Issue | Where |
|---|---|---|
| 1 | A build that does not implement every check of a level never confirms it (R4-01a). This is intended; clause 15 should say so for third-party validators that implement only some checks. | R4-01a, 15 |
| 2 | What the badge of a live copy shows, given that its claim refers to the latest frozen version. | R4-04, R4-13 |
| 3 | A Level 3 claim whose advice fails while Level 2 holds exits 1, as a Level 2 downgrade does; a CI gate must read `level3.would_confirm` to tell them apart. | R15-06 |
| 4 | A custody-run report is written into the development package folder by default, and a later run replaces it. Consider requiring `--out` outside the package, as for `--verify-release`. | 15.2 |
| 5 | A pending card (R11-03a) fails as before. Should a pending card outside `gmp_record` pass with a warning? Steward decision. | R11-03a |
| 7 | Resolved (15 December 2026): the Steward reviewed the cards of the fictional module C package set example. | Annex B.1 |

**Metadata and views**

| # | Issue | Where |
|---|---|---|
| 8 | The allowed media-type list (`media_types.json`) is marked DRAFT in the build; `.spc` maps to `application/octet-stream` and `.mzml` to `application/xml`. | 4.4, P1-FMT-01 |
| 9 | P1-CRS-03 matches distributions to tables by `contentUrl`, P1-CRS-01 by `name`; a FileObject with a URL `contentUrl` is not checked for licence placement. The two checks should map the same way. | R5-18, R5-20 |
| 11 | The licence object in the profile allows a `resources` array that no code reads and the text does not define. Drop or define it. | 5.4 |
| 12 | R5-36: when some anchors resolve and one has no metadata, P1-SNAP-01 reports findings and notes the unresolvable anchor. Say whether a partly resolvable set is `not-run` or `pass` with a note. | R5-36 |
| 13 | The ODCS `context` table no longer carries `synonyms` and `semanticType` (ODCS v3.2.0 does not allow them there). Say where they go, if wanted. | R5-23 |

**GMP layer**

| # | Issue | Where |
|---|---|---|
| 14 | R6-06a covers train and tune records, but P3-SPL-05 checks test records only. | R6-06a |
| 15 | A non-reportable QC result without a pointer fails P4-QC-02 and, when invalidated, P4-QC-01 too. One check should own the defect. | R6-20, R6-21 |
| 16 | P3-USE-01 fails a `test_events.csv` without `purpose`, while the first-use reading counts every row of such a file. One rule should hold. | R6-45a |
| 17 | P3-COV-01 reports all three splits for a `monitoring` package (build default). Confirm this is intended. | R6-30, R6-40 |
| 18 | R9-05 resolution "by ID" accepts the `record_id` in any cell of the retained raw file, not a named ID column. | R9-05 |
| 19 | Resolved (15 December 2026): the ACL pointer has the kind `access_control_list`, and P3C-CUS-01 checks the kinds of the ACL, access-log and change-log pointers. | R6-44 |
| 21 | Whether a deep-learning or Bayesian model is `static_deterministic` depends on its inference set-up; no check reads the test evidence for it. Consider a test-evidence pointer. | R6-25, Annex G |
| 25 | Resolved (Steward, 11 December 2026): a `dynamic` `assist` component in a critical use needs a declared human in the loop, as R6-25a and R6-25c say. | R6-25a, P3-INT-03 |
| 26 | Resolved (Steward, 11 December 2026): intended. Under `--strict`, a `gmp_record` package needs a QMS index even for Level 1. | 4.4, R6-10 |

**Outside actions (need the Steward's decision; not yet approved)**

| # | Issue | Where |
|---|---|---|
| 22 | Publish test vectors for the canonical hash and the sealed hash. | R5-08, R4-19 |
| 23 | Report upstream: the Data Package 2.0 profiles omit the `list` type; the DCAT-AP 3.0.1 `shapes.ttl` uses `sh:shape` in 5 places. | R5-04a, R5-27a |
| 24 | Create a frozen data deposit for Airmid before any Level 1 claim. | B.4.12 |

### E.7 Proposals for 0.2

**Metadata, values and identifiers**

| # | Proposal | Where |
|---|---|---|
| 1 | Parquet form of the per-record evidence files (`splits.csv`, `retained_records.csv`, `exclusions.csv`). | R5-02 |
| 2 | `lusmid:scale` for money and counts given in thousands. | 5.5, R7-07 |
| 3 | `all_synthetic` value of `syntheticDataStatus` for fully fictional packages. | 5.8.1 |
| 4 | Dual-licensed tables: first-listed licence only (as built), or one Croissant file per licence. | 5.4 |
| 5 | Check the R5-15a Croissant property list against the Croissant 1.1 text. | R5-15a |
| 6 | Explicit identifier marker, with the name rule (extended to `version` and `*_version`) as a warning only. | R7-09 |
| 7 | Pointer kinds for identity-map versions, investigations, four-eyes pairing records and model artefacts; a QMS approver role; optional `attested_by` (or a role) for format-only pointers outside `gmp_record`. | 5.7, R13-05a, R6-21, R6-44, R6-49 |
| 8 | A local copy of a published decision record inside the package, so that its binding can be verified offline. | R4-16, P3-DEC-01 |

**Provenance, exclusions and quality**

| # | Proposal | Where |
|---|---|---|
| 9 | `derived_from` per generated entity, or one extraction activity per source system, so that a manual source flags only the tables it fed. | 9.2, R6-05b |
| 10 | A JSON-LD `@context` for `provenance.json`. | 9.2 |
| 11 | OpenLineage facet schemas and an example RunEvent at the pinned `_schemaURL`. | 9.6, R9-06 |
| 12 | Pointer inputs marked by a `ref_id` field instead of any `*_ref` key. | R9-03 |
| 13 | Exclusion basis per row: a `rule_id` column naming a rule of the approved rule set, replacing or refining the file-level `rule_based` flag, so that a refresh may mix rule-based and ad-hoc exclusions. | R9-05a |
| 14 | A full definition of a derivation from another LUSMID package: where the used package's name and hash go, and which items of R9-04 and R9-04a apply. | 9.2, R9-01b |
| 15 | A `generated` extraction method and a `generation` activity type. | 9.2 |
| 16 | Recomputation of the monitoring baseline from the declared splits. | R6-36, P3-MON-01 |

**GMP layer, Level 3 and module C**

| # | Proposal | Where |
|---|---|---|
| 17 | A partition key for `lusmid:sequenceFields`, so that interleaved sequences (for example several historian tags) can be declared. | R6-09, P2-ALC-03 |
| 18 | Field-level `lusmid:alcoa` as the explicit Level 1 marker of actor columns, read by P2-PII-01. | R6-06 |
| 19 | An empty `steps` list with a "no pre-processing" rationale. | R6-35 |
| 20 | `split_unit` naming its data column; `model_tables` and how a split unit carries across tables. | R6-27, R6-28 |
| 21 | The usage log's `user_id` checked against the test-access list. | R6-44, R6-45 |
| 22 | A QMS pointer in `custody.json` binding the sha256 of the authoritative usage log. | R6-45 |
| 23 | A "none" entry with justification per change-trigger category. | R6-49 |

**Validator**

| # | Proposal | Where |
|---|---|---|
| 24 | `--allow-network` for looking up published records, and a resolver plug-in interface beside `qms_index.csv`. | R15-03, R13-11 |

---

## Annex F (informative): Requirement verification map (draft requirements.csv)

Generated on 11 December 2026, updated on 17 December 2026, from the clause files of this text (R4-20, R15-13), with the check registry and the conformance suite of the 0.1 reference build. The same rows are published as `requirements.csv` (columns `id`, `keyword`, `condition`, `verified_by`, `checks`, `positive`, `negative`, `gap`, `note`). Each requirement has one verification route: a machine check, a manual QA checklist item (LUSMID adoption kit, a companion document, not yet published), validator behaviour tested with fixtures or unit tests (Clause 15), a Steward obligation, or a site process outside package conformance (4.10).

**Fixtures.** Paths are relative to the suite folder `conformance/`: L1 = `fixtures/`, L2 = `level2/fixtures/`, L3 = `level3/fixtures/`, L3C = `level3c/fixtures/` (L3C names a run of `level3c/expected.json`, which validates the development package with `--custody-env`). A positive fixture is a good package on which the check is in scope and passes; the negative fixture `<level>/<check ID>` breaks one rule of that check, in the forms of 4.1 and R15-13 (W checks warn and are run with `--strict`). The run options of each fixture are in the `expected.json` of its folder. `use_gate/cases.json` holds one good and 18 broken cases for the use gate (6.17), written as changes to the tablet plant example.

**Gap column.** "gap: no check" marks a requirement verified by another route (manual QA, Steward, site process, tool output, statement or validator behaviour); "no fixture" marks a route without a fixture; "check not built" marks a check named by the text that the reference build does not yet have. "code lag" marks text that the 0.1 reference build does not yet do in full. A MAY with nothing to verify is not a gap.

**Totals.** 236 requirements. 150 map to at least one check ID; 145 of these have both a positive and a negative fixture (154 rows in all, counting validator-behaviour rows shown by suite runs). 82 rows are gaps: 77 with no check (40 validator behaviour, 14 Steward, 12 manual QA, 8 site process, 3 tool output) and 5 with a check but no fixture (shown by unit tests). 9 MAY rows have nothing to verify. 3 rows carry a code lag. Until each MUST and SHOULD has a check or a stated route with fixtures, the table is not final (0.6).

| Req. | Keyword | Verified by | Check IDs | Positive fixtures | Negative fixtures | Gap | Note |
|---|---|---|---|---|---|---|---|
| R4-01 | MUST | validator behaviour (Clause 15) | — | L2/good_gmp | every L1, L2 broken fixture (level_confirmed lowered) | gap: no check (validator behaviour) | confirm or downgrade, never upgrade |
| R4-01a | MUST (for validators) | validator behaviour (Clause 15) | — | L2/good_gmp (pre-release: P2-REL-01 not-run does not block) | L3C/good_no_custody (missing input blocks) | gap: no check (validator behaviour) | blocking table |
| R4-02 | MUST | validator behaviour (Clause 15) | — | L2/good_gmp ; L3/good_full | L2 broken fixtures (Level 1 still passes) | gap: no check (validator behaviour) |  |
| R4-03 | MUST | validator behaviour (Clause 15) | — | L3C/good | L3/P3-SPL-04 ; L3/P3-SPL-05 ; L3/P3-LAB-01 (critical, cap) | gap: no check (validator behaviour) | level cap |
| R4-04 | MUST | check; validator behaviour | P1-HASH-01 | L1/good | L1/P1-HASH-01 |  | live-copy note; unit tests |
| R4-05 | MUST | validator behaviour (Clause 15) | — | L2/good_public | — | gap: no check (validator behaviour) | check selection; unit tests |
| R4-06 | MUST | check | P1-RPT-01 | L1/good | L1/good + report hook drop_disclaimer | — | report statement |
| R4-06a | MUST | check | P1-RPT-01 | L1/good | L1/good + report hook drop_disclaimer |  | member statement |
| R4-07 | MUST NOT | validator behaviour (Clause 15); manual: QA checklist (card claims) | — | — | — | gap: no check (validator behaviour); no fixture | record class and profile consistency; unit tests |
| R4-08 | MUST | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R4-17 | MUST NOT | validator behaviour (Clause 15) | — | L3/good_full ; L3C/good (level_confirmed 2, level3.would_confirm true) | L3/P3-INT-01 (would_confirm false) | gap: no check (validator behaviour) |  |
| R4-16 | MUST | check | P3-INT-01 P3-INT-02 P3-LAB-01 P3-SPL-04 P3-SPL-05 P3-DEC-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-INT-01 ; L3/P3-INT-02 ; L3/P3-LAB-01 ; L3/P3-SPL-04 ; L3/P3-SPL-05 ; L3/P3-DEC-01 | — | severity by criticality; non-critical W form by unit tests |
| R4-18 | MUST (at Level 3) | validator behaviour (Clause 15) | — | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full | — | gap: no check (validator behaviour) | check selection by dataset role |
| R4-19 | MUST (for 3+C) | validator behaviour (Clause 15); checks P3C-* | P3C-SEP-01 | L3C/good | L3C/good_no_custody ; L3C/P3C-SEP-01 | — | package-set run, sealed hash |
| R4-09 | MAY | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | n/a reporting; unit tests |
| R4-09a | MUST (for validators) | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | always-present subject list; unit tests |
| R4-10 | MUST | check; validator behaviour (Clause 15) | P1-DP-01 | L1/good | L1/P1-DP-01 | — | schema of not_applicable |
| R4-11 | MUST NOT | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | never-n/a list; unit tests |
| R4-12 | MUST | check; manual: QA checklist (claim wording) | P1-LNT-01 | L1/good | L1/P1-LNT-01 | — |  |
| R4-13 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture; code lag | `lusmid badge` planned (15.2), not built |
| R4-14 | MUST NOT | check | P1-LNT-01 | L1/good | L1/P1-LNT-01 | — |  |
| R4-15 | MAY | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R4-20 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R5-01 | MUST | check | P1-LAY-01 | L1/good | L1/P1-LAY-01 | — |  |
| R5-01a | MUST | check | P1-HASH-01 P1-VIEW-01 P1-ODCS-01 | L1/good ; L2/good_gmp | L1/P1-HASH-01 ; L1/P1-VIEW-01 ; L2/P1-ODCS-01 |  | Table Schemas given by path: P1-DP-01 |
| R5-01b | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | descriptor parse (exit 3) and evidence readers; no check ID |
| R5-02 | MUST | check | P1-LAY-01 | L1/good | L1/P1-LAY-01 |  |  |
| R5-03 | MUST | check; validator behaviour (Clause 15) | P1-HASH-01 | L1/good | L1/P1-HASH-01 | — | no unlisted files; release-verification report outside the package (tests) |
| R5-04 | MUST | check | P1-DP-01 | L1/good | L1/P1-DP-01 |  |  |
| R5-04a | MUST (for validators) | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | stored profile copies with sha256 (review) |
| R5-05 | MUST | check | P1-HASH-01 | L1/good | L1/P1-HASH-01 |  |  |
| R5-06 | MUST | check | P1-ROLE-01 | L1/good | L1/P1-ROLE-01 | — |  |
| R5-07 | MUST | check | P1-DP-02 | L1/good | L1/P1-DP-02 | — |  |
| R5-08 | MUST | check | P1-HASH-01 | L1/good | L1/P1-HASH-01 | — |  |
| R5-08a | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) | large integers written as strings |
| R5-09 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R5-09a | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R5-10 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | alias warning; unit tests |
| R5-11 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R5-12 | MUST NOT | Steward obligation | — | — | — | gap: no check (Steward) | naming policy |
| R5-13 | MUST | check | P1-REF-01 | L2/good_gmp ; L2/good_public | L2/P1-REF-01 |  |  |
| R5-14 | MUST | check | P1-VIEW-01 | L1/good | L1/P1-VIEW-01 | — |  |
| R5-15 | MUST | check | P1-CRS-02 | L1/good | L1/P1-CRS-02 | — |  |
| R5-15a | MUST | check | P1-CRS-01 | L1/good | L1/P1-CRS-01 | — |  |
| R5-16 | MUST | check | P1-CRS-02 | L1/good | L1/P1-CRS-02 | — |  |
| R5-17 | MUST | check | P1-CRS-02 | L1/good | L1/P1-CRS-02 | — |  |
| R5-18 | MUST | check | P1-CRS-03 | L1/good | L1/P1-CRS-03 | — |  |
| R5-19 | MUST | check | P1-CRS-01 | L1/good | L1/P1-CRS-01 | — |  |
| R5-20 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R5-20a | MUST | check | P1-CRS-01 | L1/good | L1/P1-CRS-01 | — |  |
| R5-20b | MUST | check | P1-CRS-01 | L1/good | L1/P1-CRS-01 | — | generator |
| R5-20c | MUST (at Level 3) | check | P1-CRS-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | — | gap: no fixture | negative case shown by unit tests |
| R5-21 | MUST | check | P1-ODCS-01 | L2/good_gmp | L2/P1-ODCS-01 | — |  |
| R5-21a | MUST | check | P1-ODCS-01 | L2/good_gmp | L2/P1-ODCS-01 | — |  |
| R5-22 | MUST | check | P1-ODCS-02 | L2/good_gmp | L2/P1-ODCS-02 | — |  |
| R5-23 | MUST | check | P1-ODCS-02 | L2/good_gmp | L2/P1-ODCS-02 | — |  |
| R5-24 | MUST | check | P1-ODCS-01 | L2/good_gmp | L2/P1-ODCS-01 | — |  |
| R5-25 | SHOULD | reference tool output (`lusmid build`); no separate check | — | — | — | gap: no check (tool output) |  |
| R5-26 | MUST | check | P1-CAT-01 | L2/good_public | L2/P1-CAT-01 | — |  |
| R5-27 | MUST | check | P1-CAT-01 | L2/good_public | L2/P1-CAT-01 | — |  |
| R5-27a | MUST | check | P1-CAT-01 | L2/good_public | L2/P1-CAT-01 | — |  |
| R5-27b | MUST | check | P1-CAT-01 | L2/good_public | L2/P1-CAT-01 | — |  |
| R5-28 | SHOULD | reference tool output (`lusmid build`); no separate check | — | — | — | gap: no check (tool output) |  |
| R5-29 | MUST NOT | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R5-30 | MUST | check | P1-VIEW-01 | L1/good | L1/P1-VIEW-01 | — |  |
| R5-31 | MUST | check | P1-DIC-01 P1-VIEW-01 | L2/good_gmp ; L2/good_public ; L1/good | L2/P1-DIC-01 ; L1/P1-VIEW-01 | — |  |
| R5-32 | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) | public mirrors |
| R5-33 | MUST | manual: QA checklist | — | — | — | gap: no check (manual QA) | public mirrors |
| R5-34 | MUST | check | P1-DP-01 P1-DP-02 | L1/good | L1/P1-DP-01 ; L1/P1-DP-02 | — |  |
| R5-35 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R5-36 | MUST | check | P1-SNAP-01 | L2/good_gmp | L2/P1-SNAP-01 | — |  |
| R5-37 | MUST | check | P1-HASH-01 P3C-SEP-01 | L1/good ; L3C/good | L1/P1-HASH-01 ; L3C/P3C-SEP-01 |  |  |
| R5-38 | MUST (for frozen `gmp_record` packages at Level 2 and above, whatever the GMP scope decision) | check | P2-ANC-01 | L2/good_gmp ; L2/good_public | L2/P2-ANC-01 | — |  |
| R5-39 | MUST (for validators) | check; validator behaviour | P1-HASH-01 | — | — | no fixture | shown by unit tests (--expect-hash) |
| R6-01 | MUST | site process; check | P2-REC-01 | L1/good | L1/P2-REC-01 | — | the decision is the site's; its pointer is checked |
| R6-02 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | record class and profile consistency |
| R6-02a | MUST (site process) | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R6-03 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R6-04 | MUST NOT | check; manual: QA checklist | P1-LIN-01 | L2/good_gmp ; L2/good_public | L2/P1-LIN-01 | — | partly manual: P1-LIN-01 sees declared origins only |
| R6-05 | MUST (from Level 1) | check | P2-REC-01 | L1/good | L1/P2-REC-01 | — |  |
| R6-05a | MUST | check | P2-PII-02 | L1/good | L1/P2-PII-02 | — |  |
| R6-05b | MUST (from Level 1) | check | P2-REC-01 P2-HYB-01 | L1/good ; L2/good_gmp | L1/P2-REC-01 ; L2/P2-HYB-01 | — |  |
| R6-06 | MUST (from Level 2) | check | P2-ALC-01 | L2/good_gmp | L2/P2-ALC-01 | — |  |
| R6-06a | MUST (where the source has a review workflow) | check | P2-ALC-04 P3-SPL-05 | L2/good_gmp ; L3/good_test ; L3/good_full ; L3/good_gmp | L2/P2-ALC-04 ; L3/P3-SPL-05 | — |  |
| R6-07 | MUST | check | P2-ALC-02 | L2/good_gmp | L2/P2-ALC-02 | — |  |
| R6-08 | MAY | check | P2-ALC-02 P2-ALC-05 | L2/good_gmp | L2/P2-ALC-02 ; L2/P2-ALC-05 | — |  |
| R6-09 | MUST | check | P2-ALC-03 | L2/good_gmp | L2/P2-ALC-03 | — |  |
| R6-10 | MUST (from Level 2; `gmp_scope_decision` from Level 1) | check | P2-REC-01 P2-GOV-01 P2-GOV-02 P1-DP-01 | L1/good ; L2/good_gmp | L1/P2-REC-01 ; L2/P2-GOV-01 ; L2/P2-GOV-02 ; L1/P1-DP-01 |  | missing scope_rationale fails P1-DP-01 |
| R6-11 | MUST (from Level 2) | check | P2-AUD-01 | L2/good_gmp | L2/P2-AUD-01 | — |  |
| R6-12 | MUST NOT | check | P2-AUD-01 | L2/good_gmp | L2/P2-AUD-01 | — | stated in the check title |
| R6-13 | MUST | check | P3-DEC-01 P2-GOV-01 P2-REC-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp ; L2/good_gmp ; L1/good | L3/P3-DEC-01 ; L2/P2-GOV-01 ; L1/P2-REC-01 | — |  |
| R6-14 | MUST | check | P2-REL-01 P2-ANC-01 | L2/good_gmp ; L2/good_public | L2/P2-REL-01 ; L2/P2-ANC-01 |  |  |
| R6-15 | MUST (from Level 2) | check | P2-RET-01 P3C-RET-01 | L2/good_gmp ; L3C/good | L2/P2-RET-01 ; L3C/P3C-RET-01 |  |  |
| R6-16 | MUST | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R6-17 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | `lusmid diff`; unit tests |
| R6-18 | MUST | check | P3C-TPL-01 | L3C/good | L3C/P3C-TPL-01 | — |  |
| R6-19 | MUST (module C) | check | P3C-CHG-01 | L3C/good | L3C/P3C-CHG-01 | — | mapping to the site procedure |
| R6-20 | MUST (from Level 2) | check | P4-QC-02 | L2/good_gmp | L2/P4-QC-02 | — |  |
| R6-21 | MUST | check | P4-QC-01 | L2/good_gmp | L2/P4-QC-01 | — |  |
| R6-22 | SHOULD | check | P4-QC-02 | L2/good_gmp | L2/P4-QC-02 | — | warning |
| R6-23 | MUST (from Level 2) | check | P4-BAT-01 | L2/good_gmp | L2/P4-BAT-01 |  |  |
| R6-24 | MUST | check | P4-BAT-01 | L2/good_gmp | L2/P4-BAT-01 |  |  |
| R6-25 | MUST | check | P3-INT-01 P3-INT-02 P3-INT-03 P3-INT-05 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-INT-01 ; L3/P3-INT-02 ; L3/P3-INT-03 ; L3/P3-INT-05 |  |  |
| R6-25a | MUST NOT | check | P3-INT-03 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-INT-03 |  |  |
| R6-25b | MUST | check | P3-INT-03 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | — | gap: no fixture | negative cases shown by unit tests: missing criticality, role, class or file |
| R6-25c | MUST | check | P3-INT-04 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp ; L3/good_g5_batch_record_review ; L3/good_g5_supplier_data | L3/P3-INT-04 |  |  |
| R6-25d | MUST | check | P3-INT-05 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp ; L3/good_g5_batch_record_review ; L3/good_g5_supplier_data | L3/P3-INT-05 |  |  |
| R6-25e | MUST | check | P3-INT-01 P3-INT-02 P3-INT-03 P3-INT-04 P3-INT-05 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-INT-03 ; L3/P3-INT-04 ; L3/P3-INT-05 |  | findings name the baseline |
| R6-26 | MUST | check | P3-SUB-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-SUB-01 | — |  |
| R6-27 | MUST | check | P3-SPL-01 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-SPL-01 | — |  |
| R6-28 | MUST | check | P3-SPL-02 P3-SPL-03 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-SPL-02 ; L3/P3-SPL-03 | — |  |
| R6-29 | MUST | check | P3-SPL-03 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-SPL-03 | — |  |
| R6-30 | MUST | check | P3-COV-01 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-COV-01 | — |  |
| R6-31 | MUST | check | P3-SPL-04 | L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-SPL-04 | — |  |
| R6-32 | MUST | check | P3-LEAK-01 P3C-SEP-01 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp ; L3C/good | L3/P3-LEAK-01 ; L3C/P3C-SEP-01 |  |  |
| R6-33 | MUST | check | P3-LAB-01 | L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-LAB-01 | — |  |
| R6-34 | MUST | check | P3-SYN-01 P3-SYN-03 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-SYN-01 ; L3/P3-SYN-03 | — |  |
| R6-34a | MUST NOT | check | P3-SYN-02 | L3/good_gmp | L3/P3-SYN-02 | — |  |
| R6-35 | MUST | check | P3-PRE-01 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-PRE-01 | — |  |
| R6-36 | MUST | check | P3-MON-01 | L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-MON-01 | — | presence only in 0.1 |
| R6-37 | MUST | check | P3-BND-01 P3-SPL-03 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-BND-01 ; L3/P3-SPL-03 | — |  |
| R6-37a | MAY | check | P3-INT-05 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | — | gap: no fixture | unit tests |
| R6-45a | MUST (at Level 3 without module C, once the test split has been used) | check | P3-INT-02 P3-PRE-01 P3-USE-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-INT-02 ; L3/P3-PRE-01 ; L3/P3-USE-01 |  | first test use; `test_events.csv` |
| R6-38 | MUST (when `human_in_the_loop.declared` is true) | check | P3-HIT-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-HIT-01 |  | at least one row, typed columns |
| R6-39 | MUST | check | P1-PRV-01 P1-LIN-01 P1-XFR-01 P1-EXC-01 | L2/good_gmp ; L2/good_public | L2/P1-PRV-01 ; L2/P1-LIN-01 ; L2/P1-XFR-01 ; L2/P1-EXC-01 | — | every split |
| R6-40 | MUST | check | P3-COV-01 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-COV-01 | — |  |
| R6-41 | MUST | check | P3-SPL-03 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-SPL-03 | — |  |
| R6-42 | MUST | manual: QA checklist | — | — | — | gap: no check (manual QA) | card describes biases and gaps |
| R6-43 | MUST | check | P3C-SEP-01 | L3C/good | L3C/P3C-SEP-01 |  |  |
| R6-44 | MUST | check | P3C-CUS-01 P3C-IND-01 | L3C/good | L3C/P3C-CUS-01 ; L3C/P3C-IND-01 |  |  |
| R6-45 | MUST | check | P3C-LOG-01 | L3C/good | L3C/P3C-LOG-01 |  |  |
| R6-46 | MUST | check | P3C-TPL-01 P3C-TPL-02 | L3C/good | L3C/P3C-TPL-01 ; L3C/P3C-TPL-02 | — |  |
| R6-47 | MUST | check | P3C-PRD-01 | L3C/good | L3C/P3C-PRD-01 |  |  |
| R6-48 | MUST | check | P3C-DEV-01 | L3C/good | L3C/P3C-DEV-01 | — |  |
| R6-49 | MUST | check | P3C-CHG-01 | L3C/good | L3C/P3C-CHG-01 | — |  |
| R6-50 | MUST (when the model supplier is not the regulated user) | check | P3C-SUP-01 | L3C/good_supplier | L3C/P3C-SUP-01 | — |  |
| R6-51 | MUST | check | P1-CODE-01 | L1/good | L1/P1-CODE-01 | — |  |
| R6-52 | MUST | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | gate status in every report; unit tests |
| R6-53 | MUST | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-1; unit tests |
| R6-54 | MUST | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-2; unit tests |
| R6-55 | MUST (when personal_data is not none) | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-3; unit tests |
| R6-56 | MUST (GMP use) | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-4; unit tests |
| R6-57 | MUST | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-5; unit tests |
| R6-58 | MUST | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | `lusmid gate`, exit code 5; unit tests |
| R6-59 | MUST (GMP use) | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-6; unit tests |
| R6-60 | MUST | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-7; unit tests |
| R6-61 | MUST (generative component and free text) | validator behaviour (Clause 15) | — | use_gate/good | use_gate/cases.json | gap: no check (validator behaviour) | UG-8; unit tests |
| R6-62 | MUST (GMP use) | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour) | UG-9, `lusmid gate` only; unit tests |
| R7-01 | MUST | check | P1-VAL-01 | L1/good | L1/P1-VAL-01 |  |  |
| R7-02 | MUST | check; manual: QA checklist | P1-VAL-01 | L1/good | L1/P1-VAL-01 | — |  |
| R7-03 | MUST | check | P1-VAL-02 | L1/good | L1/P1-VAL-02 | — | SHOULD `pattern` not tested |
| R7-04 | MUST | check | P1-TIME-01 | L1/good | L1/P1-TIME-01 | — |  |
| R7-04a | MUST | check | P1-TIME-01 P2-ALC-03 | L1/good ; L2/good_gmp | L1/P1-TIME-01 ; L2/P2-ALC-03 | — |  |
| R7-05 | MUST | check | P1-DP-02 P1-TIME-01 P1-VAL-02 | L1/good | L1/P1-DP-02 ; L1/P1-TIME-01 ; L1/P1-VAL-02 | — |  |
| R7-06 | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R7-07 | MUST | check | P1-UNIT-01 | L1/good | L1/P1-UNIT-01 | — |  |
| R7-08 | MUST | check | P1-DP-01 | L1/good | L1/P1-DP-01 | — |  |
| R7-09 | MUST | check | P1-DP-03 | L1/good | L1/P1-DP-03 | — |  |
| R7-10 | MUST | check | P1-VAL-03 | L1/good | L1/P1-VAL-03 | — |  |
| R7-11 | MUST | check | P1-VAL-04 | L1/good | L1/P1-VAL-04 | — | HTML entities SHOULD be decoded (W) |
| R7-12 | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R7-13 | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R7-14 | MUST | check; manual: QA checklist | P1-LIN-01 | L2/good_gmp ; L2/good_public | L2/P1-LIN-01 | — | partly manual |
| R7-15 | MUST NOT | check | P1-SEC-01 | L1/good | L1/P1-SEC-01 | — | known forms only |
| R7-16 | MUST NOT | check | P1-SEC-02 | L1/good | L1/P1-SEC-02 | — |  |
| R7-17 | MUST | check | P1-SEC-03 | L2/good_public | L1/P1-SEC-03 | — | e-mail addresses only |
| R8-01 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R8-02 | MUST | check | P1-QUA-02 P2-ALC-02 | L2/good_gmp ; L2/good_public | L2/P1-QUA-02 ; L2/P2-ALC-02 | — | P2-ALC-02 for the actor-ID pattern |
| R8-03 | MUST | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R8-04 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R8-05 | SHOULD | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R8-06 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R9-01 | MUST (from Level 2) | check | P1-PRV-01 | L2/good_gmp ; L2/good_public | L2/P1-PRV-01 | — |  |
| R9-01a | MUST (`gmp_record`, from Level 2) | check | P1-LIN-02 | L2/good_gmp | L2/P1-LIN-02 |  |  |
| R9-01b | MUST (module C) | check (each member); tool (`lusmid seal`) | P1-LIN-01 P1-LIN-02 P1-XFR-01 P1-QUA-02 | L3C/good (dev and test members) ; L2/good_gmp ; L2/good_public | L2/P1-LIN-01 ; L2/P1-LIN-02 ; L2/P1-XFR-01 ; L2/P1-QUA-02 | — | seal rewrites provenance and claims |
| R9-02 | MUST (from Level 2) | check | P1-LIN-01 | L2/good_gmp ; L2/good_public | L2/P1-LIN-01 | — |  |
| R9-03 | MUST | check | P1-LIN-01 | L2/good_gmp ; L2/good_public | L2/P1-LIN-01 | — |  |
| R9-04 | MUST (from Level 2) | check | P1-XFR-01 | L2/good_gmp ; L2/good_public | L2/P1-XFR-01 |  |  |
| R9-04a | MUST (for `gmp_record` at Level 2) | check; manual: QA checklist | P2-SDV-01 | L2/good_gmp | L2/P2-SDV-01 | — | five compared field kinds: manual QA |
| R9-05 | MUST (when the transfer record shows excluded records: `excluded_count` > 0 or `source_count` > `package_count`) | check | P1-EXC-01 P1-XFR-01 | L2/good_gmp ; L2/good_public | L2/P1-EXC-01 ; L2/P1-XFR-01 | — |  |
| R9-05a | MUST | check | P3-DEC-01 | L3/good_development ; L3/good_test ; L3/good_monitoring ; L3/good_full ; L3/good_gmp | L3/P3-DEC-01 | — |  |
| R9-06 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R9-07 | MUST | check | P1-CRS-02 | L1/good | L1/P1-CRS-02 | — |  |
| R9-08 | SHOULD | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R10-01 | MUST (from Level 2) | check | P1-QUA-01 | L2/good_gmp ; L2/good_public | L2/P1-QUA-01 | — |  |
| R10-02 | MUST | check | P1-QUA-02 | L2/good_gmp ; L2/good_public | L2/P1-QUA-02 | — |  |
| R10-03 | MUST (at Level 3) | check | P3-COV-01 | L3/good_development ; L3/good_test ; L3/good_full ; L3/good_gmp | L3/P3-COV-01 | — |  |
| R10-04 | SHOULD | reference tool output (`lusmid build`); no separate check | — | — | — | gap: no check (tool output) |  |
| R10-05 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R11-01 | MUST | check | P1-CARD-01 | L1/good | L1/P1-CARD-01 | — |  |
| R11-02 | MUST | manual: QA checklist | — | — | — | gap: no check (manual QA) |  |
| R11-03 | MUST | check | P1-CARD-01 | L1/good | L1/P1-CARD-01 | — |  |
| R11-03a | MAY | check | P1-CARD-01 | — | — | gap: no fixture | unit tests |
| R11-04 | MUST | check | P1-CARD-01 | L1/good | L1/P1-CARD-01 | — |  |
| R13-01 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture |  |
| R13-02 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture |  |
| R13-03 | MUST NOT | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R13-04 | MUST | check | P1-LIC-01 | L1/good | L1/P1-LIC-01 | — |  |
| R13-05 | MUST | check | P2-ALC-02 P2-PII-01 | L2/good_gmp ; L1/good | L2/P2-ALC-02 ; L1/P2-PII-01 | — |  |
| R13-05a | MUST (site process) | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R13-06 | MUST (`gmp_record`) | check | P2-TXT-01 | L2/good_gmp | L2/P2-TXT-01 | — |  |
| R13-07 | SHOULD | check | P2-PII-01 | L1/good | L1/P2-PII-01 | — |  |
| R13-08 | MUST | check | P1-LIC-01 | L1/good | L1/P1-LIC-01 | — |  |
| R13-09 | MUST | reference tool output (`lusmid describe --for-agent`, planned); check | P1-ODCS-02 | L2/good_gmp | L2/P1-ODCS-02 | code lag | `describe --for-agent` planned, not built |
| R13-10 | MUST | check; validator behaviour (Clause 15) | P1-REF-01 | L2/good_gmp ; L2/good_public | L2/P1-REF-01 | — |  |
| R13-10a | MUST (for `gmp_record` at Level 2 and above) | check | P1-REF-02 | L2/good_gmp | L2/P1-REF-02 | — |  |
| R13-11 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) |  |
| R13-12 | MAY | n/a (optional; nothing to verify) | — | — | — | none to verify (MAY) | site decision |
| R13-12a | MUST (site process) | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R13-13 | MUST | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R13-14 | MUST (site process) | site process (outside package conformance) | — | — | — | gap: no check (site process) |  |
| R14-01 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R14-02 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R14-03 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | unit tests |
| R14-04 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R14-05 | MUST | check | P1-VER-01 | L2/good_gmp ; L2/good_public | L2/P1-VER-01 | — |  |
| R14-06 | MUST | check | P1-HASH-01 P1-VER-01 | L1/good ; L2/good_gmp ; L2/good_public | L1/P1-HASH-01 ; L2/P1-VER-01 | — |  |
| R14-07 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R14-08 | MUST | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R14-09 | SHOULD | Steward obligation | — | — | — | gap: no check (Steward) |  |
| R15-01 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture |  |
| R15-02 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture; code lag | hash-locked files and exit 4 not built |
| R15-03 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture | unit tests |
| R15-04 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture |  |
| R15-05 | MUST | validator behaviour (Clause 15) | — | L3C/good | L3C/good_no_custody (not-run blocks) | gap: no check (validator behaviour) | statuses; unit tests |
| R15-06 | MUST | validator behaviour (Clause 15) | — | L3C runs (exit_code 0) | L3C/good_no_custody (exit_code 1) | gap: no check (validator behaviour) | exit codes; unit tests |
| R15-07 | MUST NOT | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture |  |
| R15-07a | MUST | validator behaviour (Clause 15) | — | L3C/good | L3C/P3C-SEP-01 | gap: no check (validator behaviour) | review of P3C messages |
| R15-08 | MUST | check | P1-RPT-01 | L1/good | L1/good + report hook drop_disclaimer |  |  |
| R15-08a | MUST | check | P1-RPT-01 P2-REL-01 | L1/good ; L2/good_gmp | L1/good + report hook drop_disclaimer ; L2/P2-REL-01 |  |  |
| R15-09 | MUST | validator behaviour (Clause 15) | — | — | — | gap: no check (validator behaviour); no fixture |  |
| R15-10 | MUST | check | P1-REF-01 | L2/good_gmp ; L2/good_public | L2/P1-REF-01 |  | four statuses |
| R15-10a | MUST | check | P1-REF-01 | L2/good_gmp ; L2/good_public | L2/P1-REF-01 |  |  |
| R15-11 | MUST | check | P1-LNT-01 | L1/good | L1/P1-LNT-01 | — |  |
| R15-12 | MUST | check | P1-LNT-01 | L1/good | L1/P1-LNT-01 |  |  |
| R15-13 | MUST | Steward obligation | — | — | — | gap: no check (Steward) | this table is its draft |
## Annex G (informative): AI model types and GMP use: selection guide

This annex is informative. It helps a user declare the model components of an AI use (family, class and role), and
shows what the validator then does. It is aligned to the July 2025 consultation drafts. It does not decide whether a
use is critical, whether a model is suitable, or whether a site meets any regulation: the user, the process subject
matter expert (SME) and QA decide, under the site's quality system. The normative rules are R6-25 to R6-25e,
Table 6.13.1-A and checks P3-INT-03, P3-INT-04 and P3-INT-05 (clause 6.13.1 and 4.6).

Main source: [EU GMP Annex 22 (AI)](https://health.ec.europa.eu/document/download/5f38a92d-bb8e-4264-8898-ea076e926db6_en?filename=mp_vol4_chap4_annex22_consultation_guideline_en.pdf), consultation draft July 2025, chk 2026-12-11. It is still a draft: on 11 December 2026 Annex 22 was still the July 2025 consultation draft, and the EudraLex Volume 4 page listed no Annex 22 ([EudraLex Vol. 4](https://health.ec.europa.eu/medicinal-products/eudralex/eudralex-volume-4_en), chk 2026-12-11). When a final text appears, this annex and Table 6.13.1-A are re-mapped (R6-25e).

### G.0 Stop rules: when not to use or connect AI

The use gate (6.17) starts at DO NOT USE. If any line below is true, do not use the AI and do not connect it.

| Stop if | Why |
|---|---|
| Nobody has declared the AI use in the package | An AI that is not declared has not been assessed |
| An LLM, a learning model or a probabilistic model decides a critical GMP step | Annex 22 draft s.1: "should not be used in critical GMP applications" |
| You do not know whether the use is critical | It is treated as critical |
| An LLM or AI agent can write, send, release or change something before a person approves it | A qualified person must be responsible for every output (Annex 22 draft s.1) |
| An external AI service would receive data and the package says external LLMs are not allowed | The data owner has forbidden it (R13-08) |
| Any EU GMP chapter or annex is unanswered, still open, or in conflict with the use | R6-56: all 30 texts need an answer |
| Nobody has said whether the medicines are for the US market, or a US GMP text is unanswered, open or in conflict | R6-59: all 19 US texts need an answer when the site supplies the US |
| The AI does something the EU AI Act prohibits, for example inferring emotions of staff at work | EU AI Act Article 5; LUSMID always blocks it |
| The EU AI Act risk class is not decided, or a high-risk system lacks its records | R6-60; EU AI Act Articles 6, 26, 43 and 47 |
| People are not told that they deal with an AI, where they must be | EU AI Act Article 50 |
| Personal data has no lawful basis, no impact assessment decision, or no contract with the external service | GDPR Articles 6, 35 and 28 |
| Health or other special-category data has no Article 9 condition | GDPR Article 9 |
| The AI alone makes a decision about a person | GDPR Article 22; LUSMID always blocks it |
| A language model would read free text that no person read first, or it can send or change something | R6-61: an order hidden in a text must not be able to do harm |
| Nobody compared a GMP package with the fingerprint kept in the quality system | R6-62: the whole package could have been replaced |
| Any LUSMID check fails | The evidence behind the use is not sound |

Run `lusmid gate` before every connection. An open gate is not an approval: QA still decides. The gate sees only what people declare, so IT access control must stop undeclared connections.

### G.1 What the Annex 22 draft says about model types

| Topic | What the draft says | Section |
|---|---|---|
| Scope | AI models "used in critical applications with direct impact on patient safety, product quality or data integrity" | s.1 |
| AI/ML only | Models "which have obtained their functionality through training with data, rather than being explicitly programmed" | s.1 |
| Static | Applies to static models; dynamic models that "continuously and automatically learn" are not covered and "should not be used in critical GMP applications" | s.1; glossary "Static" |
| Deterministic | Applies to models whose identical inputs "provide identical outputs"; probabilistic-output models are not covered and "should not be used in critical GMP applications" | s.1 |
| Generative AI, LLM | Not covered, and "should not be used in critical GMP applications" | s.1 |
| Non-critical use | For generative models in non-critical use, qualified personnel "should always be responsible" for the outputs, "i.e. a human-in-the-loop (HITL)"; the draft's principles "may be considered where applicable" | s.1 |
| Human in the loop | Where testing effort "has been diminished", the intended use includes the operator's responsibility, and the operator's training and performance are monitored; records are kept | s.3.3, s.10.5 |
| Intended use | Described in detail, with the input sample space, limitations and erroneous or biased inputs; approved by an SME before acceptance testing | s.3.1-3.2 |
| Test data | Representative, stratified, sufficient in size, verified labels, independent of training | s.5, s.6 |
| Explainability | In testing of critical uses, features contributing to a decision are captured and reviewed | s.8 |
| Confidence | Confidence logged per prediction in testing, where applicable; a threshold, with an "undecided" outcome considered | s.9 |
| Operation | Change and configuration control; performance and input-drift monitoring | s.10.1-10.4 |

The revised Chapter 4 draft (s.4.23-4.25) brings decisions supported by AI, for example "batch release based on
in-process controls and process analytical technologies", under Annex 11 and Annex 22, and keeps accountability with
the regulated user ([Chapter 4 draft](https://health.ec.europa.eu/document/download/fa336a6e-753b-46fc-b53b-9178bacd8878_en?filename=mp_vol4_chap4_consultation_guideline_en.pdf), chk 2026-12-11). The revised Annex 11 draft has no AI-specific rule (full text searched, chk 2026-12-11).

### G.2 Model types

"Critical use" and "non-critical use" columns give what the Annex 22 draft says. The LUSMID column gives what the
validator does with a model component of that family (clause 6.13.1). "HITL" = human in the loop, declared in
`intended_use.json`. A `decision` component decides or directly drives a GMP action; an `assist` component drafts,
ranks or flags, and a person or a decision component makes the call (3.42).

| Model type | `model_family` | Usual `model_class` | Also allowed (Table 6.13.1-A) | Annex 22 draft, critical use | Annex 22 draft, non-critical use | LUSMID rule | Typical GMP uses |
|---|---|---|---|---|---|---|---|
| Rule-based logic, decision tables, expert systems, validation scripts | `rule_based` | `static_deterministic` | — | Outside Annex 22 (not trained from data, s.1); Annex 11 applies | Outside Annex 22; Annex 11 applies | Allowed in any role. Level 3 optional | Review-by-exception rules, limit checks, alarm logic |
| Classical statistical models (regression, PLS, PCA, multivariate SPC) | `statistical_classical` | `static_deterministic` | `dynamic` | In scope when static and deterministic | Not covered; principles may be considered | Allowed when frozen. If refitted automatically in use: `dynamic`; then it fails as a critical `decision` component | PAT calibration models, process monitoring, stability trending |
| Classical ML (trees, random forest, gradient boosting, SVM, k-NN) | `ml_classical` | `static_deterministic` | `dynamic` | In scope when static and deterministic | Not covered; principles may be considered | Allowed when frozen | Tabular prediction and classification, anomaly flags, triage on structured fields |
| Deep learning for vision (CNN and similar) | `deep_learning_vision` | `static_deterministic` | `dynamic`, `probabilistic` | In scope when static and deterministic | Not covered; principles may be considered | Allowed when frozen and deterministic. Sampling at inference makes it `probabilistic`: it then fails as a critical `decision` component and needs HITL in any other role or use | Visual inspection, label and print checks, particle images |
| Deep learning for sequences (RNN, 1-D CNN, attention models, not generative) | `deep_learning_sequence` | `static_deterministic` | `dynamic`, `probabilistic` | In scope when static and deterministic | Not covered; principles may be considered | As for vision | Sensor time series, spectra, equipment signals |
| Probabilistic and Bayesian models (Bayesian regression, Gaussian processes) | `probabilistic_bayesian` | `probabilistic`, or `static_deterministic` when outputs repeat exactly | `dynamic` | `probabilistic`: should not be used (s.1). Deterministic form: in scope | Not covered; principles may be considered | `probabilistic`: fails as a critical `decision` component; HITL MUST in any other role or use | Early-warning trend models, uncertainty estimates for planning |
| Online or continuously learning models, reinforcement learning in operation | `online_learning` | `dynamic` | — | Should not be used (s.1) | Not covered | Fails as a critical `decision` component; HITL MUST as a critical `assist` component; HITL SHOULD in non-critical use (W) | Adaptive scheduling, non-GMP optimisation |
| Large language models and agents built on them | `generative_llm` | `generative` | — | Should not be used (s.1) | Qualified person responsible for outputs, i.e. HITL (s.1) | Fails as a critical `decision` component; HITL MUST in any other role or use | Drafting, summarising, search over SOPs, first-pass text triage reviewed by a person |
| Generative image, audio, signal or tabular models (diffusion, GAN, VAE) | `generative_media` | `generative` | — | Should not be used (s.1) | As for LLMs | Fails as a critical `decision` component; HITL MUST in any other role or use. Generated test data or labels are "not recommended" (s.5.6; P3-SYN rules) | Training-data augmentation outside the test set, illustration |

A use built from several models lists each one as a component (s.1: "Models may consist of several individual
models"). Each component is judged by its own class and role (R6-25a to R6-25d), never by a class for the whole
use. An LLM that drafts a summary for a person to check is an `assist` component; it does not change the class of
the static model that decides. Allowing a generative or probabilistic `assist` component in a critical use, under
human in the loop, is LUSMID's reading of the draft, put to consultees (E.4, question 18).

### G.3 Use cases

"Usual criticality" is a starting point only. The site decides through its risk assessment (Annex 22 draft s.2.3)
and records it in `criticality_ref`. "Model components to consider" lists, as `decision` components, model types the
draft does not exclude for that criticality and that fit the data type, and, as `assist` components, where LUSMID's
reading (R6-25a) lets a generative or probabilistic model help under human in the loop. It is not a recommendation
and not a statement that a model will pass testing.

| Use case | Model components to consider (role) | Not as a critical `decision` component | Usual criticality | Evidence LUSMID needs |
|---|---|---|---|---|
| Automated visual inspection of filled units | `deep_learning_vision` (frozen) or `ml_classical` on measured features (`decision`) | Generative, online, probabilistic | Critical: it accepts or rejects units. EU GMP Annex 1 s.8.32-8.33 sets the bar for automated inspection (Annex A, row A20) | Level 3 + module C (R4-03); draft vi-images profile; predictions with confidence and feature attribution reviewed in testing (s.8, s.9; P3C-PRD-01) |
| Process monitoring and PAT | `statistical_classical` (PLS, PCA, MSPC), `ml_classical`, `deep_learning_sequence` (frozen) (`decision`) | Online, probabilistic, generative | Critical when it supports release or control decisions (Chapter 4 draft s.4.23 names "batch release based on in-process controls and process analytical technologies"). Non-critical when it only informs engineers | Critical: Level 3 + module C. Monitoring baseline and drift metrics (s.10.3-10.4; P3-MON-01) |
| Predictive maintenance | `ml_classical`, `deep_learning_sequence`, `statistical_classical` | Not usually critical | Usually non-critical (it plans work; qualification and calibration decisions stay with people). Critical if it replaces a GMP calibration or qualification decision | Level 3; module C MAY. HITL MUST for a probabilistic or generative component |
| Deviation and CAPA text triage | Critical: `ml_classical` text classifier or frozen `deep_learning_sequence` (`decision`); `generative_llm` only as `assist`, with HITL. Non-critical: also `generative_llm` in any role, with HITL | `generative_llm` and any non-static model | Site decides: triage that can change the classification, timeliness or depth of an investigation may be critical (note under 6.13.1) | Critical: Level 3 + module C. LLM component: HITL declared, `hitl_log` (R6-38, P3-HIT-01), free-text redaction (L2-11c) |
| Batch record review | `rule_based` review by exception (Annex 11) (`decision`); `ml_classical` anomaly flags (`decision` when frozen, or `assist`); `generative_llm` summaries (`assist`, with HITL) | Generative, online, probabilistic | Critical when it removes or replaces a human check of release-relevant entries. Non-critical when every flagged and unflagged entry is still reviewed by a person | Rule-based only: Level 2 (Annex 11 evidence). With AI components: Level 3; critical: + module C. Records of human review (s.10.5; FDA example, Annex A row A29). Worked declaration in G.5 |
| Stability trending | `statistical_classical` (frozen regression); `probabilistic_bayesian` in deterministic form (`decision`) | Probabilistic, online, generative | Critical when it sets shelf life or decides out-of-trend results. Non-critical for early-warning views | Critical: Level 3 + module C. Subgroups per product, strength and pack (s.3.2; P3-SUB-01) |
| Supplier data (certificate-of-analysis review, supplier risk ranking) | `rule_based` or `ml_classical` for CoA value checks (`decision`); `ml_classical` for risk ranking; `generative_llm` for extracting values from documents (`assist`, with HITL; every value verified by a person) | Generative for acceptance of material data | CoA data acceptance: critical. Ranking suppliers for audit planning: usually non-critical | Critical: Level 3 + module C. LLM extraction: an `assist` component with HITL; every value verified by a person and logged (R6-38). Worked declaration in G.5 |

### G.4 How to declare a use, step by step

1. **Decide criticality with QA.** Ask whether the output has direct impact on patient safety, product quality or
   data integrity (Annex 22 draft s.1). Record the decision and its risk assessment; put the pointers in
   `criticality_ref` and `risk_assessment_ref`. If in doubt, declare `critical`: an unreadable value is read as
   critical anyway (R6-25b).
2. **List the model components.** Add one entry to `model_components` for each model in the use, with its family
   from G.2 (Table 6.13.1-A). There is no "other": if none fits, raise it with the LUSMID editors.
3. **Give each component its class and role.** Class: does it generate content (`generative`)? Does it learn in use
   (`dynamic`)? Can identical inputs give different outputs (`probabilistic`)? If none, it is
   `static_deterministic`; show in testing that identical inputs give identical outputs. Role: `decision` if its
   output decides or directly drives a GMP action; `assist` if it drafts, ranks or flags and a person or a decision
   component makes the call. If unsure, declare `decision`: a missing role is read as `decision` anyway (R6-25b).
4. **Check the combination before you build.**
   - `critical` with a `decision` component that is not `static_deterministic`: P3-INT-03 fails. Nothing clears it.
     Change the design (freeze the model, or take the generative step out of the decision path). Criticality is
     not changed to pass this check: it follows the site's risk assessment (Annex 22 draft s.2.3). If that
     assessment is revised for other reasons, record the new decision in `criticality_ref`.
   - `critical` with a `dynamic`, `probabilistic` or `generative` `assist` component: declare human in the loop,
     its description and an operator-monitoring pointer (P3-INT-03, P3-INT-04). Keep the `hitl_log` (P3-HIT-01).
   - `non_critical` with a `probabilistic` or `generative` component: the same human-in-the-loop declaration
     (P3-INT-04).
   - A class not allowed for its family (for example `generative_llm` declared `static_deterministic`): P3-INT-05
     fails.
5. **Fill the rest of `intended_use.json`.** Sample space, subgroups, input features, SME approver and approval
   time, before acceptance testing (s.3.1-3.2; P3-INT-01, P3-INT-02).
6. **Add the evidence for the level.** Critical: Level 3 and module C. Non-critical: Level 3; module C MAY.
7. **Run the validator.** It reads the pinned baseline (`lusmid.regulatory_baseline`) and reports P3-INT-03,
   P3-INT-04 and P3-INT-05 with the rule and the source sentence. A failure means LUSMID cannot confirm Level 3 for
   the declared use. It is a LUSMID result, not a regulatory finding (R15-07).

### G.5 Worked declarations

Components are written {family, class, role}. "HITL" means `human_in_the_loop.declared` = `true` with a description
and an operator-monitoring pointer.

| Declared | Result |
|---|---|
| `critical`; {`deep_learning_vision`, `static_deterministic`, `decision`} | P3-INT-03, -04, -05 pass |
| `critical`; {`generative_llm`, `generative`, `decision`}; `annex22_scope_ref` resolved; HITL | P3-INT-03 fails (E); the pointer and HITL do not clear it |
| `critical`; {`generative_llm`, `generative`} with no role | Read as `decision`: P3-INT-03 fails (E); P3-INT-05 fails (E, no role) |
| Batch record review, `critical`; {`rule_based`, `static_deterministic`, `decision`}, {`ml_classical`, `static_deterministic`, `assist`}, {`generative_llm`, `generative`, `assist`}; HITL | P3-INT-03, -04, -05 pass |
| The same without HITL | P3-INT-03 fails (E, generative `assist` component without HITL); P3-INT-04 fails (E) |
| Supplier data, `critical`; {`ml_classical`, `static_deterministic`, `decision`}, {`generative_llm`, `generative`, `assist`}; HITL | P3-INT-03, -04, -05 pass |
| `non_critical`; {`generative_llm`, `generative`, `assist`}; no HITL | P3-INT-04 fails (E) |
| `non_critical`; {`generative_llm`, `static_deterministic`, `decision`} | P3-INT-05 fails (E) |
| `non_critical`; {`online_learning`, `dynamic`, `decision`}; no HITL | P3-INT-04 warns (W) |
| criticality missing; {`probabilistic_bayesian`, `probabilistic`, `decision`} | P3-INT-01 fails; P3-INT-03 fails (read as critical) |

The batch record review declaration, in part (other keys as in 6.13.1):

```json
{
  "criticality": "critical", "criticality_ref": "ref-qa-scope-11",
  "model_components": [
    {"model_family": "rule_based", "model_class": "static_deterministic", "role": "decision"},
    {"model_family": "ml_classical", "model_class": "static_deterministic", "role": "assist"},
    {"model_family": "generative_llm", "model_class": "generative", "role": "assist"}
  ],
  "human_in_the_loop": {"declared": true, "description": "A qualified reviewer reads every flag and summary and decides; the summary is never the record of review", "operator_monitoring_ref": "ref-sop-hitl-02"}
}
```

## Annex H: Legal notices

**Status of this section.** A lawyer has not reviewed these notices.

In these notices, "we" and "us" mean Priya Life Science, its owners, its editors and everyone who contributes to LUSMID. "You" means the person and the organisation that uses LUSMID or this document. "LUSMID" means the standard, the software, the use gate, the forms and the examples.

**If you do not accept these notices, do not use LUSMID or this document.** They do not take away any right that the open licences in H.9 give you.

**H.1 Draft, for professionals.** LUSMID 0.1 and this document are drafts by Priya Life Science (Ireland). They can contain errors, be incomplete, change or be withdrawn at any time. They are not for live GMP use. They are written for organisations and trained professionals, not for consumers or patients.

**H.2 No advice.** This document is general information. It is not legal, regulatory, data protection, medical or quality advice, and reading or using it creates no adviser or client relationship. Laws and guidelines change, and this document may be out of date. Always check the official text, and get advice for your own case and your own country.

**H.3 No approval or endorsement.** LUSMID is independent. The European Commission, the European Medicines Agency, the HPRA, the US FDA, the Data Protection Commission and other authorities have not reviewed, approved or endorsed it. Their texts are named only so that you can find them. The official texts always come first.

**H.4 What a result means.** A LUSMID report is a self-check made by software. It is not a certification, an audit, a validation or a regulatory assessment. "No blocking rule was found" is not an approval and does not show that a law or GMP rule is met. The software can miss a problem or report one that is not there. It sees only what you declare. A "DO NOT USE" result is a LUSMID result, not a finding by an authority.

**H.5 Your responsibility.** You alone are responsible for:

- your data, systems, products, batches, staff, contracts and authorisations
- checking that LUSMID is suitable for your purpose, and validating it where your rules ask for that
- the answers you give the gate and the evidence you point to
- every decision, including batch release. The QP's duties do not change
- meeting the law, GMP and your contracts, including your client's permission to use its data
- claims by your clients, patients, staff, authorities or others that come from your use of LUSMID.

**H.6 No warranty.** LUSMID and this document are provided "as is" and "as available". To the fullest extent the law allows, we give no warranty, condition or promise of any kind, stated or implied. This includes accuracy, completeness, suitability for a purpose, quality, security, freedom from errors or viruses, and not infringing the rights of others. Sections 7 and 8 of the Apache License 2.0 (software) and section 5 of CC BY 4.0 (the standard and this document) also apply.

**H.7 No liability.** To the fullest extent the law allows, we are not liable for any loss or damage connected with LUSMID or this document, or with not being able to use them. This applies to every legal ground, including contract, negligence and breach of a legal duty, and to direct and indirect loss, even if we were told that the loss could happen. It includes:

- lost, changed, damaged, leaked or wrongly deleted data
- wrong, missing or misunderstood check results and gate results
- anything an AI produces, decides or does
- lost, rejected or recalled batches, shortages and stopped production
- inspection findings, refused or withdrawn authorisations, fines and other action by an authority
- lost profit, business, contracts, time or reputation
- system failure, security incidents and the cost of repair or replacement
- claims that others make against you.

**What cannot be excluded.** Nothing in these notices limits or excludes a liability that the law does not allow to be limited or excluded, for example for fraud.

**H.8 Building LUSMID into a product.** The new EU Product Liability Directive, (EU) 2024/2853, covers products placed on the market after 9 December 2026, and software counts as a product. It does not apply to free and open-source software developed or supplied outside a commercial activity (Article 2(2)). A manufacturer that builds such software into its own commercial product can be liable for it (recital 15). Towards an injured person, that liability cannot be excluded by contract (Article 15). Check the Irish law that puts the directive into effect.

**H.9 Licences.** The software is under the Apache License 2.0. The standard and this document are under CC BY 4.0. Example data made up for LUSMID is under CC0 1.0. Files from other publishers keep their own licences, listed in `THIRD_PARTY_NOTICES.md`. These licences do not cover your data, which stays yours or your client's.

**You must credit us when you share it.** If you share or publish LUSMID or this document, changed or not, the licences require you to name Priya Life Science. Put this line where readers can easily find it, for example on the web page or in the document, and keep both links:

> LUSMID by Priya Life Science, licensed under CC BY 4.0, provided "as is" without warranty. Web page: https://priyalifescience.com/lusmid. Source: https://github.com/priyalifescience/lusmid

- If you changed something, say so.
- If you share the software, or a product that contains it, also keep the files `LICENSE` and `NOTICE`.
- If you use LUSMID only inside your organisation, you do not need to show the line. If you say in public that you use LUSMID, we ask you to show it there too.
- The credit must not suggest that Priya Life Science approves you, your product or your data.

**H.10 Name.** LUSMID is the name Priya Life Science uses for this standard. It is not a registered trade mark and has not been legally cleared. Do not show it with the ® sign or call it registered. In Ireland it is an offence to knowingly present a mark as registered when it is not (Trade Marks Act 1996, section 94). Other names in this document belong to their owners. Tools made by others must say that they are not connected with Priya Life Science.

| You may say | You may not say |
|---|---|
| "Implements LUSMID 0.1, Level 2 (self-checked with lusmid-validate 0.1.0 on 15 December 2026)" | "LUSMID certified", "LUSMID approved" or "LUSMID compliant" |
| "Compatible with LUSMID" | "GMP-validated by LUSMID" |
| "The LUSMID gate found no blocking rule on [date]" | "LUSMID shows that we meet Annex 22" |

**H.11 Privacy.** The checks run on your computer. The tool has no function that sends your data to Priya Life Science. Do not send us client, patient or staff data when you ask for help. Use made-up data instead.

**H.12 Patents.** The Apache License 2.0 includes a patent licence for the software. CC BY 4.0 gives no patent rights in the standard. A separate patent promise is planned but not yet made.

**H.13 Governing law and disputes.** The law of Ireland applies to these notices and to any dispute or claim connected with LUSMID or this document, including a claim that is not based on a contract. Only the courts of Ireland can decide such a dispute. Both rules apply to the fullest extent the law allows. They do not take away a right, or a choice of court, that the law gives you and that cannot be excluded. Please write to us first (H.24), so that we can try to solve the problem without a court. This notice does not change the open licences in H.9.

**H.14 How this document was made.** It was written with AI assistance, and reviewed and approved by a person at Priya Life Science.

**H.15 Your data and backups.** Work only on copies, never on original records. Make a backup before you run any command. Some commands write or replace files in the package folder. LUSMID is not a backup, an archive or a records system, and we cannot recover your data.

**H.16 Security.** LUSMID has not had an independent security test. Your IT must review it before installing it. You are responsible for access rights, network protection and the computer it runs on.

**H.17 Software, AI and websites of others.** LUSMID uses open-source packages made by others, and this document links to other websites. We do not control them and are not responsible for them. We do not supply, test or recommend any AI model.

**H.18 Free, with no obligation.** LUSMID is a free open-source project. Anyone may use it under the open licences, and nobody pays us for it. By publishing it we take on no obligation to you. We may answer questions, correct errors or publish new versions, but we have no duty to do so. Any help we give is also covered by these notices.

**H.19 Changed versions.** Anyone may adapt LUSMID and this document. We are not responsible for a version, translation or product that somebody else made or changed.

**H.20 If one part is not valid.** If a court finds that one part of these notices is not valid, the other parts continue to apply.

**H.21 Not for patient care.** LUSMID and this document are not medical devices. They are not made for the diagnosis, treatment or monitoring of patients, or for any use where an error could directly cause death, injury or serious damage. Do not use them for that.

**H.22 Only these written notices count.** Nothing that we say or write elsewhere, for example in an email, a talk, a demonstration or a social media post, is a warranty or widens our responsibility.

**H.23 Language.** If a translation differs from the English text, the English text applies.

**H.24 Contact.** Priya Life Science, info@priyalifescience.com, priyalifescience.com.
