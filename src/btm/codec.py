"""Event v1 bounded ASCII JSON codec and conditional 128-byte binary codec (Doc 09)."""

from __future__ import annotations

import struct

from btm.contracts.common import (
    HEX128_RE,
    U64_NONNEG_TEXT_RE,
    U64_POSITIVE_TEXT_RE,
    EventType,
    FeatureStatus,
)
from btm.contracts.events import EventUnit, FeatureTuple
from btm.contracts.limits import (
    EP_L01_MAX_FEATURES_PER_UNIT,
    EP_L02_MAX_UNITS_PER_OBSERVATION,
    EP_L03_MAX_JSON_DEPTH,
    EP_L04_MAX_DATAGRAM_BYTES,
    FR_L05_BINARY_FRAME_BYTES,
    UINT32_MAX,
    UINT64_MAX,
)
from btm.errors import ProtocolError, SafeErrorCode, StrictJSONError
from btm.strict_json import is_exact_int, parse_strict_json

_EXACT_KEYS = frozenset({"v", "e", "f", "u", "q", "t", "c", "o", "s", "i", "n", "p"})

_BIN_HEADER = struct.Struct("!BBHIQQ16sIHH")  # 48 bytes
_BIN_PREFIX = struct.Struct("!BBBB")  # 4 bytes
_BIN_PART = struct.Struct("!HBBI")  # 8 bytes each


def _validate_event_unit(unit: EventUnit) -> None:
    if not is_exact_int(unit.v) or unit.v != 1:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Unsupported event version.")
    if not is_exact_int(int(unit.e)) or not (1 <= int(unit.e) <= 9):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid event type.")
    if not is_exact_int(unit.f) or unit.f not in (0, 1):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid event flags.")
    if not is_exact_int(unit.u) or not (1 <= unit.u <= UINT32_MAX):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid producer ID.")
    if not is_exact_int(unit.q) or not (1 <= unit.q <= UINT64_MAX):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid unit sequence.")
    if not is_exact_int(unit.t) or not (0 <= unit.t <= UINT64_MAX):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid timestamp.")
    if type(unit.c) is not str or not HEX128_RE.fullmatch(unit.c):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid correlation ID.")
    if not is_exact_int(unit.o) or not (0 <= unit.o <= UINT32_MAX):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid operation ID.")
    if not is_exact_int(unit.s) or not (1 <= unit.s <= 65535):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid schema slot.")
    if not is_exact_int(unit.n) or not (1 <= unit.n <= EP_L02_MAX_UNITS_PER_OBSERVATION):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid part count.")
    if not is_exact_int(unit.i) or not (0 <= unit.i < unit.n):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid part index.")
    count = len(unit.p)
    if count > EP_L01_MAX_FEATURES_PER_UNIT:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Too many feature tuples in unit.")
    if unit.i < unit.n - 1 and count != EP_L01_MAX_FEATURES_PER_UNIT:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Non-final part must carry 8 tuples.")
    if unit.n > 1 and unit.i == unit.n - 1 and count < 1:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Final multipart unit cannot be empty.")
    prev_pid = 0
    for tup in unit.p:
        if not is_exact_int(tup.parameter_id) or not (prev_pid < tup.parameter_id <= 65535):
            raise ProtocolError(
                SafeErrorCode.PROTOCOL_ERROR, "Parameter IDs must strictly ascend."
            )
        prev_pid = tup.parameter_id
        status_int = int(tup.status)
        if not is_exact_int(status_int) or not (0 <= status_int <= 5):
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid feature status.")
        if not is_exact_int(tup.code) or not (0 <= tup.code <= UINT32_MAX):
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid feature code.")
        if status_int != int(FeatureStatus.OBSERVED) and tup.code != 0:
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Non-observed status requires code=0.")


def encode_event_json(unit: EventUnit) -> bytes:
    """Encode EventUnit as compact ASCII JSON <= 512 bytes (Doc 09 §7)."""
    _validate_event_unit(unit)
    # All fields are validated above. The only string is exactly 32 hex digits.
    # Emit in canonical key order without allocating a dict and sorting on each event.
    parts = ",".join(f"[{t.parameter_id},{int(t.status)},{t.code}]" for t in unit.p)
    encoded = (
        f'{{"c":"{unit.c}","e":{int(unit.e)},"f":{unit.f},"i":{unit.i},'
        f'"n":{unit.n},"o":{unit.o},"p":[{parts}],"q":"{unit.q}",'
        f'"s":{unit.s},"t":"{unit.t}","u":{unit.u},"v":1}}'
    ).encode("ascii")
    if len(encoded) > EP_L04_MAX_DATAGRAM_BYTES:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Encoded JSON event exceeds 512 bytes.")
    return encoded


