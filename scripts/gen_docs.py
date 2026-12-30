"""Regenerates docs/DATABASE_SCHEMA.md and docs/API_DOCUMENTATION.md from the code. Run from backend/: uv run python ../scripts/gen_docs.py"""

import sys
from pathlib import Path

sys.path.insert(0, ".")
from app import models  # noqa: E402, F401
from app.db import Base  # noqa: E402
from app.main import app  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "docs"
SCHEMAS = {
    "core": "Accounts, sessions and sign-in throttling.",
    "finance": "Everything about the person's money. Every row belongs to one user and is deleted with them.",
    "knowledge": "Public information: sources, articles, events, indicators. Holds nothing personal except follow and dismiss marks.",
    "intellect": "Worldview, notes, reading, memory and companion conversations. No foreign key leads from here to the finance schema.",
}

out = ["# Database schema", "", "Generated from `backend/app/models.py` by `scripts/gen_docs.py`. PostgreSQL 16, migrations in `backend/migrations`.", ""]
for schema, what in SCHEMAS.items():
    tables = [t for t in Base.metadata.sorted_tables if t.schema == schema]
    if not tables:
        continue
    out += [f"## {schema}", "", what, ""]
    for t in tables:
        out += [f"### {schema}.{t.name}", "", "| Column | Type | Notes |", "| --- | --- | --- |"]
        for c in t.columns:
            notes = (["primary key"] if c.primary_key else []) + ([] if c.nullable or c.primary_key else ["required"]) + [f"references {f.target_fullname}{', on delete ' + f.ondelete.lower() if f.ondelete else ''}" for f in c.foreign_keys]
            out.append(f"| {c.name} | {str(c.type).lower()} | {', '.join(notes)} |")
        out.append("")
(DOCS / "DATABASE_SCHEMA.md").write_text("\n".join(out))

spec = app.openapi()
out = ["# API", "", "Generated from the running application by `scripts/gen_docs.py`. In development, interactive documentation is at `/api/docs`.", "",
       "All routes except `/api/health` and `/api/auth/*` need a session cookie. Every request that changes something must send the header `X-Requested-With: fi` from an allowed origin. Errors are `{\"detail\": \"…\"}`.", "",
       "Calculated amounts are objects: `{value, kind, how, unit}`. `kind` is `recorded`, `assumption`, `estimate` or `projection`, and `how` states the calculation.", ""]
groups: dict[str, list[str]] = {}
for path, ops in spec["paths"].items():
    for verb, op in ops.items():
        body = op.get("requestBody", {}).get("content", {})
        ref = next((v["schema"].get("$ref", "").rsplit("/", 1)[-1] for v in body.values() if "schema" in v), "")
        params = ", ".join(p["name"] for p in op.get("parameters", []) if p["in"] == "query")
        groups.setdefault(path.split("/")[2], []).append(f"| {verb.upper()} | `{path}` | {op.get('description', op.get('summary', '')).splitlines()[0]} | {params} | {ref} |")
for g, rows in groups.items():
    out += [f"## {g}", "", "| Method | Path | Purpose | Query | Body |", "| --- | --- | --- | --- | --- |", *rows, ""]
out += ["## Request bodies", ""]
for name, s in spec["components"]["schemas"].items():
    if "properties" in s and not name.startswith(("HTTP", "Validation", "Body_")):
        out += [f"**{name}**: " + ", ".join(f"`{k}`" + ("" if k in s.get("required", []) else "?") for k in s["properties"]), ""]
(DOCS / "API_DOCUMENTATION.md").write_text("\n".join(out))
