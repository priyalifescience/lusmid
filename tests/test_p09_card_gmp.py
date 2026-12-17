"""P09: P1-CARD-01, P1-LNT-01, P2-REC-01, P2-PII-01, P2-PII-02. FICTIONAL data only."""
import json

from helpers import CSV, README, sha, write_package
from lusmid.cli import validate


def run(folder, mutate=None, qms=None, **kw):
    write_package(str(folder), mutate, **kw)
    rep, code = validate(str(folder), quiet=True, qms_index=qms)
    return {c["id"]: c for c in rep["checks"]}, code


def msgs(c):
    return " | ".join(f["message"] for f in c.get("findings", []))


def readme(new):
    def m(desc, files):
        b = new.encode()
        files["README.md"] = b
        r = next(r for r in desc["resources"] if r["path"] == "README.md")
        r["bytes"], r["hash"] = len(b), "sha256:" + sha(b)
    return m


# ---- P1-CARD-01 ----

def test_card_good(tmp_path):
    c, _ = run(tmp_path)
    assert c["P1-CARD-01"]["status"] == "pass", c["P1-CARD-01"]
    assert c["P1-LNT-01"]["status"] == "pass", c["P1-LNT-01"]


def test_card_missing_section_and_empty_section(tmp_path):
    text = README.replace("## Maintenance\n\nMaintained with the test suite; changes follow the code history.\n", "")
    text = text.replace("## Motivation\n\nTest input for the LUSMID self-check tool.\n", "## Motivation\n\n")
    c, _ = run(tmp_path, readme(text))
    m = msgs(c["P1-CARD-01"])
    assert "Maintenance" in m and "'Motivation' is empty" in m


def test_card_heading_match_is_case_and_slash_space_insensitive(tmp_path):
    text = README.replace("## Preprocessing / cleaning / labelling", "## PREPROCESSING/Cleaning/ labelling")
    c, _ = run(tmp_path, readme(text))
    assert c["P1-CARD-01"]["status"] == "pass", c["P1-CARD-01"]


def test_card_heading_wrong_level_fails(tmp_path):
    c, _ = run(tmp_path, readme(README.replace("## Collection", "### Collection")))
    assert "Collection" in msgs(c["P1-CARD-01"])


def test_card_not_for_list_required(tmp_path):
    text = README.replace("Not for:\n- any real batch decision\n- training or testing a model\n", "")
    c, _ = run(tmp_path, readme(text))
    assert "Not for" in msgs(c["P1-CARD-01"])
    text = README.replace("Not for:\n- any real batch decision\n- training or testing a model\n", "Not for:\n\n")
    c, _ = run(tmp_path / "b", readme(text))
    assert "Not for" in msgs(c["P1-CARD-01"])


def test_card_front_matter_roles(tmp_path):
    c, _ = run(tmp_path, readme(README.replace("lusmid_reviewer_role: qa_reviewer\n", "")))
    assert "lusmid_reviewer_role" in msgs(c["P1-CARD-01"])
    c, _ = run(tmp_path / "b", readme(README.split("---\n", 2)[2]))
    assert c["P1-CARD-01"]["status"] == "fail" and "front matter" in msgs(c["P1-CARD-01"])


def test_card_never_na(tmp_path):
    def m(desc, files):
        desc["lusmid"]["not_applicable"] = [{"item": "P1-CARD-01", "justification": "no card",
                                             "decided_by": "U-AAAAAA", "decided_at": "2027-01-10"}]
    c, _ = run(tmp_path, m)
    assert c["P1-CARD-01"]["status"] == "fail"


# ---- P1-LNT-01 ----

def test_lint_card_claim_fails(tmp_path):
    text = README.replace("Test input for the LUSMID self-check tool.",
                          "This dataset is GMP-compliant and certified by our team.")
    c, _ = run(tmp_path, readme(text))
    m = msgs(c["P1-LNT-01"])
    assert c["P1-LNT-01"]["status"] == "fail" and "certified" in m and "'compliant'" in m


def test_lint_field_description_and_allow_list(tmp_path):
    def m(desc, files):
        desc["resources"][0]["schema"]["fields"][5]["description"] = "Approved for release"
    c, _ = run(tmp_path, m)
    assert c["P1-LNT-01"]["status"] == "fail" and "field passed" in json.dumps(c["P1-LNT-01"])

    def m2(desc, files):
        desc["resources"][0]["schema"]["fields"][5]["description"] = "Batch passed; see the approval record and QP certification"
    c, _ = run(tmp_path / "b", m2)
    assert c["P1-LNT-01"]["status"] == "advisory", c["P1-LNT-01"]
    assert "QP certification" in msgs(c["P1-LNT-01"])


def test_lint_other_languages(tmp_path):
    text = README.replace("Test input for the LUSMID self-check tool.", "Datensatz ist GMP-konform.")
    c, _ = run(tmp_path, readme(text))
    assert c["P1-LNT-01"]["status"] == "fail"  # a hyphen is a word boundary: "GMP-konform" is caught
    text = README.replace("Test input for the LUSMID self-check tool.", "Le jeu de données est conforme.")
    c, _ = run(tmp_path / "b", readme(text))
    assert c["P1-LNT-01"]["status"] == "fail"


