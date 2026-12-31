"""Business logic: CRUD, search, alerts and statistics."""

from __future__ import annotations

from datetime import date, timedelta

from .errors import NotFoundError, ValidationError
from .models import Item
from .storage import Store


class Service:
    def __init__(self, store: Store) -> None:
        self.store = store

    # -- CRUD ---------------------------------------------------------
    def add(self, **fields) -> Item:
        items = self.store.load()
        item = Item(**fields)
        if any(i.id == item.id for i in items):
            raise ValidationError(f"an item with id {item.id} already exists")
        items.append(item)
        self.store.save(items)
        return item

    def get(self, item_id: str) -> Item:
        for item in self.store.load():
            if item.id == item_id:
                return item
        raise NotFoundError(f"no item with id {item_id}")

    def list_items(self, include_archived: bool = False, category: str | None = None,
                   status: str | None = None, today: date | None = None) -> list[Item]:
        today = today or date.today()
        out = []
        for item in self.store.load():
            if item.archived and not include_archived:
                continue
            if category and item.category != category:
                continue
            if status and item.status(today) != status:
                continue
            out.append(item)
        out.sort(key=lambda i: (i.expiry_date, i.name.lower()))
        return out

    def update(self, item_id: str, **fields) -> Item:
        items = self.store.load()
        for idx, item in enumerate(items):
            if item.id == item_id:
                data = item.to_dict()
                data.update({k: v for k, v in fields.items() if v is not None})
                data["id"] = item.id
                updated = Item.from_dict(data)
                items[idx] = updated
                self.store.save(items)
                return updated
        raise NotFoundError(f"no item with id {item_id}")

    def remove(self, item_id: str) -> Item:
        items = self.store.load()
        for idx, item in enumerate(items):
            if item.id == item_id:
                removed = items.pop(idx)
                self.store.save(items)
                return removed
        raise NotFoundError(f"no item with id {item_id}")

    def set_archived(self, item_id: str, archived: bool) -> Item:
        return self.update(item_id, archived=archived)

    def search(self, query: str, include_archived: bool = False) -> list[Item]:
        q = (query or "").strip().lower()
        if not q:
            raise ValidationError("search query must not be empty")
        results = []
        for item in self.store.load():
            if item.archived and not include_archived:
                continue
            haystack = " ".join([item.name, item.category, item.owner, item.notes]).lower()
            if q in haystack:
                results.append(item)
        results.sort(key=lambda i: (i.expiry_date, i.name.lower()))
        return results

    # -- Alerts & stats ----------------------------------------------
    def alerts(self, today: date | None = None) -> list[Item]:
        today = today or date.today()
        return [i for i in self.list_items(today=today)
                if i.status(today) in ("EXPIRED", "EXPIRING")]

    def stats(self, today: date | None = None) -> dict:
        today = today or date.today()
        active = self.list_items(today=today)
        by_status = {"EXPIRED": 0, "EXPIRING": 0, "OK": 0}
        by_category: dict[str, int] = {}
        next_30 = next_90 = 0
        total_cost = 0.0
        for item in active:
            by_status[item.status(today)] += 1
            by_category[item.category] = by_category.get(item.category, 0) + 1
            left = item.days_left(today)
            if 0 <= left <= 30:
                next_30 += 1
            if 0 <= left <= 90:
                next_90 += 1
            total_cost += item.cost
        archived = sum(1 for i in self.store.load() if i.archived)
        return {
            "total_active": len(active),
            "archived": archived,
            "by_status": by_status,
            "by_category": dict(sorted(by_category.items())),
            "expiring_next_30_days": next_30,
            "expiring_next_90_days": next_90,
            "total_cost": round(total_cost, 2),
            "today": today.isoformat(),
        }

    def import_items(self, rows: list[dict]) -> int:
        """All-or-nothing import: validate everything before saving anything."""
        if not isinstance(rows, list):
            raise ValidationError("import payload must be a JSON list of items")
        existing = self.store.load()
        existing_ids = {i.id for i in existing}
        new_items: list[Item] = []
        batch_ids: set[str] = set()
        for row in rows:
            item = Item.from_dict(row)
            if item.id in existing_ids or item.id in batch_ids:
                raise ValidationError(f"import aborted: duplicate id {item.id}")
            batch_ids.add(item.id)
            new_items.append(item)
        self.store.save(existing + new_items)
        return len(new_items)

    def due_between(self, start: date, days: int) -> list[Item]:
        if days < 0:
            raise ValidationError("days must be >= 0")
        end = start + timedelta(days=days)
        return [i for i in self.list_items(today=start) if start <= i.expiry_date <= end]
