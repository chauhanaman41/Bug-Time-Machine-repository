"""Safe Typer CLI matching Doc 20 §3 command taxonomy, JSON envelope, and exit codes."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import typer

from btm import __version__
from btm.contracts.common import IDENT_RE, UUID4_RE
from btm.contracts.limits import LIST_LIMIT_DEFAULT, LIST_LIMIT_MAX
from btm.doctor import run_doctor
from btm.errors import BTMError, SafeErrorCode
from btm.replay import require_docker_sandbox_for_public_replay
from btm.spool import IncidentSpool
from btm.strict_json import canonical_json_bytes

app = typer.Typer(add_completion=False, no_args_is_help=True)
incidents_app = typer.Typer(no_args_is_help=True)
report_app = typer.Typer(no_args_is_help=True)
spool_app = typer.Typer(no_args_is_help=True)
app.add_typer(incidents_app, name="incidents")
app.add_typer(report_app, name="report")
app.add_typer(spool_app, name="spool")

# Doc 20 §11.5 / §17.1 exit codes
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_CONFIG = 3
EXIT_AUTH = 4
EXIT_NETWORK = 5
EXIT_IO = 6
EXIT_INVALID = 7
EXIT_PRIVACY = 8
EXIT_ISOLATION = 9
EXIT_NOT_VERIFIED = 10
EXIT_SYMPTOM = 11
EXIT_INCONCLUSIVE = 12
EXIT_UNSUPPORTED = 13
EXIT_INTERNAL = 14


def _emit(
    ctx: typer.Context,
    *,
    command: str,
    status: str,
    reason_code: str,
    data: dict[str, Any] | None,
    exit_code: int,
    warnings: tuple[str, ...] = (),
) -> None:
    obj = ctx.obj or {}
    fmt = obj.get("format", "text")
    quiet = bool(obj.get("quiet", False))
    if fmt == "json":
        payload = {
            "schema_version": 1,
            "command": command,
            "status": status,
            "reason_code": reason_code,
            "data": data,
            "warnings": list(warnings[:16]),
            "exit_code": exit_code,
        }
        typer.echo(canonical_json_bytes(payload).decode("utf-8"))
    elif not quiet or exit_code != 0:
        typer.echo(f"{command}: {status} ({reason_code})")
        if data and not quiet:
            typer.echo(json.dumps(data, indent=2, sort_keys=True))
    raise typer.Exit(code=exit_code)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"btm {__version__}")
        raise typer.Exit(code=0)


@app.callback()
def root_callback(
    ctx: typer.Context,
    local_demo: bool = typer.Option(
        False, "--local-demo", help="Use private Linux demo storage and local Docker only."
    ),
    config: Path = typer.Option(Path("btm.yaml"), "--config", help="Local trusted config path."),
    output_format: str = typer.Option("text", "--format", help="Output mode: text or json."),
    no_color: bool = typer.Option(False, "--no-color", help="Disable ANSI styling."),
    quiet: bool = typer.Option(False, "--quiet", help="Suppress nonessential output."),
    version: bool = typer.Option(
        False,
        "--version",
        callback=_version_callback,
        is_eager=True,
        help="Print installed version and exit.",
    ),
) -> None:
    _ = version
    if output_format not in ("text", "json"):
        typer.echo("Invalid --format; choose text or json.", err=True)
        raise typer.Exit(code=EXIT_USAGE)
    ctx.obj = {
        "local_demo": local_demo,
        "config": config,
        "format": output_format,
        "no_color": no_color or ("NO_COLOR" in os.environ),
        "quiet": quiet,
    }


def _local(ctx: typer.Context, command: str) -> None:
    if not ctx.obj.get("local_demo"):
        return
    from btm.local_service import run_local

    try:
        data = run_local(command, **ctx.params)
    except Exception as exc:
        reason = exc.code if isinstance(exc, BTMError) else SafeErrorCode.IO_UNAVAILABLE.value
        code = {
            SafeErrorCode.USAGE_INVALID.value: EXIT_USAGE,
            SafeErrorCode.HOST_ISOLATION_UNAVAILABLE.value: EXIT_ISOLATION,
            SafeErrorCode.ENROLL_INVALID.value: EXIT_CONFIG,
            SafeErrorCode.IO_UNAVAILABLE.value: EXIT_IO,
        }.get(reason, EXIT_INVALID)
        _emit(
            ctx, command=command, status="rejected", reason_code=reason, data=None, exit_code=code
        )
        return
    code = EXIT_OK
    if command == "replay":
        code = EXIT_SYMPTOM if data["result"] == "symptom_match" else EXIT_INCONCLUSIVE
    _emit(
        ctx,
        command=command,
        status="ok" if code == 0 else "incomplete",
        reason_code=data.get("result", SafeErrorCode.OK.value),
        data={"scope": "local_demo", **data},
        exit_code=code,
    )


@app.command("init")
def cmd_init(
    ctx: typer.Context,
    output: Path = typer.Option(Path("btm.toml"), "--output"),
    force: bool = typer.Option(False, "--force"),
    dry_run: bool = typer.Option(False, "--dry-run"),
) -> None:
    """Initialize local fictional config file without touching credentials."""
    if output.is_symlink():
        _emit(
            ctx,
            command="init",
            status="rejected",
            reason_code=SafeErrorCode.OUTPUT_PATH_UNSAFE.value,
            data=None,
            exit_code=EXIT_IO,
        )
    if output.exists() and not force:
        _emit(
            ctx,
            command="init",
            status="ok",
            reason_code=SafeErrorCode.ALREADY_PRESENT.value,
            data={"path": output.name, "written": False},
            exit_code=EXIT_OK,
        )
    sample = (
        'config_version = "1.0"\n'
        'mode = "local"\n'
        'app_id = "demo_orders"\n'
        'policy_version = "1.0"\n'
        'dictionary_id = "demo_srpd"\n'
        'runtime_dir = ".btm-state"\n'
        'spool_dir = ".btm-state/spool"\n'
        'capsules_dir = ".btm-state/capsules"\n'
        'reports_dir = ".btm-state/reports"\n'
        "allow_network = false\n"
    )
    if dry_run:
        _emit(
            ctx,
            command="init",
            status="ok",
            reason_code=SafeErrorCode.OK.value,
            data={"path": output.name, "written": False, "dry_run": True},
            exit_code=EXIT_OK,
        )
    output.write_text(sample, encoding="utf-8")
    if os.name == "posix":
        os.chmod(output, 0o600)
    _emit(
        ctx,
        command="init",
        status="ok",
        reason_code=SafeErrorCode.OK.value,
        data={"path": output.name, "written": True},
        exit_code=EXIT_OK,
    )


@app.command("doctor")
def cmd_doctor(
    ctx: typer.Context,
    scope: str = typer.Option("all", "--scope"),
    strict: bool = typer.Option(False, "--strict"),
) -> None:
    """Inspect local, source, replay, and cloud capability gates (H0-H6)."""
    if scope not in ("local", "source", "replay", "cloud", "all"):
        _emit(
            ctx,
            command="doctor",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    report = run_doctor(scope=scope)
    if report["overall"] == "PASS":
        code = EXIT_OK
        status = "ok"
        reason = SafeErrorCode.OK.value
    elif strict:
        code = EXIT_ISOLATION if scope == "replay" else EXIT_UNSUPPORTED
        status = "incomplete"
        reason = SafeErrorCode.HOST_ISOLATION_UNAVAILABLE.value
    else:
        code = EXIT_OK
        status = "incomplete"
        reason = SafeErrorCode.OK.value
    _emit(ctx, command="doctor", status=status, reason_code=reason, data=report, exit_code=code)


@app.command("enroll")
def cmd_enroll(
    ctx: typer.Context,
    config_path: Path = typer.Option(Path("btm.toml"), "--config"),
    policy_path: Path | None = typer.Option(None, "--policy"),
    srpd_path: Path | None = typer.Option(None, "--srpd"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    approve_policy_ref: str | None = typer.Option(None, "--approve-policy-ref"),
) -> None:
    """Review or validate an approved local policy + SRPD binding for any enrolled app."""
    _local(ctx, "enroll")
    from btm.parameter_dictionary import dictionary_sha256, load_srpd_file
    from btm.privacy import load_policy_file, validate_policy_binding

    if not config_path.exists() or config_path.is_symlink():
        _emit(
            ctx,
            command="enroll",
            status="error",
            reason_code=SafeErrorCode.CONFIG_INVALID.value,
            data=None,
            exit_code=EXIT_CONFIG,
        )
    if approve_policy_ref is not None and not IDENT_RE.fullmatch(approve_policy_ref):
        _emit(
            ctx,
            command="enroll",
            status="error",
            reason_code=SafeErrorCode.ENROLL_INVALID.value,
            data=None,
            exit_code=EXIT_CONFIG,
        )
    if (policy_path is None) != (srpd_path is None):
        _emit(
            ctx,
            command="enroll",
            status="error",
            reason_code=SafeErrorCode.ENROLL_INVALID.value,
            data=None,
            exit_code=EXIT_CONFIG,
        )
    if policy_path is not None and srpd_path is not None:
        try:
            pol = load_policy_file(policy_path)
            srpd = load_srpd_file(srpd_path)
            validate_policy_binding(pol, srpd)
        except BTMError as exc:
            _emit(
                ctx,
                command="enroll",
                status="rejected",
                reason_code=exc.code,
                data=None,
                exit_code=EXIT_PRIVACY,
            )
        _emit(
            ctx,
            command="enroll",
            status="ok",
            reason_code=SafeErrorCode.OK.value,
            data={
                "dry_run": dry_run,
                "app_id": pol.app_id,
                "policy_id": pol.policy_id,
                "policy_sha256": pol.digest_sha256,
                "dictionary_id": srpd.dictionary_id,
                "dictionary_sha256": dictionary_sha256(srpd),
                "operation_count": len(pol.operations),
            },
            exit_code=EXIT_OK,
        )
    _emit(
        ctx,
        command="enroll",
        status="ok" if dry_run else "incomplete",
        reason_code=SafeErrorCode.OK.value if dry_run else SafeErrorCode.ENROLL_INVALID.value,
        data={"dry_run": dry_run, "policy_ref_valid": approve_policy_ref is not None},
        exit_code=EXIT_OK if dry_run else EXIT_CONFIG,
    )


@app.command("run")
def cmd_run(
    ctx: typer.Context,
    case: str = typer.Option("quote", "--case", help="Local demo: quote, reserve, profile."),
    app_id: str = typer.Option("demo_orders", "--app-id"),
    detach: bool = typer.Option(False, "--detach"),
) -> None:
    """Supervise an enrolled application (requires qualified Linux host and active build)."""
    _local(ctx, "run")
    _ = detach
    if not IDENT_RE.fullmatch(app_id):
        _emit(
            ctx,
            command="run",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    _emit(
        ctx,
        command="run",
        status="incomplete",
        reason_code=SafeErrorCode.HOST_ISOLATION_UNAVAILABLE.value,
        data={"app_id": app_id},
        exit_code=EXIT_UNSUPPORTED,
    )


@incidents_app.command("list")
def cmd_incidents_list(
    ctx: typer.Context,
    app_id: str = typer.Option(..., "--app-id"),
    limit: int = typer.Option(LIST_LIMIT_DEFAULT, "--limit"),
    cursor: str | None = typer.Option(None, "--cursor"),
) -> None:
    _local(ctx, "incidents.list")
    if not IDENT_RE.fullmatch(app_id) or not (1 <= limit <= LIST_LIMIT_MAX):
        _emit(
            ctx,
            command="incidents.list",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    _emit(
        ctx,
        command="incidents.list",
        status="error",
        reason_code=SafeErrorCode.NETWORK_UNAVAILABLE.value,
        data=None,
        exit_code=EXIT_NETWORK,
    )


@incidents_app.command("show")
def cmd_incidents_show(ctx: typer.Context, incident_id: str) -> None:
    _local(ctx, "incidents.show")
    if not UUID4_RE.fullmatch(incident_id):
        _emit(
            ctx,
            command="incidents.show",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    _emit(
        ctx,
        command="incidents.show",
        status="error",
        reason_code=SafeErrorCode.NETWORK_UNAVAILABLE.value,
        data=None,
        exit_code=EXIT_NETWORK,
    )


@app.command("fetch")
def cmd_fetch(
    ctx: typer.Context,
    incident_id: str,
    output: Path | None = typer.Option(None, "--output"),
    no_image: bool = typer.Option(False, "--no-image"),
) -> None:
    _local(ctx, "fetch")
    if not UUID4_RE.fullmatch(incident_id):
        _emit(
            ctx,
            command="fetch",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    _emit(
        ctx,
        command="fetch",
        status="error",
        reason_code=SafeErrorCode.NETWORK_UNAVAILABLE.value,
        data=None,
        exit_code=EXIT_NETWORK,
    )


@app.command("replay")
def cmd_replay(
    ctx: typer.Context,
    target: str,
    strategy: str = typer.Option("incident-guided", "--strategy"),
    report: bool = typer.Option(False, "--report"),
    output_dir: Path | None = typer.Option(None, "--output-dir"),
    no_export: bool = typer.Option(False, "--no-export"),
) -> None:
    """Verify signed capsule and replay in restricted Docker sandbox (never falls back)."""
    _local(ctx, "replay")
    if strategy not in ("incident-guided", "generic"):
        _emit(
            ctx,
            command="replay",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    try:
        require_docker_sandbox_for_public_replay()
    except BTMError:
        _emit(
            ctx,
            command="replay",
            status="rejected",
            reason_code=SafeErrorCode.HOST_ISOLATION_UNAVAILABLE.value,
            data={"target_is_uuid": bool(UUID4_RE.fullmatch(target)), "strategy": strategy},
            exit_code=EXIT_ISOLATION,
        )
    _emit(
        ctx,
        command="replay",
        status="incomplete",
        reason_code=SafeErrorCode.CAP_INVALID_SIGNATURE.value,
        data=None,
        exit_code=EXIT_INVALID,
    )


@app.command("export-test")
def cmd_export_test(
    ctx: typer.Context,
    artifact_path: Path,
    output_dir: Path = typer.Option(Path("replay-output"), "--output-dir"),
    kind: str = typer.Option("auto", "--kind"),
    oracle_verified: bool = typer.Option(False, "--oracle-verified"),
) -> None:
    """Export safe data-only fixture and static template from a verified local artifact JSON."""
    _local(ctx, "export-test")
    import uuid

    from btm.contracts.common import EvidenceLevel, ReplayOutcome, VerificationMethod
    from btm.contracts.limits import INCIDENT_POST_BODY_MAX_BYTES
    from btm.contracts.replay import VerificationRecord
    from btm.regression_export import export_verification_artifact
    from btm.strict_json import parse_strict_json

    if kind not in ("auto", "regression", "reproducer"):
        _emit(
            ctx,
            command="export-test",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    if artifact_path.is_symlink() or not artifact_path.is_file():
        _emit(
            ctx,
            command="export-test",
            status="rejected",
            reason_code=SafeErrorCode.OUTPUT_PATH_UNSAFE.value,
            data=None,
            exit_code=EXIT_IO,
        )
    try:
        if artifact_path.stat().st_size > INCIDENT_POST_BODY_MAX_BYTES:
            raise BTMError(SafeErrorCode.CAP_TOO_LARGE, "Artifact exceeds size limit.")
        doc = parse_strict_json(
            artifact_path.read_bytes(), max_bytes=INCIDENT_POST_BODY_MAX_BYTES, max_depth=8
        )
        if not isinstance(doc, dict) or "verification" not in doc or "synthetic_fixture" not in doc:
            raise BTMError(SafeErrorCode.CAP_SCHEMA_INVALID, "Missing verification/fixture.")
        ver = doc["verification"]
        rec = VerificationRecord(
            result=ReplayOutcome(str(ver["result"])),
            evidence_level=EvidenceLevel(str(ver["evidence_level"])),
            verification_method=VerificationMethod(
                "registered_predicate"
                if ver["evidence_level"] in ("registered_predicate", "independent_oracle")
                else "symptom_signature_only"
            ),
            attempts=int(ver["attempts"]),
            matching_runs=int(ver["matching_runs"]),
            total_runs=int(ver["total_runs"]),
            elapsed_ms=int(ver.get("elapsed_ms", 0)),
            budget_exhausted=bool(ver.get("budget_exhausted", False)),
            reset_validated=bool(ver.get("reset_validated", True)),
            fresh_worker_used=bool(ver.get("fresh_worker_used", False)),
            predicate_id=str(ver["predicate_id"]),
            predicate_version=str(ver["predicate_version"]),
            image_digest=str(ver["image_digest"]),
            verified_at=str(ver["verified_at"]),
            reason_code=SafeErrorCode.OK.value,
        )
        aid = str(doc.get("capsule_id", uuid.uuid4()))
        if not UUID4_RE.fullmatch(aid):
            aid = str(uuid.uuid4())
        exported = export_verification_artifact(
            output_dir=output_dir,
            artifact_id=aid,
            record=rec,
            synthetic_fixture=doc["synthetic_fixture"],
            kind=kind,
            # An untrusted file and a caller flag cannot establish oracle provenance.
            has_independent_oracle=False,
        )
    except (BTMError, KeyError, ValueError) as exc:
        code = exc.code if isinstance(exc, BTMError) else SafeErrorCode.CAP_SCHEMA_INVALID.value
        _emit(
            ctx,
            command="export-test",
            status="rejected",
            reason_code=code,
            data=None,
            exit_code=EXIT_PRIVACY if "PRIVACY" in code else EXIT_INVALID,
        )
    _emit(
        ctx,
        command="export-test",
        status="ok",
        reason_code=SafeErrorCode.OK.value,
        data=exported,
        exit_code=EXIT_OK,
    )


@report_app.command("submit")
def cmd_report_submit(
    ctx: typer.Context,
    result_path: Path,
    incident_id: str = typer.Option(..., "--incident-id"),
) -> None:
    _local(ctx, "report.submit")
    if not UUID4_RE.fullmatch(incident_id):
        _emit(
            ctx,
            command="report.submit",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    if result_path.is_symlink() or not result_path.is_file():
        _emit(
            ctx,
            command="report.submit",
            status="rejected",
            reason_code=SafeErrorCode.OUTPUT_PATH_UNSAFE.value,
            data=None,
            exit_code=EXIT_IO,
        )
    _emit(
        ctx,
        command="report.submit",
        status="error",
        reason_code=SafeErrorCode.NETWORK_UNAVAILABLE.value,
        data=None,
        exit_code=EXIT_NETWORK,
    )


@spool_app.command("status")
def cmd_spool_status(
    ctx: typer.Context,
    spool_dir: Path = typer.Option(Path(".btm-state/spool"), "--spool-dir"),
) -> None:
    _local(ctx, "spool.status")
    try:
        spool = IncidentSpool(spool_dir)
        data = spool.status()
    except BTMError as exc:
        _emit(
            ctx,
            command="spool.status",
            status="error",
            reason_code=exc.code,
            data=None,
            exit_code=EXIT_IO,
        )
    _emit(
        ctx,
        command="spool.status",
        status="ok",
        reason_code=SafeErrorCode.OK.value,
        data=data,
        exit_code=EXIT_OK,
    )


@spool_app.command("sync")
def cmd_spool_sync(
    ctx: typer.Context,
    limit: int = typer.Option(1, "--limit"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    spool_dir: Path = typer.Option(Path(".btm-state/spool"), "--spool-dir"),
) -> None:
    _local(ctx, "spool.sync")
    if not (1 <= limit <= 100):
        _emit(
            ctx,
            command="spool.sync",
            status="error",
            reason_code=SafeErrorCode.USAGE_INVALID.value,
            data=None,
            exit_code=EXIT_USAGE,
        )
    spool = IncidentSpool(spool_dir)
    entries = spool.list_entries()
    if dry_run:
        from btm.capsule import parse_unsigned_evidence_submission

        eligible = 0
        local_only = 0
        for entry in entries[:limit]:
            try:
                parse_unsigned_evidence_submission(spool.read_bytes(entry), cloud_sync=True)
                eligible += 1
            except BTMError:
                local_only += 1
        _emit(
            ctx,
            command="spool.sync",
            status="ok",
            reason_code=SafeErrorCode.OK.value,
            data={
                "queued": len(entries),
                "limit": limit,
                "dry_run": True,
                "cloud_eligible": eligible,
                "local_only_portability_miss": local_only,
            },
            exit_code=EXIT_OK,
        )
    _emit(
        ctx,
        command="spool.sync",
        status="error",
        reason_code=SafeErrorCode.NETWORK_UNAVAILABLE.value,
        data={"queued": len(entries)},
        exit_code=EXIT_NETWORK,
    )


def main() -> int:
    try:
        result = app(standalone_mode=False)
        return int(result) if isinstance(result, int) else 0
    except typer.Exit as exc:
        return int(exc.exit_code)
    except typer.BadParameter:
        typer.echo("Invalid CLI parameter.", err=True)
        return EXIT_USAGE
    except KeyboardInterrupt:
        return 130
    except Exception:
        typer.echo(f"error: {SafeErrorCode.INTERNAL_ERROR.value}", err=True)
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main())
