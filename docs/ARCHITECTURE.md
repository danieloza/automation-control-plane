# Architecture

## Goal

Model the control layer that sits between an automation catalog and real customer execution.

This project focuses on the product logic that answers:

- can this tenant run this workflow?
- does the current plan allow this workflow category?
- does this request need human approval?
- what usage count should be recorded?
- what audit trail should remain after the decision?

## Flow

1. The caller authenticates with a tenant-scoped API key.
2. The service resolves the user role and organization context.
3. The workflow request is evaluated against:
   - tenant scope
   - plan restrictions
   - approval requirements
   - monthly usage limits
4. The decision is written to the execution log.
5. If needed, a pending approval item is added to the approval queue.
6. Owners or platform admins can approve or reject the queued request.

## Main Components

- `src/automation_control_plane/main.py`
  FastAPI delivery layer and app factory used by tests.
- `src/automation_control_plane/services.py`
  Policy and execution decision engine.
- `src/automation_control_plane/repository.py`
  SQLite persistence for workflows, approvals, counters, and logs.
- `src/automation_control_plane/seed_data.py`
  Demo tenants, users, workflows, and plan shapes.

## Persistence Model

SQLite stores:

- organizations
- workflows
- users
- usage counters
- approvals
- execution logs

This keeps the demo deterministic while still showing persistent operational state.

## Current Tradeoffs

- API key auth is intentionally lightweight for demo speed.
- Workflow execution is modeled as a decision engine, not a real worker runtime.
- Usage counters are simple monthly totals without calendar reset jobs yet.

## Production-Oriented Next Steps

- Replace demo API keys with OAuth or signed service credentials.
- Add Redis or queue-backed asynchronous execution adapters.
- Introduce migration tooling instead of implicit schema setup.
- Add audit filters, pagination, and richer RBAC policies.
