"""Data model and validation for tracked expiry items."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field, asdict
from datetime import date

from .errors import ValidationError

CATEGORIES = (
    "document",
    "certificate",
    "domain",
    "license",
    "warranty",
    "subscription",
    "contract",
    "other",
)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(value: str, field_name: str = "expires_on") -> date:
    """Parse a strict YYYY-MM-DD date, rejecting impossible dates."""
    if not isinstance(value, str) or not _DATE_RE.match(value.strip()):
        raise ValidationError(f"{field_name} must use YYYY-MM-DD format, got: {value!r}")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValidationError(f"{field_name} is not a real calendar date: {value!r}") from exc


def validate_name(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise ValidationError("name must not be empty")
    if len(cleaned) > 120:
        raise ValidationError("name must be at most 120 characters")
    return cleaned


def validate_category(category: str) -> str:
    cleaned = (category or "other").strip().lower()
    if cleaned not in CATEGORIES:
        raise ValidationError(
            f"category must be one of: {', '.join(CATEGORIES)}; got: {category!r}"
        )
    return cleaned


def validate_remind_days(value) -> int:
    try:
        days = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"remind_days must be an integer, got: {value!r}") from exc
    if days < 0 or days > 365:
        raise ValidationError("remind_days must be between 0 and 365")
    return days


def validate_cost(value) -> float:
    if value is None or value == "":
        return 0.0
    try:
        cost = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"cost must be a number, got: {value!r}") from exc
    if cost < 0:
        raise ValidationError("cost must not be negative")
    return round(cost, 2)


@dataclass
class Item:
    name: str
    expires_on: str
    category: str = "other"
    owner: str = ""
    notes: str = ""
    remind_days: int = 30
    cost: float = 0.0
    auto_renew: bool = False
    archived: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    created_at: str = field(default_factory=lambda: date.today().isoformat())

    def __post_init__(self) -> None:
        self.name = validate_name(self.name)
        # validates format and real calendar date; keeps canonical string
        self.expires_on = parse_date(self.expires_on).isoformat()
        self.category = validate_category(self.category)
        self.remind_days = validate_remind_days(self.remind_days)
        self.cost = validate_cost(self.cost)
        self.owner = (self.owner or "").strip()[:80]
        self.notes = (self.notes or "").strip()[:500]
        self.auto_renew = bool(self.auto_renew)
        self.archived = bool(self.archived)
        if not self.id or not isinstance(self.id, str):
            raise ValidationError("id must be a non-empty string")

    @property
    def expiry_date(self) -> date:
        return date.fromisoformat(self.expires_on)

    def days_left(self, today: date) -> int:
        return (self.expiry_date - today).days

    def status(self, today: date) -> str:
        left = self.days_left(today)
        if left < 0:
            return "EXPIRED"
        if left <= self.remind_days:
            return "EXPIRING"
        return "OK"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Item":
        if not isinstance(data, dict):
            raise ValidationError("each item must be a JSON object")
        allowed = {
            "id", "name", "expires_on", "category", "owner", "notes",
            "remind_days", "cost", "auto_renew", "archived", "created_at",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValidationError(f"unknown item fields: {', '.join(sorted(unknown))}")
        if "name" not in data or "expires_on" not in data:
            raise ValidationError("each item needs at least 'name' and 'expires_on'")
        kwargs = {k: v for k, v in data.items()}
        return cls(**kwargs)
