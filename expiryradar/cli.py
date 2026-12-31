"""Command-line interface for ExpiryRadar.

Exit codes: 0 = success, 1 = user/domain error, 2 = argparse usage error,
3 = `check` found at least one EXPIRED item.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .errors import ExpiryRadarError
from .exporters import to_csv, to_html, to_json, to_markdown
from .models import CATEGORIES
from .service import Service
from .storage import Store, default_path

EXPIRY_EXIT = 3


def resolve_today() -> date:
    env = os.environ.get("EXPIRYRADAR_TODAY")
    if env:
        try:
            return date.fromisoformat(env)
        except ValueError:
            raise ExpiryRadarError(
                f"EXPIRYRADAR_TODAY must be YYYY-MM-DD, got: {env!r}")
    return date.today()


def _fmt(item, today: date) -> str:
    return (f"{item.id}  {item.expires_on}  {item.status(today):8s} "
            f"{item.days_left(today):>5d}d  {item.category:12s} {item.name}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="expiryradar",
        description="Local-first tracker for expiring documents, certificates, "
                    "domains, licenses, warranties and subscriptions.")
    p.add_argument("--version", action="version", version=f"expiryradar {__version__}")
    p.add_argument("--file", help="data file path (default: EXPIRYRADAR_FILE or ~/.expiryradar/items.json)")
    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("add", help="add an item")
    a.add_argument("name")
    a.add_argument("--expires", required=True, help="expiry date YYYY-MM-DD")
    a.add_argument("--category", default="other", choices=list(CATEGORIES))
    a.add_argument("--owner", default="")
    a.add_argument("--notes", default="")
    a.add_argument("--remind-days", type=int, default=30)
    a.add_argument("--cost", type=float, default=0.0)
    a.add_argument("--auto-renew", action="store_true")

    l = sub.add_parser("list", help="list items sorted by expiry date")
    l.add_argument("--category", choices=list(CATEGORIES))
    l.add_argument("--status", choices=["EXPIRED", "EXPIRING", "OK"])
    l.add_argument("--all", action="store_true", help="include archived items")

    s = sub.add_parser("show", help="show one item")
    s.add_argument("id")

    u = sub.add_parser("update", help="update an item")
    u.add_argument("id")
    u.add_argument("--name")
    u.add_argument("--expires")
    u.add_argument("--category", choices=list(CATEGORIES))
    u.add_argument("--owner")
    u.add_argument("--notes")
    u.add_argument("--remind-days", type=int)
    u.add_argument("--cost", type=float)

    r = sub.add_parser("remove", help="remove an item")
    r.add_argument("id")

    ar = sub.add_parser("archive", help="archive an item")
    ar.add_argument("id")
    un = sub.add_parser("unarchive", help="unarchive an item")
    un.add_argument("id")

    f = sub.add_parser("search", help="search name, category, owner and notes")
    f.add_argument("query")
    f.add_argument("--all", action="store_true")

    sub.add_parser("check", help="print alerts; exit 3 if anything is EXPIRED")
    sub.add_parser("stats", help="print statistics as JSON")

    e = sub.add_parser("export", help="export items")
    e.add_argument("--format", choices=["json", "csv", "md", "html"], default="json")
    e.add_argument("--out", help="write to this file instead of stdout")
    e.add_argument("--all", action="store_true")

    im = sub.add_parser("import", help="import items from a JSON file (all-or-nothing)")
    im.add_argument("path")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        today = resolve_today()
        store = Store(Path(args.file) if args.file else default_path())
        svc = Service(store)

        if args.command == "add":
            item = svc.add(name=args.name, expires_on=args.expires, category=args.category,
                           owner=args.owner, notes=args.notes, remind_days=args.remind_days,
                           cost=args.cost, auto_renew=args.auto_renew)
            print(f"added {_fmt(item, today)}")
        elif args.command == "list":
            items = svc.list_items(include_archived=args.all, category=args.category,
                                   status=args.status, today=today)
            if not items:
                print("no items")
            for item in items:
                print(_fmt(item, today))
        elif args.command == "show":
            item = svc.get(args.id)
            print(json.dumps({**item.to_dict(),
                              "days_left": item.days_left(today),
                              "status": item.status(today)}, indent=2, ensure_ascii=False))
        elif args.command == "update":
            fields = {"name": args.name, "expires_on": args.expires, "category": args.category,
                      "owner": args.owner, "notes": args.notes,
                      "remind_days": args.remind_days, "cost": args.cost}
            item = svc.update(args.id, **fields)
            print(f"updated {_fmt(item, today)}")
        elif args.command == "remove":
            item = svc.remove(args.id)
            print(f"removed {item.id}  {item.name}")
        elif args.command == "archive":
            item = svc.set_archived(args.id, True)
            print(f"archived {item.id}  {item.name}")
        elif args.command == "unarchive":
            item = svc.set_archived(args.id, False)
            print(f"unarchived {item.id}  {item.name}")
        elif args.command == "search":
            items = svc.search(args.query, include_archived=args.all)
            if not items:
                print("no matches")
            for item in items:
                print(_fmt(item, today))
        elif args.command == "check":
            alerts = svc.alerts(today)
            if not alerts:
                print("all clear: nothing expired or expiring within its reminder window")
                return 0
            for item in alerts:
                print(f"ALERT {_fmt(item, today)}")
            if any(i.status(today) == "EXPIRED" for i in alerts):
                return EXPIRY_EXIT
            return 0
        elif args.command == "stats":
            print(json.dumps(svc.stats(today), indent=2, ensure_ascii=False))
        elif args.command == "export":
            items = svc.list_items(include_archived=args.all, today=today)
            render = {"json": to_json, "csv": to_csv, "md": to_markdown, "html": to_html}[args.format]
            text = render(items, today)
            if args.out:
                Path(args.out).write_text(text, encoding="utf-8")
                print(f"exported {len(items)} item(s) to {args.out}")
            else:
                sys.stdout.write(text)
        elif args.command == "import":
            raw = Path(args.path).read_text(encoding="utf-8")
            try:
                rows = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ExpiryRadarError(f"import file is not valid JSON: {exc}") from exc
            count = svc.import_items(rows)
            print(f"imported {count} item(s)")
        return 0
    except ExpiryRadarError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
