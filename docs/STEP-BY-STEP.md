# Multi-Tenant SaaS Data Isolation Pipeline with AWS IAM & Row-Level Security: step-by-step guide

> Follow this document from top to bottom and you will have the whole project running on your own machine, understand every moving part, and know exactly what to change to build your own version. Commands are given for **Windows PowerShell** and for **macOS / Linux (bash)** wherever they differ.

## Contents

1. [What you are building](#what-you-are-building)
2. [Prerequisites](#prerequisites)
3. [Get the code](#get-the-code)
4. [Project map: what every file is for](#project-map-what-every-file-is-for)
5. [Set up your local environment](#set-up-your-local-environment)
6. [Build and understand it, step by step](#build-and-understand-it-step-by-step)
7. [Verify it works](#verify-it-works)
8. [How the CI pipeline protects you](#how-the-ci-pipeline-protects-you)
9. [Make it your own](#make-it-your-own)
10. [Troubleshooting](#troubleshooting)
11. [Clean up](#clean-up)
12. [Further reading](#further-reading)

## What you are building

Tenant isolation enforced in the database: PostgreSQL row-level security keyed on a session variable, a connection wrapper that always sets it, and a policy linter.

**The problem it solves.** A B2B SaaS platform with shared tables must guarantee that tenant A can never read or change tenant B's rows, even through application bugs.

![Architecture](architecture.svg)

*Figure 1: the architecture you will assemble. The same diagram, with a written walkthrough of every box and arrow, is in [architecture.md](architecture.md).*

| | |
|---|---|
| Difficulty | Beginner-friendly |
| Time to reproduce | 1 to 2 hours |
| What you need | Git, Python 3.11+ |
| Cloud cost | Nothing. Everything runs locally. |

**How much has been verified.** The unit tests pass (5 tests on the last run). Anything not listed here is a design described in the documentation rather than something measured.

## Prerequisites

Install each tool below, then run its check command. Every check should print a version number rather than an error.

| Tool | Windows (PowerShell) | macOS (Homebrew) | Check |
|---|---|---|---|
| Git | `winget install --id Git.Git -e` | `brew install git` | `git --version` |
| Python 3.12+ | `winget install --id Python.Python.3.12 -e` | `brew install python@3.12` | `python --version` |

On Linux use your package manager (`apt`, `dnf`, ...) or the vendor's download page for the same tools.

## Get the code

```bash
git clone https://github.com/Maarioon/Multi-Tenant-SaaS-Data-Isolation-Pipeline-IAM-Row-Level-Security.git
cd Multi-Tenant-SaaS-Data-Isolation-Pipeline-IAM-Row-Level-Security
```
Look around before you run anything:

```bash
ls            # macOS / Linux
dir           # Windows
```
## Project map: what every file is for

| Path | What it is |
|---|---|
| `.editorconfig` | Editor formatting rules |
| `.github/workflows/ci.yml` | GitHub Actions pipeline (lint, test, validate on every push and pull request) |
| `.gitignore` | Files Git must never track (virtualenvs, state, secrets) |
| `LICENSE` | MIT license |
| `README.md` | Project overview |
| `conftest.py` | pytest configuration so tests can import the project from the repo root |
| `docs/architecture.md` | Documentation |
| `docs/architecture.svg` | Architecture diagram (vector) |
| `requirements-dev.txt` | Python dependencies |
| `sql/001_tenant_orders.sql` | SQL: tenant_orders, tenant_isolation_policy |
| `sql/002_roles.sql` | SQL script |
| `tenancy/__init__.py` | Package marker |
| `tenancy/session.py` | Tenant-scoped data access modelled in memory; the real policy lives in sql/. |
| `tests/__init__.py` | Package marker |
| `tests/test_core.py` | Unit tests (5 test functions) |
| `tools/__init__.py` | Package marker |
| `tools/rls_lint.py` | Fail if a table with tenant_id lacks RLS, FORCE RLS or a policy. |

## Set up your local environment

**Step 1. Create an isolated Python environment** so this project's packages do not mix with anything else on your machine.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If PowerShell refuses to run the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```
Your prompt now starts with `(.venv)`. Everything you install from here stays inside this folder.

**Step 2. Install the dependencies.**

```bash
pip install -r requirements-dev.txt
```
`requirements-dev.txt` lists exactly what is needed:

```text
pytest>=8
```
**Step 3. Run the tests.** This is the quickest way to prove your environment is correct.

```bash
python -m pytest -v
```
What you should see: every test line ending in `PASSED`, and a final summary like:

```text
5 passed, 1 warning in 0.05s
```
## Build and understand it, step by step

This is the heart of the guide. Each step explains **what** you are building, **why** it is designed that way, and shows the real code from this repository so you can copy the approach for your own project.

### Step 1. Every tenant table has tenant_id, ENABLE and FORCE ROW LEVEL SECURITY, and a policy...

**What and why.** Every tenant table has `tenant_id`, `ENABLE` and `FORCE ROW LEVEL SECURITY`, and a policy comparing `tenant_id` with `current_setting('app.current_tenant_id')`.

**Status of this step.** This repository documents the step as part of the design, but does not ship a separate source file for it. To build it yourself: write the smallest module or script that does exactly this one job, give it a unit test in `tests/` that fails first, then connect it to the neighbouring steps using the data shapes shown in the surrounding code.

### Step 2. The application connects with IAM database authentication as a role that is not the...

**What and why.** The application connects with IAM database authentication as a role that is not the table owner (so RLS applies), and a wrapper sets the tenant for each transaction with `SET LOCAL`; a missing tenant fails closed.

**Status of this step.** This repository documents the step as part of the design, but does not ship a separate source file for it. To build it yourself: write the smallest module or script that does exactly this one job, give it a unit test in `tests/` that fails first, then connect it to the neighbouring steps using the data shapes shown in the surrounding code.

### Step 3. tools/rls_lint.py scans migrations and fails the build if a tenant table lacks RLS or...

**What and why.** `tools/rls_lint.py` scans migrations and fails the build if a tenant table lacks RLS or a policy, or if the app role could bypass RLS.

**Files for this step:** `tools/rls_lint.py`

`tools/rls_lint.py` explained: Fail if a table with tenant_id lacks RLS, FORCE RLS or a policy.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `lint_sql` | def | `(sql: str) -> list[str]` | see source |
| `lint_dir` | def | `(path: str) -> list[str]` | see source |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `lint_sql` (line 10)
  - **Takes** `sql` (`str`)
  - **Decides on** `re.search('\\bbypassrls\\b', low) and (not re.search('nobypassrls', low))`; `'tenant_id' not in body.lower()`; `not re.search(f'alter\\s+table\\s+{re.escape(name)}\\s+enable\\s+row\\s+level\\s`; `not re.search(f'alter\\s+table\\s+{re.escape(name)}\\s+force\\s+row\\s+level\\s+`
  - **Calls** `findall`, `search`, `escape`
  - **Returns** `problems`
- `lint_dir` (line 27)
  - **Takes** `path` (`str`)
  - **Calls** `glob`, `Path`, `lint_sql`, `read_text`
  - **Returns** `out`

<details>
<summary><code>tools/rls_lint.py</code> (31 lines) &mdash; click to read the full file</summary>

```python
"""Fail if a table with tenant_id lacks RLS, FORCE RLS or a policy."""
from __future__ import annotations

import pathlib
import re

CREATE = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?([\w.]+)\s*\((.*?)\);", re.I | re.S)


def lint_sql(sql: str) -> list[str]:
    problems = []
    low = sql.lower()
    for name, body in CREATE.findall(sql):
        if "tenant_id" not in body.lower():
            continue
        if not re.search(rf"alter\s+table\s+{re.escape(name)}\s+enable\s+row\s+level\s+security", low):
            problems.append(f"{name}: ROW LEVEL SECURITY not enabled")
        if not re.search(rf"alter\s+table\s+{re.escape(name)}\s+force\s+row\s+level\s+security", low):
            problems.append(f"{name}: FORCE ROW LEVEL SECURITY missing (table owner would bypass policies)")
        if not re.search(rf"create\s+policy\s+\w+\s+on\s+{re.escape(name)}", low):
            problems.append(f"{name}: no policy defined")
    if re.search(r"\bbypassrls\b", low) and not re.search(r"nobypassrls", low):
        problems.append("a role is granted BYPASSRLS")
    return problems


def lint_dir(path: str) -> list[str]:
    out = []
    for f in sorted(pathlib.Path(path).glob("*.sql")):
        out += [f"{f.name}: {p}" for p in lint_sql(f.read_text())]
    return out
```

</details>

**Checkpoint 3.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### Step 4. Supporting files that wire the pieces together

**What and why.** Supporting files that wire the pieces together

**Files for this step:** `sql/001_tenant_orders.sql`, `sql/002_roles.sql`, `tenancy/session.py`

<details>
<summary><code>sql/001_tenant_orders.sql</code> (13 lines) &mdash; click to read the full file</summary>

```sql
CREATE TABLE IF NOT EXISTS tenant_orders (
  id bigserial PRIMARY KEY,
  tenant_id text NOT NULL,
  total numeric(12,2) NOT NULL
);

ALTER TABLE tenant_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation_policy ON tenant_orders
  FOR ALL
  USING (tenant_id = current_setting('app.current_tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.current_tenant_id', true));
```

</details>

<details>
<summary><code>sql/002_roles.sql</code> (7 lines) &mdash; click to read the full file</summary>

```sql
-- Application role: IAM database authentication, not the table owner, cannot bypass RLS.
CREATE ROLE app_user LOGIN NOBYPASSRLS;
GRANT rds_iam TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON tenant_orders TO app_user;

-- Per request (inside a transaction):
--   SET LOCAL app.current_tenant_id = 'tenant_company_abc';
```

</details>

`tenancy/session.py` explained: Tenant-scoped data access modelled in memory; the real policy lives in sql/.

| Name | Kind | Signature | Notes |
|---|---|---|---|
| `TenantRequired` | class | `(RuntimeError)` | see source |
| `Database` | class | `` | Methods: `session` |
| `TenantSession` | class | `` | Mirrors: USING (tenant_id = current_setting('app.current_tenant_id')) WITH CHECK (same). Methods: `select`, `insert`, `update` |

**Reading guide.** Read the code in this order; each entry says what the function takes, what it decides, what it calls and what it gives back, so you can follow the logic before reading the lines.

- `Database.__init__` (line 10)
  - **Updates state** `self.rows`
- `Database.session` (line 13)
  - **Takes** `tenant_id` (`str | None`)
  - **Decides on** `not tenant_id`
  - **Calls** `TenantSession`, `TenantRequired`
  - **Returns** `TenantSession(self, tenant_id)`
  - **Raises** `TenantRequired('refusing to open a session without a tenant (fail closed)')`
- `TenantSession.__init__` (line 22)
  - **Takes** `db` (`Database`), `tenant` (`str`)
- `TenantSession.select` (line 25)
  - **Returns** `[r for r in self.db.rows if r['tenant_id'] == self.tenant]`
- `TenantSession.insert` (line 28)
  - **Takes** `row` (`dict`)
  - **Decides on** `row.get('tenant_id') != self.tenant`
  - **Calls** `PermissionError`
  - **Raises** `PermissionError('new row violates row-level security policy')`
- `TenantSession.update` (line 33)
  - **Takes** `row_id` (`int`)
  - **Decides on** `r['id'] == row_id and r['tenant_id'] == self.tenant`; `changes.get('tenant_id', self.tenant) != self.tenant`
  - **Calls** `update`, `PermissionError`
  - **Returns** `n`
  - **Raises** `PermissionError('cannot move a row to another tenant')`

<details>
<summary><code>tenancy/session.py</code> (41 lines) &mdash; click to read the full file</summary>

```python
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
```

</details>

**Checkpoint 4.** Run `python -m pytest -v` again; the tests that exercise these files must still pass. If a test fails, the failure message names the exact function and the expected value.

### SQL

`sql/001_tenant_orders.sql` (SQL: tenant_orders, tenant_isolation_policy). Run it against your database with `psql -f sql/001_tenant_orders.sql` (PostgreSQL) or paste it into your SQL client.

`sql/002_roles.sql` (SQL script). Run it against your database with `psql -f sql/002_roles.sql` (PostgreSQL) or paste it into your SQL client.

## Verify it works

The tests are the executable specification of the behaviour. Run them all, then one file or one test while you work:

```bash
python -m pytest -v
python -m pytest tests/ -k <word-in-test-name> -v
```
| Test file | Test | What it proves |
|---|---|---|
| `tests/test_core.py` | `test_tenant_cannot_read_other_tenants_rows` | Tenant cannot read other tenants rows. |
| `tests/test_core.py` | `test_cross_tenant_write_attempts_fail` | Cross tenant write attempts fail. |
| `tests/test_core.py` | `test_missing_tenant_fails_closed` | Missing tenant fails closed. |
| `tests/test_core.py` | `test_repo_sql_passes_lint` | Repo sql passes lint. |
| `tests/test_core.py` | `test_linter_catches_missing_rls` | Linter catches missing rls. |

To see that a test genuinely protects behaviour, break the code on purpose (for example change a threshold constant), run the tests, watch the matching test fail with a clear message, then undo the change.

**Further checks suggested by the project:**

- `pytest` runs the cross-tenant attempts (read, update, insert with a foreign tenant id) and the linter checks.
- On Aurora: run the same attempts as the app role and expect zero rows/permission errors.

## How the CI pipeline protects you

`.github/workflows/ci.yml` runs automatically on every push and pull request on GitHub, so nobody can merge code that breaks the checks. Its steps, in order:


Open the **Actions** tab of your fork to watch it run. A red cross means a step failed; click it to read the log, fix the cause locally with the same command, and push again.

<details>
<summary><code>.github/workflows/ci.yml</code> (18 lines) &mdash; click to read the full file</summary>

```yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: python -m pytest -q
```

</details>

## Make it your own

Follow this checklist to turn the project into your own, not a copy of mine:

1. **Fork or copy.** Click *Fork* on GitHub (or `git clone` then delete `.git` and run `git init`) so history starts clean.
2. **Rename identifiers.** Search for the project's resource and package names and replace them with yours: `git grep -n "<old-name>"`.
3. **Swap the inputs.** Replace sample data and config values with your own sources, keeping the data shapes the tests expect.
4. **Change one behaviour at a time.** Write or edit a test first, watch it fail, change the code until it passes.
5. **Keep the tests green.** They are your safety net when you change thresholds, schemas or rules.
6. **Update the diagram** in `docs/architecture.svg` and the notes in `docs/architecture.md` whenever the design changes, so the documentation stays true.
7. **Never commit secrets or account IDs.** Use environment variables or a secret manager; `.gitignore` already excludes common secret files.

### Design decisions you should understand before changing anything

| Challenge | Approach |
|---|---|
| Forgotten tenant filter | Database policy filters regardless of application queries |
| Owner bypass | `FORCE ROW LEVEL SECURITY` and a non-owner, non-BYPASSRLS app role |
| Missing tenant context | `current_setting(..., true)` returns NULL so no rows match; the wrapper also raises before querying |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `python` is not recognized | Python not on PATH | Reinstall and tick *Add python.exe to PATH*; or use `py` on Windows |
| `ModuleNotFoundError` when running tests | Virtual environment not active or dependencies not installed | Activate `.venv`, then re-run the install command |
| PowerShell: *running scripts is disabled* | Execution policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pytest` collects 0 tests | Wrong directory | Run it from the repository root, where `conftest.py` lives |

## Clean up

Leave the Python environment with `deactivate` and delete the `.venv` folder when you no longer need it.

## Further reading

- [pytest documentation](https://docs.pytest.org/)
- [AWS documentation](https://docs.aws.amazon.com/)
- [GitHub Actions documentation](https://docs.github.com/actions)

- Architecture write-up for this repo: [architecture.md](architecture.md)

