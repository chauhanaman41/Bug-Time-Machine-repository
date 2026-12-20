"""Real local CLI round trips. No remote clients or network dependency."""

import json
import os
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from btm.cli import app

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux credentials required")


def test_bounded_overflow_is_opt_in():
    from btm.errors import BTMError
    from btm.strategy_compiler import FieldContract, PublicOperationContract, compile_strategy

    def compile_field(enabled, upper):
        field = FieldContract("n", "int", 51, 0, upper, allow_bounded_overflow=enabled)
        return compile_strategy(mode="C", public_contract=PublicOperationContract(404, "scale", (field,)),
                                approved_features=[[51, 0, 8]])

    with pytest.raises(BTMError):
        compile_field(False, 10000)
    with pytest.raises(BTMError):
        compile_field(True, 10001)
    values = [item["n"] for item in compile_field(True, 10000).boundary_candidates]
    assert min(values) == 1001 and max(values) == 10000


def test_local_operator(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    runner = CliRunner()

    def call(*args, code=0):
        result = runner.invoke(app, ["--local-demo", "--format", "json", *args])
        assert result.exit_code == code, (args, result.stdout, result.exception)
        return json.loads(result.stdout)["data"]

    call("run", code=3)
    call("enroll", "--dry-run")
    assert not (tmp_path / ".btm-demo").exists()
    call("enroll")
    for case in ("quote", "reserve", "profile"):
        iid = call("run", "--case", case)["incident_id"]
        assert call("spool", "status")["queued"] == 1
        call("spool", "sync", "--dry-run")
        assert call("spool", "status")["queued"] == 1
        call("spool", "sync")
        assert (
            call("incidents", "list", "--app-id", "demo_orders")["items"][0]["incident_id"] == iid
        )
        summary = call("incidents", "show", iid)
        assert summary["authority"] == "local_development_validation"
        assert Path(call("fetch", iid)["file"]).is_file()
        if os.getenv("BTM_DEMO_IMAGE_REF"):
            result = call("replay", iid, code=11)
            assert result["matches"] == 5 and result["fresh_worker"]
            exported = call(
                "export-test", result["artifact"], "--output-dir", str(tmp_path / "export")
            )
            assert exported["kind"] == "reproducer" and Path(exported["script"]).is_file()
            report = Path(result["report_file"])
            assert call("report", "submit", str(report), "--incident-id", iid)["reported"]
            report.write_bytes(report.read_bytes() + b" ")
            call("report", "submit", str(report), "--incident-id", iid, code=7)
            assert call("incidents", "show", iid)["reported"]
    assert call("spool", "status")["published"] == 3


def test_operator_terminal(tmp_path, monkeypatch, capsys):
    import btm_tui

    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    keys = ["1", "", "y", "2", "", "y", "3", "", "y", "4", "", "5", "", "y"]
    if os.getenv("BTM_DEMO_IMAGE_REF"):
        keys.extend(["6", "", "y", "7", "", "y", "8", "", "y"])
    seq = iter([*keys, "q"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(seq))
    btm_tui.interact(True, tmp_path, True)
    out = capsys.readouterr().out
    assert "Signature valid" in out and "Action failed" not in out
    if os.getenv("BTM_DEMO_IMAGE_REF"):
        assert "5/5 matches" in out and "Local receipt saved" in out and "reproducer" in out
