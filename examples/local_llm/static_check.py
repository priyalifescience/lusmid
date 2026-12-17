# Copyright 2026 Priya Life Science. SPDX-License-Identifier: Apache-2.0
"""Check that a local language model in Ollama has not changed and still gives the same answers.

  python static_check.py record MODEL --questions questions.json --out baseline.json
  python static_check.py check  baseline.json --out result.json

Only the Python standard library is used. Exit codes: 0 the same, 1 something differs, 2 the check could not run.
"The same" covers only the questions you asked, on this computer. It does not show that an answer is right, and it
does not make a language model suitable to decide anything in GMP. Use made-up or approved questions only: the
questions and answers are stored in plain text in the output file.
"""
import argparse
import hashlib
import json
import platform
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

LOCAL = ("127.0.0.1", "localhost", "::1")


class CannotRun(Exception):
    pass


def call(host, path, body=None, timeout=900):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(host + path, data=data, headers={"Content-Type": "application/json"})
    # no proxy: a proxy setting on the computer must not carry the questions elsewhere
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise CannotRun(f"no usable answer from {host}{path}: {e}") from e


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def state(host, model):
    """What is installed now: program version, model fingerprint and settings."""
    name = model if ":" in model.rsplit("/", 1)[-1] else model + ":latest"
    if "cloud" in name.rsplit(":", 1)[-1]:
        raise CannotRun(f"{name} is a cloud model: it does not run on this computer")
    hit = [m for m in call(host, "/api/tags").get("models", []) if m.get("name") == name or m.get("model") == name]
    if not hit:
        raise CannotRun(f"{name} is not installed")
    show = call(host, "/api/show", {"model": name})
    if hit[0].get("remote_host") or hit[0].get("remote_model") or show.get("remote_host") or show.get("remote_model"):
        raise CannotRun(f"{name} runs on another computer, not on this one")
    digest = hit[0].get("digest")
    if not digest:
        raise CannotRun(f"{name} has no fingerprint")
    return {"model": name, "digest": digest, "program_version": call(host, "/api/version").get("version"),
            "settings_sha256": sha([show.get("parameters"), show.get("system"), show.get("template")]),
            "parameters": show.get("parameters"),
            "computer": {"system": platform.system(), "release": platform.release(), "machine": platform.machine()}}


def ask(host, model, prompt):
    r = call(host, "/api/generate", {"model": model, "prompt": prompt, "stream": False})
    if r.get("error") or not isinstance(r.get("response"), str) or r.get("done") is False:
        raise CannotRun(f"the model gave no complete answer: {r.get('error', 'no text')}")
    return r["response"]


def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CannotRun(f"cannot read {path}: {e}") from e


def save(path, obj):
    obj["content_sha256"] = sha(obj)
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as f:  # never replaces an earlier record
            f.write(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    except OSError as e:
        raise CannotRun(f"cannot write {path} (an existing file is never replaced): {e}") from e


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record(a):
    qs = load_json(a.questions)
    if not isinstance(qs, list) or not qs or not all(
            isinstance(q, dict) and isinstance(q.get("id"), str) and isinstance(q.get("prompt"), str) for q in qs):
        raise CannotRun("the questions file must be a list of {id, prompt}")
    if len({q["id"] for q in qs}) != len(qs):
        raise CannotRun("every question needs its own id")
    st, rows, moved = state(a.host, a.model), [], []
    for q in qs:
        answers = [ask(a.host, st["model"], q["prompt"]) for _ in range(a.repeat)]
        if len(set(answers)) > 1:
            moved.append(q["id"])
        rows.append({"id": q["id"], "prompt": q["prompt"], "answer": answers[0], "repeatable": len(set(answers)) == 1})
    save(a.out, {"kind": "local-llm-baseline", "recorded_at": now(), "repeats": a.repeat, "state": st, "answers": rows})
    for i in moved:
        print(f"DIFFERENT: {i} did not give the same answer {a.repeat} times")
    print(f"{len(rows) - len(moved)} of {len(rows)} questions gave the same answer {a.repeat} times. Saved: {a.out}")
    return 1 if moved else 0


def check(a):
    base = load_json(a.baseline)
    if not isinstance(base, dict) or base.get("kind") != "local-llm-baseline":
        raise CannotRun("this is not a baseline made by 'record'")
    if sha({k: v for k, v in base.items() if k != "content_sha256"}) != base.get("content_sha256"):
        raise CannotRun("the baseline file was changed after it was made")
    old = base["state"]
    new, diff = state(a.host, old["model"]), []
    for k in ("digest", "program_version", "settings_sha256", "computer"):
        if new[k] != old[k]:
            diff.append(f"{k}: was {old[k]}, is {new[k]}")
    for q in base["answers"]:
        if ask(a.host, old["model"], q["prompt"]) != q["answer"]:
            diff.append(f"answer to {q['id']} is not the same")
    if a.out:
        save(a.out, {"kind": "local-llm-check", "checked_at": now(), "baseline_sha256": base["content_sha256"],
                     "state": new, "same": not diff, "differences": diff})
    for d in diff:
        print("DIFFERENT:", d)
    print("STOP: do not use the model until the change is assessed." if diff else
          f"The same: model, program, settings and {len(base['answers'])} answers.")
    return 1 if diff else 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Check that a local language model has not changed.")
    p.add_argument("--host", default="http://127.0.0.1:11434", help="address of Ollama on this computer")
    s = p.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("record"); r.add_argument("model"); r.add_argument("--questions", required=True)
    r.add_argument("--out", required=True); r.add_argument("--repeat", type=int, default=3)
    c = s.add_parser("check"); c.add_argument("baseline"); c.add_argument("--out")
    a = p.parse_args(argv)
    a.host = a.host.rstrip("/")
    try:
        if urllib.parse.urlsplit(a.host).hostname not in LOCAL:
            raise CannotRun("the address must be this computer. Run the script on the server itself")
        if a.cmd == "record" and a.repeat < 2:
            raise CannotRun("--repeat must be 2 or more")
        return record(a) if a.cmd == "record" else check(a)
    except CannotRun as e:
        print("CANNOT RUN:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
