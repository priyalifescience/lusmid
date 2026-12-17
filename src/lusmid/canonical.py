"""RFC 8785 (JSON Canonicalization Scheme) for the values this tool writes, and sha256 helpers.

Numbers follow RFC 8785 section 3.2.2.3 (ECMAScript number printing); integers are written as integers.
"""
import hashlib
import json
import decimal
import math
import re

_SURROGATE = re.compile("[\\ud800-\\udfff]")


def es_number(x: float) -> str:
    """ECMAScript Number::toString, which RFC 8785 uses for numbers (shortest round-trip digits)."""
    if not math.isfinite(x):
        raise ValueError("NaN and Infinity cannot be written as JSON")
    if x == 0:
        return "0"
    if x < 0:
        return "-" + es_number(-x)
    sign, digits, exp = decimal.Decimal(repr(x)).as_tuple()
    ds = "".join(map(str, digits)).rstrip("0") or "0"
    exp += len(digits) - len(ds)
    k, n = len(ds), len(ds) + exp  # n = position of the decimal point
    if k <= n <= 21:
        return ds + "0" * (n - k)
    if 0 < n <= 21:
        return ds[:n] + "." + ds[n:]
    if -6 < n <= 0:
        return "0." + "0" * (-n) + ds
    e = n - 1
    return ds[0] + ("." + ds[1:] if k > 1 else "") + "e" + ("+" if e > 0 else "-") + str(abs(e))


class _Num(str):
    """A number already in its RFC 8785 text form."""


def _check(v):
    if isinstance(v, str):
        if _SURROGATE.search(v):  # P50: a lone surrogate from a JSON \udc00 escape
            raise ValueError("a string holds a lone UTF-16 surrogate (a \\uD800-\\uDFFF escape without its pair), "
                             "which has no UTF-8 form (RFC 8785)")
        return v
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, int):
        if abs(v) < 2 ** 53:
            return v
        # RFC 8785 works on IEEE doubles: a large integer is written as the double it becomes
        # (9007199254740993 -> 9007199254740992, 10**21 -> 1e+21)
        try:
            return _Num(es_number(float(v)))
        except OverflowError:
            raise ValueError(f"integer {v} is out of the IEEE double range (RFC 8785)") from None
    if isinstance(v, float):
        return _Num(es_number(v))
    if isinstance(v, dict):
        return {_check(str(k)): _check(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_check(x) for x in v]
    raise ValueError(f"cannot canonicalise {type(v).__name__}")


def _sort_key(k):
    # RFC 8785 sorts member names by their UTF-16 code units
    return k.encode("utf-16-be")


def _dump(v):
    if isinstance(v, dict):
        items = sorted(v.items(), key=lambda kv: _sort_key(kv[0]))
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + _dump(x) for k, x in items) + "}"
    if isinstance(v, list):
        return "[" + ",".join(_dump(x) for x in v) + "]"
    if isinstance(v, _Num):
        return str.__str__(v)
    return json.dumps(v, ensure_ascii=False)


def canonical_bytes(value) -> bytes:
    return _dump(_check(value)).encode("utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path, chunk=1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


# ---- I-JSON (RFC 7493) on reading: R5-01a (CC-05) -----------------------------------------------------------

_NONCHAR = re.compile("[\ufdd0-\ufdef\ufffe\uffff\U0001fffe\U0001ffff\U0002fffe\U0002ffff\U0003fffe"
                      "\U0003ffff\U0004fffe\U0004ffff\U0005fffe\U0005ffff\U0006fffe\U0006ffff\U0007fffe"
                      "\U0007ffff\U0008fffe\U0008ffff\U0009fffe\U0009ffff\U000afffe\U000affff\U000bfffe"
                      "\U000bffff\U000cfffe\U000cffff\U000dfffe\U000dffff\U000efffe\U000effff\U000ffffe"
                      "\U000fffff\U0010fffe\U0010ffff]")
MAX_IJSON_PROBLEMS = 10


def _ijson_walk(v, path, out):
    if len(out) >= MAX_IJSON_PROBLEMS:
        return
    if isinstance(v, str):
        if _NONCHAR.search(v):
            out.append(f"the string at {path or '(root)'} holds a Unicode noncharacter "
                       f"(U+{ord(_NONCHAR.search(v).group()):04X})")
    elif isinstance(v, int) and not isinstance(v, bool):
        try:
            float(v)
        except OverflowError:
            out.append(f"the number at {path or '(root)'} is beyond the range of an IEEE 754 double")
    elif isinstance(v, dict):
        for k, x in v.items():
            if isinstance(k, str) and _NONCHAR.search(k):
                out.append(f"the member name {k!r} at {path or '(root)'} holds a Unicode noncharacter")
            _ijson_walk(x, f"{path}.{k}" if path else str(k), out)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            _ijson_walk(x, f"{path}[{i}]", out)


def loads_ijson(text):
    """(value, problems): parse JSON text as json.loads does (the last of two equal member names wins) and list
    what breaks I-JSON (RFC 7493, R5-01a): duplicate member names, NaN or Infinity, a number beyond the IEEE 754
    double range (1e400 or a longer integer) and Unicode noncharacters (U+FDD0-U+FDEF, U+xFFFE, U+xFFFF), also when
    written as escapes. Lone surrogates are left to the callers' own test (lone_surrogate_path, _check)."""
    problems = []

    def note(msg):
        if len(problems) < MAX_IJSON_PROBLEMS:
            problems.append(msg)

    def pairs(items):
        seen = set()
        for k, _ in items:
            if k in seen:
                note(f"member name {k!r} appears twice in one object")
            seen.add(k)
        return dict(items)

    def const(name):
        note(f"{name} is not a JSON number")
        return float(name.replace("Infinity", "inf"))

    def flt(txt):
        f = float(txt)
        if not math.isfinite(f):
            note(f"the number {txt} is beyond the range of an IEEE 754 double")
        return f

    value = json.loads(text, object_pairs_hook=pairs, parse_constant=const, parse_float=flt)
    walk = []
    _ijson_walk(value, "", walk)
    for w in walk:
        note(w)
    return value, problems
