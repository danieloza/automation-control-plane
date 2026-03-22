from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal


RiskLevel = Literal["allow", "approval_required", "blocked"]
ExecutionStatus = Literal["approved", "denied", "pending_approval"]


@dataclass(slots=True)
class Organization:
    id: str
    name: str
    plan: str


@dataclass(slots=True)
class Workflow:
    id: str
    organization_id: str
    name: str
    category: str
    approval_required: bool
    monthly_limit: int


@dataclass(slots=True)
class User:
    id: str
    name: str
    organization_id: str | None
    role: Literal["platform_admin", "owner", "operator", "viewer"]
    api_key: str


@dataclass(slots=True)
class ExecutionRequest:
    workflow_id: str
    actor_id: str
    payload_summary: str
    requested_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class ExecutionDecision:
    status: ExecutionStatus
    reason: str
    request_id: str
    workflow_id: str
    organization_id: str
    requires_approval: bool
    usage_after_decision: int
    approved_by: str | None = None
    decided_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class ApprovalItem:
    id: str
    workflow_id: str
    organization_id: str
    actor_id: str
    payload_summary: str
    created_at: datetime
    status: Literal["pending", "approved", "rejected"] = "pending"
    approved_by: str | None = None
