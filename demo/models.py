"""Public Pydantic v2 request/response models for `demo_orders`."""

from __future__ import annotations

from pydantic import BaseModel, Field


class QuoteRequest(BaseModel):
    quantity: int = Field(ge=0, le=100)
    discount_cents: int = Field(default=0, ge=0, le=1000)
    coupon_code: str = Field(default="", max_length=64)
    customer_email: str = Field(default="", max_length=128)


class ReserveRequest(BaseModel):
    quantity: int = Field(ge=1, le=50)
    sku_code: str = Field(default="widget_a", max_length=32)
    customer_email: str = Field(default="", max_length=128)


class ProfileRequest(BaseModel):
    include_region: bool = True
    customer_id: str = Field(default="fictional_cust_01", max_length=64)
