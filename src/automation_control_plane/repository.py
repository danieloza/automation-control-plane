from __future__ import annotations

import os
import sqlite3
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from automation_control_plane.models import ApprovalItem, ExecutionDecision, Organization, User, Workflow
from automation_control_plane.seed_data import SEED_ORGANIZATIONS, SEED_USERS, SEED_WORKFLOWS


def default_db_path() -> Path:
    configured_path = os.environ.get("ACP_DB_PATH")
    if configured_path:
        return Path(configured_path).expanduser().resolve()
    return Path(__file__).resolve().parents[2] / "data" / "control_plane.db"


class SQLiteRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_if_empty()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS organizations (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    plan TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY,
                    organization_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    approval_required INTEGER NOT NULL,
                    monthly_limit INTEGER NOT NULL,
                    FOREIGN KEY (organization_id) REFERENCES organizations (id)
                );

                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    organization_id TEXT NULL,
                    role TEXT NOT NULL,
                    api_key TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS usage_counters (
                    workflow_id TEXT PRIMARY KEY,
                    monthly_usage INTEGER NOT NULL DEFAULT 0,
                    FOREIGN KEY (workflow_id) REFERENCES workflows (id)
                );

                CREATE TABLE IF NOT EXISTS approvals (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    organization_id TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    payload_summary TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    approved_by TEXT NULL,
                    FOREIGN KEY (workflow_id) REFERENCES workflows (id),
                    FOREIGN KEY (organization_id) REFERENCES organizations (id)
                );

                CREATE TABLE IF NOT EXISTS execution_logs (
                    request_id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    organization_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    requires_approval INTEGER NOT NULL,
                    usage_after_decision INTEGER NOT NULL,
                    approved_by TEXT NULL,
                    decided_at TEXT NOT NULL,
                    FOREIGN KEY (workflow_id) REFERENCES workflows (id),
                    FOREIGN KEY (organization_id) REFERENCES organizations (id)
                );
                """
            )

    def _seed_if_empty(self) -> None:
        with self._connect() as connection:
            has_orgs = connection.execute("SELECT COUNT(*) FROM organizations").fetchone()[0]
            if has_orgs:
                return

            connection.executemany(
                "INSERT INTO organizations (id, name, plan) VALUES (:id, :name, :plan)",
                [asdict(item) for item in SEED_ORGANIZATIONS],
            )
            connection.executemany(
                """
                INSERT INTO workflows
                (id, organization_id, name, category, approval_required, monthly_limit)
                VALUES (:id, :organization_id, :name, :category, :approval_required, :monthly_limit)
                """,
                [
                    {
                        **asdict(item),
                        "approval_required": int(item.approval_required),
                    }
                    for item in SEED_WORKFLOWS
                ],
            )
            connection.executemany(
                """
                INSERT INTO users (id, name, organization_id, role, api_key)
                VALUES (:id, :name, :organization_id, :role, :api_key)
                """,
                [asdict(item) for item in SEED_USERS],
            )
            connection.executemany(
                "INSERT INTO usage_counters (workflow_id, monthly_usage) VALUES (?, 0)",
                [(item.id,) for item in SEED_WORKFLOWS],
            )

    def _next_id(self, prefix: str, table: str, id_column: str) -> str:
        with self._connect() as connection:
            row = connection.execute(
                f"SELECT {id_column} FROM {table} WHERE {id_column} LIKE ? ORDER BY {id_column} DESC LIMIT 1",
                (f"{prefix}_%",),
            ).fetchone()
        if not row:
            return f"{prefix}_0001"
        current = int(str(row[id_column]).split("_")[-1])
        return f"{prefix}_{current + 1:04d}"

    def next_request_id(self) -> str:
        return self._next_id("req", "execution_logs", "request_id")

    def next_approval_id(self) -> str:
        return self._next_id("apr", "approvals", "id")

    def list_organizations(self) -> list[Organization]:
        with self._connect() as connection:
            rows = connection.execute("SELECT id, name, plan FROM organizations ORDER BY name").fetchall()
        return [Organization(**dict(row)) for row in rows]

    def get_organization(self, organization_id: str) -> Organization | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, name, plan FROM organizations WHERE id = ?",
                (organization_id,),
            ).fetchone()
        return Organization(**dict(row)) if row else None

    def list_workflows(self, organization_id: str | None = None) -> list[Workflow]:
        query = """
            SELECT id, organization_id, name, category, approval_required, monthly_limit
            FROM workflows
        """
        params: tuple[Any, ...] = ()
        if organization_id:
            query += " WHERE organization_id = ?"
            params = (organization_id,)
        query += " ORDER BY name"
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [
            Workflow(
                id=row["id"],
                organization_id=row["organization_id"],
                name=row["name"],
                category=row["category"],
                approval_required=bool(row["approval_required"]),
                monthly_limit=row["monthly_limit"],
            )
            for row in rows
        ]

    def get_workflow(self, workflow_id: str) -> Workflow | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, organization_id, name, category, approval_required, monthly_limit
                FROM workflows WHERE id = ?
                """,
                (workflow_id,),
            ).fetchone()
        if not row:
            return None
        return Workflow(
            id=row["id"],
            organization_id=row["organization_id"],
            name=row["name"],
            category=row["category"],
            approval_required=bool(row["approval_required"]),
            monthly_limit=row["monthly_limit"],
        )

    def get_user_by_api_key(self, api_key: str) -> User | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, name, organization_id, role, api_key
                FROM users WHERE api_key = ?
                """,
                (api_key,),
            ).fetchone()
        return User(**dict(row)) if row else None

    def current_usage(self, workflow_id: str) -> int:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT monthly_usage FROM usage_counters WHERE workflow_id = ?",
                (workflow_id,),
            ).fetchone()
        return row["monthly_usage"] if row else 0

    def increment_usage(self, workflow_id: str) -> int:
        with self._connect() as connection:
            connection.execute(
                "UPDATE usage_counters SET monthly_usage = monthly_usage + 1 WHERE workflow_id = ?",
                (workflow_id,),
            )
            row = connection.execute(
                "SELECT monthly_usage FROM usage_counters WHERE workflow_id = ?",
                (workflow_id,),
            ).fetchone()
        return row["monthly_usage"]

    def create_approval(self, approval: ApprovalItem) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO approvals
                (id, workflow_id, organization_id, actor_id, payload_summary, created_at, status, approved_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    approval.id,
                    approval.workflow_id,
                    approval.organization_id,
                    approval.actor_id,
                    approval.payload_summary,
                    approval.created_at.isoformat(),
                    approval.status,
                    approval.approved_by,
                ),
            )

    def get_approval(self, approval_id: str) -> ApprovalItem | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, workflow_id, organization_id, actor_id, payload_summary, created_at, status, approved_by
                FROM approvals WHERE id = ?
                """,
                (approval_id,),
            ).fetchone()
        if not row:
            return None
        return ApprovalItem(
            id=row["id"],
            workflow_id=row["workflow_id"],
            organization_id=row["organization_id"],
            actor_id=row["actor_id"],
            payload_summary=row["payload_summary"],
            created_at=datetime.fromisoformat(row["created_at"]),
            status=row["status"],
            approved_by=row["approved_by"],
        )

    def list_pending_approvals(self, organization_id: str | None = None) -> list[ApprovalItem]:
        query = """
            SELECT id, workflow_id, organization_id, actor_id, payload_summary, created_at, status, approved_by
            FROM approvals WHERE status = 'pending'
        """
        params: tuple[Any, ...] = ()
        if organization_id:
            query += " AND organization_id = ?"
            params = (organization_id,)
        query += " ORDER BY created_at DESC"
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [
            ApprovalItem(
                id=row["id"],
                workflow_id=row["workflow_id"],
                organization_id=row["organization_id"],
                actor_id=row["actor_id"],
                payload_summary=row["payload_summary"],
                created_at=datetime.fromisoformat(row["created_at"]),
                status=row["status"],
                approved_by=row["approved_by"],
            )
            for row in rows
        ]

    def update_approval(self, approval_id: str, status: str, approved_by: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE approvals SET status = ?, approved_by = ? WHERE id = ?",
                (status, approved_by, approval_id),
            )

    def add_execution_log(self, decision: ExecutionDecision) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO execution_logs
                (request_id, workflow_id, organization_id, status, reason, requires_approval, usage_after_decision, approved_by, decided_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision.request_id,
                    decision.workflow_id,
                    decision.organization_id,
                    decision.status,
                    decision.reason,
                    int(decision.requires_approval),
                    decision.usage_after_decision,
                    decision.approved_by,
                    decision.decided_at.isoformat(),
                ),
            )

    def list_recent_executions(self, organization_id: str | None = None, limit: int = 20) -> list[ExecutionDecision]:
        query = """
            SELECT request_id, workflow_id, organization_id, status, reason, requires_approval,
                   usage_after_decision, approved_by, decided_at
            FROM execution_logs
        """
        params: tuple[Any, ...] = ()
        if organization_id:
            query += " WHERE organization_id = ?"
            params = (organization_id,)
        query += " ORDER BY decided_at DESC LIMIT ?"
        params = (*params, limit)
        with self._connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [
            ExecutionDecision(
                request_id=row["request_id"],
                workflow_id=row["workflow_id"],
                organization_id=row["organization_id"],
                status=row["status"],
                reason=row["reason"],
                requires_approval=bool(row["requires_approval"]),
                usage_after_decision=row["usage_after_decision"],
                approved_by=row["approved_by"],
                decided_at=datetime.fromisoformat(row["decided_at"]),
            )
            for row in rows
        ]

    def health_snapshot(self) -> dict[str, int | str]:
        with self._connect() as connection:
            organizations = connection.execute("SELECT COUNT(*) FROM organizations").fetchone()[0]
            workflows = connection.execute("SELECT COUNT(*) FROM workflows").fetchone()[0]
            execution_logs = connection.execute("SELECT COUNT(*) FROM execution_logs").fetchone()[0]
            pending_approvals = connection.execute(
                "SELECT COUNT(*) FROM approvals WHERE status = 'pending'"
            ).fetchone()[0]
        return {
            "service": "automation-control-plane",
            "organizations": organizations,
            "workflows": workflows,
            "execution_logs": execution_logs,
            "pending_approvals": pending_approvals,
        }

repository = SQLiteRepository(default_db_path())
