# Automation Control Plane

Backend-first MVP for governing AI and automation workflow execution.

Instead of building yet another workflow demo, this project builds the control layer around automations:

- who can run a workflow
- which plan allows which workflow category
- when human approval is required
- how monthly usage is counted
- how approvals and decisions are logged

## Why this project exists

Most automation demos stop at "the workflow runs." Real products need a layer that decides:

- can this organization run the workflow at all?
- is the workflow over its plan limit?
- should this execution be auto-approved or sent to human review?
- how do we keep an audit trail of what happened?

This MVP models that layer as a focused FastAPI backend with tenant auth, a persistent SQLite store, and a lightweight admin dashboard.

## Core capabilities

- organization and workflow registry
- entitlement and plan checks
- automatic vs manual approval routing
- usage-based execution limits
- approval queue for sensitive workflows
- execution decision logs
- tenant-scoped API key auth
- persistent SQLite-backed state
- browser dashboard for operators and owners

## Example workflows in the seed data

- `Lead Triage Agent`
- `Proposal Sender`
- `Brand Insight Report`
- `Market Watch Report`

## Quickstart

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -e .
uvicorn automation_control_plane.main:app --reload
```

Open:

- `http://127.0.0.1:8000/docs`
- `http://127.0.0.1:8000/dashboard`

## Demo API keys

- platform admin: `acp-admin-demo`
- agency owner: `acp-agency-demo`
- ops operator: `acp-ops-demo`

## API overview

- `GET /health`
- `GET /me`
- `GET /organizations`
- `GET /workflows`
- `POST /workflows/{workflow_id}/execute`
- `GET /approvals`
- `POST /approvals/{approval_id}/decision`
- `GET /executions`

## Example request

```bash
curl -X POST http://127.0.0.1:8000/workflows/wf_proposal_send/execute ^
  -H "X-API-Key: acp-agency-demo" ^
  -H "Content-Type: application/json" ^
  -d "{\"payload_summary\":\"Send proposal to ACME after legal review\"}"
```

## What this project proves

- Python backend engineering
- API and domain modeling
- workflow governance logic
- deterministic approval routing
- tenant auth and access scoping
- persistent operational state
- basic operator dashboard design
- recruiter-friendly product thinking

## Next logical upgrades

- Stripe-backed billing and plan enforcement
- real job execution adapters
- richer RBAC and audit filters
- React admin dashboard with charts
