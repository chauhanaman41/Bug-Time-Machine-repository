"""Opt-in Linux terminal for the same typed local operations as the CLI."""

from pathlib import Path
from textwrap import wrap

from .tools import display

ACTIONS = (
    ("Enroll", "Bind this checkout's reviewed demo policy, dictionary and Docker image."),
    (
        "Capture",
        "Run a fictional FastAPI failure through the SDK and recorder. C changes scenario.",
    ),
    ("Publish", "Check signatures and move queued incidents to the local index."),
    ("Browse", "Load recent incidents. Use J/K to pick one and Enter to inspect."),
    ("Fetch", "Verify the signature and write the envelope under ~/.btm-demo."),
    ("Replay", "Run the pinned local Docker worker. Allow up to two minutes. No image download."),
    ("Report", "Record the latest local replay receipt for the selected incident."),
    ("Export", "Write a synthetic reproducer from this session's replay result."),
    ("Queue", "Inspect local storage and queued incident counts."),
)


class Operator:
    def __init__(self, service):
        self.service = service
        self.done = False
        self.fields = []
        self.row = self.case = self.index = 0
        self.items = []
        self.selected = ""
        self.replay = {}
        self.confirm = False
        self.lines = ["Press Enter to begin. All operations stay local."]

    def handle(self, key):
        if key in ("q", "QUIT"):
            self.done = True
            return
        if key == "ESC":
            self.confirm = False
            self.lines = ["Cancelled."]
            return
        if self.confirm:
            if key != "y":
                return
            self.confirm = False
        elif key == "c":
            self.case = (self.case + 1) % 3
            self.row = 1
            self.lines = []
            return
        elif key in ("DOWN", "UP", "j", "k", "TAB") or key in tuple("123456789"):
            if self.row == 3 and self.items and key in ("j", "k"):
                self.index = (self.index + (1 if key == "j" else -1)) % len(self.items)
                self.selected = self.items[self.index]["incident_id"]
                self.lines = [
                    f"Incident {self.index + 1}/{len(self.items)}",
                    self.items[self.index]["profile"],
                ]
                return
            self.row = (
                int(key) - 1
                if key in tuple("123456789")
                else (self.row + (-1 if key in ("UP", "k") else 1)) % len(ACTIONS)
            )
            self.lines = []
            return
        elif key != "ENTER":
            return
        elif self.row in (0, 1, 2, 4, 5, 6, 7):
            self.confirm = True
            self.lines = ["Y confirms   Esc cancels"]
            return
        try:
            self.perform()
        except Exception as exc:
            self.lines = [
                getattr(exc, "code", "Action failed"),
                "Check enrollment, selected incident, local files and Docker.",
            ]

    def perform(self):
        run = self.service
        if self.row == 0:
            run("enroll")
            self.lines = ["Demo enrolled. Choose 2 to capture."]
        elif self.row == 1:
            data = run("run", case=("quote", "reserve", "profile")[self.case])
            self.selected = data["incident_id"]
            self.items = []
            self.lines = [f"Queued {data['health']['accepted']} events. Choose 3 to publish."]
        elif self.row == 2:
            count = len(run("spool.sync", limit=100)["items"])
            self.items = []
            self.lines = [f"Published {count} locally. Choose 4 to browse."]
        elif self.row == 3:
            if not self.items:
                self.items = run("incidents.list", limit=100)["items"]
                if not self.items:
                    self.lines = ["No published incidents. Try capture and publish."]
                    return
                self.index = 0
                self.selected = self.items[0]["incident_id"]
            d = run("incidents.show", incident_id=self.selected)
            self.lines = [
                f"{self.index + 1}/{len(self.items)}   {d['profile']}",
                d["failure"]["exception_code"],
                "Local receipt saved" if d["reported"] else "No report yet",
                "J/K select. 5 fetches, 6 replays.",
            ]
        elif self.row == 8:
            self.lines = [f"{k}   {v}" for k, v in run("spool.status").items()]
        elif not self.selected:
            self.lines = ["Choose 4 to select an incident first."]
        elif self.row == 4:
            self.lines = ["Signature valid", run("fetch", incident_id=self.selected)["file"]]
        elif self.row == 5:
            self.replay = {}
            d = run("replay", target=self.selected)
            self.replay = d
            self.lines = [
                d["result"],
                f"{d['matches']}/{d['runs']} matches in {d['attempts']} executions",
                "Cause unconfirmed. 7 saves the local report.",
                d["artifact"],
            ]
        elif self.replay.get("incident_id") != self.selected:
            self.lines = ["Replay this incident first with 6."]
        elif self.row == 6:
            run(
                "report.submit",
                incident_id=self.selected,
                result_path=Path(self.replay["report_file"]),
            )
            self.lines = ["Local receipt saved."]
        else:
            result = run(
                "export-test",
                incident_id=self.selected,
                artifact_path=Path(self.replay["artifact"]),
            )
            self.lines = [result["kind"], result.get("script", result.get("report", ""))]

    def render(self, width, height, color):
        if width < 56 or height < 16:
            return ["Resize to 56x16. Q exits."]
        w = min(108, width - 1)

        def paint(text, style):
            return f"\033[{style}m{text}\033[0m" if color else text

        title = ("QUOTE", "RESERVE", "PROFILE")[self.case]
        out = [
            paint(" <<(@)  BUG TIME MACHINE    /    LOCAL DEMO    " + title, "1;96"),
            "   capture  --->  sign  --->  replay  --->  report",
            "   " + (self.selected or "No incident selected"),
            "-" * w,
        ]
        details = []
        for line in [ACTIONS[self.row][1], "", *self.lines]:
            details.extend(wrap(display(line), w - 18) or [""])
        for i in range(min(height - 7, max(len(details), 9))):
            label = f" {i + 1} {ACTIONS[i][0]}" if i < 9 else ""
            active = i == self.row
            left = ((">" if active else " ") + label).ljust(14)
            out.append(
                (paint(left, "30;106") if active else left)
                + " | "
                + (details[i] if i < len(details) else "")
            )
        out.extend(
            [
                "-" * w,
                paint(
                    " Y confirm    Esc cancel"
                    if self.confirm
                    else " 1-9 select   Enter act   C case   J/K incident",
                    "1;93",
                ),
                " Up/Down move    Q quit    Local only",
            ]
        )
        return out
