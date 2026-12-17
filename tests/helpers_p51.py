"""P51 (scale and formats): good packages of any row count, as CSV or Parquet, built on the existing helpers.

  make_l1(folder, n, fmt="csv")       Level 1 package of tests/helpers.py with n rows in data/batches.<fmt>
  make_multi(folder, n, fmt="csv")    Level 1 package with three related data tables (batches, qc_results with a
                                      foreign key to batches, and a code list); fmt "mixed" = one CSV, two Parquet
  make_l2(folder, n, fmt="csv")       public_reference Level 2 package of tests/helpers_l2.make_public, n rows
  make_l3(folder, n, fmt="csv")       Level 3 package of tests/helpers_l3.make_l3, n rows (fmt "parquet" turns the
                                      data table and the code list into Parquet: no CSV table is left)

fmt "parquet" writes every table as Parquet (with real Arrow types: timestamp with time zone, int64, double, bool).
Evidence CSV files whose format the specification fixes (exclusions.csv, splits.csv, model_bindings.csv, ...) stay
CSV. FICTIONAL data only: no real company, site, person, product or model. Results are self-check results, not
certifications.
"""
import io
import json
import os

import helpers as h1
import helpers_l2 as h2
import helpers_l3 as h3

PARQUET_MT = "application/vnd.apache.parquet"


