"""Core Layer 0/1 unit tests: package, strict JSON, Event v1 + binary golden, schemas, imports."""

from __future__ import annotations

import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import jsonschema
import pytest

import btm
from btm.codec import (
    decode_event_binary,
    decode_event_json,
    encode_event_binary,
    encode_event_json,
)
from btm.contracts.capsules import (
    build_capsule_v1_schema,
    build_envelope_v1_schema,
    build_replay_report_v1_schema,
)
from btm.contracts.common import EventType, FeatureStatus
from btm.contracts.events import EventUnit, FeatureTuple
from btm.errors import ProtocolError, StrictJSONError
from btm.parameter_dictionary import serialize_dictionary, validate_dictionary
from btm.strict_json import (
    canonical_json_bytes,
    decode_base64url_nopad,
    decode_strict_base64,
    encode_base64url_nopad,
    encode_canonical_base64,
    parse_strict_json,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.unit
def test_package_version_matches_metadata() -> None:
    assert btm.__version__ == version("bug-time-machine")


@pytest.mark.unit
def test_strict_json_rejects_hostile_inputs() -> None:
    with pytest.raises(StrictJSONError):
        parse_strict_json(b"", max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b"\xef\xbb\xbf{}", max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b"\xff\xfe", max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"a":1,"a":2}', max_bytes=128)
    # Escaped duplicate key
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"a":1,"\\u0061":2}', max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"x":NaN}', max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"x":Infinity}', max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"x":"\\uD800"}', max_bytes=128)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"x":1.5}', max_bytes=128, reject_floats=True)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b"[" * 13 + b"]" * 13, max_bytes=128, max_depth=12)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"a":1}', max_bytes=4)
    big_arr = canonical_json_bytes(list(range(257)))
    with pytest.raises(StrictJSONError):
        parse_strict_json(big_arr, max_bytes=4096, max_members=256)
    with pytest.raises(StrictJSONError):
        parse_strict_json(b'{"k":"\\u00e9"}', max_bytes=128, ascii_only=True)


@pytest.mark.unit
def test_strict_base64_helpers() -> None:
    raw = b"synthetic-bytes-123"
    b64 = encode_canonical_base64(raw)
    assert decode_strict_base64(b64, max_decoded_bytes=64) == raw
    with pytest.raises(StrictJSONError):
        decode_strict_base64(b64, max_decoded_bytes=4)
    with pytest.raises(StrictJSONError):
        decode_strict_base64(b64 + "\n", max_decoded_bytes=64)
    # Non-canonical trailing bits
    with pytest.raises(StrictJSONError):
        decode_strict_base64("AB==", max_decoded_bytes=16)

    b64u = encode_base64url_nopad(raw)
    assert decode_base64url_nopad(b64u, max_decoded_bytes=64) == raw
    with pytest.raises(StrictJSONError):
        decode_base64url_nopad(b64u + "=", max_decoded_bytes=64)


@pytest.mark.unit
def test_doc09_golden_json_and_128b_binary_codec() -> None:
    golden_json = (
        b'{"v":1,"e":1,"f":0,"u":7,"q":"1","t":"1000",'
        b'"c":"00112233445566778899aabbccddeeff","o":12,"s":1,"i":0,"n":1,"p":[[4,0,3]]}'
    )
    unit = decode_event_json(golden_json)
    assert unit.e == EventType.OP_START
    assert unit.u == 7
    assert unit.q == 1
    assert unit.t == 1000
    assert unit.p == (FeatureTuple(4, FeatureStatus.OBSERVED, 3),)

    reencoded = encode_event_json(unit)
    assert decode_event_json(reencoded) == unit

    # Compare against exact Golden hex extracted directly from Doc 09!
    doc09 = (REPO_ROOT / "docs" / "recorder" / "09.EVENT_PROTOCOL_SPEC.md").read_text("utf-8")
    expected_hex = doc09.split("Golden hex (")[1].split("```")[1].split("\n", 1)[1].strip()
    binary = encode_event_binary(unit)
    assert len(binary) == 128
    assert binary == bytes.fromhex(expected_hex)
    assert decode_event_binary(binary) == unit

    # Reject nonzero padding / reserved bytes
    bad_pad = bytearray(binary)
    bad_pad[-1] = 1
    with pytest.raises(ProtocolError):
        decode_event_binary(bytes(bad_pad))
    bad_res = bytearray(binary)
    bad_res[51] = 1
    with pytest.raises(ProtocolError):
        decode_event_binary(bytes(bad_res))


@pytest.mark.unit
def test_event_codec_rejects_protocol_violations() -> None:
    # Non-ascending parameter IDs
    bad = EventUnit(
        1, EventType.OP_START, 0, 7, 1, 100, "a" * 32, 12, 1, 0, 1,
        (FeatureTuple(5, FeatureStatus.OBSERVED, 1), FeatureTuple(4, FeatureStatus.OBSERVED, 1)),
    )
    with pytest.raises(ProtocolError):
        encode_event_json(bad)
    # Non-observed feature with nonzero code
    bad_status = EventUnit(
        1, EventType.OP_START, 0, 7, 1, 100, "a" * 32, 12, 1, 0, 1,
        (FeatureTuple(4, FeatureStatus.MISSING, 2),),
    )
    with pytest.raises(ProtocolError):
        encode_event_json(bad_status)
    # Leading zero on q
    raw = (
        b'{"v":1,"e":1,"f":0,"u":7,"q":"01","t":"1000",'
        b'"c":"00112233445566778899aabbccddeeff","o":12,"s":1,"i":0,"n":1,"p":[[4,0,3]]}'
    )
    with pytest.raises(ProtocolError):
        decode_event_json(raw)
    # Non-final part with < 8 tuples
    bad_multi = EventUnit(
        1, EventType.OP_START, 0, 7, 1, 100, "a" * 32, 12, 1, 0, 2,
        (FeatureTuple(4, FeatureStatus.OBSERVED, 1),),
    )
    with pytest.raises(ProtocolError):
        encode_event_json(bad_multi)


@pytest.mark.unit
def test_srpd_validation(demo_srpd) -> None:
    validate_dictionary(demo_srpd)
    encoded = serialize_dictionary(demo_srpd)
    assert len(encoded) < 65_536


@pytest.mark.unit
def test_exported_schemas_match_and_validate_golden(golden_capsule) -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "export_schemas.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr

    capsule_schema = build_capsule_v1_schema()
    jsonschema.Draft202012Validator.check_schema(capsule_schema)
    jsonschema.validate(golden_capsule, capsule_schema)

    env_schema = build_envelope_v1_schema()
    jsonschema.Draft202012Validator.check_schema(env_schema)

    rep_schema = build_replay_report_v1_schema()
    jsonschema.Draft202012Validator.check_schema(rep_schema)

    # Reject unknown property in capsule schema
    bad = dict(golden_capsule, exec_cmd="id")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, capsule_schema)

    # Validate events/*.json parse cleanly
    for ev_name in ("incident.json", "query.json", "replay_report.json"):
        ev = json.loads((REPO_ROOT / "events" / ev_name).read_text("utf-8"))
        assert ev["version"] == "2.0"


@pytest.mark.unit
def test_import_boundaries_and_staged_artifacts() -> None:
    imp_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "check_imports.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert imp_proc.returncode == 0, imp_proc.stdout + imp_proc.stderr

    stage_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "stage_artifacts.py"), "--with-requirements"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert stage_proc.returncode == 0, stage_proc.stdout + stage_proc.stderr

    check_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "check_artifacts.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert check_proc.returncode == 0, check_proc.stdout + check_proc.stderr
