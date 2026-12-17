"""examples/local_llm/static_check.py against a small stand-in for the Ollama API (no real model is used)."""
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

EX = Path(__file__).resolve().parent.parent / "examples" / "local_llm"
spec = importlib.util.spec_from_file_location("static_check", EX / "static_check.py")
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)


@pytest.fixture
def fake():
    cfg = {"digest": "a" * 64, "version": "0.40.23", "parameters": "temperature 0", "remote": None, "drift": False,
           "answer": "Answer to: ", "n": 0}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, o):
            b = json.dumps(o).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        def do_GET(self):
            self.send({"version": cfg["version"]} if self.path == "/api/version" else
                      {"models": [{"name": "helper:1", "digest": cfg["digest"]}]})

        def do_POST(self):
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                return self.send({"parameters": cfg["parameters"], "remote_host": cfg["remote"]})
            cfg["n"] += 1
            self.send({"response": cfg["answer"] + q["prompt"] + (str(cfg["n"]) if cfg["drift"] else ""), "done": True})

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    cfg["host"] = f"http://127.0.0.1:{s.server_port}"
    yield cfg
    s.shutdown(); s.server_close()


def run(cfg, *a):
    return sc.main(["--host", cfg["host"], *map(str, a)])


@pytest.fixture
def base(fake, tmp_path):
    b = tmp_path / "baseline.json"
    assert run(fake, "record", "helper:1", "--questions", EX / "questions.json", "--out", b) == 0
    return b


def test_same(fake, base, tmp_path):
    assert run(fake, "check", base, "--out", tmp_path / "r.json") == 0
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["same"] is True


@pytest.mark.parametrize("key,value", [("digest", "b" * 64), ("version", "0.41.0"), ("parameters", "temperature 1"),
                                       ("answer", "Other: ")])
def test_any_change_stops(fake, base, key, value, capsys):
    fake[key] = value
    assert run(fake, "check", base) == 1
    assert "STOP" in capsys.readouterr().out


def test_answers_that_vary_are_found(fake, tmp_path):
    fake["drift"] = True
    assert run(fake, "record", "helper:1", "--questions", EX / "questions.json", "--out", tmp_path / "b.json") == 1


def test_changed_baseline_is_refused(fake, base):
    base.write_text(base.read_text(encoding="utf-8").replace("22.0", "23.0"), encoding="utf-8")
    assert run(fake, "check", base) == 2


def test_record_is_never_replaced(fake, base):
    assert run(fake, "record", "helper:1", "--questions", EX / "questions.json", "--out", base) == 2


def test_not_local_is_refused(fake, tmp_path):
    q = ("--questions", EX / "questions.json", "--out", tmp_path / "x.json")
    assert run(fake, "record", "helper:20b-cloud", *q) == 2
    assert sc.main(["--host", "https://ollama.com", "record", "helper:1", *map(str, q)]) == 2
    fake["remote"] = "https://ollama.com:443"
    assert run(fake, "record", "helper:1", *q) == 2
    assert fake["n"] == 0 and not (tmp_path / "x.json").exists()   # no question was sent


def test_missing_model_and_stopped_server(fake, base, tmp_path):
    assert run(fake, "record", "other:1", "--questions", EX / "questions.json", "--out", tmp_path / "x.json") == 2
    assert sc.main(["--host", "http://127.0.0.1:9", "check", str(base)]) == 2