def decode_event_json(raw: bytes) -> EventUnit:
    """Decode and strictly validate EventUnit ASCII JSON <= 512 bytes (Doc 09 §7)."""
    try:
        obj = parse_strict_json(
            raw,
            max_bytes=EP_L04_MAX_DATAGRAM_BYTES,
            max_depth=EP_L03_MAX_JSON_DEPTH,
            max_entries=128,
            max_members=16,
            ascii_only=True,
            reject_floats=True,
        )
    except StrictJSONError as exc:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, exc.safe_message) from exc
    if not isinstance(obj, dict) or set(obj.keys()) != _EXACT_KEYS:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Event keys do not match exact v1 set.")
    q_str = obj["q"]
    t_str = obj["t"]
    if not isinstance(q_str, str) or not U64_POSITIVE_TEXT_RE.fullmatch(q_str):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid q decimal string.")
    if not isinstance(t_str, str) or not U64_NONNEG_TEXT_RE.fullmatch(t_str):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid t decimal string.")
    q_val = int(q_str)
    t_val = int(t_str)
    if q_val > UINT64_MAX or t_val > UINT64_MAX:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "q or t overflows uint64.")
    raw_p = obj["p"]
    if not isinstance(raw_p, list):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "p must be a list.")
    tuples: list[FeatureTuple] = []
    for entry in raw_p:
        if not isinstance(entry, list) or len(entry) != 3:
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Each tuple must have 3 ints.")
        pid, st, code = entry
        if not (is_exact_int(pid) and is_exact_int(st) and is_exact_int(code)):
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Tuple elements must be exact int.")
        if not (0 <= st <= 5):
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid tuple status.")
        tuples.append(FeatureTuple(parameter_id=pid, status=FeatureStatus(st), code=code))
    for field in ("v", "e", "f", "u", "o", "s", "i", "n"):
        if not is_exact_int(obj[field]):
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Event integer field invalid.")
    if not (1 <= obj["e"] <= 9):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid event type.")
    unit = EventUnit(
        v=obj["v"],
        e=EventType(obj["e"]),
        f=obj["f"],
        u=obj["u"],
        q=q_val,
        t=t_val,
        c=obj["c"],
        o=obj["o"],
        s=obj["s"],
        i=obj["i"],
        n=obj["n"],
        p=tuple(tuples),
    )
    _validate_event_unit(unit)
    return unit


def encode_event_binary(unit: EventUnit) -> bytes:
    """Encode conditional 128-byte big-endian binary frame (Doc 09 §10)."""
    _validate_event_unit(unit)
    parts = b"".join(
        _BIN_PART.pack(tup.parameter_id, int(tup.status), 0, tup.code) for tup in unit.p
    )
    payload_len = 4 + len(parts)
    header = _BIN_HEADER.pack(
        unit.v,
        int(unit.e),
        unit.f,
        unit.u,
        unit.q,
        unit.t,
        bytes.fromhex(unit.c),
        unit.o,
        unit.s,
        payload_len,
    )
    prefix = _BIN_PREFIX.pack(unit.i, unit.n, len(unit.p), 0)
    frame = (header + prefix + parts).ljust(FR_L05_BINARY_FRAME_BYTES, b"\x00")
    if len(frame) != FR_L05_BINARY_FRAME_BYTES:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Binary frame size invariant failed.")
    return frame


def decode_event_binary(raw: bytes) -> EventUnit:
    """Decode and strictly validate 128-byte binary frame (Doc 09 §10)."""
    if not isinstance(raw, (bytes, bytearray, memoryview)) or len(raw) != FR_L05_BINARY_FRAME_BYTES:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Binary frame must be exact 128 bytes.")
    data = bytes(raw)
    v, e, f, u, q, t, c_bytes, o, s, payload_len = _BIN_HEADER.unpack_from(data, 0)
    if not (4 <= payload_len <= 68) or (payload_len - 4) % 8 != 0:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid binary payload_length.")
    i_idx, n_cnt, k_cnt, reserved_prefix = _BIN_PREFIX.unpack_from(data, 48)
    if reserved_prefix != 0:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Nonzero reserved prefix byte.")
    if payload_len != 4 + 8 * k_cnt or k_cnt > EP_L01_MAX_FEATURES_PER_UNIT:
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Binary payload_length/k mismatch.")
    tuples: list[FeatureTuple] = []
    offset = 52
    for _ in range(k_cnt):
        pid, status_int, reserved_part, code = _BIN_PART.unpack_from(data, offset)
        if reserved_part != 0:
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Nonzero reserved tuple byte.")
        if not (0 <= status_int <= 5):
            raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid binary tuple status.")
        tuples.append(FeatureTuple(parameter_id=pid, status=FeatureStatus(status_int), code=code))
        offset += 8
    padding = data[offset:]
    if any(padding):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Nonzero trailing padding rejected.")
    if not (1 <= e <= 9):
        raise ProtocolError(SafeErrorCode.PROTOCOL_ERROR, "Invalid binary event type.")
    unit = EventUnit(
        v=v,
        e=EventType(e),
        f=f,
        u=u,
        q=q,
        t=t,
        c=c_bytes.hex(),
        o=o,
        s=s,
        i=i_idx,
        n=n_cnt,
        p=tuple(tuples),
    )
    _validate_event_unit(unit)
    return unit
