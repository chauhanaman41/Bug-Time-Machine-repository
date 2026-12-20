"""Offline NDJSON worker harness executing 8 real BugsInPy commits across 5 projects inside Docker.

Runs as uid=10001 with --network none and read-only rootfs. Uses exact draft policy/SRPD field
names and returns only fixed safe codes and structural flags (never raw payloads, paths, or traces).
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from typing import Any


def _eval_tqdm_1(cand: dict[str, Any]) -> dict[str, Any]:
    from tqdm.contrib import tenumerate  # type: ignore[import-untyped]

    seq = list(cand["items"])
    start = int(cand["start"])
    buf = io.StringIO()
    try:
        actual = list(tenumerate(seq, start, file=buf))
        expected = list(enumerate(seq, start))
        if actual != expected:
            return {"outcome": "exception", "exc_code": "exc_semantic_mismatch", "frames": [401, 1], "oracle_pass": False}
        return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
    except Exception as exc:
        code = "exc_type_error" if isinstance(exc, TypeError) else "unknown_exception"
        return {"outcome": "exception", "exc_code": code, "frames": [401, 2], "oracle_pass": False}


def _eval_tqdm_3(cand: dict[str, Any]) -> dict[str, Any]:
    from tqdm import tqdm  # type: ignore[import-untyped]

    has_iter = bool(cand["has_iterable"])
    total_present = bool(cand["total_present"])
    total_val = int(cand["total"]) if total_present else None
    iterable = ([0] * 1) if has_iter else None
    buf = io.StringIO()
    try:
        if iterable is not None:
            with tqdm(iterable, total=total_val, file=buf, disable=True) as t:
                got = bool(t)
        elif total_val is not None:
            with tqdm(total=total_val, file=buf, disable=True) as t:
                got = bool(t)
        else:
            with tqdm(file=buf, disable=True) as t:
                got = bool(t)
    except TypeError as exc:
        if iterable is None and total_val is None and "Boolean cast is undefined" in str(exc):
            return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
        return {"outcome": "exception", "exc_code": "exc_type_error", "frames": [402, 1], "oracle_pass": False}
    except Exception:
        return {"outcome": "exception", "exc_code": "unknown_exception", "frames": [402, 2], "oracle_pass": False}

    if iterable is None and total_val is None:
        return {"outcome": "exception", "exc_code": "exc_semantic_mismatch", "frames": [402, 3], "oracle_pass": False}
    expected = (total_val > 0) if total_val is not None else bool(iterable)
    if got != expected:
        return {"outcome": "exception", "exc_code": "exc_semantic_mismatch", "frames": [402, 4], "oracle_pass": False}
    return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}


def _eval_tqdm_4(cand: dict[str, Any]) -> dict[str, Any]:
    from tqdm import tqdm

    total_present = bool(cand["total_present"])
    unit_scale = int(cand["unit_scale"])
    total_val = 5 if total_present else None
    buf = io.StringIO()
    try:
        gen = (i for i in range(5))
        if total_val is None:
            for _ in tqdm(gen, file=buf, unit_scale=unit_scale, mininterval=0):
                pass
        else:
            for _ in tqdm(gen, total=total_val, file=buf, unit_scale=unit_scale, mininterval=0):
                pass
        return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
    except TypeError:
        return {"outcome": "exception", "exc_code": "exc_type_error", "frames": [403, 1], "oracle_pass": False}
    except Exception:
        return {"outcome": "exception", "exc_code": "unknown_exception", "frames": [403, 2], "oracle_pass": False}


def _expected_format_sizeof(num: float) -> str:
    val = float(num)
    for unit in ["", "K", "M", "G", "T", "P", "E", "Z"]:
        if abs(val) < 999.95:
            if abs(val) < 99.95:
                if abs(val) < 9.995:
                    return f"{val:1.2f}{unit}"
                return f"{val:2.1f}{unit}"
            return f"{val:3.0f}{unit}"
        val /= 1000.0
    return f"{val:3.1f}Y"


def _eval_tqdm_9(cand: dict[str, Any]) -> dict[str, Any]:
    from tqdm._tqdm import format_sizeof  # type: ignore[import-untyped]

    num = float(cand["num_int"])
    got = format_sizeof(num)
    expected = _expected_format_sizeof(num)
    if got != expected:
        return {"outcome": "exception", "exc_code": "exc_rounding_mismatch", "frames": [404, 1], "oracle_pass": False}
    return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}


def _eval_pysnooper_3(cand: dict[str, Any]) -> dict[str, Any]:
    import pysnooper.pysnooper as ps  # type: ignore[import-not-found]

    kind = str(cand["output_kind"])
    try:
        if kind == "none":
            fn = ps.get_write_function(None)
            fn("synthetic_line\n")
        elif kind == "stream":
            buf = io.StringIO()
            fn = ps.get_write_function(buf)
            fn("synthetic_line\n")
            if "synthetic_line" not in buf.getvalue():
                return {"outcome": "exception", "exc_code": "exc_semantic_mismatch", "frames": [405, 1], "oracle_pass": False}
        else:
            with tempfile.TemporaryDirectory(dir="/tmp", prefix="pysn-") as td:
                path = os.path.join(td, "trace.log")
                fn = ps.get_write_function(path)
                fn("synthetic_line\n")
                with open(path, encoding="utf-8") as fh:
                    if "synthetic_line" not in fh.read():
                        return {"outcome": "exception", "exc_code": "exc_semantic_mismatch", "frames": [405, 2], "oracle_pass": False}
        return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
    except NameError:
        return {"outcome": "exception", "exc_code": "exc_name_error", "frames": [405, 3], "oracle_pass": False}
    except Exception:
        return {"outcome": "exception", "exc_code": "unknown_exception", "frames": [405, 4], "oracle_pass": False}


def _eval_cookiecutter_1(cand: dict[str, Any]) -> dict[str, Any]:
    from cookiecutter.generate import generate_context  # type: ignore[import-not-found]

    has_non_ascii = bool(cand["has_non_ascii"])
    payload = {"greeting": "café naïve résumé"} if has_non_ascii else {"greeting": "hello"}
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="cc1-") as td:
        ctx_path = os.path.join(td, "cookiecutter.json")
        with open(ctx_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
        try:
            ctx = generate_context(ctx_path)
            if ctx.get("cookiecutter", {}).get("greeting") != payload["greeting"]:
                return {"outcome": "exception", "exc_code": "exc_semantic_mismatch", "frames": [406, 1], "oracle_pass": False}
            return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
        except Exception as exc:
            if isinstance(exc, UnicodeDecodeError) or isinstance(exc.__context__, UnicodeDecodeError):
                return {"outcome": "exception", "exc_code": "exc_unicode_decode", "frames": [406, 2], "oracle_pass": False}
            return {"outcome": "exception", "exc_code": "unknown_exception", "frames": [406, 3], "oracle_pass": False}


def _eval_httpie_3(cand: dict[str, Any]) -> dict[str, Any]:
    from httpie.sessions import Session  # type: ignore[import-not-found]

    present = bool(cand["header_value_present"])
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="ht3-") as td:
        sess_path = os.path.join(td, "session.json")
        sess = Session(sess_path)
        hdrs: dict[str, bytes | None] = {"X-Demo": b"value" if present else None}
        try:
            sess.update_headers(hdrs)
            return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
        except AttributeError:
            return {"outcome": "exception", "exc_code": "exc_attribute_error", "frames": [407, 1], "oracle_pass": False}
        except Exception:
            return {"outcome": "exception", "exc_code": "unknown_exception", "frames": [407, 2], "oracle_pass": False}


def _eval_black_4(cand: dict[str, Any]) -> dict[str, Any]:
    import black  # type: ignore[import-not-found]

    has_prev = bool(cand["has_previous_line"])
    try:
        tracker = black.EmptyLineTracker()
        # Construct minimal line with leading newline prefix mimicking beginning_backslash.py
        if has_prev:
            prev_line = black.Line()
            prev_line.append(black.Leaf(black.token.NAME, "x"))
            tracker.previous_line = prev_line
            tracker.previous_after = 1
        cur = black.Line()
        cur.append(black.Leaf(black.token.NAME, "y", prefix=""))
        tracker.previous_after = 1
        before, _after = tracker.maybe_empty_lines(cur)
        # Buggy code subtracts previous_after even when previous_line is None -> before == -1.
        if not has_prev and before != 0:
            return {"outcome": "exception", "exc_code": "exc_empty_lines_mismatch", "frames": [408, 1], "oracle_pass": False}
        if has_prev and before != -1:
            return {"outcome": "exception", "exc_code": "exc_empty_lines_mismatch", "frames": [408, 2], "oracle_pass": False}
        return {"outcome": "ok", "exc_code": None, "frames": [], "oracle_pass": True}
    except Exception:
        return {"outcome": "exception", "exc_code": "unknown_exception", "frames": [408, 3], "oracle_pass": False}


_DISPATCH = {
    "bugsinpy_tqdm_1": _eval_tqdm_1,
    "bugsinpy_tqdm_3": _eval_tqdm_3,
    "bugsinpy_tqdm_4": _eval_tqdm_4,
    "bugsinpy_tqdm_9": _eval_tqdm_9,
    "bugsinpy_pysnooper_3": _eval_pysnooper_3,
    "bugsinpy_cookiecutter_1": _eval_cookiecutter_1,
    "bugsinpy_httpie_3": _eval_httpie_3,
    "bugsinpy_black_4": _eval_black_4,
}


def main() -> int:
    case = os.environ.get("BTM_BUGSINPY_CASE", "")
    if case not in _DISPATCH:
        sys.stderr.write("unknown_case\n")
        return 2
    handler = _DISPATCH[case]
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        op = req.get("op")
        if op == "probe":
            ro_blocked = False
            try:
                with open("/app/ro_probe", "w", encoding="utf-8") as fh:
                    fh.write("x")
            except OSError:
                ro_blocked = True
            resp: dict[str, Any] = {
                "uid": os.getuid(),
                "ro_blocked": ro_blocked,
                "docker_sock": os.path.exists("/var/run/docker.sock"),
                "aws_env": [k for k in os.environ if k.startswith("AWS_")],
                "no_new_privs": "NoNewPrivs:\t1" in open("/proc/self/status", encoding="utf-8").read(),
            }
        elif op == "eval":
            resp = handler(req.get("candidate", {}))
        elif op == "quit":
            sys.stdout.write(json.dumps({"ok": True}) + "\n")
            sys.stdout.flush()
            return 0
        else:
            resp = {"outcome": "exception", "exc_code": "unknown_op", "frames": [], "oracle_pass": False}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
