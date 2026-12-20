"""Durable local-only demo service for the CLI and interactive terminal."""

from __future__ import annotations

import datetime as dt
import os
import sqlite3
import stat
import sys
import time
import uuid
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
from typing import Any

from btm.capsule import (
    finalize_evidence_with_attestation,
    parse_signed_capsule,
    parse_unsigned_evidence_submission,
)
from btm.contracts.common import UUID4_RE
from btm.contracts.limits import (
    FR_L15_SPOOL_MAX_BYTES,
    FR_L16_SPOOL_MAX_FILES,
    INCIDENT_RETENTION_SECONDS,
)
from btm.errors import BTMError, SafeErrorCode
from btm.integrity import build_signed_envelope, sha256_hex
from btm.local_signing import LocalDevSigner, save_private_key_0600
from btm.strict_json import canonical_json_bytes, parse_strict_json
from btm.verification import to_cloud_replay_report


def require(ok: bool, code: SafeErrorCode = SafeErrorCode.USAGE_INVALID) -> None:
    if not ok:
        raise BTMError(code, "Local operation rejected.")


def write_new(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def run_local(command: str, **options: Any) -> dict[str, Any]:
    """Never interpret a command string, shell input or capsule field as executable code."""
    require(sys.platform == "linux", SafeErrorCode.HOST_ISOLATION_UNAVAILABLE)
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    from btm import demo_pipeline as demo

    root = Path.home() / ".btm-demo"
    dry = options.get("dry_run", False)
    require(
        options.get("app_id", "demo_orders") == "demo_orders"
        and not options.get("detach")
        and not options.get("cursor")
    )
    require(not options.get("policy_path") and not options.get("srpd_path"))
    if command == "enroll" and dry:
        return {"binding": demo.binding(), "dry_run": True}
    if command == "enroll":
        root.mkdir(mode=0o700, exist_ok=True)
    require(root.is_dir(), SafeErrorCode.ENROLL_INVALID)
    info = root.lstat()
    require(
        stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and info.st_mode & 0o077 == 0,
        SafeErrorCode.OUTPUT_PATH_UNSAFE,
    )
    key = root / "local.pem"
    store = root / "local.db"
    for p in (key, store):
        require(
            not p.is_symlink() and (not p.exists() or (p.is_file() and p.stat().st_nlink == 1)),
            SafeErrorCode.OUTPUT_PATH_UNSAFE,
        )
    if command == "enroll" and not key.exists() and not store.exists():
        private = ec.generate_private_key(ec.SECP256R1())
        save_private_key_0600(
            key,
            private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ),
        )
    require(key.is_file() and key.stat().st_mode & 0o077 == 0, SafeErrorCode.ENROLL_INVALID)
    signer = LocalDevSigner("demo", key.read_bytes())
    now = int(time.time())
    with closing(sqlite3.connect(store)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS enrollment(id INTEGER PRIMARY KEY, binding TEXT)")
        db.execute(
            "CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY, expires INTEGER, synced INTEGER, env BLOB, report BLOB)"
        )
        pin = demo.binding() + sha256_hex(signer.public_key_spki_der())
        if command == "enroll":
            db.execute("INSERT OR IGNORE INTO enrollment VALUES(1,?)", (pin,))
        require(
            db.execute("SELECT binding FROM enrollment WHERE id=1").fetchone() == (pin,),
            SafeErrorCode.ENROLL_INVALID,
        )
        if command == "enroll":
            return {"app_id": "demo_orders", "binding": demo.binding(), "cases": list(demo.CASES)}
        if not dry:
            db.execute("DELETE FROM queue WHERE expires<=?", (now,))
        count, size, queued = db.execute(
            "SELECT count(*),coalesce(sum(length(env)),0),coalesce(sum(1-synced),0) FROM queue WHERE expires>?",
            (now,),
        ).fetchone()
        if command == "spool.status":
            return {"queued": queued, "published": count - queued, "envelope_bytes": size}
        if command == "run":
            name = options.get("case", "quote")
            require(name in demo.CASES)
            cap, health = demo.capture(name)
            raw = canonical_json_bytes(cap)
            obj, digest = parse_unsigned_evidence_submission(raw, cloud_sync=False)
            _, payload = finalize_evidence_with_attestation(
                obj,
                raw_submission_len=len(raw),
                submission_sha256=digest,
                authority=signer.authority,
                validator_version="1.0",
                policy_version="1.0",
                validated_at=dt.datetime.now(dt.UTC),
            )
            env = build_signed_envelope(finalized_payload_bytes=payload, signer=signer)
            require(
                count < FR_L16_SPOOL_MAX_FILES and size + len(env) <= FR_L15_SPOOL_MAX_BYTES,
                SafeErrorCode.IO_UNAVAILABLE,
            )
            db.execute(
                "INSERT INTO queue VALUES(?,?,0,?,NULL)",
                (cap["incident_id"], now + INCIDENT_RETENTION_SECONDS, env),
            )
            return {
                "incident_id": cap["incident_id"],
                "case": name,
                "queued": True,
                "health": health,
            }

        def verified(i: str, raw_env: bytes) -> dict[str, Any]:
            item = parse_signed_capsule(
                raw_env,
                pinned_keys={signer.key_id: signer.public_key_spki_der()},
                allowed_authorities=frozenset([signer.authority]),
                now_epoch=int(time.time()),
            )
            require(
                item.payload["incident_id"] == i
                and item.payload["build"]["app_id"] == "demo_orders",
                SafeErrorCode.CAP_INVALID_SIGNATURE,
            )
            return item.payload

        limit = int(options.get("limit", 20))
        require(1 <= limit <= 100)
        if command in ("spool.sync", "incidents.list"):
            sync = command == "spool.sync"
            rows = db.execute(
                "SELECT id,env FROM queue WHERE synced=? AND expires>? ORDER BY rowid DESC LIMIT ?",
                (int(not sync), now, limit),
            ).fetchall()
            items = []
            for iid, blob in rows:
                doc = verified(iid, blob)
                items.append(
                    {
                        "incident_id": iid,
                        "profile": doc["build"]["profile_id"],
                        "created_at": doc["created_at"],
                    }
                )
                if sync and not dry:
                    db.execute("UPDATE queue SET synced=1 WHERE id=?", (iid,))
            return {"items": items, "dry_run": dry}
        db.execute("CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY,digest TEXT)")
        if command == "export-test":
            from btm.contracts.common import EvidenceLevel, ReplayOutcome, VerificationMethod
            from btm.contracts.replay import VerificationRecord
            from btm.regression_export import export_verification_artifact

            path = Path(options["artifact_path"])
            require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 262144)
            raw = path.read_bytes()
            require(
                db.execute(
                    "SELECT 1 FROM artifacts JOIN queue USING(id) WHERE digest=? AND expires>?",
                    (sha256_hex(raw), now),
                ).fetchone()
                is not None,
                SafeErrorCode.CAP_INVALID_SIGNATURE,
            )
            saved = parse_strict_json(raw, max_bytes=262144, max_depth=10)
            fields = saved["verification"]
            fields["result"] = ReplayOutcome(fields["result"])
            fields["evidence_level"] = EvidenceLevel(fields["evidence_level"])
            fields["verification_method"] = VerificationMethod(fields["verification_method"])
            return export_verification_artifact(
                output_dir=options.get("output_dir") or root / "exports",
                artifact_id=saved["capsule_id"],
                record=VerificationRecord(**fields),
                synthetic_fixture=saved["synthetic_fixture"],
                kind=options.get("kind", "auto"),
            )
        incident = str(options.get("incident_id", options.get("target", "")))
        require(bool(UUID4_RE.fullmatch(incident)))
        row = db.execute(
            "SELECT env,report FROM queue WHERE id=? AND synced=1 AND expires>?", (incident, now)
        ).fetchone()
        if not row:
            raise BTMError(SafeErrorCode.CAP_EXPIRED, "No active published incident.")
        envelope, stored = row
        doc = verified(incident, envelope)
        summary = {
            "incident_id": incident,
            "profile": doc["build"]["profile_id"],
            "failure": doc["failure"],
            "authority": signer.authority.value,
            "envelope_sha256": sha256_hex(envelope),
            "reported": stored is not None,
        }
        if command == "incidents.show":
            return summary
        if command == "fetch":
            dest = options.get("output") or root / (incident + ".json")
            if (
                dest == root / (incident + ".json")
                and dest.is_file()
                and not dest.is_symlink()
                and dest.read_bytes() == envelope
            ):
                return {**summary, "file": str(dest)}
            write_new(dest, envelope)
            return {**summary, "file": str(dest)}
        db.execute("CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,digest TEXT)")
        if command == "report.submit":
            path = Path(options["result_path"])
            require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 8192)
            raw_result = path.read_bytes()
            report = parse_strict_json(raw_result, max_bytes=8192, max_depth=4)
            require(
                isinstance(report, dict) and report.get("envelope_sha256") == sha256_hex(envelope)
            )
            require(
                db.execute(
                    "SELECT 1 FROM receipts WHERE id=? AND digest=?",
                    (incident, sha256_hex(raw_result)),
                ).fetchone()
                is not None,
                SafeErrorCode.CAP_INVALID_SIGNATURE,
            )
            db.execute("UPDATE queue SET report=? WHERE id=?", (raw_result, incident))
            return {**summary, "reported": True}
        require(command == "replay")
        strategy = options.get("strategy", "incident-guided")
        require(strategy in ("incident-guided", "generic"))
        db.commit()
        record = demo.replay(doc, strategy)
        rid = str(uuid.uuid4())
        report_bytes = canonical_json_bytes(
            to_cloud_replay_report(record, replay_id=rid, envelope_sha256=sha256_hex(envelope))
        )
        db.execute("BEGIN IMMEDIATE")
        require(
            db.execute(
                "SELECT 1 FROM queue WHERE id=? AND expires>? AND env=?",
                (incident, int(time.time()), envelope),
            ).fetchone()
            is not None,
            SafeErrorCode.CAP_EXPIRED,
        )
        db.execute("CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,digest TEXT)")
        db.execute("DELETE FROM receipts WHERE id NOT IN (SELECT id FROM queue)")
        db.execute(
            "INSERT OR REPLACE INTO receipts VALUES(?,?)", (incident, sha256_hex(report_bytes))
        )
        if options.get("report"):
            db.execute("UPDATE queue SET report=? WHERE id=?", (report_bytes, incident))
        result = {
            **summary,
            "result": record.result.value,
            "matches": record.matching_runs,
            "runs": record.total_runs,
            "attempts": record.attempts,
            "fresh_worker": record.fresh_worker_used,
            "reported": bool(options.get("report")),
        }
        if not options.get("no_export"):
            folder = options.get("output_dir") or root
            folder.mkdir(mode=0o700, exist_ok=True)
            artifact = folder / (rid + ".json")
            receipt = folder / (rid + ".report.json")
            encoded = canonical_json_bytes(
                {
                    "capsule_id": rid,
                    "verification": asdict(record),
                    "synthetic_fixture": {"input": record.candidate},
                }
            )
            write_new(artifact, encoded)
            db.execute("DELETE FROM artifacts WHERE id NOT IN (SELECT id FROM queue)")
            db.execute(
                "INSERT OR REPLACE INTO artifacts VALUES(?,?)", (incident, sha256_hex(encoded))
            )
            write_new(receipt, report_bytes)
            result.update(artifact=str(artifact), report_file=str(receipt))
        return result
