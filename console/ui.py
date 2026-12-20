"""Pure screen state. All text shown from Git passes through display()."""
import re
import textwrap

from .lab import CASES, challenge
from .tools import ROOT, COMMANDS, compare, display, draft, inventory, guides, console_graph

PAGES = ("Lab", "Changes", "Commands", "Setup", "Guide", "Docs")
HELP = (
    ("Start here", "In Lab, pick a case with Up or Down. Enter runs fictional rules. "
     "Compare the two causes. Press P to try a different evidence field. No live data is read."),
    ("Read a result", "COLLISION means the same visible evidence hides two different outcomes. "
     "SEPARATED covers only the enumerated examples. A proposed field needs privacy review."),
    ("Count changed files", "Changes compares two local Git commits. Enter the earlier revision "
     "and then the later one. A rename counts once. This view does not infer affected callers."),
    ("Prepare a command", "Commands creates a local draft. Choose a task, press Enter and fill "
     "the requested IDs. The full btm service is planned. No draft runs or uploads anything."),
    ("Check tools", "Setup checks the current interpreter, project and PATH. A detected executable "
     "does not prove isolation, permission or deployment. See docs/BUILD_AND_TEST.md."),
    ("Keyboard", "1-6 open tabs. Tab cycles. Up/Down or K/J selects. [ and ] scroll detail. "
     "Enter acts. Esc backs out. Q exits. Inside a form type normally, Esc cancels."),
)

HINTS = {"incident": "Lowercase UUIDv4 from the incident list",
         "app": "App ID, e.g. demo_orders", "policy": "Reviewed local policy ID, e.g. demo_v1",
         "file": "Local JSON filename only, e.g. result.json",
         "base": "Earlier local commit, e.g. HEAD~1", "head": "Later local commit, e.g. HEAD"}


