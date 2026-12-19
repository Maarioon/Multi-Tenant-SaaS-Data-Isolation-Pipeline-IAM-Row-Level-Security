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