def test_lint_crosswalk_scans_only_notes_and_artefacts(tmp_path):
    def m(desc, files):
        cw = {"rows": [{"expectation": "Systems must be validated and certified",
                        "lusmid_artefacts": ["record_status"], "notes": "supports evidence for"}]}
        b = json.dumps(cw).encode()
        files["crosswalk.json"] = b
        desc["resources"].append({"name": "crosswalk", "path": "crosswalk.json", "lusmid:role": "view",
                                  "mediatype": "application/json", "bytes": len(b), "hash": "sha256:" + sha(b)})
    c, _ = run(tmp_path, m)
    assert c["P1-LNT-01"]["status"] == "pass", c["P1-LNT-01"]


def test_lint_badge_text(tmp_path):
    write_package(str(tmp_path))
    (tmp_path / "badge.svg").write_text("<svg><text>LUSMID certified</text></svg>", encoding="utf-8")
    rep, _ = validate(str(tmp_path), quiet=True)
    c = {x["id"]: x for x in rep["checks"]}["P1-LNT-01"]
    assert c["status"] == "fail" and "badge" in json.dumps(c)


# ---- gmp_record package (fictional) ----

GMP_CSV = (
    "batch_id,product_code,started_at,yield_pct,tablet_count,passed,analyst,comment\r\n"
    "FX-0001,PRD-A,2027-01-04T08:00:00+00:00,97.5,120000,true,U-7Q2K9P,ok\r\n"
    "FX-0002,PRD-A,2027-01-05T08:00:00+00:00,96.1,118500,true,U-5KD20M,ok\r\n"
)
APPROVAL_SHA = "a" * 64


def gmp(**over):
    o = {"status": "derived_extract", "medium": "electronic", "csv": GMP_CSV, "refs": True, "personal": "none",
         "provenance": None}
    o.update(over)

    def m(desc, files):
        lb = desc["lusmid"]
        lb.update(record_class="gmp_record", profiles=["lusmid:gmp-record/0.1"], synthetic_example=False,
                  actor_id_pattern="^U-[A-Z0-9]{6}$", personal_data=o["personal"],
                  governance={"gmp_scope_decision": {"decision": "in_gmp",
                                                     "approval": {"ref_id": "ref-scope-01", "sha256": APPROVAL_SHA}}})
        if o["personal"] == "pseudonymised":
            lb["identity_map_ref"] = {"ref_id": "ref-idmap-01"}
        b = o["csv"].encode()
        files["data/batches.csv"] = b
        r = desc["resources"][0]
        r["bytes"], r["hash"] = len(b), "sha256:" + sha(b)
        s = r["schema"]
        s["fields"] += [{"name": "analyst", "type": "string", "description": "Pseudonymous analyst ID"},
                        {"name": "comment", "type": "string", "description": "Free-text comment"}]
        if o["status"]:
            s["lusmid:recordStatus"] = o["status"]
        if o["medium"]:
            s["lusmid:originalMedium"] = o["medium"]
        s["lusmid:systemOfRecord"] = {"ref_id": "ref-mes-01"}
        if o["refs"]:
            refs = {"$schema": "https://w3id.org/lusmid/schemas/0.1/refs.schema.json", "refs": [
                {"ref_id": "ref-scope-01", "kind": "approval", "system": "eqms:QMS-01", "document_id": "QA-SCOPE-0007",
                 "version": "1", "approved_at": "2027-01-08T10:00:00+00:00", "sha256": APPROVAL_SHA,
                 "retrieved_at": "2027-01-10T08:00:00+00:00", "attested_by": "U-5KD20M"},
                {"ref_id": "ref-mes-01", "kind": "validation_report", "system": "eqms:QMS-01",
                 "document_id": "VAL-MES-0001", "version": "2", "retrieved_at": "2027-01-10T08:00:00+00:00",
                 "attested_by": "U-5KD20M"}]}
            rb = json.dumps(refs, indent=2).encode()
            files["evidence/refs.json"] = rb
            desc["resources"].append({"name": "refs", "path": "evidence/refs.json", "lusmid:role": "evidence",
                                      "mediatype": "application/json", "bytes": len(rb), "hash": "sha256:" + sha(rb)})
        if o["provenance"] is not None:
            pb = json.dumps(o["provenance"]).encode()
            files["provenance.json"] = pb
            desc["resources"].append({"name": "provenance", "path": "provenance.json", "lusmid:role": "evidence",
                                      "mediatype": "application/json", "bytes": len(pb), "hash": "sha256:" + sha(pb)})
    return m


def qms(tmp_path, sha_value=APPROVAL_SHA, status="effective"):
    p = tmp_path / "qms_index.csv"
    p.write_text("ref_id,system,document_id,version,status,effective_from,effective_to,approved_at,sha256,bound_sha256\n"
                 f"ref-scope-01,eqms:QMS-01,QA-SCOPE-0007,1,{status},2027-01-08,,2027-01-08T10:00:00+00:00,"
                 f"{sha_value},\n", encoding="utf-8")
    return str(p)


