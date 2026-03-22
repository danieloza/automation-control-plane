from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class OrganizationOut(BaseModel):
    id: str
    name: str
    plan: str


class WorkflowOut(BaseModel):
    id: str
    organization_id: str
    name: str
    category: str
    approval_required: bool
    monthly_limit: int
    monthly_usage: int


class ExecutionRequestIn(BaseModel):
    payload_summary: str = Field(min_length=4, max_length=240)


class ExecutionDecisionOut(BaseModel):
    request_id: str
    workflow_id: str
    organization_id: str
    status: str
    reason: str
    requires_approval: bool
    usage_after_decision: int
    approved_by: str | None = None
    decided_at: datetime


class ApprovalItemOut(BaseModel):
    id: str
    workflow_id: str
    organization_id: str
    actor_id: str
    payload_summary: str
    created_at: datetime
    status: str
    approved_by: str | None = None


class ApprovalDecisionIn(BaseModel):
    reviewer_id: str = Field(min_length=2)
    approve: bool = True


class HealthOut(BaseModel):
    service: str
    organizations: int
    workflows: int
    execution_logs: int
    pending_approvals: int


class UserOut(BaseModel):
    id: str
    name: str
    organization_id: str | None = None
    role: str
