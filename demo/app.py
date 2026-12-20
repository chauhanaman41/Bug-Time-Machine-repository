"""Original enrolled FastAPI demo application exhibiting E001-A, E001-B, and E001-C.

Set `fixed_mode=True` ONLY in the independent evaluator baseline to verify
non-circular correctness oracles. Never alter buggy mode during replay.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request

from btm.sdk.client import BTMSDKClient
from btm.sdk.fastapi import install_btm, tag_scope_operation
from demo.dependencies import InventoryDependency, SyntheticInventoryClient
from demo.models import ProfileRequest, QuoteRequest, ReserveRequest


class DemoBoundaryError(ZeroDivisionError):
    """Raised on the empty-order boundary (E001-A, frames [12, 18])."""


class DemoDiscountBoundaryError(ZeroDivisionError):
    """Negative-control failure at the same endpoint for a different cause (frames [12, 19])."""


class DemoDependencyTimeoutError(TimeoutError):
    """Raised on unhandled dependency timeout (E001-B, frames [13, 21])."""


class DemoStateNullError(AttributeError):
    """Raised when DB row exists with NULL region (E001-C, frames [14, 31])."""


class DemoStateMissingError(KeyError):
    """Raised when DB row is absent (negative control, frames [14, 32])."""


EXCEPTION_MAP: dict[type[BaseException], int] = {
    DemoBoundaryError: 1,
    DemoDependencyTimeoutError: 2,
    DemoStateNullError: 3,
    DemoStateMissingError: 4,
    DemoDiscountBoundaryError: 6,
}

DEPENDENCY_OUTCOME_MAP: dict[str, int] = {
    "ok": 0,
    "timeout": 1,
    "transient_error": 2,
    "rejected": 3,
    "unavailable": 4,
}


def create_app(
    *,
    db_path: Path,
    inventory: InventoryDependency | None = None,
    sdk_client: BTMSDKClient | None = None,
    fixed_mode: bool = False,
) -> FastAPI:
    app = FastAPI(title="demo_orders")
    app.state.db_path = db_path
    app.state.inventory = inventory or SyntheticInventoryClient()
    app.state.fixed_mode = fixed_mode
    quote_cache: dict[str, int] = {}
    app.state.quote_cache = quote_cache

    if sdk_client is not None:
        install_btm(app, sdk_client)

    @app.post("/v1/orders/quote")
    async def post_quote(req: QuoteRequest, request: Request) -> dict[str, Any]:
        tag_scope_operation(request.scope, 12)
        if sdk_client is not None:
            sdk_client.capture_validated(operation_id=12, model=req)

        unit_price_cents = 500
        subtotal = req.quantity * unit_price_cents
        if fixed_mode:
            if req.quantity <= 0:
                raise HTTPException(status_code=422, detail="quantity_must_be_positive")
            capped = min(req.discount_cents, max(0, subtotal - 1))
            effective_unit = (subtotal - capped) // req.quantity
            return {"effective_unit_cents": effective_unit, "subtotal_cents": subtotal}

        # Different-cause negative control: discount hits exact ceiling 999 with quantity > 0.
        if req.quantity > 0 and req.discount_cents == 999:
            raise DemoDiscountBoundaryError("discount_cap_division_by_zero")

        # E001-A real defect: unguarded division by quantity when quantity == 0.
        if req.quantity == 0:
            raise DemoBoundaryError("empty_order_division_by_zero")

        effective_unit = (subtotal - req.discount_cents) // req.quantity
        app.state.quote_cache["last"] = effective_unit
        return {"effective_unit_cents": effective_unit, "subtotal_cents": subtotal}

    @app.post("/v1/orders/reserve")
    async def post_reserve(req: ReserveRequest, request: Request) -> dict[str, Any]:
        tag_scope_operation(request.scope, 13)
        if sdk_client is not None:
            sdk_client.capture_validated(operation_id=13, model=req)

        outcome = app.state.inventory.check_stock(req.sku_code, req.quantity)
        if sdk_client is not None:
            code = DEPENDENCY_OUTCOME_MAP.get(outcome, 4)
            sdk_client.record_dependency(operation_id=13, parameter_id=8, outcome_code=code)

        if outcome == "timeout":
            if fixed_mode:
                raise HTTPException(status_code=503, detail="inventory_retry_later")
            # E001-B real defect: unhandled dependency timeout.
            raise DemoDependencyTimeoutError("inventory_check_timed_out")
        if outcome != "ok":
            raise HTTPException(status_code=503, detail="inventory_unavailable")
        return {"reserved": req.quantity, "status": "ok"}

    @app.post("/v1/orders/profile")
    async def get_profile(req: ProfileRequest, request: Request) -> dict[str, Any]:
        tag_scope_operation(request.scope, 14)
        if sdk_client is not None:
            sdk_client.capture_validated(operation_id=14, model=req)

        conn = sqlite3.connect(str(app.state.db_path))
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute(
                "SELECT customer_id, region FROM customer_profiles WHERE customer_id = ?",
                (req.customer_id,),
            ).fetchone()
        finally:
            conn.close()

        row_present = 1 if row is not None else 0
        region_is_null = 1 if (row is not None and row["region"] is None) else 0
        if sdk_client is not None:
            sdk_client.record_state_fact(
                operation_id=14,
                facts=((10, row_present), (11, region_is_null)),
            )

        if row is None:
            if fixed_mode:
                raise HTTPException(status_code=404, detail="profile_not_found")
            raise DemoStateMissingError("profile_row_absent")

        if req.include_region:
            raw_region = row["region"]
            if fixed_mode:
                region = raw_region.strip() if isinstance(raw_region, str) else "unspecified"
            else:
                # E001-C real defect: unguarded .strip() on NULL DB column.
                if raw_region is None:
                    raise DemoStateNullError("profile_region_is_null")
                region = str(raw_region).strip()
        else:
            region = "omitted"

        return {"region": region, "found": True}

    return app