def test_gmp_items_nothing_to_check_for_research(tmp_path):
    # R4-10 keeps n/a-justified for recorded entries; an absent subject is a pass with nothing to check (P14)
    c, _ = run(tmp_path)
    for cid in ("P2-REC-01", "P2-PII-01", "P2-PII-02"):
        assert c[cid]["status"] == "pass" and c[cid]["reason"].startswith("nothing to check")


def test_gmp_good_package_passes_level_1(tmp_path):
    c, code = run(tmp_path / "pkg", gmp(), qms=qms(tmp_path))
    bad = {k: v for k, v in c.items() if v.get("level", 1) == 1 and v["status"] not in ("pass", "n/a-justified", "advisory")}
    assert not bad and code == 0, bad


def test_rec01_without_qms_index_warns(tmp_path):
    # CC-40 (owner decision 11 Dec 2026, R15-10a): without an index the pointer is format-only and the check warns
    c, _ = run(tmp_path / "pkg", gmp())
    assert c["P2-REC-01"]["status"] == "warn" and "no QMS index given" in msgs(c["P2-REC-01"])


def test_rec01_qms_mismatch_and_withdrawn(tmp_path):
    c, _ = run(tmp_path / "a", gmp(), qms=qms(tmp_path, sha_value="b" * 64))
    assert "not the one cited" in msgs(c["P2-REC-01"])
    c, _ = run(tmp_path / "b", gmp(), qms=qms(tmp_path, status="withdrawn"))
    assert "withdrawn" in msgs(c["P2-REC-01"])


def test_rec01_table_declarations(tmp_path):
    c, _ = run(tmp_path / "a", gmp(status=None, medium=None), qms=qms(tmp_path))
    m = msgs(c["P2-REC-01"])
    assert "recordStatus" in m and "originalMedium" in m
    c, _ = run(tmp_path / "b", gmp(status="true_copy"), qms=qms(tmp_path))
    assert "trueCopyProcedure" in msgs(c["P2-REC-01"])
    c, _ = run(tmp_path / "c", gmp(status="original", medium="paper"), qms=qms(tmp_path))
    assert "derived_extract" in msgs(c["P2-REC-01"])


def test_rec01_refs_missing(tmp_path):
    c, _ = run(tmp_path / "pkg", gmp(refs=False), qms=qms(tmp_path))
    assert "evidence/refs.json" in msgs(c["P2-REC-01"])


def test_rec01_never_na_for_gmp(tmp_path):
    def m(desc, files):
        gmp()(desc, files)
        desc["lusmid"]["not_applicable"] = [{"item": "P2-REC-01", "justification": "x", "decided_by": "U-AAAAAA",
                                             "decided_at": "2027-01-10"}]
    c, _ = run(tmp_path / "pkg", m, qms=qms(tmp_path))
    assert c["P2-REC-01"]["status"] == "fail"


def test_pii01_role_only_actor_fails(tmp_path):
    csv = GMP_CSV.replace("U-5KD20M", "QA")
    c, _ = run(tmp_path / "pkg", gmp(csv=csv), qms=qms(tmp_path))
    assert c["P2-PII-01"]["status"] == "fail" and "'QA'" in msgs(c["P2-PII-01"])


def test_pii01_email_and_name_warn_or_fail(tmp_path):
    csv = GMP_CSV.replace("U-5KD20M", "Mary Byrne").replace(",ok\r\nFX-0002", ",see mary.byrne@example.org\r\nFX-0002")
    c, _ = run(tmp_path / "pkg", gmp(csv=csv), qms=qms(tmp_path))
    m = msgs(c["P2-PII-01"])
    assert c["P2-PII-01"]["status"] == "fail" and "personal name" in m and "e-mail" in m


def test_pii01_free_text_title_warns(tmp_path):
    csv = GMP_CSV.replace(",ok\r\nFX-0002", ",checked with Dr Byrne\r\nFX-0002")
    c, _ = run(tmp_path / "pkg", gmp(csv=csv), qms=qms(tmp_path))
    assert c["P2-PII-01"]["status"] == "warn" and "Dr Byrne" in msgs(c["P2-PII-01"])


def test_pii02_pseudonymised_table_must_be_derived(tmp_path):
    prov = {"activities": [{"id": "act-pseudo-01", "kind": "pseudonymisation", "generated": ["data/batches.csv"]}]}
    c, _ = run(tmp_path / "a", gmp(status="original", provenance=prov), qms=qms(tmp_path))
    assert c["P2-PII-02"]["status"] == "fail" and "provenance" in msgs(c["P2-PII-02"])
    c, _ = run(tmp_path / "b", gmp(status="original", personal="pseudonymised"), qms=qms(tmp_path))
    assert c["P2-PII-02"]["status"] == "fail" and "pseudonymised" in msgs(c["P2-PII-02"])
    c, _ = run(tmp_path / "c", gmp(status="derived_extract", provenance=prov), qms=qms(tmp_path))
    assert c["P2-PII-02"]["status"] == "pass"
