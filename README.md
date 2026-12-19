# Multi-Tenant SaaS Data Isolation Pipeline with AWS IAM & Row-Level Security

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

```bash
pip install -r requirements-dev.txt && python -m pytest
```

## How to prove it works

- `pytest` runs the cross-tenant attempts (read, update, insert with a foreign tenant id) and the linter checks.
- On Aurora: run the same attempts as the app role and expect zero rows/permission errors.

## Layout

```
src dirs   tenancy, tools
other       sql
tests/      unit tests
```

## License

MIT
