from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse

from automation_control_plane.repository import SQLiteRepository, repository as default_repository
from automation_control_plane.schemas import (
    ApprovalDecisionIn,
    ApprovalItemOut,
    ExecutionDecisionOut,
    ExecutionRequestIn,
    HealthOut,
    OrganizationOut,
    UserOut,
    WorkflowOut,
)
from automation_control_plane.services import AuthContext, ControlPlaneService


dashboard_path = Path(__file__).with_name("dashboard.html")


def get_repository(request: Request) -> SQLiteRepository:
    return request.app.state.repository


def get_service(request: Request) -> ControlPlaneService:
    return request.app.state.service


def get_current_auth(
    request: Request,
    x_api_key: str | None = Header(default=None),
) -> AuthContext:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key header.")
    repository = request.app.state.repository
    service = request.app.state.service
    user = repository.get_user_by_api_key(x_api_key)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid API key.")
    return service.build_auth_context(user)


def create_app(repo: SQLiteRepository | None = None) -> FastAPI:
    app = FastAPI(
        title="Automation Control Plane",
        version="0.2.0",
        description="Backend-first MVP for governing AI and automation workflow execution.",
    )
    app.state.repository = repo or default_repository
    app.state.service = ControlPlaneService(app.state.repository)

    @app.get("/", response_class=HTMLResponse)
    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard():
        return dashboard_path.read_text(encoding="utf-8")

    @app.get("/health", response_model=HealthOut)
    def health(service: ControlPlaneService = Depends(get_service)):
        return service.health_snapshot()

    @app.get("/me", response_model=UserOut)
    def me(auth: AuthContext = Depends(get_current_auth)):
        return {
            "id": auth.user_id,
            "name": auth.name,
            "organization_id": auth.organization_id,
            "role": auth.role,
        }

    @app.get("/organizations", response_model=list[OrganizationOut])
    def list_organizations(
        auth: AuthContext = Depends(get_current_auth),
        service: ControlPlaneService = Depends(get_service),
    ):
        return service.list_organizations(auth)

    @app.get("/workflows", response_model=list[WorkflowOut])
    def list_workflows(
        auth: AuthContext = Depends(get_current_auth),
        service: ControlPlaneService = Depends(get_service),
    ):
        items = []
        for workflow in service.list_workflows(auth):
            items.append(
                WorkflowOut(
                    **asdict(workflow),
                    monthly_usage=service.current_usage(workflow.id),
                )
            )
        return items

    @app.post("/workflows/{workflow_id}/execute", response_model=ExecutionDecisionOut)
    def execute_workflow(
        workflow_id: str,
        payload: ExecutionRequestIn,
        auth: AuthContext = Depends(get_current_auth),
        service: ControlPlaneService = Depends(get_service),
    ):
        try:
            return service.request_execution(
                auth=auth,
                workflow_id=workflow_id,
                payload_summary=payload.payload_summary,
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Workflow not found.") from None
        except PermissionError:
            raise HTTPException(
                status_code=403,
                detail="Workflow is outside your tenant scope.",
            ) from None

    @app.get("/approvals", response_model=list[ApprovalItemOut])
    def list_approvals(
        auth: AuthContext = Depends(get_current_auth),
        service: ControlPlaneService = Depends(get_service),
    ):
        return service.list_pending_approvals(auth)

    @app.post("/approvals/{approval_id}/decision", response_model=ExecutionDecisionOut)
    def review_approval(
        approval_id: str,
        payload: ApprovalDecisionIn,
        auth: AuthContext = Depends(get_current_auth),
        service: ControlPlaneService = Depends(get_service),
    ):
        try:
            return service.decide_approval(
                auth=auth,
                approval_id=approval_id,
                approve=payload.approve,
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Approval item not found.") from None
        except PermissionError as exc:
            message = str(exc)
            if message == "approval_role_forbidden":
                raise HTTPException(
                    status_code=403,
                    detail="Your role cannot review approvals.",
                ) from None
            raise HTTPException(
                status_code=403,
                detail="Approval is outside your tenant scope.",
            ) from None

    @app.get("/executions", response_model=list[ExecutionDecisionOut])
    def list_executions(
        auth: AuthContext = Depends(get_current_auth),
        service: ControlPlaneService = Depends(get_service),
    ):
        return service.list_recent_executions(auth)

    return app


app = create_app()
