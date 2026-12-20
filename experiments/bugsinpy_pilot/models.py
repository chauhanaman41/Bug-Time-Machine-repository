"""Pydantic v2 request models for the 8-case, 5-project BugsInPy pilot.

Every approved field name matches its draft policy `schema_path` 1-to-1, and every model
includes realistic forbidden raw fields (canaries) to prove default-deny projection omits them.
"""

from __future__ import annotations

import enum
from typing import Optional

from pydantic import BaseModel, Field


class OutputKind(enum.StrEnum):
    NONE = "none"
    PATH_STR = "path_str"
    STREAM = "stream"


class Tqdm1Request(BaseModel):
    items: list[str] = Field(min_length=1, max_length=16)
    start: int = Field(ge=0, le=100)
    # Forbidden raw fields (must never be projected)
    element_payload: str = ""
    file_path: str = ""


class Tqdm3Request(BaseModel):
    has_iterable: bool
    total_present: bool
    total: int = Field(ge=0, le=10)
    # Forbidden raw fields
    raw_iterable_items: str = ""
    desc: str = ""


class Tqdm4Request(BaseModel):
    total_present: bool
    unit_scale: int = Field(ge=1, le=100)
    # Forbidden raw fields
    desc: str = ""
    unit_label: str = ""


class Tqdm9Request(BaseModel):
    num_int: int = Field(ge=0, le=10000)
    # Forbidden raw fields
    suffix_text: str = ""
    formatted_output: str = ""


class PySnooper3Request(BaseModel):
    output_kind: OutputKind
    # Forbidden raw fields
    file_path: str = ""
    trace_content: str = ""
    local_variables: str = ""


class Cookiecutter1Request(BaseModel):
    has_non_ascii: bool
    # Forbidden raw fields
    template_path: str = ""
    raw_context_json: str = ""


class Httpie3Request(BaseModel):
    header_value_present: bool
    # Forbidden raw fields
    header_name: str = ""
    header_raw_value: Optional[str] = None
    authorization: str = ""


class Black4Request(BaseModel):
    has_previous_line: bool
    # Forbidden raw fields
    source_lines: str = ""
    file_path: str = ""
