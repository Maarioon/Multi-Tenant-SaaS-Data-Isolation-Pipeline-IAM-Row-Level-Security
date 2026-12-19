# Hands-on walkthrough: make it impossible for one customer to read another customer's rows

In a multi-tenant SaaS product all customers' data often lives in the same tables. The worst bug you can ship is one where customer A sees customer B's orders, usually because someone forgot a `WHERE tenant_id = ...` in one query. The robust fix is to move the rule **into the database** with PostgreSQL **Row Level Security (RLS)**, so the database itself filters every query, even buggy ones. This project provides the SQL, a **linter that fails CI if a tenant table lacks RLS**, and an in-memory model of the behaviour that you can test in seconds.

Time: about 75 minutes. Python 3.11+ for the model and linter. PostgreSQL 14+ (a local Docker container is fine) to try the real policy.

---

## The idea

```
request for tenant A -> app opens a transaction -> SET LOCAL app.current_tenant_id = 'A'
every query on tenant_orders is automatically filtered:  tenant_id = current_setting('app.current_tenant_id')
```

The application role **cannot bypass** the policy (`NOBYPASSRLS`), is **not the table owner**, and signs in with **IAM database authentication** (a short-lived token, no stored password).

---

## Step 1. Tests

```powershell
git clone https://github.com/Maarioon/Multi-Tenant-SaaS-Data-Isolation-Pipeline-IAM-Row-Level-Security.git
cd Multi-Tenant-SaaS-Data-Isolation-Pipeline-IAM-Row-Level-Security
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest -q
```

## Step 2. The in-memory model (`tenancy/session.py`)

`Database.session(tenant_id)` returns a `TenantSession` bound to one tenant, and **refuses to open at all without a tenant** (it *fails closed*: no tenant means no access, never "all access"). The session mirrors the SQL policy: `select()` sees only the tenant's rows; `insert` of a row for another tenant raises `new row violates row-level security policy` (the `WITH CHECK` half of the policy); `update` touches only the tenant's own rows and cannot **move** a row to another tenant. Real run with tenant A owning row 1 and tenant B owning row 2:

```text
session("A").select()   -> [{'id': 1, 'tenant_id': 'A', 'total': 10}]
session("B").select()   -> [{'id': 2, 'tenant_id': 'B', 'total': 99}]
A inserts a row for B   -> PermissionError: new row violates row-level security policy
A updates id 2 (B's)    -> 0 rows changed          A updates id 1 -> 1 row changed
A changes id 1's tenant -> PermissionError: cannot move a row to another tenant
session(None) or ("")   -> TenantRequired: refusing to open a session without a tenant (fail closed)
```

The point of modelling it: you can write fast unit tests for isolation behaviour, then **also** prove the real SQL (Step 4).

## Step 3. The SQL (`sql/001_tenant_orders.sql`, `sql/002_roles.sql`)

```sql
ALTER TABLE tenant_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_policy ON tenant_orders
  FOR ALL
  USING      (tenant_id = current_setting('app.current_tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true));
```

- `ENABLE` turns RLS on. `FORCE` makes it apply **even to the table owner** (which otherwise bypasses it).
- `USING` filters which existing rows are visible or updatable; `WITH CHECK` restricts which rows may be written.
- `current_setting('app.current_tenant_id', true)`: the `true` means "return NULL if unset instead of an error", and `tenant_id = NULL` is never true, so **an unset tenant sees nothing**.
- The role file creates `app_user` with `LOGIN NOBYPASSRLS`, grants `rds_iam` (so on Amazon RDS it authenticates with an IAM token), and grants only `SELECT, INSERT, UPDATE, DELETE` on the table.

Per request, inside a transaction: `SET LOCAL app.current_tenant_id = 'tenant_company_abc';`. `SET LOCAL` lasts only until the transaction ends, so a pooled connection cannot leak one tenant's setting into the next request (a classic bug with plain `SET`). Take the tenant ID from the **verified** login token, never from a request parameter the user controls.

## Step 4. Prove it on a real PostgreSQL

```powershell
docker run -d --name pg -e POSTGRES_PASSWORD=labpass -p 5432:5432 postgres:16
Start-Sleep 5
Get-Content sql/001_tenant_orders.sql | docker exec -i pg psql -U postgres
# for the lab, create the role without IAM: remove the rds_iam line
(Get-Content sql/002_roles.sql | Where-Object { $_ -notmatch 'rds_iam' }) | docker exec -i pg psql -U postgres
docker exec pg psql -U postgres -c "INSERT INTO tenant_orders(tenant_id,total) VALUES ('A',10),('B',99);"
```

Now act as the app role (the superuser would bypass RLS; that is exactly why the app role exists):

```powershell
docker exec pg psql -U app_user -d postgres -c "BEGIN; SET LOCAL app.current_tenant_id='A'; SELECT * FROM tenant_orders; COMMIT;"
docker exec pg psql -U app_user -d postgres -c "SELECT * FROM tenant_orders;"
docker exec pg psql -U app_user -d postgres -c "BEGIN; SET LOCAL app.current_tenant_id='A'; INSERT INTO tenant_orders(tenant_id,total) VALUES ('B',1); COMMIT;"
```

Expected: the first shows only tenant A's row; the second (no tenant set) shows **zero rows**; the third fails with `new row violates row-level security policy for table "tenant_orders"`. (If `app_user` needs a password for local login, set one with `ALTER ROLE app_user PASSWORD '...'`, a lab-only step.) Remove the container afterwards: `docker rm -f pg`.

## Step 5. The CI linter (`tools/rls_lint.py`)

`lint_sql(sql)` finds every `CREATE TABLE` that has a `tenant_id` column and requires: `ENABLE ROW LEVEL SECURITY`, `FORCE ROW LEVEL SECURITY`, and a `CREATE POLICY` on that table; it also fails if any role is granted `BYPASSRLS`. `lint_dir("sql")` checks every `.sql` file. Real outputs:

```text
lint_dir("sql")                                    -> []     the project's own SQL is clean
a tenant table with no RLS statements at all       -> ['tenant_orders: ROW LEVEL SECURITY not enabled',
                                                       'tenant_orders: FORCE ROW LEVEL SECURITY missing (table owner would bypass policies)',
                                                       'tenant_orders: no policy defined']
same table with only ENABLE                        -> ['... FORCE ROW LEVEL SECURITY missing ...', '... no policy defined']
```

Run it in CI so a developer adding a new tenant table without RLS cannot merge. (Honest limit: it is regex-based; it cannot verify that the policy expression is *correct*, which is why the real-database test in Step 4 matters. Add a database test that tries a cross-tenant read for every table.)

## Exercises

1. Add a second table `tenant_invoices` and watch the linter fail until you add RLS and a policy.
2. Add a `tenant_admin` role that can see all tenants (a separate policy `TO tenant_admin USING (true)`), audited.
3. Write a pytest that runs the Step 4 checks against a Dockerised PostgreSQL.
4. Index `tenant_id` and compare the query plan with and without it (RLS adds a filter to every query).
5. Add IAM authentication in a real RDS instance: `aws rds generate-db-auth-token` as the password.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| App sees all tenants' rows | Connected as a superuser or the table owner, or no FORCE | Use `app_user`; keep `FORCE ROW LEVEL SECURITY` |
| App sees no rows | Tenant setting missing for the transaction | Run `SET LOCAL` inside the same transaction |
| Tenant leaks across requests | Plain `SET` on a pooled connection | Use `SET LOCAL` only |
| `role "rds_iam" does not exist` | Not on Amazon RDS or Aurora | Remove that line for local labs |
