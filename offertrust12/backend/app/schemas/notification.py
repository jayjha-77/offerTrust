"""Pydantic v2 schemas for notifications and analytics."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class NotificationResponse(BaseModel):
    id: UUID
    type: str
    title: str
    message: str
    is_read: bool
    created_at: datetime
    resource_type: str | None = None
    resource_id: UUID | None = None

    model_config = {"from_attributes": True}


class UnreadCountResponse(BaseModel):
    unread_count: int


class PlatformAnalyticsResponse(BaseModel):
    total_offers: int
    verified_offers: int
    pending_offers: int
    fraud_reports_open: int
    fraud_reports_resolved: int
    registered_candidates: int
    registered_recruiters: int
    registered_organizations: int


class CompensationAnalyticsResponse(BaseModel):
    sample_size: int
    median_ctc: Decimal | None
    p25_ctc: Decimal | None
    p75_ctc: Decimal | None
    currency: str
    filters_applied: dict
