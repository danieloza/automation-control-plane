# Case Study

## Problem

Automation products are usually demoed at the workflow layer:

- an inbound trigger happens
- an LLM or script runs
- something useful comes out

That is the easy part.

What is usually missing is the control layer around the workflow:

- Who can run it?
- Which tenant plan allows it?
- When does it require human approval?
- What happens when usage limits are reached?
- How do you keep a durable audit trail?

Without that layer, automation looks impressive in demos but becomes risky in real SaaS products.

## Solution

This project implements a small automation control plane in Python using FastAPI and SQLite.

The system exposes workflows through an API, resolves tenant scope from API keys, evaluates plan restrictions, routes sensitive executions into a manual approval queue, increments usage counters, and records each decision in an execution log.

## Architecture Choices

### Deterministic decision engine

The approval and entitlement rules live in backend service code, not in prompts. That keeps the control path explicit and testable.

### Persistent state

Approvals, usage counters, and execution logs are stored in SQLite so the demo still behaves like a stateful operational service rather than a stateless mock.

### Multi-tenant scoping

Users and workflows are linked to organizations. Non-admin users can only act within their own tenant scope.

### App factory for testability

The FastAPI app can be instantiated with an injected repository, which keeps API-level tests isolated and deterministic.

## What It Demonstrates

- backend domain modeling
- workflow governance
- plan and entitlement enforcement
- audit-friendly decision trails
- testable service boundaries
- product thinking around AI and automation operations

## What I Would Add Next

- stronger auth than demo API keys
- queue-backed execution adapters
- schema migration tooling
- usage reset jobs and billing integration
- richer RBAC, pagination, and audit filtering
