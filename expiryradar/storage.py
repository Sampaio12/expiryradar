"""Atomic JSON storage with backup and corruption guard."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from .errors import StorageError
from .models import Item

SCHEMA_VERSION = 1


def default_path() -> Path:
    env = os.environ.get("EXPIRYRADAR_FILE")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".expiryradar" / "items.json"


class Store:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else default_path()

    def load(self) -> list[Item]:
        if not self.path.exists():
            return []
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"could not read data file {self.path}: {exc}") from exc
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            # Never overwrite a corrupted file: surface a clear error and keep it intact.
            raise StorageError(
                f"data file {self.path} is corrupted (invalid JSON: {exc}). "
                "The file was left untouched; fix it manually or restore the .bak backup."
            ) from exc
        if not isinstance(payload, dict) or payload.get("version") != SCHEMA_VERSION:
            raise StorageError(f"data file {self.path} has an unsupported schema version")
        rows = payload.get("items")
        if not isinstance(rows, list):
            raise StorageError(f"data file {self.path} is corrupted ('items' must be a list)")
        items: list[Item] = []
        seen: set[str] = set()
        for row in rows:
            item = Item.from_dict(row)
            if item.id in seen:
                raise StorageError(f"data file {self.path} contains duplicate id {item.id}")
            seen.add(item.id)
            items.append(item)
        return items

    def save(self, items: list[Item]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": SCHEMA_VERSION, "items": [i.to_dict() for i in items]}
        text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        if self.path.exists():
            backup = self.path.with_suffix(self.path.suffix + ".bak")
            try:
                shutil.copy2(self.path, backup)
            except OSError as exc:
                raise StorageError(f"could not write backup {backup}: {exc}") from exc
        fd, tmp_name = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_name, self.path)
        except OSError as exc:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise StorageError(f"could not write data file {self.path}: {exc}") from exc
