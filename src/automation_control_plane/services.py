from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from automation_control_plane.models import ApprovalItem, ExecutionDecision, User
from automation_control_plane.repository import SQLiteRepository


PLAN_RULES = {
    "starter": {"blocked_categories": {"analytics"}, "approval_on_overage": True},
    "growth": {"blocked_categories": set(), "approval_on_overage": True},
}


@dataclass(slots=True)
class AuthContext:
    user_id: str
    name: str
    role: str
    organization_id: str | None

    @property
    def is_platform_admin(self) -> bool:
        return self.role == "platform_admin"


class ControlPlaneService:
    def __init__(self, repo: SQLiteRepository) -> None:
        self.repo = repo

    def build_auth_context(self, user: User) -> AuthContext:
        return AuthContext(
            user_id=user.id,
            name=user.name,
            role=user.role,
            organization_id=user.organization_id,
        )

    def list_organizations(self, auth: AuthContext):
        if auth.is_platform_admin:
            return self.repo.list_organizations()
        organization = self.repo.get_organization(auth.organization_id)
        return [organization] if organization else []

    def list_workflows(self, auth: AuthContext):
        if auth.is_platform_admin:
            return self.repo.list_workflows()
        return self.repo.list_workflows(auth.organization_id)

    def current_usage(self, workflow_id: str) -> int:
        return self.repo.current_usage(workflow_id)

    def list_recent_executions(self, auth: AuthContext, limit: int = 20):
        if auth.is_platform_admin:
            return self.repo.list_recent_executions(limit=limit)
        return self.repo.list_recent_executions(organization_id=auth.organization_id, limit=limit)

    def list_pending_approvals(self, auth: AuthContext):
        if auth.is_platform_admin:
            return self.repo.list_pending_approvals()
        return self.repo.list_pending_approvals(auth.organization_id)

    def request_execution(self, auth: AuthContext, workflow_id: str, payload_summary: str) -> ExecutionDecision:
        workflow = self.repo.get_workflow(workflow_id)
        if workflow is None:
            raise KeyError("workflow_not_found")
        if not auth.is_platform_admin and workflow.organization_id != auth.organization_id:
            raise PermissionError("workflow_scope_forbidden")

        org = self.repo.get_organization(workflow.organization_id)
        if org is None:
            raise KeyError("organization_not_found")

        rules = PLAN_RULES[org.plan]
        request_id = self.repo.next_request_id()
        current_usage = self.repo.current_usage(workflow_id)

        if workflow.category in rules["blocked_categories"]:
            decision = ExecutionDecision(
                status="denied",
                reason=f"{org.plan} plan cannot run {workflow.category} workflows.",
                request_id=request_id,
                workflow_id=workflow_id,
                organization_id=org.id,
                requires_approval=False,
                usage_after_decision=current_usage,
            )
            self.repo.add_execution_log(decision)
            return decision

        if workflow.approval_required:
            approval = ApprovalItem(
                id=self.repo.next_approval_id(),
                workflow_id=workflow.id,
                organization_id=org.id,
                actor_id=auth.user_id,
                payload_summary=payload_summary,
                created_at=datetime.now(UTC),
            )
            self.repo.create_approval(approval)
            decision = ExecutionDecision(
                status="pending_approval",
                reason="Workflow requires human approval before execution.",
                request_id=request_id,
                workflow_id=workflow_id,
                organization_id=org.id,
                requires_approval=True,
                usage_after_decision=current_usage,
            )
            self.repo.add_execution_log(decision)
            return decision

        if current_usage >= workflow.monthly_limit:
            if rules["approval_on_overage"]:
                approval = ApprovalItem(
                    id=self.repo.next_approval_id(),
                    workflow_id=workflow.id,
                    organization_id=org.id,
                    actor_id=auth.user_id,
                    payload_summary=f"Overage execution requested: {payload_summary}",
                    created_at=datetime.now(UTC),
                )
                self.repo.create_approval(approval)
                decision = ExecutionDecision(
                    status="pending_approval",
                    reason="Monthly execution limit reached. Manual approval required for overage.",
                    request_id=request_id,
                    workflow_id=workflow_id,
                    organization_id=org.id,
                    requires_approval=True,
                    usage_after_decision=current_usage,
                )
                self.repo.add_execution_log(decision)
                return decision

            decision = ExecutionDecision(
                status="denied",
                reason="Monthly execution limit reached.",
                request_id=request_id,
                workflow_id=workflow_id,
                organization_id=org.id,
                requires_approval=False,
                usage_after_decision=current_usage,
            )
            self.repo.add_execution_log(decision)
            return decision

        updated_usage = self.repo.increment_usage(workflow_id)
        decision = ExecutionDecision(
            status="approved",
            reason="Execution approved automatically.",
            request_id=request_id,
            workflow_id=workflow_id,
            organization_id=org.id,
            requires_approval=False,
            usage_after_decision=updated_usage,
        )
        self.repo.add_execution_log(decision)
        return decision

    def decide_approval(self, auth: AuthContext, approval_id: str, approve: bool):
        if auth.role not in {"platform_admin", "owner"}:
            raise PermissionError("approval_role_forbidden")

        approval = self.repo.get_approval(approval_id)
        if approval is None:
            raise KeyError("approval_not_found")
        if not auth.is_platform_admin and approval.organization_id != auth.organization_id:
            raise PermissionError("approval_scope_forbidden")

        self.repo.update_approval(
            approval_id=approval_id,
            status="approved" if approve else "rejected",
            approved_by=auth.user_id,
        )

        current_usage = self.repo.current_usage(approval.workflow_id)
        if approve:
            current_usage = self.repo.increment_usage(approval.workflow_id)

        decision = ExecutionDecision(
            status="approved" if approve else "denied",
            reason="Manual approval granted." if approve else "Manual approval rejected.",
            request_id=f"{approval.id}_decision",
            workflow_id=approval.workflow_id,
            organization_id=approval.organization_id,
            requires_approval=True,
            usage_after_decision=current_usage,
            approved_by=auth.user_id,
            decided_at=datetime.now(UTC),
        )
        self.repo.add_execution_log(decision)
        return decision

    def health_snapshot(self):
        return self.repo.health_snapshot()