class Screen:
    def __init__(self, repo=ROOT):
        self.repo = repo
        self.page = 0
        self.row = 0
        self.offset = 0
        self.result = None
        self.fields = []
        self.values = {}
        self.buffer = ""
        self.notice = ""
        self.tools = inventory(repo)
        self.changes = None
        self.preview = ""
        self.done = False
        self.docs = []
        self.book = None
        self.graph = {}

    def menu(self):
        if self.page == 0:
            return [c.title for c in CASES]
        if self.page == 1:
            return ["Compare commits", "How it counts"] + list(self.graph)
        if self.page == 5:
            if self.book is not None:
                return [s[0] for s in self.docs[self.book][1]]
            return [p.split("/")[-1].removesuffix(".md").replace("_", " ").title()
                    for p, _ in self.docs] or ["Missing docs"]
        if self.page == 2:
            return [c[0] for c in COMMANDS]
        if self.page == 3:
            return ["Check tools", "Next steps"]
        return [h[0] for h in HELP]

    def go(self, page):
        self.page, self.row, self.offset = page, 0, 0
        self.result = self.changes = None
        self.preview = self.notice = self.buffer = ""
        self.fields, self.values = [], {}

        self.book = None
        if page == 5:
            self.docs = guides()
        elif page == 1:
            try:
                self.graph = console_graph()
            except (ValueError, SyntaxError, OSError, RecursionError):
                self.graph = {}
                self.notice = "Import map unavailable. Check console sources."

    def finish(self):
        if self.page == 1:
            self.changes = compare(self.values["base"], self.values["head"], self.repo)
        elif self.page == 2:
            self.preview = draft(self.row, self.values)
        self.notice = ""

    def handle(self, key):
        self.notice = ""
        if key == "QUIT":
            self.done = True
            return
        if self.fields:
            if key == "ESC":
                self.fields, self.values, self.buffer = [], {}, ""
                self.notice = "Cancelled"
            elif key == "BACK":
                self.buffer = self.buffer[:-1]
            elif key == "ENTER":
                if not self.buffer:
                    self.notice = "Enter a value or press Esc to cancel."
                    return
                self.values[self.fields.pop(0)] = self.buffer
                self.buffer = ""
                if not self.fields:
                    try:
                        self.finish()
                    except ValueError as exc:
                        self.notice = str(exc) + " Enter retries."
            elif len(key) == 1 and len(self.buffer) < 97:
                # One extra character forces validation to fail on overlong
                # input. Never silently turn an invalid ID into a valid one.
                self.buffer += display(key)
            return
        if key == "q":
            self.done = True
        elif key in tuple("123456"):
            self.go(int(key) - 1)
        elif key in ("TAB", "RIGHT", "LEFT", "?"):
            self.go(4 if key == "?" else (self.page + (-1 if key == "LEFT" else 1)) % len(PAGES))
        elif key == "ESC" and self.book is not None:
            self.row, self.book, self.offset = self.book, None, 0
        elif key == "ESC":
            self.go(0)
        elif key in ("UP", "DOWN", "j", "k"):
            self.row = (self.row + (-1 if key in ("UP", "k") else 1)) % len(self.menu())
            self.result, self.preview, self.offset = None, "", 0
        elif key in ("[", "]"):
            self.offset = max(0, self.offset + (3 if key == "]" else -3))
        elif self.page == 0 and key in ("ENTER", "p"):
            policy = 0 if key == "ENTER" else ((self.result or {}).get("policy", 0) + 1) % 3
            self.result = challenge(self.row, policy)
            self.offset = 0
        elif key == "ENTER":
            self.offset = 0
            self.values = {}
            if self.page == 1 and self.row == 0:
                self.fields, self.changes = ["base", "head"], None
            elif self.page == 2:
                self.preview = ""
                self.fields = re.findall(r'{(\w+)}', COMMANDS[self.row][1])
                if not self.fields:
                    self.finish()
            elif self.page == 3:
                self.tools = inventory(self.repo)
                self.notice = "Local inventory refreshed."
            elif self.page == 4 and self.row < 5:
                self.go((0, 0, 1, 2, 3)[self.row])

            elif self.page == 5 and self.docs and self.book is None:
                self.book, self.row = self.row, 0

    def detail(self):
        if self.fields:
            field = self.fields[0]
            if field == "incident" and not self.buffer:
                hint = "Format 8-4-4-4-12. Third group starts with 4."
            else:
                hint = "Never enter credentials or request data."
            return ["INPUT   /   " + field.upper(), HINTS[field], "",
                    "> " + self.buffer + "_", "", "Enter continues. Esc cancels.",
                    hint]
        if self.page == 0:
            c = CASES[self.row]
            if not self.result:
                return ["CASE 0%d   /   %s" % (self.row + 1, c.title), c.operation, "",
                        "Can the same trace hide two bugs?", "",
                        "01  Generate fictional inputs",
                        "02  Group failures by visible evidence",
                        "03  Try two repairs on both cases", "",
                        "ENTER  Run example    P  Try a field"]
            r = self.result
            mode = r["policy"]
            label = c.policies[mode-1] if mode else "symptom only"
            body = [("COLLISION" if r["collision"] else "SEPARATED IN SAMPLE") + "  /  " + c.symptom,
                    f"{r['attempts']} probes + {r['repair_calls']} repair runs   /   {r['failures']} failures",
                    "View: " + label]
            for n, item in enumerate(r["witnesses"]):
                feature = "   " + str(item["feature"][1]) if mode else ""
                body += ["", "AB"[n] + "  " + item["label"] + feature,
                         "   " + "  ".join(f"{k}={v}" for k,v in zip(c.fields, item["inputs"])),
                         "   " + c.controls[n]]
            body += ["", "REPAIR CHECK       Fix A    Fix B"]
            for n, row in enumerate(r["repairs"]):
                body.append("Example " + "AB"[n] + "          " +
                            "     ".join("OK  " if passed else "FAIL" for passed in row))
            return body + ["", "P  Next field    Enter  Reset view",
                           "Same evidence, two causes. Keep investigating." if r["collision"] else
                           "Only this sample separates. Review disclosure before collecting a field."]
        if self.page == 1:
            if self.row > 1:
                name = self.menu()[self.row]
                paths = self.graph[name]
                return ["IF YOU EDIT   /   " + name, "",
                        f"{len(paths)} possible downstream modules",
                        *[" <- ".join(p) for p in paths], "",
                        "Static imports in this console only. Excludes dynamic references and tests."]
            if self.row:
                return ["COUNTING RULES", "Git compares two local commits directly.",
                        "Each added, modified or deleted path counts once. A detected rename counts once.",
                        "", "Predicted impact needs the future graph adapter. No inference here."]
            if self.changes is None:
                return ["CHANGE MAP   /   LOCAL GIT", "Checkout: " + display(self.repo.name),
                        "Enter two revisions to count changed files.",
                        "Example: HEAD~1 then HEAD.", "",
                        "Use --repo PATH to select a checkout. Uncommitted edits are excluded.",
                        "", "ENTER  Choose revisions", "Or pick a module below to see callers without Git."]
            base, head, rows = self.changes
            return [f"{len(rows)} FILES   /   {base} -> {head}", ""] + [
                status + "  " + path for status, path in rows[:250]] + (
                ["Showing the first 250 paths."] if len(rows) > 250 else [])
        if self.page == 2:
            title, template, needs, effect = COMMANDS[self.row]
            return ["DRAFT ONLY   /   " + title, "Needs: " + needs, effect, "",
                    self.preview or "btm " + template, "",
                    "Prepared locally. Nothing executed." if self.preview else "ENTER  Prepare command",
                    "Production CLI is not included."]
        if self.page == 3:
            if self.row:
                return ["NEXT STEPS", "Python 3.10+ runs this console.", "",
                        "For BTM use qualified Linux amd64, Python 3.12 and isolated Docker.",
                        "Follow docs/BUILD_AND_TEST.md before cloud setup."]
            return ["TOOL INVENTORY   /   LOCAL"] + [
                f"{name:14} {value}" for name, value in self.tools] + ["", "Enter refreshes. PATH only."]
        if self.page == 5:
            if not self.docs:
                return ["No readable project guides found."]
            path, sections = self.docs[self.row if self.book is None else self.book]
            if self.book is None:
                return [path, "Enter opens sections. Esc returns.", ""] + [s[0] for s in sections]
            title, paragraphs = sections[self.row]
            body = []
            for line in paragraphs:
                if re.fullmatch(r"[ |:-]+", line):
                    continue
                line = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line)
                line = line.replace("**", "").replace("\x60", "")
                line = line.replace("→", "->").replace("…", "...").replace("—", "-").replace("–", "-")
                body.append(line.strip("| ").replace(" | ", "  /  "))
            return [title, path, ""] + body
        title, body = HELP[self.row]
        return ["FIELD GUIDE   /   " + title, "", body, "", "See docs/TUI.md for details."]


