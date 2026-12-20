"""Random public corpus audit. No production requests or generated bug fixtures."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import random
import subprocess
import urllib.request
import zipfile

from experiments.release_pairs import IMAGE
from btm.corpus import differential_flags, select_public_cases

LOCK = json.loads(Path(__file__).with_name("random-draw.json").read_bytes())
ROOT = Path(".build/conformance")
WORKER = """
import base64, importlib, io, json, sys, zipfile
wheel, cases = json.load(sys.stdin)
with zipfile.ZipFile(io.BytesIO(base64.b64decode(wheel))) as archive:
    archive.extractall('/libtest')
sys.path.insert(0,'/libtest')
name=sys.argv[1]
errors=(ValueError,)
if name=="ijson":
    import ijson
    errors+=(ijson.JSONError,)
    def loads(raw):
        return list(ijson.basic_parse(io.BytesIO(raw)))
elif name=="json-parser":
    import json_parser
    from json_parser.lexer import TokenizeError
    from json_parser.parser import ParseError
    errors+=(TokenizeError,ParseError)
    def loads(raw):
        return json_parser.parse(raw.decode("utf-8"))
elif name=="msgspec":
    import msgspec
    loads=msgspec.json.decode
    errors+=(msgspec.DecodeError,)
elif name=="cysimdjson":
    import cysimdjson
    loads=cysimdjson.JSONParser().parse
elif name=="pysimdjson":
    import simdjson
    loads=simdjson.loads
else:
    loads=importlib.import_module(name).loads
def accepts(raw):
    try:
        loads(base64.b64decode(raw))
        return 'y'
    except errors:
        return 'n'
    except IndexError:
        return 'i'
    except KeyError:
        return 'k'
    except TypeError:
        return 't'
    except StopIteration:
        return 's'
    except Exception:
        return '?'
print(''.join(map(accepts,cases)))
"""


def checked(file, meta, fetch):
    path = ROOT / file
    if fetch:
        if not meta["url"].startswith(
            (
                "https://files.pythonhosted.org/packages/",
                "https://codeload.github.com/nst/JSONTestSuite/zip/",
            )
        ):
            raise ValueError("Unexpected source")
        with urllib.request.urlopen(meta["url"], timeout=90) as res:
            data = res.read(80000000)
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("Hash mismatch")
    if fetch:
        path.write_bytes(data)
    return path


def encode(data):
    return base64.b64encode(data).decode("ascii")


def run(name, wheel, cases, *, detailed=False):
    cmd = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/libtest:rw,exec,nosuid,nodev,size=48m",
        "--user",
        "10001:10001",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--pids-limit=32",
        "--cpus=1",
        "--memory=256m",
        "-i",
        "--entrypoint",
        "python",
        IMAGE,
        "-I",
        "-B",
        "-c",
        WORKER,
        name,
    ]
    p = subprocess.run(
        cmd, input=json.dumps([encode(wheel), cases]).encode(), capture_output=True, timeout=20
    )
    if p.returncode:
        for marker in (
            b"ModuleNotFoundError",
            b"ImportError",
            b"AttributeError",
            b"PermissionError",
            b"GLIBC",
            b"Illegal instruction",
        ):
            if marker in p.stderr:
                raise RuntimeError(f"Worker error: {marker.decode()}")
    out = p.stdout.strip().decode("ascii")
    if p.returncode or len(out) != len(cases) or set(out) - set("yn?ikts"):
        raise RuntimeError("Incomplete worker response")
    return out if detailed else "".join(c if c in "yn" else "?" for c in out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    fetch = parser.parse_args().fetch
    ROOT.mkdir(parents=True, exist_ok=True)
    archive = checked("suite.zip", LOCK, fetch)
    rng = random.Random(LOCK["seed"])
    names = rng.sample(sorted(["orjson", "ujson", "simplejson", "python-rapidjson"]), 3)
    if names != LOCK["projects"]:
        raise ValueError("Draw mismatch")
    with zipfile.ZipFile(archive) as z:
        files = sorted(
            i.filename
            for i in z.infolist()
            if "/test_parsing/" in i.filename
            and i.file_size <= 4096
            and Path(i.filename).name.startswith(("y_", "n_"))
        )
        rng.shuffle(files)
        cases = [encode(z.read(f)) for f in files]
    selected = select_public_cases([base64.b64decode(x) for x in cases])
    observations = {}
    holdout = random.Random(LOCK["holdout_seed"]).sample(range(len(files)), 95)
    results = {}
    for name in [*names, "rapidjson"]:
        wheel = checked(name + ".whl", LOCK["wheels"][name], fetch).read_bytes()
        if fetch:
            continue
        sample_ids = holdout if name == "rapidjson" else list(range(95))
        sample = run(name, wheel, [cases[i] for i in sample_ids])
        diverse = run(name, wheel, [cases[i] for i in selected])
        full = run(name, wheel, cases)
        repeat = run(name, wheel, cases[::-1])[::-1]
        observations[name] = full
        expected = [Path(f).name[0] for f in files]
        mismatches = [i for i, x in enumerate(full) if x != expected[i] and x != "?"]
        results[name] = dict(
            total=len(files),
            sample=95,
            sample_mismatches=sum(i in sample_ids for i in mismatches),
            diverse_size=len(selected),
            diverse_mismatches=sum(i in selected for i in mismatches),
            full_mismatches=len(mismatches),
            errors=full.count("?"),
            stable=sample == "".join(full[i] for i in sample_ids)
            and full == repeat
            and diverse == "".join(full[i] for i in selected),
            rejected_valid=sum(expected[i] == "y" for i in mismatches),
            accepted_invalid=sum(expected[i] == "n" for i in mismatches),
            case_ids=[Path(files[i]).name for i in mismatches],
        )
        print(name, {k: v for k, v in results[name].items() if k != "case_ids"})
    if not fetch:
        for name, full in observations.items():
            peers = tuple(observations[n] for n in names if n != name)
            flags = differential_flags(full, peers)
            for key, indices in (
                ("all", range(len(files))),
                ("random", holdout if name == "rapidjson" else range(95)),
            ):
                results[name][key] = {
                    "tp": sum(flags[i] == 1 and full[i] != expected[i] for i in indices),
                    "fp": sum(flags[i] == 1 and full[i] == expected[i] for i in indices),
                    "missed": sum(flags[i] != 1 and full[i] != expected[i] for i in indices),
                    "abstained": sum(flags[i] is None for i in indices),
                }
        (ROOT / "results.json").write_text(
            json.dumps(dict(image=IMAGE, seed=LOCK["seed"], projects=results), indent=2) + "\n"
        )
        if any(v["errors"] or not v["stable"] for v in results.values()):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
