"""Run python btm_tui.py from this checkout."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import shutil
import sys

from console.lab import CASES, challenge
from console.tools import ROOT, compare, inventory
from console.ui import Screen, render


@contextlib.contextmanager
def keyboard():
    if os.name == "nt":
        import ctypes
        import msvcrt
        kernel = ctypes.windll.kernel32
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdout.fileno()))
        mode = ctypes.c_ulong()
        if not kernel.GetConsoleMode(handle, ctypes.byref(mode)) or not kernel.SetConsoleMode(handle, mode.value | 4):
            raise OSError("Use Windows Terminal or --plain.")
        def read():
            ch = msvcrt.getwch()
            if ch in ("\x00", "\xe0"):
                return dict(H="UP", P="DOWN", K="LEFT", M="RIGHT").get(msvcrt.getwch(), "")
            return ch
        try:
            yield read
        finally:
            kernel.SetConsoleMode(handle, mode.value)
    else:
        import select
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        def read():
            ch = os.read(fd, 1)
            if ch != b"\x1b":
                return ch.decode("ascii", "ignore") if ch else "QUIT"
            seq = b""
            while len(seq) < 2 and select.select([fd], [], [], .05)[0]:
                seq += os.read(fd, 1)
            return {b"[A": "UP", b"[B": "DOWN", b"[C": "RIGHT", b"[D": "LEFT"}.get(seq, "ESC")
        try:
            tty.setcbreak(fd)
            yield read
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


def interact(plain, repo, local_demo=False):
    state = Screen(repo)
    if local_demo:
        if not sys.platform.startswith("linux") or sys.version_info[:2] != (3,12):
            sys.exit("Local demo requires Linux and the Python 3.12 product environment.")
        from console.operator_ui import Operator
        from btm.local_service import run_local
        state = Operator(run_local)
    def frame(w,h,color):
        return state.render(w,h,color) if local_demo else render(state,w,h,color)
    def send(key):
        if local_demo and state.confirm and key=="y":
            print("Working locally. Docker replay may take up to two minutes.", flush=True)
        state.handle(key)
    if plain:
        while not state.done:
            print("\n".join(frame(90, 28, False)))
            try:
                value = input("Value or /cancel > " if state.fields else "Key (blank = Enter, j/k move) > ")
            except EOFError:
                return
            if state.fields and value != "/cancel":
                for c in value:
                    state.handle(c)
                state.handle("ENTER")
            else:
                key = value.strip()
                send("ESC" if value == "/cancel" else key.lower() or "ENTER")
        return
    with keyboard() as read:
        try:
            print("\x1b[?1049h\x1b[?25l", end="")
            while not state.done:
                size = shutil.get_terminal_size()
                lines = frame(*size, color="NO_COLOR" not in os.environ)
                print("\x1b[H\x1b[2J" + "\n".join(lines), end="", flush=True)
                key = read()
                if size.columns < 56 or size.lines < 16:
                    if key in ("q", "Q", "QUIT", "\x03"):
                        return
                    continue
                key = {"\r":"ENTER", "\n":"ENTER", "\x03":"QUIT", "\t":"TAB",
                       "\x1b":"ESC", "\x08":"BACK", "\x7f":"BACK"}.get(key, key)
                send(key.lower() if len(key) == 1 and not state.fields else key)
        finally:
            print("\x1b[0m\x1b[?25h\x1b[?1049l", end="", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Bug Time Machine | offline workbench")
    parser.add_argument("--local-demo",action="store_true",help="Linux Python 3.12 local capture and Docker replay")
    parser.add_argument("--repo", type=Path, default=ROOT,
                        help="trusted checkout for Git comparisons only")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--plain", action="store_true", help="line mode, no ANSI")
    group.add_argument("--snapshot", action="store_true", help="print opening screen")
    group.add_argument("--lab", action="store_true", help="all synthetic comparisons in JSON")
    group.add_argument("--diff", nargs=2, metavar=("BASE","HEAD"), help="local Git revisions")
    group.add_argument("--tools", action="store_true", help="inspect PATH only")
    args = parser.parse_args()
    if not args.repo.is_dir():
        parser.error("Choose an existing directory for --repo.")
    repo = args.repo.resolve()
    if args.lab:
        print(json.dumps(dict(scope="synthetic teaching examples only",
                              results=[challenge(i, p) for i in range(len(CASES))
                                       for p in range(3)]), indent=2))
    elif args.diff:
        try:
            base, head, rows = compare(*args.diff, root=repo)
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(dict(base=base, head=head, count=len(rows), files=rows), indent=2))
    elif args.tools:
        print(json.dumps(dict(inventory(repo)), indent=2))
    elif args.snapshot or (not args.plain and not (sys.stdin.isatty() and sys.stdout.isatty())):
        print("\n".join(render(Screen(repo), 88, 27, False)))
    else:
        interact(args.plain, repo,args.local_demo)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        sys.exit(str(exc))
