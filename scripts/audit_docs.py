"""Read-only audit for the BTM specification set. Run from any working directory."""
import ast
import datetime as dt
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


def unique(items):
    output = {}
    for k, v in items:
        if k in output:
            raise ValueError("duplicate JSON key")
        output[k] = v
    return output


def invalid_constant(_):
    raise ValueError("non-finite JSON number")


def audit():
    paths = list(ROOT.glob("*.md")) + list((ROOT / "docs").rglob("*.md"))
    issues = []
    docs = {}
    links = examples = python_blocks = 0
    for path in sorted(paths):
        name = path.relative_to(ROOT).as_posix()
        raw = path.read_text(encoding="utf-8-sig")
        if path.name[:2].isdigit():
            number = int(path.name[:2])
            if number in docs:
                issues.append(f"Duplicate document {number}")
            docs[number] = raw
        fence = None
        language, start = "", 0
        columns = None
        snippet = []
        for i, line in enumerate(raw.splitlines(), 1):
            token = re.match(r"^ {0,3}(\x60{3,}|~{3,})(.*)", line)
            if not fence and line.startswith("|") and line.rstrip().endswith("|"):
                width = len(re.findall(r"(?<!\\)\|", line))
                columns = columns or width
                if width != columns:
                    issues.append(f"{name}:{i} inconsistent table columns")
            else:
                columns = None
            if fence:
                if token and token[1][0] == fence[0] and len(token[1]) >= len(fence) and not token[2].strip():
                    if language == "json":
                        examples += 1
                        try:
                            value = json.loads("\n".join(snippet), object_pairs_hook=unique,
                                               parse_constant=invalid_constant)
                            if path.name.startswith("19.") and isinstance(value, dict) and "created_at_epoch" in value:
                                epoch = int(dt.datetime.fromisoformat(value["created_at"].replace("Z", "+00:00")).timestamp())
                                if (epoch != value["created_at_epoch"] or value["expires_at"] != epoch + 604800
                                        or value["lease_until_epoch"] != epoch + 45):
                                    issues.append(f"{name}:{start} wrong lease or expiry")
                        except ValueError as exc:
                            issues.append(f"{name}:{start} {exc}")
                    elif language == "python":
                        python_blocks += 1
                        try:
                            ast.parse("\n".join(snippet))
                        except SyntaxError:
                            issues.append(f"{name}:{start} Python syntax")
                    fence = None
                else:
                    snippet.append(line)
            elif token:
                fence, language, start, snippet = token[1], token[2].strip(), i, []
            else:
                for target in re.findall(r"\]\(([^)]+)\)", line):
                    rel = unquote(target.strip("<>").split("#")[0])
                    if not rel or "://" in rel or rel.startswith("mailto:"):
                        continue
                    links += 1
                    resolved = (path.parent / rel).resolve()
                    if not resolved.is_relative_to(ROOT) or not resolved.is_file():
                        issues.append(f"{name}:{i} unresolved local target {rel}")
        if fence:
            issues.append(f"{name}:{start} open fence")

    if set(docs) != set(range(1, 26)):
        issues.append("Expected numbered documents 01 to 25 exactly once")
    tasks = re.findall(r"^\| \x60((?:M[0-4]|R)-\d\d)\x60 \|", docs.get(24, ""), re.M)
    if len(tasks) != 77 or len(set(tasks)) != 77:
        issues.append("Expected 77 unique plan rows")
    for n in (13, 17, 18, 19):
        if "incidents/<app_id>/<incident_id>/<submission_sha256>.json" not in docs.get(n, ""):
            issues.append(f"Doc {n} needs the canonical object key")
    for n in (13, 16, 17, 18, 19, 20, 21):
        if "envelope_sha256" not in docs.get(n, "") or '"capsule_sha256"' in docs.get(n, ""):
            issues.append(f"Doc {n} report digest mismatch")
    for n in (13, 17, 18, 19, 22):
        if not all(lim in docs.get(n, "") for lim in ("266,240", "393,216")):
            issues.append(f"Doc {n} missing final payload/envelope ceilings")
    try:
        event = json.loads(docs[9].split("### 7.1 Golden JSON")[1].split("\x60\x60\x60")[1].split("\n", 1)[1])
        parts = b"".join(struct.pack("!HBBI", pid, status, 0, code)
                         for pid, status, code in event["p"])
        header = struct.pack("!BBHIQQ16sIHH", event["v"], event["e"], event["f"], event["u"],
                             int(event["q"]), int(event["t"]), bytes.fromhex(event["c"]),
                             event["o"], event["s"], 4 + len(parts))
        prefix = bytes([event["i"], event["n"], len(event["p"]), 0])
        expected = docs[9].split("Golden hex (")[1].split("\x60\x60\x60")[1].split("\n", 1)[1]
        if (header + prefix + parts).ljust(128, b"\0") != bytes.fromhex(expected):
            issues.append("Doc 09 JSON and binary examples disagree")
    except (ValueError, IndexError, KeyError, struct.error):
        issues.append("Doc 09 event examples missing or malformed")
    try:
        golden = docs[13].split("### 8.5 Executable golden")[1].split("\x60\x60\x60")
        fixture = json.loads(golden[1].split("\n", 1)[1])
        encoded = json.dumps(fixture, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode()
        if len(encoded) != 1480 or hashlib.sha256(encoded).hexdigest() != golden[3].splitlines()[1]:
            issues.append("Doc 13 golden byte count or SHA-256 differs")
    except (ValueError, IndexError, KeyError):
        issues.append("Doc 13 missing or invalid golden example")
    try:
        ElementTree.parse(ROOT / "assets" / "btm.svg")
    except (OSError, ElementTree.ParseError):
        issues.append("Missing or malformed SVG")
    print(f"{len(paths)} Markdown files | {links} local links | {examples} JSON blocks | {python_blocks} Python blocks | {len(tasks)} task rows")
    for issue in issues:
        print(issue)
    print(f"{len(issues)} findings within audit scope")
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(audit())
