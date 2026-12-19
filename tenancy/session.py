"""Tenant-scoped data access modelled in memory; the real policy lives in sql/."""
from __future__ import annotations


class TenantRequired(RuntimeError):
    pass


class Database:
    def __init__(self):
        self.rows: list[dict] = []

    def session(self, tenant_id: str | None) -> "TenantSession":
        if not tenant_id:
            raise TenantRequired("refusing to open a session without a tenant (fail closed)")
        return TenantSession(self, tenant_id)


class TenantSession:
    """Mirrors: USING (tenant_id = current_setting('app.current_tenant_id')) WITH CHECK (same)."""

    def __init__(self, db: Database, tenant: str):
        self.db, self.tenant = db, tenant

    def select(self) -> list[dict]:
        return [r for r in self.db.rows if r["tenant_id"] == self.tenant]

    def insert(self, row: dict) -> None:
        if row.get("tenant_id") != self.tenant:
            raise PermissionError("new row violates row-level security policy")
        self.db.rows.append(dict(row))

    def update(self, row_id: int, **changes) -> int:
        n = 0
        for r in self.db.rows:
            if r["id"] == row_id and r["tenant_id"] == self.tenant:
                if changes.get("tenant_id", self.tenant) != self.tenant:
                    raise PermissionError("cannot move a row to another tenant")
                r.update(changes)
                n += 1
        return n
