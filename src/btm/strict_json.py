"""Bounded strict UTF-8 JSON parser, canonical encoder, and Base64 helpers."""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from btm.errors import SafeErrorCode, StrictJSONError

_UTF8_BOM = b"\xef\xbb\xbf"


def _has_unpaired_surrogate(text: str) -> bool:
    for ch in text:
        code = ord(ch)
        if 0xD800 <= code <= 0xDFFF:
            return True
    return False


def _scan_json_bounds(
    text: str,
    *,
    max_depth: int,
    max_entries: int,
    max_members: int | None,
    ascii_only: bool,
    reject_floats: bool,
) -> None:
    """Linear pre-scan bounding depth, entry count, member count, and literal types.

    Prevents Python RecursionError and oversized container allocations before
    calling ``json.loads``.
    """
    n = len(text)
    i = 0
    stack: list[tuple[str, int, bool]] = []  # (kind '{'|'[', member_count, expect_value)
    entries = 0

    def _enter_container(kind: str) -> None:
        nonlocal entries
        if stack and stack[-1][0] == "[" and stack[-1][2]:
            parent_kind, count, _ = stack[-1]
            count += 1
            if max_members is not None and count > max_members:
                raise StrictJSONError(
                    SafeErrorCode.CAP_MEMBERS_EXCEEDED,
                    "JSON array exceeds maximum member count.",
                )
            stack[-1] = (parent_kind, count, False)
        elif stack and stack[-1][0] == "{" and stack[-1][2]:
            parent_kind, count, _ = stack[-1]
            stack[-1] = (parent_kind, count, False)
        entries += 1
        if entries > max_entries:
            raise StrictJSONError(
                SafeErrorCode.CAP_ENTRIES_EXCEEDED,
                "JSON document exceeds maximum entry count.",
            )
        if len(stack) + 1 > max_depth:
            raise StrictJSONError(
                SafeErrorCode.CAP_DEPTH_EXCEEDED,
                "JSON document exceeds maximum nesting depth.",
            )
        stack.append((kind, 0, True))

    while i < n:
        ch = text[i]
        if ascii_only and ord(ch) > 0x7F:
            raise StrictJSONError(
                SafeErrorCode.CAP_INVALID_JSON,
                "Non-ASCII character rejected in strict ASCII JSON.",
            )
        if ch in " \t\r\n":
            i += 1
            continue
        if ch == "{":
            _enter_container("{")
            i += 1
            continue
        if ch == "[":
            _enter_container("[")
            i += 1
            continue
        if ch == "}" or ch == "]":
            if not stack:
                raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Unmatched JSON bracket.")
            kind, _, _ = stack.pop()
            if (ch == "}" and kind != "{") or (ch == "]" and kind != "["):
                raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Mismatched JSON bracket.")
            i += 1
            continue
        if ch == ":":
            if not stack or stack[-1][0] != "{":
                raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Unexpected colon.")
            parent_kind, count, _ = stack[-1]
            count += 1
            if max_members is not None and count > max_members:
                raise StrictJSONError(
                    SafeErrorCode.CAP_MEMBERS_EXCEEDED,
                    "JSON object exceeds maximum member count.",
                )
            stack[-1] = (parent_kind, count, True)
            i += 1
            continue
        if ch == ",":
            if not stack:
                raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Unexpected comma.")
            parent_kind, count, _ = stack[-1]
            stack[-1] = (parent_kind, count, True)
            i += 1
            continue
        if ch == '"':
            if stack and stack[-1][0] == "[" and stack[-1][2]:
                parent_kind, count, _ = stack[-1]
                count += 1
                if max_members is not None and count > max_members:
                    raise StrictJSONError(
                        SafeErrorCode.CAP_MEMBERS_EXCEEDED,
                        "JSON array exceeds maximum member count.",
                    )
                stack[-1] = (parent_kind, count, False)
            elif stack and stack[-1][0] == "{" and stack[-1][2]:
                parent_kind, count, _ = stack[-1]
                stack[-1] = (parent_kind, count, False)
            entries += 1
            if entries > max_entries:
                raise StrictJSONError(
                    SafeErrorCode.CAP_ENTRIES_EXCEEDED,
                    "JSON document exceeds maximum entry count.",
                )
            i += 1
            while i < n:
                sc = text[i]
                if ascii_only and ord(sc) > 0x7F:
                    raise StrictJSONError(
                        SafeErrorCode.CAP_INVALID_JSON,
                        "Non-ASCII character rejected in JSON string.",
                    )
                if sc == "\\":
                    if ascii_only:
                        raise StrictJSONError(
                            SafeErrorCode.CAP_INVALID_JSON,
                            "String escape rejected in strict ASCII JSON.",
                        )
                    i += 2
                    continue
                if sc == '"':
                    i += 1
                    break
                if ord(sc) < 0x20:
                    raise StrictJSONError(
                        SafeErrorCode.CAP_INVALID_JSON,
                        "Unescaped control character in JSON string.",
                    )
                i += 1
            else:
                raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Unterminated JSON string.")
            continue
        # Scalar literal (number, true, false, null, or invalid constant).
        if stack and stack[-1][0] == "[" and stack[-1][2]:
            parent_kind, count, _ = stack[-1]
            count += 1
            if max_members is not None and count > max_members:
                raise StrictJSONError(
                    SafeErrorCode.CAP_MEMBERS_EXCEEDED,
                    "JSON array exceeds maximum member count.",
                )
            stack[-1] = (parent_kind, count, False)
        elif stack and stack[-1][0] == "{" and stack[-1][2]:
            parent_kind, count, _ = stack[-1]
            stack[-1] = (parent_kind, count, False)
        entries += 1
        if entries > max_entries:
            raise StrictJSONError(
                SafeErrorCode.CAP_ENTRIES_EXCEEDED,
                "JSON document exceeds maximum entry count.",
            )
        start = i
        while i < n and text[i] not in " \t\r\n,]}:":
            if ascii_only and ord(text[i]) > 0x7F:
                raise StrictJSONError(
                    SafeErrorCode.CAP_INVALID_JSON,
                    "Non-ASCII character rejected in JSON literal.",
                )
            i += 1
        token = text[start:i]
        if reject_floats and token and (token[0] in "-0123456789"):
            if "." in token or "e" in token or "E" in token:
                raise StrictJSONError(
                    SafeErrorCode.CAP_INVALID_JSON,
                    "Floating-point number rejected in strict integer JSON.",
                )

    if stack:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Truncated JSON document.")


