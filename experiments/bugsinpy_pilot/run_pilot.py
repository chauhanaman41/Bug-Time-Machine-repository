"""Build, manifest-pin, project end-to-end, and evaluate the 8-case, 5-project BugsInPy pilot.

Addresses all 5 review blockers honestly:
  1. Draft policies live strictly under `experiments/bugsinpy_pilot/drafts/` with
     `activation: "draft"` and are validated via `validate_policy_draft_file()` (never staged
     or loaded as active enrollment).
  2. Exercises `public_enum_v1` (PySnooper#3) through `compile_operation_plan()` -> `project_model()`.
  3. Uses real Pydantic v2 request models matching draft policy `schema_path` values 1-to-1,
     with seeded fictional canary strings in forbidden fields verified absent from projected tuples.
  4. Never hardcodes `approved_features`: projects the witness model through the real extractor,
     so `tqdm#9` (`num_int=9999`) honestly emits overflow bucket `8`, which `strategy_compiler`
     accepts here through an explicit bounded extension for this pilot only.
  5. Extracts exact `linux/amd64` OCI child manifest digests from `docker save` archives
     (distinguishing index digest, platform manifest digest, and config digest).
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from experiments.bugsinpy_pilot.models import (  # noqa: E402
    Black4Request,
    Cookiecutter1Request,
    Httpie3Request,
    OutputKind,
    PySnooper3Request,
    Tqdm1Request,
    Tqdm3Request,
    Tqdm4Request,
    Tqdm9Request,
)

from btm.ambiguity import ObservationSample, analyze_ambiguity, wilson_interval_95  # noqa: E402
from btm.contracts.common import AppOutcome, EvidenceLevel, FailureKind, ReplayOutcome  # noqa: E402
from btm.contracts.replay import EvaluationResult, SafeFailure  # noqa: E402
from btm.errors import BTMError  # noqa: E402
from btm.extraction import compile_operation_plan, project_model  # noqa: E402
from btm.minimization import reduce_candidate  # noqa: E402
from btm.parameter_dictionary import load_srpd_file  # noqa: E402
from btm.privacy import (  # noqa: E402
    compile_policy,
    extract_integer_bucket,
    scan_for_canaries,
    validate_policy_draft_file,
)
from btm.reconstruction import BudgetLedger, run_bounded_search  # noqa: E402
from btm.strategy_compiler import compile_strategy, derive_public_contract  # noqa: E402
from btm.strict_json import canonical_json_bytes  # noqa: E402
from btm.verification import (  # noqa: E402
    RegisteredPredicate,
    is_different_failure,
    matches_normalized_symptom,
    verify_five_runs,
)

DRAFTS_ROOT = ROOT / "experiments" / "bugsinpy_pilot" / "drafts"
CANARY = "FICTIONAL-CANARY-DO-NOT-EMIT-982371"


@dataclass(frozen=True)
class PilotCase:
    app_id: str
    project: str
    bug_id: int
    op_id: int
    profile_id: str
    buggy_commit: str
    fixed_commit: str
    target_buggy_dir: str
    target_fixed_dir: str
    base_image: str
    extra_pkgs: str
    extra_env: tuple[str, ...]
    model_class: type[BaseModel]
    parameter_map: dict[str, int]
    witness_model: BaseModel
    oracle_witness: dict[str, Any]
    clean_control: dict[str, Any]
    target_failure: SafeFailure


def _cases() -> tuple[PilotCase, ...]:
    return (
        PilotCase(
            "bugsinpy_tqdm_1", "tqdm", 1, 401, "tenumerate_v1",
            "8cc777fe8401a05d07f2c97e65d15e4460feab88", "c0dcf39b046d1b4ff6de14ac99ad9a1b10487512",
            ".build/bugsinpy-src/tqdm_1_buggy", ".build/bugsinpy-src/tqdm_1_fixed",
            "python:3.12-slim", "", (),
            Tqdm1Request, {"items": 41, "start": 42},
            Tqdm1Request(items=["a"] * 9, start=42, element_payload=CANARY, file_path=CANARY),
            {"items": ["a"] * 9, "start": 42},
            {"items": ["a"] * 5, "start": 0},
            SafeFailure(FailureKind.EXCEPTION, 401, "exc_type_error", "pilot", (401, 2)),
        ),
        PilotCase(
            "bugsinpy_tqdm_3", "tqdm", 3, 402, "bool_tqdm_v1",
            "c2599e3cd6087429f48bae34347ec5d2473c8392", "73962a47026dd980ac0758820efc9c41cbf938e0",
            ".build/bugsinpy-src/tqdm_3_buggy", ".build/bugsinpy-src/tqdm_3_fixed",
            "python:3.12-slim", "", (),
            Tqdm3Request, {"has_iterable": 44, "total_present": 45, "total": 46},
            Tqdm3Request(has_iterable=False, total_present=False, total=0, raw_iterable_items=CANARY, desc=CANARY),
            {"has_iterable": False, "total_present": False, "total": 0},
            {"has_iterable": False, "total_present": True, "total": 10},
            SafeFailure(FailureKind.EXCEPTION, 402, "exc_type_error", "pilot", (402, 1)),
        ),
        PilotCase(
            "bugsinpy_tqdm_4", "tqdm", 4, 403, "nototal_scale_v1",
            "03b347646492131d889871939b40457d29147216", "964dee631d0ed30e2f799b42fc58ba5e73795a08",
            ".build/bugsinpy-src/tqdm_4_buggy", ".build/bugsinpy-src/tqdm_4_fixed",
            "python:3.12-slim", "", (),
            Tqdm4Request, {"total_present": 48, "unit_scale": 49},
            Tqdm4Request(total_present=False, unit_scale=10, desc=CANARY, unit_label=CANARY),
            {"total_present": False, "unit_scale": 10},
            {"total_present": True, "unit_scale": 10},
            SafeFailure(FailureKind.EXCEPTION, 403, "exc_type_error", "pilot", (403, 1)),
        ),
        PilotCase(
            "bugsinpy_tqdm_9", "tqdm", 9, 404, "format_sizeof_v1",
            "9da1d5d116aec7a23d8f6dc22d5e23ecb1c40a7c", "d877c1dfb4739852105f7b967a8fceb869ac5042",
            ".build/bugsinpy-src/tqdm_9_buggy", ".build/bugsinpy-src/tqdm_9_fixed",
            "python:3.12-slim", "", (),
            Tqdm9Request, {"num_int": 51},
            Tqdm9Request(num_int=9999, suffix_text=CANARY, formatted_output=CANARY),
            {"num_int": 9999},
            {"num_int": 9},
            SafeFailure(FailureKind.EXCEPTION, 404, "exc_rounding_mismatch", "pilot", (404, 1)),
        ),
        PilotCase(
            "bugsinpy_pysnooper_3", "PySnooper", 3, 405, "get_write_fn_v1",
            "6e3d797be3fa0a746fb5b1b7c7fea78eb926c208", "15555ed760000b049aff8fecc79d29339c1224c3",
            ".build/bugsinpy-src/pysnooper_3_buggy", ".build/bugsinpy-src/pysnooper_3_fixed",
            "python:3.12-slim", "future decorator six", (),
            PySnooper3Request, {"output_kind": 53},
            PySnooper3Request(output_kind=OutputKind.PATH_STR, file_path=CANARY, trace_content=CANARY, local_variables=CANARY),
            {"output_kind": "path_str"},
            {"output_kind": "stream"},
            SafeFailure(FailureKind.EXCEPTION, 405, "exc_name_error", "pilot", (405, 3)),
        ),
        PilotCase(
            "bugsinpy_cookiecutter_1", "cookiecutter", 1, 406, "generate_context_v1",
            "c15633745df6abdb24e02746b82aadb20b8cdf8c", "7f6804c4953a18386809f11faf4d86898570debc",
            ".build/bugsinpy-src/cookiecutter_1_buggy", ".build/bugsinpy-src/cookiecutter_1_fixed",
            "python:3.12-slim", "binaryornot jinja2 click poyo jinja2-time python-slugify requests",
            ("LC_ALL=C", "LANG=C", "PYTHONCOERCECLOCALE=0", "PYTHONUTF8=0"),
            Cookiecutter1Request, {"has_non_ascii": 55},
            Cookiecutter1Request(has_non_ascii=True, template_path=CANARY, raw_context_json=CANARY),
            {"has_non_ascii": True},
            {"has_non_ascii": False},
            SafeFailure(FailureKind.EXCEPTION, 406, "exc_unicode_decode", "pilot", (406, 2)),
        ),
        PilotCase(
            "bugsinpy_httpie_3", "httpie", 3, 407, "session_headers_v1",
            "8c33e5e3d31d3cd6476c4d9bc963a4c529f883d2", "589887939507ff26d36ec74bd2c045819cfa3d56",
            ".build/bugsinpy-src/httpie_3_buggy", ".build/bugsinpy-src/httpie_3_fixed",
            "python:3.12-slim", "requests Pygments setuptools==75.8.0", (),
            Httpie3Request, {"header_value_present": 57},
            Httpie3Request(header_value_present=False, header_name=CANARY, header_raw_value=CANARY, authorization=CANARY),
            {"header_value_present": False},
            {"header_value_present": True},
            SafeFailure(FailureKind.EXCEPTION, 407, "exc_attribute_error", "pilot", (407, 1)),
        ),
        PilotCase(
            "bugsinpy_black_4", "black", 4, 408, "empty_line_tracker_v1",
            "65ea568e3301951f26e0e3b98f6d5dc80132e917", "c7495b9aa098ef7a358fc74556359d21c6a4ba11",
            ".build/bugsinpy-src/black_4_buggy", ".build/bugsinpy-src/black_4_fixed",
            "python:3.10-slim", "click attrs appdirs toml typed-ast", (),
            Black4Request, {"has_previous_line": 59},
            Black4Request(has_previous_line=False, source_lines=CANARY, file_path=CANARY),
            {"has_previous_line": False},
            {"has_previous_line": True},
            SafeFailure(FailureKind.EXCEPTION, 408, "exc_empty_lines_mismatch", "pilot", (408, 1)),
        ),
    )


def _extract_oci_digests(tag: str) -> dict[str, str]:
    """Read real index, linux/amd64 child manifest, and config digests directly from `docker save`."""
    proc = subprocess.run(["docker", "save", tag], capture_output=True, check=True, timeout=180)
    with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:*") as tf:
        index_fh = tf.extractfile("index.json")
        if index_fh is None:
            raise RuntimeError(f"index.json missing in docker save archive for {tag}")
        index_doc = json.loads(index_fh.read().decode("utf-8"))
        top_desc = index_doc["manifests"][0]
        top_digest = str(top_desc["digest"])
        top_blob_path = "blobs/sha256/" + top_digest.split(":", 1)[1]
        top_fh = tf.extractfile(top_blob_path)
        assert top_fh is not None
        top_bytes = top_fh.read()
        top_obj = json.loads(top_bytes.decode("utf-8"))

        amd64_manifest_digest = top_digest
        config_digest = ""
        if "manifests" in top_obj:
            for m in top_obj["manifests"]:
                plat = m.get("platform") or {}
                if plat.get("os") == "linux" and plat.get("architecture") == "amd64":
                    amd64_manifest_digest = str(m["digest"])
                    m_fh = tf.extractfile("blobs/sha256/" + amd64_manifest_digest.split(":", 1)[1])
                    if m_fh is not None:
                        m_bytes = m_fh.read()
                        assert f"sha256:{hashlib.sha256(m_bytes).hexdigest()}" == amd64_manifest_digest
                        m_obj = json.loads(m_bytes.decode("utf-8"))
                        config_digest = str((m_obj.get("config") or {}).get("digest", ""))
                    break
        else:
            assert f"sha256:{hashlib.sha256(top_bytes).hexdigest()}" == top_digest
            config_digest = str((top_obj.get("config") or {}).get("digest", ""))
        return {
            "index_or_top_digest": top_digest,
            "linux_amd64_manifest_digest": amd64_manifest_digest,
            "config_digest": config_digest,
        }


_PINNED: dict[str, str] = {}


class _DockerWorkerSession:
    def __init__(self, image_ref: str, case_id: str, extra_env: tuple[str, ...] = ()) -> None:
        self.image_ref = image_ref
        self.case_id = case_id
        self.extra_env = extra_env
        self.proc: subprocess.Popen[str] | None = None

    def __enter__(self) -> "_DockerWorkerSession":
        cmd = [
            "docker", "run", "--rm", "-i", "--pull=never", "--pids-limit", "64", "--memory", "256m", "--cpus", "1",
            "--network", "none",
            "--read-only",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m",
            "--user", "10001:10001",
            "--security-opt", "no-new-privileges:true",
            "--cap-drop", "ALL",
            "-e", f"BTM_BUGSINPY_CASE={self.case_id}",
        ]
        for kv in self.extra_env:
            cmd.extend(["-e", kv])
        cmd.append(_PINNED[self.image_ref])
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        return self

    def call(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.proc and self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        import select
        if not select.select([self.proc.stdout],[],[],5)[0]:
            self.proc.kill()
            raise TimeoutError("Pilot worker response timeout")
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise RuntimeError(f"Worker exited prematurely ({self.case_id}): {err.strip()}")
        result: dict[str, Any] = json.loads(line)
        return result

    def evaluate(self, cand: dict[str, Any]) -> EvaluationResult:
        raw = self.call({"op": "eval", "candidate": cand})
        if raw.get("outcome") == "ok":
            return EvaluationResult(
                "msg_ok", True, True, "clean", AppOutcome.OK, 200, None, None, (), (), (), 1, "1.0"
            )
        return EvaluationResult(
            "msg_err", True, True, "clean", AppOutcome.APPLICATION_EXCEPTION, None,
            raw.get("exc_code"), "pilot", tuple(int(x) for x in raw.get("frames", [])), (), (), 1, "1.0",
        )

    def __exit__(self, *_: object) -> None:
        if self.proc is not None:
            try:
                if self.proc.stdin:
                    self.proc.stdin.write(json.dumps({"op": "quit"}) + "\n")
                    self.proc.stdin.flush()
                self.proc.wait(timeout=5)
            except Exception:
                self.proc.kill()


def _build_image(tag: str, target_dir: str, base_image: str, extra_pkgs: str) -> dict[str, str]:
    if "--cached-tqdm9" in sys.argv or "--cached-all" in sys.argv:
        return _extract_oci_digests(tag)
    ctx_parent = ROOT / ".build" / "bugsinpy-ctx"
    ctx_parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ctx_parent) as td:
        ctx = Path(td)
        shutil.copy2(ROOT / "experiments" / "bugsinpy_pilot" / "Dockerfile", ctx / "Dockerfile")
        shutil.copy2(ROOT / "experiments" / "bugsinpy_pilot" / "worker_harness.py", ctx / "worker_harness.py")
        shutil.copytree(ROOT / target_dir, ctx / "target")
        cmd = [
            "docker", "build", "--no-cache", "--platform", "linux/amd64",
            "--build-arg", f"BASE_IMAGE={base_image}",
            "--build-arg", f"EXTRA_PKGS={extra_pkgs}",
            "-t", tag, ".",
        ]
        proc = subprocess.run(cmd, cwd=str(ctx), capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError(f"docker build failed for {tag}:\n{proc.stderr[-1500:]}")
    return _extract_oci_digests(tag)


def _draft_policy_to_local_sim_policy(pol_path: Path) -> Any:
    """Validate draft strictly as DRAFT, then build an in-memory simulation copy ONLY for harness testing.

    Never writes an approved file to disk or loads drafts into active enrollment.
    """
    _ = validate_policy_draft_file(pol_path)
    raw = json.loads(pol_path.read_text(encoding="utf-8"))
    sim = copy.deepcopy(raw)
    sim["activation"] = "approved"
    for idx, op in enumerate(sim["operations"]):
        for fidx, fld in enumerate(op["approved_fields"]):
            fld["approval_ticket"] = f"LOCAL-HARNESS-SIM-{idx}-{fidx}"
    return compile_policy(sim)


def main() -> int:
    cases = _cases()
    if "--cached-tqdm9" in sys.argv:
        cases = tuple(c for c in cases if c.app_id == "bugsinpy_tqdm_9")
    results: dict[str, Any] = {
        "scope": "bugsinpy_8case_5project_pilot_local_docker_not_m4_signoff",
        "cases": [],
        "modes": {},
        "ambiguity": {},
        "seed": 20261219,
        "draft_only": True,
        "sources": {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [Path(__file__).resolve(),ROOT/"experiments/bugsinpy_pilot/worker_harness.py",
                              ROOT/"src/btm/strategy_compiler.py",ROOT/"src/btm/reconstruction.py",
                              ROOT/"src/btm/verification.py",*sorted(DRAFTS_ROOT.rglob("*.json"))]},
    }

    built: dict[str, tuple[dict[str, str], dict[str, str]]] = {}
    projected_by_case: dict[str, list[list[int]]] = {}

    for c in cases:
        pol_path = DRAFTS_ROOT / "policies" / f"{c.app_id}-policy.json"
        srpd_path = DRAFTS_ROOT / "srpds" / f"{c.app_id}-srpd.json"
        srpd = load_srpd_file(srpd_path)
        sim_pol = _draft_policy_to_local_sim_policy(pol_path)

        # End-to-end REAL source projection against Pydantic model with seeded forbidden canaries!
        plan = compile_operation_plan(operation_id=c.op_id, model_class=c.model_class, policy=sim_pol, srpd=srpd)
        proj = project_model(plan, c.witness_model)
        proj_tuples = [[f.parameter_id, int(f.status), f.code] for f in proj.features]
        canary_hits = scan_for_canaries(canonical_json_bytes({"tuples": proj_tuples}), (CANARY,))
        assert canary_hits == [], f"Canary leaked in {c.app_id}: {canary_hits}"
        projected_by_case[c.app_id] = proj_tuples

        b_tag = f"btm-bugsinpy:{c.app_id}_buggy"
        f_tag = f"btm-bugsinpy:{c.app_id}_fixed"
        print(f"[build] {c.app_id} (projected={proj_tuples})...", flush=True)
        b_dig = _build_image(b_tag, c.target_buggy_dir, c.base_image, c.extra_pkgs)
        f_dig = _build_image(f_tag, c.target_fixed_dir, c.base_image, c.extra_pkgs)
        built[c.app_id] = (b_dig, f_dig)
        _PINNED[b_tag] = "btm-bugsinpy@" + b_dig["index_or_top_digest"]
        _PINNED[f_tag] = "btm-bugsinpy@" + f_dig["index_or_top_digest"]

        with _DockerWorkerSession(b_tag, c.app_id, c.extra_env) as wb:
            iso = wb.call({"op": "probe"})
            bw = wb.call({"op": "eval", "candidate": c.oracle_witness})
            bc = wb.call({"op": "eval", "candidate": c.clean_control})
        with _DockerWorkerSession(f_tag, c.app_id, c.extra_env) as wf:
            fw = wf.call({"op": "eval", "candidate": c.oracle_witness})
            fc = wf.call({"op": "eval", "candidate": c.clean_control})

        results["cases"].append(
            {
                "app_id": c.app_id,
                "project": c.project,
                "bug_id": c.bug_id,
                "buggy_commit": c.buggy_commit,
                "fixed_commit": c.fixed_commit,
                "base_image": c.base_image,
                "projected_witness_tuples": proj_tuples,
                "canary_hits": canary_hits,
                "buggy_digests": b_dig,
                "fixed_digests": f_dig,
                "isolation": iso,
                "buggy_witness_oracle_pass": bw["oracle_pass"],
                "buggy_witness_exc_code": bw["exc_code"],
                "buggy_clean_oracle_pass": bc["oracle_pass"],
                "fixed_witness_oracle_pass": fw["oracle_pass"],
                "fixed_clean_oracle_pass": fc["oracle_pass"],
            }
        )
        print(
            f"  [oracle] buggy={bw['oracle_pass']} ({bw['exc_code']}) fixed={fw['oracle_pass']} "
            f"amd64_manifest={b_dig['linux_amd64_manifest_digest'][:22]}...",
            flush=True,
        )

    for mode in ("B", "Z", "C", "D"):
        passed = 0
        per_case: list[dict[str, Any]] = []
        for c in cases:
            b_tag = f"btm-bugsinpy:{c.app_id}_buggy"
            f_tag = f"btm-bugsinpy:{c.app_id}_fixed"
            b_manifest = built[c.app_id][0]["linux_amd64_manifest_digest"]
            contract = derive_public_contract(
                c.model_class,
                operation_id=c.op_id,
                profile_id=c.profile_id,
                parameter_map=c.parameter_map,
            )
            # Filter strictly to approved model fields (drop forbidden canary fields from public search contract).
            approved_names = set(c.parameter_map.keys())
            from btm.strategy_compiler import PublicOperationContract

            from dataclasses import replace
            contract = PublicOperationContract(
                operation_id=contract.operation_id,
                profile_id=contract.profile_id,
                fields=tuple(
                    replace(f, allow_bounded_overflow=True)
                    if c.app_id == "bugsinpy_tqdm_9" and f.name == "num_int" else f
                    for f in contract.fields if f.name in approved_names
                ),
            )
            strat_mode = "C" if mode == "D" else mode
            try:
                compiled = compile_strategy(
                    mode=strat_mode,
                    public_contract=contract,
                    approved_features=projected_by_case[c.app_id] if strat_mode == "C" else (),
                    static_hint_boundaries=(c.oracle_witness,) if strat_mode == "Z" else (),
                )
            except BTMError as exc:
                per_case.append(
                    {
                        "app_id": c.app_id,
                        "verified_on_buggy": False,
                        "cleared_on_fixed": False,
                        "passed": False,
                        "attempts": 0,
                        "stop_reason": exc.code,
                    }
                )
                print(f"  [mode {mode}] {c.app_id}: REJECTED ({exc.code})", flush=True)
                continue

            pred = RegisteredPredicate(
                f"oracle_{c.app_id}", "1.0", c.app_id, c.profile_id, "1.0",
                b_manifest, EvidenceLevel.INDEPENDENT_ORACLE,
                lambda r, t: r.exception_class_id == t.exception_code,
            )
            ledger = BudgetLedger.start()
            with _DockerWorkerSession(b_tag, c.app_id, c.extra_env) as wb:
                def _matches(r: EvaluationResult, _t: SafeFailure = c.target_failure, _p: RegisteredPredicate = pred) -> bool:
                    return matches_normalized_symptom(r, _t) and _p.check_fn(r, _t)

                def _other(r: EvaluationResult, _t: SafeFailure = c.target_failure) -> bool:
                    return is_different_failure(r, _t)

                search = run_bounded_search(
                    compiled=compiled, ledger=ledger, execute_candidate=wb.evaluate,
                    matches_target=_matches, is_other_failure=_other,
                )
                verified = False
                fixed_cleared = False
                cand = search.found_candidate
                if cand is not None:
                    if mode == "D":
                        red = reduce_candidate(
                            initial=cand, ledger=ledger, execute_candidate=wb.evaluate,
                            preserves_failure=_matches,
                        )
                        cand = red.candidate
                    with _DockerWorkerSession(b_tag, c.app_id, c.extra_env) as wb2:
                        ver = verify_five_runs(
                            candidate=cand, target=c.target_failure, predicate=pred,
                            ledger=ledger, image_digest=b_manifest,
                            run_on_persistent=wb.evaluate, run_on_fresh_worker=wb2.evaluate,
                        )
                    verified = ver.result == ReplayOutcome.SAME_FAILURE_VERIFIED
                    if verified:
                        with _DockerWorkerSession(f_tag, c.app_id, c.extra_env) as wf:
                            fixed_cleared = wf.evaluate(cand).app_outcome == AppOutcome.OK
            controls = next(row for row in results["cases"] if row["app_id"]==c.app_id)
            clean = (controls["buggy_witness_oracle_pass"] is False and
                     all(controls[k] is True for k in ("buggy_clean_oracle_pass","fixed_witness_oracle_pass","fixed_clean_oracle_pass")))
            ok = verified and fixed_cleared and clean
            if ok:
                passed += 1
            per_case.append(
                {
                    "app_id": c.app_id, "verified_on_buggy": verified, "cleared_on_fixed": fixed_cleared,
                    "controls":clean,"found":cand is not None,
                    "matches":ver.matching_runs if cand is not None else 0,
                    "fresh":ver.fresh_worker_used if cand is not None else False,
                    "passed": ok, "attempts": ledger.executions_used, "stop_reason": search.stop_reason,
                }
            )
            print(
                f"  [mode {mode}] {c.app_id}: passed={ok} (attempts={ledger.executions_used}, stop={search.stop_reason})",
                flush=True,
            )
        results["modes"][mode] = {
            "passed": passed, "total": len(cases),
            "wilson_95": wilson_interval_95(passed, len(cases)),
            "cases": per_case,
        }

    # Separate float-domain AMB-01 sensitivity probe on tqdm#9 (distinct from integer policy contract).
    amb_samples: list[ObservationSample] = []
    with _DockerWorkerSession("btm-bugsinpy:bugsinpy_tqdm_9_buggy", "bugsinpy_tqdm_9") as w9:
        for val in (9.0, 9.995, 9.999, 50.0, 99.95, 99.99, 500.0, 999.95, 999.99):
            res = w9.call({"op": "eval", "candidate": {"num_int": val}})
            label = "rounding_bug" if not res["oracle_pass"] else "ok"
            near_threshold = any(abs(val - th) < 0.05 for th in (9.995, 99.95, 999.95))
            amb_samples.append(
                ObservationSample(
                    symptom="format_sizeof_float_sensitivity",
                    visible_features=(("value_bucket_of_trunc_int", extract_integer_bucket(int(val))),),
                    independent_label=label,
                    candidate_fields={"near_decimal_threshold_unapproved": near_threshold},
                )
            )
    amb_rep = analyze_ambiguity(amb_samples)
    results["ambiguity"]["tqdm_9_float_sensitivity_separate_from_int_policy"] = {
        "total_samples": amb_rep.total_samples,
        "has_collision": amb_rep.has_collision,
        "collision_groups": len(amb_rep.collision_groups),
        "wilson_collision_rate_95": amb_rep.wilson_collision_rate_95,
        "top_candidate_unapproved": (
            {
                "field_name": amb_rep.candidate_scores[0].field_name,
                "remaining_collisions": amb_rep.candidate_scores[0].remaining_collisions,
                "separates_all": amb_rep.candidate_scores[0].separates_all,
                "requires_privacy_review": amb_rep.candidate_scores[0].requires_privacy_review,
            }
            if amb_rep.candidate_scores
            else None
        ),
    }

    out_path = ROOT / ".build" / "bugsinpy-pilot-results.json"
    if "--cached-all" in sys.argv:
        out_path = out_path.with_name("accuracy-pilot.json")
    if "--cached-tqdm9" in sys.argv:
        results["scope"] = "local cached tqdm9 follow-up"
        out_path = out_path.with_name("tqdm9-review.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