def parquet_bytes(columns):
    """columns: {name: pyarrow array}. Uncompressed, one row group per 128k rows, deterministic bytes."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    buf = io.BytesIO()
    pq.write_table(pa.table(columns), buf, compression="NONE", row_group_size=131072)
    return buf.getvalue()


def _as_parquet(res, path):
    res["path"] = path
    res["format"] = "parquet"
    res["mediatype"] = PARQUET_MT
    res.pop("encoding", None)


# ---- Level 1 ---------------------------------------------------------------------------------------------------

def l1_columns(n):
    ids = [f"FX-{i + 1:07d}" for i in range(n)]
    prod = ["PRD-A" if i % 3 else "PRD-B" for i in range(n)]
    mins = [i * 7 for i in range(n)]  # one batch every 7 minutes from 2027-01-04
    yld = [round(90.0 + (i % 97) * 0.1, 1) for i in range(n)]
    count = [100000 + (i % 5000) for i in range(n)]
    passed = [i % 11 != 0 for i in range(n)]
    return ids, prod, mins, yld, count, passed


def _ts(minute):
    import datetime as dt
    return dt.datetime(2027, 1, 4, tzinfo=dt.timezone.utc) + dt.timedelta(minutes=minute)


def l1_data(n, fmt):
    ids, prod, mins, yld, count, passed = l1_columns(n)
    if fmt == "csv":
        lines = ["batch_id,product_code,started_at,yield_pct,tablet_count,passed"]
        lines += [f"{a},{b},{_ts(m).isoformat()},{y:.1f},{c},{'true' if p else 'false'}"
                  for a, b, m, y, c, p in zip(ids, prod, mins, yld, count, passed)]
        return ("\r\n".join(lines) + "\r\n").encode("utf-8")
    import pyarrow as pa
    return parquet_bytes({"batch_id": pa.array(ids, pa.string()), "product_code": pa.array(prod, pa.string()),
                          "started_at": pa.array([_ts(m) for m in mins], pa.timestamp("us", tz="UTC")),
                          "yield_pct": pa.array(yld, pa.float64()), "tablet_count": pa.array(count, pa.int64()),
                          "passed": pa.array(passed, pa.bool_())})


def make_l1(folder, n, fmt="csv"):
    """helpers.write_package with n rows. Returns the descriptor."""
    path = f"data/batches.{fmt}"
    files = {path: l1_data(n, fmt), "README.md": h1.README.encode()}
    if fmt != "csv":
        files["data/batches.csv"] = b""  # placeholder for helpers.descriptor, dropped below

    def mutate(desc, fs):
        if fmt != "csv":
            fs.pop("data/batches.csv")
            r = desc["resources"][0]
            _as_parquet(r, path)
            b = fs[path]
            r["bytes"], r["hash"] = len(b), "sha256:" + h1.sha(b)
    os.makedirs(folder, exist_ok=True)
    return h1.write_package(str(folder), mutate=mutate, files=files)


# ---- several data tables (Level 1) -----------------------------------------------------------------------------

QC_FIELDS = [
    {"name": "result_id", "type": "string", "description": "Result identifier"},
    {"name": "batch_id", "type": "string", "description": "Batch the sample came from"},
    {"name": "test_code", "type": "string", "description": "Test code (code list test_codes)"},
    {"name": "result_pct", "type": "number", "description": "Result", "lusmid:unit": "%"},
]
CODE_FIELDS = [{"name": "code", "type": "string", "description": "Test code"},
               {"name": "label", "type": "string", "description": "Meaning"}]
TEST_CODES = [("ASSAY", "Assay"), ("DISS30", "Dissolution at 30 minutes"), ("WATER", "Water content")]


def multi_files(n, fmt):
    """{path: bytes} for the three tables. fmt csv, parquet or mixed (batches CSV, the other two Parquet)."""
    f_b = "csv" if fmt in ("csv", "mixed") else "parquet"
    f_o = "csv" if fmt == "csv" else "parquet"
    ids = [f"FX-{i + 1:07d}" for i in range(n)]
    q_ids = [f"QC-{i + 1:07d}" for i in range(n)]
    q_batch = [ids[(i * 7) % n] for i in range(n)]
    q_code = [TEST_CODES[i % 3][0] for i in range(n)]
    q_val = [round(95.0 + (i % 101) * 0.1, 1) for i in range(n)]
    out = {f"data/batches.{f_b}": l1_data(n, f_b)}
    if f_o == "csv":
        out["data/qc_results.csv"] = h2.csv_bytes([f["name"] for f in QC_FIELDS],
                                                  [[a, b, c, f"{v:.1f}"] for a, b, c, v in
                                                   zip(q_ids, q_batch, q_code, q_val)])
        out["codelists/test_codes.csv"] = h2.csv_bytes(["code", "label"], [list(t) for t in TEST_CODES])
    else:
        import pyarrow as pa
        out["data/qc_results.parquet"] = parquet_bytes({
            "result_id": pa.array(q_ids, pa.string()), "batch_id": pa.array(q_batch, pa.string()),
            "test_code": pa.array(q_code, pa.string()), "result_pct": pa.array(q_val, pa.float64())})
        out["codelists/test_codes.parquet"] = parquet_bytes({
            "code": pa.array([t[0] for t in TEST_CODES], pa.string()),
            "label": pa.array([t[1] for t in TEST_CODES], pa.string())})
    return out


def make_multi(folder, n, fmt="csv"):
    data = multi_files(n, fmt)
    files = dict(data)
    files["README.md"] = h1.README.encode()
    b_path = next(p for p in data if p.startswith("data/batches."))
    files.setdefault("data/batches.csv", data[b_path])

    def mutate(desc, fs):
        if b_path != "data/batches.csv":
            fs.pop("data/batches.csv")
        res = desc["resources"]
        res[0] = _res(desc, "batches", b_path, fs[b_path], res[0]["schema"])
        qc_schema = {"fields": json.loads(json.dumps(QC_FIELDS)), "primaryKey": ["result_id"], "missingValues": [""],
                     "foreignKeys": [{"fields": ["batch_id"], "reference": {"resource": "batches",
                                                                              "fields": ["batch_id"]}},
                                     {"fields": ["test_code"], "reference": {"resource": "test_codes",
                                                                               "fields": ["code"]}}]}
        q_path = next(p for p in fs if p.startswith("data/qc_results."))
        c_path = next(p for p in fs if p.startswith("codelists/test_codes."))
        res.insert(1, _res(desc, "qc_results", q_path, fs[q_path], qc_schema))
        cl = _res(desc, "test_codes", c_path, fs[c_path], {"fields": json.loads(json.dumps(CODE_FIELDS)),
                                                            "primaryKey": ["code"], "missingValues": [""]})
        cl["lusmid:role"] = "codelist"
        cl["version"] = "2027.1.0"
        res.insert(2, cl)
    os.makedirs(folder, exist_ok=True)
    return h1.write_package(str(folder), mutate=mutate, files=files)


def _res(desc, name, path, b, schema):
    r = {"name": name, "path": path, "bytes": len(b), "hash": "sha256:" + h1.sha(b), "lusmid:role": "data",
         "type": "table", "format": "csv", "mediatype": "text/csv", "encoding": "utf-8", "schema": schema}
    if path.endswith(".parquet"):
        _as_parquet(r, path)
    return r


# ---- Level 2 (public_reference) -------------------------------------------------------------------------------

def _public_mutate(n, fmt):
    def m(d):
        rows = []
        for i in range(n):
            v = 800.0 + (i % 997) * 0.5
            rows.append([f"EXP-{i + 1:07d}", ("2026-01", "2026-02", "2026-03")[i % 3], "XA" if i % 2 == 0 else "XB",
                         f"{v:.1f}", f"{v / 1000:.4f}", "true"])
        header = ["row_id", "period", "destination_code", "value_eur_thousand", "value_eur_million", "is_synthetic"]
        raw_rows = [r[:4] for r in rows]
        dup_id = f"EXP-{n + 1:07d}"
        raw_rows.append([dup_id] + rows[-1][1:4])  # an exact duplicate of the last row in the source file
        raw = h2.csv_bytes(header[:4], raw_rows)
        if fmt == "csv":
            path, data = "data/exports.csv", h2.csv_bytes(header, rows)
        else:
            import pyarrow as pa
            path = "data/exports.parquet"
            data = parquet_bytes({
                "row_id": pa.array([r[0] for r in rows], pa.string()),
                "period": pa.array([r[1] for r in rows], pa.string()),
                "destination_code": pa.array([r[2] for r in rows], pa.string()),
                "value_eur_thousand": pa.array([float(r[3]) for r in rows], pa.float64()),
                "value_eur_million": pa.array([float(r[4]) for r in rows], pa.float64()),
                "is_synthetic": pa.array([True] * n, pa.bool_())})
            _as_parquet(d.desc["resources"][0], path)
        del d.files["data/exports.csv"]
        d.files[path] = data
        d.files["exclusions.csv"] = h2.csv_bytes(
            ["record_id", "exclusion_scope", "reason_code", "justification", "decided_by", "decided_at", "retained_in",
             "table"], [[dup_id, "package", "DUPLICATE_ROW", f"Exact duplicate of {rows[-1][0]} in the retrieved file",
                         h2.ENGINEER, "2026-12-08T11:00:00+00:00", "sha256:" + h2.sha(raw), "exports"]])
        d.files["evidence/retained_records.csv"] = h2.retained_hash_list("sha256:" + h2.sha(raw), raw)
        d.notes.update(raw_sha=h2.sha(raw), raw_rows=len(raw_rows), rows=n)
        prov = d.docs["provenance.json"]
        a0, a1 = prov["activities"]
        a0["used"][0]["row_count"] = len(raw_rows)
        a0["generated"][0].update(sha256=h2.sha(raw), row_count=len(raw_rows))
        a1["used"][0]["sha256"] = h2.sha(raw)
        a1["generated"][0] = {"entity": path, "sha256": h2.sha(data), "row_count": n}
        prov["transfer"].update(source_count=len(raw_rows), package_count=n)
        prov["transfer"]["control_totals"].update(before=h2.sha(raw), after=h2.list_hash([(path, h2.sha(data))]))
        vals = {h: h2._col(header, rows, h) for h in header}
        res = {"q-pub-01": h2._measure("completeness", vals["value_eur_thousand"]),
               "q-pub-02": h2._measure("uniqueness", vals["row_id"]),
               "q-pub-03": h2._measure("type_conformance", vals["value_eur_thousand"], parse=float),
               "q-pub-04": h2._measure("code_validity", vals["destination_code"], allowed={"XA", "XB"})}
        for c in d.docs["quality.json"]["claims"]:
            c["result"] = round(res[c["id"]], 4)
    return m


def make_l2(folder, n, fmt="csv"):
    return h2.make_public(str(folder), mutate=_public_mutate(n, fmt))


# ---- Level 3 -----------------------------------------------------------------------------------------------------

def l3_rows(n):
    """n batches in blocks of 12 (k 0-11) over the four (product, line) combinations, as helpers_l3._rows."""
    rows = []
    combos = [(p_i, prod, l_i, line) for p_i, prod in enumerate(("FX-P1", "FX-P2"))
              for l_i, line in enumerate(("L1", "L2"))]
    for i in range(n):
        p_i, prod, l_i, line = combos[(i // 12) % 4]
        k = i % 12
        gt = 55.0 + p_i * 2 + l_i + (k % 5) * 0.8
        dt_ = 70.0 + l_i * 3 + (k % 4) * 1.1
        hard = 95.0 + p_i * 10 + (k % 6) * 2.5
        moist = 1.2 + (k % 7) * 0.15 + (1.3 if k == 11 else 0.0)
        rows.append({"batch_id": f"FX-B-{i + 1:07d}", "product_id": prod, "line_id": line,
                     "granulation_temp": round(gt, 2), "dryer_inlet_temp": round(dt_, 2),
                     "tablet_hardness": round(hard, 2), "api_moisture": round(moist, 2),
                     "diss_at_risk": moist > 2.0 or hard > 115.0, "k": k})
    return rows


L3_TYPES = {"batch_id": "string", "product_id": "string", "line_id": "string", "granulation_temp": "float64",
            "dryer_inlet_temp": "float64", "tablet_hardness": "float64", "api_moisture": "float64",
            "granulation_temp_z": "float64", "diss_at_risk": "bool", "label_batch_id": "string",
            "review_status": "string", "is_synthetic": "bool"}


def _l3_parquet(d):
    """Turn the data table and the code list into Parquet; every hash that names the data file follows."""
    import pyarrow as pa
    rows = d.notes["rows"]
    old, path = f"data/{h3.TABLE}.csv", f"data/{h3.TABLE}.parquet"
    cols = {}
    for c in h3.HEADER:
        t = L3_TYPES[c]
        cols[c] = pa.array([r[c] for r in rows], {"string": pa.string(), "float64": pa.float64(),
                                                  "bool": pa.bool_()}[t])
    data = parquet_bytes(cols)
    old_sha = h2.sha(d.files.pop(old))
    d.files[path] = data
    new_sha = h2.sha(data)
    cl_old = "codelists/review_status.csv"
    cl_bytes = d.files.pop(cl_old)
    import csv as _csv
    cl_rows = list(_csv.reader(io.StringIO(cl_bytes.decode("utf-8"))))[1:]
    cl = parquet_bytes({"code": pa.array([r[0] for r in cl_rows], pa.string()),
                        "label": pa.array([r[1] for r in cl_rows], pa.string()),
                        "final": pa.array([r[2] == "true" for r in cl_rows], pa.bool_()),
                        "version": pa.array([r[3] for r in cl_rows], pa.string())})
    cl_path = "codelists/review_status.parquet"
    d.files[cl_path] = cl
    for r in d.desc["resources"]:
        if r.get("path") == old:
            _as_parquet(r, path)
        elif r.get("path") == cl_old:
            _as_parquet(r, cl_path)
        for f in (r.get("schema") or {}).get("fields", []):
            if f.get("lusmid:vocabulary") == cl_old:
                f["lusmid:vocabulary"] = cl_path
    text = json.dumps(d.docs)
    text = text.replace(old_sha, new_sha).replace(old, path)
    text = text.replace(h2.list_hash([(old, old_sha)]), h2.list_hash([(path, new_sha)]))
    text = text.replace(h2.sha(cl_bytes), h2.sha(cl)).replace(cl_old, cl_path)
    d.docs = json.loads(text)


def make_l3(folder, n, fmt="csv", **kw):
    """helpers_l3.make_l3 with n rows (a multiple of 48 keeps every split and subgroup as in the 48-row package)."""
    real = h3._rows
    h3._rows = lambda: l3_rows(n)
    try:
        return h3.make_l3(str(folder), mutate=_l3_parquet if fmt == "parquet" else None, _cache=False, **kw)
    finally:
        h3._rows = real
