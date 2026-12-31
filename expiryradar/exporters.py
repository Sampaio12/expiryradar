"""Exporters: JSON, CSV (formula-injection safe), Markdown and HTML (escaped)."""

from __future__ import annotations

import csv
import html
import io
import json
from datetime import date

from .models import Item

FIELDS = ["id", "name", "category", "expires_on", "days_left", "status",
          "owner", "remind_days", "cost", "auto_renew", "notes"]


def _row(item: Item, today: date) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "expires_on": item.expires_on,
        "days_left": item.days_left(today),
        "status": item.status(today),
        "owner": item.owner,
        "remind_days": item.remind_days,
        "cost": f"{item.cost:.2f}",
        "auto_renew": "yes" if item.auto_renew else "no",
        "notes": item.notes,
    }


def _neutralize_formula(value: str) -> str:
    """Prefix spreadsheet formula starters so exports cannot inject formulas."""
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def to_json(items: list[Item], today: date) -> str:
    return json.dumps([_row(i, today) for i in items], indent=2, ensure_ascii=False) + "\n"


def to_csv(items: list[Item], today: date) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS)
    writer.writeheader()
    for item in items:
        row = _row(item, today)
        writer.writerow({k: _neutralize_formula(str(v)) for k, v in row.items()})
    return buf.getvalue()


def to_markdown(items: list[Item], today: date) -> str:
    lines = [
        "# ExpiryRadar export",
        "",
        f"Generated for {today.isoformat()} — {len(items)} item(s).",
        "",
        "| Name | Category | Expires | Days left | Status | Owner | Cost |",
        "|---|---|---|---:|---|---|---:|",
    ]
    for item in items:
        row = _row(item, today)
        name = str(row["name"]).replace("|", "\\|")
        owner = str(row["owner"]).replace("|", "\\|")
        lines.append(
            f"| {name} | {row['category']} | {row['expires_on']} | {row['days_left']} "
            f"| {row['status']} | {owner} | {row['cost']} |"
        )
    return "\n".join(lines) + "\n"


def to_html(items: list[Item], today: date) -> str:
    rows = []
    for item in items:
        row = _row(item, today)
        cells = "".join(f"<td>{html.escape(str(row[k]))}</td>" for k in
                        ["name", "category", "expires_on", "days_left", "status", "owner", "cost"])
        rows.append(f"    <tr>{cells}</tr>")
    body = "\n".join(rows)
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head><meta charset=\"utf-8\">"
        "<title>ExpiryRadar export</title></head>\n<body>\n"
        f"<h1>ExpiryRadar export — {html.escape(today.isoformat())}</h1>\n"
        f"<p>{len(items)} item(s)</p>\n<table>\n  <thead><tr><th>Name</th><th>Category</th>"
        "<th>Expires</th><th>Days left</th><th>Status</th><th>Owner</th><th>Cost</th></tr></thead>\n"
        f"  <tbody>\n{body}\n  </tbody>\n</table>\n</body>\n</html>\n"
    )
