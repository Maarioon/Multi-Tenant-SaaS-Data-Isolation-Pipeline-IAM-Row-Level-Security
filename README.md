# Multi-Tenant SaaS Data Isolation Pipeline with AWS IAM & Row-Level Security

> **New here? Start with the [step-by-step guide](docs/STEP-BY-STEP.md)** and the **[hands-on walkthrough](docs/WALKTHROUGH.md).** The guide walks through prerequisites, setup, building each component, deploying, verifying, troubleshooting and adapting the project to your own.

Tenant isolation enforced in the database: PostgreSQL row-level security keyed on a session variable, a connection wrapper that always sets it, and a policy linter.

![Architecture](docs/architecture.svg)

## Problem

A B2B SaaS platform with shared tables must guarantee that tenant A can never read or change tenant B's rows, even through application bugs.

## Architecture

- Every tenant table has `tenant_id`, `ENABLE` and `FORCE ROW LEVEL SECURITY`, and a policy comparing `tenant_id` with `current_setting('app.current_tenant_id')`.
- The application connects with IAM database authentication as a role that is not the table owner (so RLS applies), and a wrapper sets the tenant for each transaction with `SET LOCAL`; a missing tenant fails closed.
- `tools/rls_lint.py` scans migrations and fails the build if a tenant table lacks RLS or a policy, or if the app role could bypass RLS.

| Component | Role |
|---|---|
| `tenancy/session.py` | Tenant-scoped session wrapper that fails closed |
| `tools/rls_lint.py` | SQL linter for RLS coverage |
| `sql/001_tenant_orders.sql` | Table, RLS enablement and policy |
| `tests/` | Cross-tenant attack tests against the in-memory policy model |

## Operational challenges and how this design handles them

| Challenge | Approach |
|---|---|
| Forgotten tenant filter | Database policy filters regardless of application queries |
| Owner bypass | `FORCE ROW LEVEL SECURITY` and a non-owner, non-BYPASSRLS app role |
| Missing tenant context | `current_setting(..., true)` returns NULL so no rows match; the wrapper also raises before querying |

## Getting started

Full detail, with Windows and macOS/Linux commands, expected output and troubleshooting, is in the [step-by-step guide](docs/STEP-BY-STEP.md). The short version:

1. Install Git and Python 3.11+ (add Docker Desktop and Terraform if the guide's prerequisites list them).
2. Clone and enter the repo: `git clone https://github.com/Maarioon/Multi-Tenant-SaaS-Data-Isolation-Pipeline-IAM-Row-Level-Security.git` then `cd` into it.
3. Create and activate a virtual environment: `python -m venv .venv` then `.\.venv\Scripts\Activate.ps1` (Windows) or `source .venv/bin/activate` (macOS/Linux).
4. Install and test:

```bash
pip install -r requirements-dev.txt && python -m pytest
```

5. Continue with *Build and understand it, step by step* in the guide to run the stack, deploy and adapt it.

## How to prove it works

- `pytest` runs the cross-tenant attempts (read, update, insert with a foreign tenant id) and the linter checks.
- On Aurora: run the same attempts as the app role and expect zero rows/permission errors.

## Layout

Every tracked file and what it is for (the step-by-step guide explains each one in depth):

| Path | What it is |
|---|---|
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `requirements-dev.txt` | Python dependencies |
| `sql/001_tenant_orders.sql` | SQL: tenant_orders, tenant_isolation_policy |
| `sql/002_roles.sql` | SQL script |
| `tenancy/session.py` | Tenant-scoped data access modelled in memory; the real policy lives in sql/. |
| `tests/test_core.py` | Unit tests (5 test functions) |
| `tools/rls_lint.py` | Fail if a table with tenant_id lacks RLS, FORCE RLS or a policy. |

## License

MIT