def _unique_object_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if _has_unpaired_surrogate(key):
            raise StrictJSONError(
                SafeErrorCode.CAP_INVALID_JSON,
                "Unpaired surrogate rejected in JSON key.",
            )
        if key in obj:
            raise StrictJSONError(
                SafeErrorCode.CAP_INVALID_JSON,
                "Duplicate JSON object key rejected.",
            )
        obj[key] = value
    return obj


def _reject_constant(_value: str) -> Any:
    raise StrictJSONError(
        SafeErrorCode.CAP_INVALID_JSON,
        "Non-finite JSON number rejected.",
    )


def _reject_float(_value: str) -> Any:
    raise StrictJSONError(
        SafeErrorCode.CAP_INVALID_JSON,
        "Floating-point JSON number rejected.",
    )


def _check_surrogates_iterative(root: Any) -> None:
    stack: list[Any] = [root]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            if _has_unpaired_surrogate(item):
                raise StrictJSONError(
                    SafeErrorCode.CAP_INVALID_JSON,
                    "Unpaired surrogate rejected in JSON string.",
                )
        elif isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)


def parse_strict_json(
    raw: bytes,
    *,
    max_bytes: int,
    max_depth: int = 12,
    max_entries: int = 20_000,
    max_members: int | None = None,
    ascii_only: bool = False,
    reject_floats: bool = False,
) -> Any:
    """Parse strict UTF-8 JSON bytes enforcing all structural caps before decoding."""
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Expected raw bytes input.")
    data = bytes(raw)
    if not data:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Empty JSON input.")
    if len(data) > max_bytes:
        raise StrictJSONError(SafeErrorCode.CAP_TOO_LARGE, "JSON payload exceeds maximum bytes.")
    if data.startswith(_UTF8_BOM):
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "UTF-8 BOM rejected.")
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Invalid UTF-8 bytes.") from exc
    if _has_unpaired_surrogate(text):
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Unpaired surrogate rejected.")
    _scan_json_bounds(
        text,
        max_depth=max_depth,
        max_entries=max_entries,
        max_members=max_members,
        ascii_only=ascii_only,
        reject_floats=reject_floats,
    )
    try:
        value = json.loads(
            text,
            object_pairs_hook=_unique_object_pairs,
            parse_constant=_reject_constant,
            parse_float=_reject_float if reject_floats else float,
        )
    except StrictJSONError:
        raise
    except (ValueError, RecursionError) as exc:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Malformed JSON syntax.") from exc
    _check_surrogates_iterative(value)
    return value


