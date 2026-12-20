"""Local read-only utilities and draft commands. No AWS calls."""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import ast

ROOT = Path(__file__).resolve().parents[1]


def guides(root=ROOT):
    """Index local headings, ignoring fenced examples and terminal escapes."""
    pages = []
    for file in [root / "README.md", root / "AGENTS.md", root / "PLANS.md", root / "24.PLANS.md",
                 root / "25.AGENTS.md", *sorted((root / "docs").rglob("*.md"))]:
        try:
            if file.is_symlink() or not file.resolve().is_relative_to(root) or file.stat().st_size > 500000:
                continue
            lines = file.read_text(encoding="utf-8-sig").splitlines()
        except (OSError, UnicodeError):
            continue
        sections = []
        fence = ""
        for line in lines:
            if line.startswith(("\x60\x60\x60", "~~~")):
                fence = "" if fence == line[:3] else fence or line[:3]
            elif not fence and line.startswith("## "):
                sections.append([line[3:], []])
            elif not fence and sections and line and not line.startswith("!"):
                sections[-1][1].append(line)
        if sections:
            pages.append((file.relative_to(root).as_posix(), sections))
    return pages


def console_graph(root=ROOT):
    """Bounded file-level import graph for this console. No import execution."""
    files = [root / "btm_tui.py", *sorted((root / "console").glob("*.py"))]
    files = [p for p in files if p.name != "__init__.py"]
    modules = {'.'.join(p.relative_to(root).with_suffix('').parts): p for p in files}
    callers = {name: set() for name in modules}
    for name, path in modules.items():
        if not path.resolve().is_relative_to(root) or path.stat().st_size > 262144:
            raise ValueError("Console source outside scanner limits.")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = ("console." if node.level == 1 else "") + (node.module or "")
                edges = [module, *(module + "." + n.name for n in node.names)]
            elif isinstance(node, ast.Import):
                edges = [n.name for n in node.names]
            else:
                continue
            for dep in edges:
                if dep in callers and dep != name:
                    callers[dep].add(name)
    paths = {}
    for source in modules:
        queue = [(source,)]
        seen = {source}
        for path in queue:
            for dep in sorted(callers[path[-1]] - seen):
                seen.add(dep)
                queue.append((*path, dep))
        paths[source] = queue[1:]
    return paths
REF = re.compile(r"[a-zA-Z0-9_][a-zA-Z0-9_./~^-]{0,95}")
IDENT = re.compile(r"[a-z][a-z0-9_-]{0,63}")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def display(value):
    return ''.join(c if ' ' <= c <= '~' else '?' for c in str(value))


def parse_diff(data):
    fields = iter(data.rstrip(b'\0').split(b'\0') if data else [])
    rows = []
    for token in fields:
        status = token[:1].decode('ascii')
        if status not in ('A', 'M', 'D', 'R', 'C', 'T', 'U', 'X', 'B'):
            raise ValueError("Unexpected Git status")
        old = next(fields, None)
        new = next(fields, None) if status in ('R', 'C') else old
        if not old or not new:
            raise ValueError("Incomplete Git output")
        label = old if old == new else old + b' -> ' + new
        rows.append((status, display(label.decode('utf8', 'replace'))))
    return rows


def compare(base, head, root=ROOT):
    """Compare exact commits, with no shell, textconv, external diff or network."""
    if not all(REF.fullmatch(ref) for ref in (base, head)):
        raise ValueError("Use a simple branch, tag, HEAD~1 or commit ID.")
    git = shutil.which("git")
    if not git:
        raise ValueError("Install Git and reopen the terminal.")

    def run(*args):
        import os

        env = dict(os.environ)
        env["GIT_NO_LAZY_FETCH"] = "1"
        try:
            return subprocess.run([git, "--no-pager",
                                   "-c", "core.fsmonitor=false", *args],
                                  cwd=root, env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  timeout=6, check=True).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Check Git, checkout and both local revisions.") from exc

    start, end = [run("rev-parse", "--verify", "--end-of-options",
                      ref + "^{commit}").strip().decode("ascii") for ref in (base, head)]
    data = run("diff", "--no-ext-diff", "--no-textconv", "--name-status",
               "-z", "-M50%", start, end, "--")
    return start[:10], end[:10], parse_diff(data)


def inventory(repo=ROOT):
    result = [("Python", platform.python_version()),
              ("System", platform.system() + " / " + platform.machine()),
              ("Console", "ready" if sys.version_info >= (3, 10) else "upgrade Python"),
              ("Git checkout", "found" if (repo / ".git").exists() else "absent")]
    for name in ("git", "uv", "docker", "sam", "aws", "btm"):
        result.append((name, "on PATH" if shutil.which(name) else "missing"))
    return result


# Title, draft template, prerequisites, observable side effect.
COMMANDS = (
    ("Preview setup", "init --dry-run", "New workspace", "Preview local settings"),
    ("Check this machine", "doctor --scope local --strict", "Python and BTM", "Local checks"),
    ("Check replay", "doctor --scope replay --strict", "Qualified Linux host", "Inspect worker controls"),
    ("Check AWS", "doctor --scope cloud --strict", "Approved AWS profile", "Contacts AWS"),
    ("Review enrollment", "enroll --config btm.yaml --dry-run", "Reviewed btm.yaml", "Preview local policy"),
    ("Enroll app", "enroll --config btm.yaml --approve-policy-ref {policy}", "Reviewed policy reference", "Registers local policy"),
    ("Start recorder", "run --app-id {app}", "Enrolled app and approved build", "Starts supervised application"),
    ("Local queue", "spool status", "Approved local spool", "Reads local counters"),
    ("Preview sync", "spool sync --dry-run", "Approved local spool", "Preview queued work"),
    ("Upload queue", "spool sync --limit 1", "Authorized uploader", "Uploads one incident"),
    ("List incidents", "incidents list --app-id {app} --limit 20", "Authorized reader", "Reads AWS index"),
    ("Inspect incident", "incidents show {incident}", "Authorized reader", "Reads AWS details"),
    ("Fetch capsule", "fetch {incident}", "Pinned signing key and reader", "Downloads evidence and image"),
    ("Guided replay", "replay {incident} --strategy incident-guided", "Verified evidence and sandbox", "May fetch and run worker"),
    ("Generic replay", "replay {incident} --strategy generic", "Verified evidence and sandbox", "May fetch and run worker"),
    ("Export test", "export-test {file} --kind auto", "Verified derivative", "Writes local artifact"),
    ("Submit report", "report submit {file} --incident-id {incident}", "Authorized reporter", "Uploads result to AWS"),
)


def draft(index, fields):
    template = COMMANDS[index][1]
    for key in re.findall(r'{(\w+)}', template):
        value = fields.get(key, '')
        if key == 'incident':
            valid = UUID.fullmatch(value)
        elif key == 'file':
            valid = re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,90}\.json', value)
        else:
            valid = IDENT.fullmatch(value)
        if not valid:
            raise ValueError("Invalid " + key + ". Check the format shown.")
    return "btm " + template.format(**fields)
