import pathlib

import pytest

from tenancy.session import Database, TenantRequired
from tools.rls_lint import lint_dir, lint_sql

ROOT = pathlib.Path(__file__).resolve().parents[1]


def seeded():
    db = Database()
    db.rows += [{"id": 1, "tenant_id": "A", "total": 10}, {"id": 2, "tenant_id": "B", "total": 99}]
    return db


def test_tenant_cannot_read_other_tenants_rows():
    assert [r["id"] for r in seeded().session("A").select()] == [1]


def test_cross_tenant_write_attempts_fail():
    db = seeded()
    s = db.session("A")
    assert s.update(2, total=0) == 0 and db.rows[1]["total"] == 99
    with pytest.raises(PermissionError):
        s.insert({"id": 3, "tenant_id": "B", "total": 1})
    with pytest.raises(PermissionError):
        s.update(1, tenant_id="B")


def test_missing_tenant_fails_closed():
    for bad in (None, ""):
        with pytest.raises(TenantRequired):
            seeded().session(bad)


def test_repo_sql_passes_lint():
    assert lint_dir(str(ROOT / "sql")) == []


def test_linter_catches_missing_rls():
    sql = "create table orders (id int, tenant_id text);"
    assert len(lint_sql(sql)) == 3
    assert lint_sql("create table t (id int);") == []