def render(state, width, height, color=True):
    """Return a viewport without terminal cursor control."""
    w = min(112, width - 1)
    if w < 55 or height < 16:
        return ["Resize to 56x16 or larger. Q exits."[:max(0, w)]]
    def ink(text, code):
        return f"\x1b[{code}m{text}\x1b[0m" if color else text

    teal, white, muted, amber = "1;96", "1;97", "37", "1;93"
    side = 22 if w >= 68 else 18
    right = w - side - 5
    wide = height >= 25 and w >= 76
    h = min(height - (11 if wide else 9), 32)
    rule = ink(" " + "-" * (w-2), muted)
    header = "  <<(@)  BUG TIME MACHINE"
    badge = "OFFLINE  /  SYNTHETIC  "
    out = [ink(header.ljust(w-len(badge)), teal) + ink(badge, amber),
           ink("  rewind  .----o----o--", teal) + ink("X", amber) + "----<    inspect / compare"]
    if wide:
        out = [ink("    .-----.", teal),
               ink("  <<  /|   )   ", teal) + ink("B U G   T I M E   M A C H I N E".ljust(w-15-len(badge)), white) + ink(badge, amber),
               ink("   (  +--  )   ", teal) + ink("REC  o---------o---------", muted) + ink("X", amber) + ink("-------<<   REPLAY", teal),
               ink("    '-----'", teal)]
    tabs = []
    for i, name in enumerate(PAGES):
        selected = state.page == i
        mark = ">" if selected and not color else " "
        tabs.append(ink(f"{mark}{i+1} {name}" + (" " if w >= 64 else ""),
                        "30;106" if selected else white))
    out += [rule, " " + "".join(tabs), rule]
    menu = state.menu()
    start = max(0, min(state.row - h//2, len(menu)-h))
    lines = []
    for text in state.detail():
        lines += textwrap.wrap(display(text), right, break_on_hyphens=False) or [""]
    state.offset = min(state.offset, max(0, len(lines)-h))
    if state.fields:
        state.offset = max(0, len(lines)-h)
    for i in range(h):
        pos = i + start
        title = menu[pos] if pos < len(menu) else ""
        active = state.row == pos
        label = ("> " if active else "  ") + display(title)
        k = i + state.offset
        body = lines[k] if k < len(lines) else ""
        style = amber if body.startswith("COLLISION") else teal if k == 0 else white if body.startswith(("A  ", "B  ", "> ")) else ""
        if body.startswith(("A  ", "B  ")):
            style = "1;95" if body[0] == "B" else teal
        if body.startswith("Example ") and "FAIL" in body:
            body = body.replace("FAIL", ink("FAIL", amber)).replace("OK", ink("OK", teal))
        out.append(" " + ink(label[:side].ljust(side), "30;106" if active else muted)
                   + ink(" | ", muted) + ink(body, style or "0"))
    extra = " [ ] Scroll" if len(lines) > h else ""
    action = "Up/Down pick   Enter act   ? help"
    if state.fields:
        action = "Enter next   Esc cancel"
    elif state.page == 0:
        action = "Enter run   P field   ? help"
    elif state.book is not None:
        action = "Up/Down chapter   Esc books"
    hint = f" {state.row+1}/{len(menu)}  " + action + extra
    out += [rule, ink(hint[:w], teal),
            ink((" " + state.notice)[:w], amber) if state.notice else
            ink(" 1-6 Tabs    Tab Next    Esc Back    Q Exit" if not state.fields else " Input mode   Ctrl+C exits", muted)]
    return out