def canonical_json_bytes(value: Any, *, max_bytes: int | None = None) -> bytes:
    """Serialize deterministically using Doc 13 canonical ASCII UTF-8 JSON."""
    try:
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise StrictJSONError(
            SafeErrorCode.CAP_INVALID_JSON,
            "Value cannot be encoded as strict canonical JSON.",
        ) from exc
    if max_bytes is not None and len(encoded) > max_bytes:
        raise StrictJSONError(
            SafeErrorCode.CAP_TOO_LARGE,
            "Canonical JSON exceeds maximum byte limit.",
        )
    return encoded


def decode_strict_base64(text: str, *, max_decoded_bytes: int) -> bytes:
    """Decode canonical Base64 without whitespace, enforcing decoded size before allocation."""
    if not isinstance(text, str) or not text:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Base64 field must be non-empty.")
    if len(text) % 4 != 0:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Invalid Base64 length.")
    # Upper-bound decoded size before calling b64decode.
    padding = 2 if text.endswith("==") else (1 if text.endswith("=") else 0)
    estimated = (len(text) // 4) * 3 - padding
    if estimated > max_decoded_bytes:
        raise StrictJSONError(
            SafeErrorCode.CAP_TOO_LARGE,
            "Base64 payload exceeds maximum decoded bytes.",
        )
    try:
        decoded = base64.b64decode(text.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error, ValueError) as exc:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Invalid Base64 encoding.") from exc
    if len(decoded) > max_decoded_bytes:
        raise StrictJSONError(
            SafeErrorCode.CAP_TOO_LARGE,
            "Decoded Base64 exceeds maximum bytes.",
        )
    if base64.b64encode(decoded).decode("ascii") != text:
        raise StrictJSONError(
            SafeErrorCode.CAP_INVALID_JSON,
            "Non-canonical Base64 encoding rejected.",
        )
    return decoded


def encode_canonical_base64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def encode_base64url_nopad(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def decode_base64url_nopad(text: str, *, max_decoded_bytes: int) -> bytes:
    if not isinstance(text, str) or not text or "=" in text:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Invalid base64url token.")
    pad_len = (-len(text)) % 4
    if pad_len == 3:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Invalid base64url length.")
    estimated = ((len(text) + pad_len) // 4) * 3 - pad_len
    if estimated > max_decoded_bytes:
        raise StrictJSONError(SafeErrorCode.CAP_TOO_LARGE, "Decoded token too large.")
    try:
        decoded = base64.urlsafe_b64decode((text + ("=" * pad_len)).encode("ascii"))
    except (UnicodeEncodeError, binascii.Error, ValueError) as exc:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Invalid base64url bytes.") from exc
    if encode_base64url_nopad(decoded) != text:
        raise StrictJSONError(SafeErrorCode.CAP_INVALID_JSON, "Non-canonical base64url token.")
    return decoded


def is_exact_int(value: Any) -> bool:
    """True only for exact int, explicitly excluding bool subclasses."""
    return type(value) is int
