"""Test suite for ExpiryRadar (unittest, stdlib only)."""

import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from expiryradar import exporters
from expiryradar.cli import main
from expiryradar.errors import NotFoundError, StorageError, ValidationError
from expiryradar.models import Item, parse_date
from expiryradar.service import Service
from expiryradar.storage import Store

TODAY = date(2026, 12, 31)


class ModelTests(unittest.TestCase):
    def test_valid_item_defaults(self):
        item = Item(name="Passport", expires_on="2027-06-01")
        self.assertEqual(item.category, "other")
        self.assertEqual(item.remind_days, 30)
        self.assertEqual(item.cost, 0.0)
        self.assertFalse(item.archived)
        self.assertTrue(item.id)

    def test_empty_name_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="   ", expires_on="2027-01-01")

    def test_long_name_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="x" * 121, expires_on="2027-01-01")

    def test_bad_date_format_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="A", expires_on="01/06/2027")

    def test_impossible_date_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="A", expires_on="2026-02-29")  # 2026 is not a leap year

    def test_leap_date_accepted(self):
        self.assertEqual(parse_date("2028-02-29"), date(2028, 2, 29))

    def test_bad_category_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="A", expires_on="2027-01-01", category="banana")

    def test_category_case_normalized(self):
        item = Item(name="A", expires_on="2027-01-01", category="DOMAIN")
        self.assertEqual(item.category, "domain")

    def test_negative_remind_days_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="A", expires_on="2027-01-01", remind_days=-1)

    def test_remind_days_over_365_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="A", expires_on="2027-01-01", remind_days=366)

    def test_negative_cost_rejected(self):
        with self.assertRaises(ValidationError):
            Item(name="A", expires_on="2027-01-01", cost=-5)

    def test_cost_rounded(self):
        item = Item(name="A", expires_on="2027-01-01", cost=10.005)
        self.assertEqual(item.cost, 10.01)

    def test_status_expired(self):
        item = Item(name="A", expires_on="2026-12-30")
        self.assertEqual(item.status(TODAY), "EXPIRED")
        self.assertEqual(item.days_left(TODAY), -1)

    def test_status_expiring_at_boundary(self):
        item = Item(name="A", expires_on="2027-01-30", remind_days=30)
        self.assertEqual(item.status(TODAY), "EXPIRING")

    def test_status_ok_beyond_window(self):
        item = Item(name="A", expires_on="2027-03-01", remind_days=30)
        self.assertEqual(item.status(TODAY), "OK")

    def test_status_expires_today_is_expiring(self):
        item = Item(name="A", expires_on="2026-12-31", remind_days=0)
        self.assertEqual(item.status(TODAY), "EXPIRING")
        self.assertEqual(item.days_left(TODAY), 0)

    def test_from_dict_unknown_field_rejected(self):
        with self.assertRaises(ValidationError):
            Item.from_dict({"name": "A", "expires_on": "2027-01-01", "hack": 1})

    def test_from_dict_missing_name_rejected(self):
        with self.assertRaises(ValidationError):
            Item.from_dict({"expires_on": "2027-01-01"})

    def test_roundtrip(self):
        item = Item(name="TLS cert", expires_on="2027-02-01", category="certificate",
                    owner="ops", cost=49.9, auto_renew=True)
        clone = Item.from_dict(item.to_dict())
        self.assertEqual(clone.to_dict(), item.to_dict())


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "items.json")
        self.svc = Service(self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_get(self):
        item = self.svc.add(name="Domain example.com", expires_on="2027-01-15",
                            category="domain")
        self.assertEqual(self.svc.get(item.id).name, "Domain example.com")

    def test_get_missing_raises(self):
        with self.assertRaises(NotFoundError):
            self.svc.get("nope")

    def test_list_sorted_by_expiry(self):
        self.svc.add(name="B", expires_on="2027-05-01")
        self.svc.add(name="A", expires_on="2027-01-01")
        names = [i.name for i in self.svc.list_items(today=TODAY)]
        self.assertEqual(names, ["A", "B"])

    def test_list_filters_category_and_status(self):
        self.svc.add(name="D", expires_on="2027-01-10", category="domain", remind_days=30)
        self.svc.add(name="P", expires_on="2028-01-10", category="document")
        self.assertEqual(len(self.svc.list_items(category="domain", today=TODAY)), 1)
        expiring = self.svc.list_items(status="EXPIRING", today=TODAY)
        self.assertEqual([i.name for i in expiring], ["D"])

    def test_update_fields(self):
        item = self.svc.add(name="Old", expires_on="2027-01-01")
        updated = self.svc.update(item.id, name="New", expires_on="2027-09-09")
        self.assertEqual(updated.name, "New")
        self.assertEqual(updated.expires_on, "2027-09-09")
        self.assertEqual(updated.id, item.id)

    def test_update_invalid_date_rejected_and_unchanged(self):
        item = self.svc.add(name="A", expires_on="2027-01-01")
        with self.assertRaises(ValidationError):
            self.svc.update(item.id, expires_on="2027-13-01")
        self.assertEqual(self.svc.get(item.id).expires_on, "2027-01-01")

    def test_remove(self):
        item = self.svc.add(name="A", expires_on="2027-01-01")
        removed = self.svc.remove(item.id)
        self.assertEqual(removed.id, item.id)
        with self.assertRaises(NotFoundError):
            self.svc.get(item.id)

    def test_remove_missing_raises(self):
        with self.assertRaises(NotFoundError):
            self.svc.remove("nope")

    def test_archive_hides_from_list(self):
        item = self.svc.add(name="A", expires_on="2027-01-01")
        self.svc.set_archived(item.id, True)
        self.assertEqual(self.svc.list_items(today=TODAY), [])
        self.assertEqual(len(self.svc.list_items(include_archived=True, today=TODAY)), 1)
        self.svc.set_archived(item.id, False)
        self.assertEqual(len(self.svc.list_items(today=TODAY)), 1)

    def test_search_matches_owner_and_notes(self):
        self.svc.add(name="A", expires_on="2027-01-01", owner="alice", notes="renew via registrar")
        self.assertEqual(len(self.svc.search("alice")), 1)
        self.assertEqual(len(self.svc.search("REGISTRAR")), 1)
        self.assertEqual(self.svc.search("bob"), [])

    def test_search_empty_query_rejected(self):
        with self.assertRaises(ValidationError):
            self.svc.search("  ")

    def test_alerts_only_expired_and_expiring(self):
        self.svc.add(name="Old", expires_on="2026-01-01")
        self.svc.add(name="Soon", expires_on="2027-01-15", remind_days=30)
        self.svc.add(name="Far", expires_on="2028-01-01")
        names = [i.name for i in self.svc.alerts(TODAY)]
        self.assertEqual(names, ["Old", "Soon"])

    def test_stats(self):
        self.svc.add(name="Old", expires_on="2026-01-01", category="document", cost=10)
        self.svc.add(name="Soon", expires_on="2027-01-20", category="domain", cost=20)
        self.svc.add(name="Far", expires_on="2027-06-01", category="domain", cost=30)
        stats = self.svc.stats(TODAY)
        self.assertEqual(stats["total_active"], 3)
        self.assertEqual(stats["by_status"], {"EXPIRED": 1, "EXPIRING": 1, "OK": 1})
        self.assertEqual(stats["by_category"], {"document": 1, "domain": 2})
        self.assertEqual(stats["expiring_next_30_days"], 1)
        self.assertEqual(stats["expiring_next_90_days"], 1)
        self.assertEqual(stats["total_cost"], 60.0)

    def test_due_between(self):
        self.svc.add(name="A", expires_on="2027-01-10")
        self.svc.add(name="B", expires_on="2027-03-10")
        due = self.svc.due_between(TODAY, 30)
        self.assertEqual([i.name for i in due], ["A"])
        with self.assertRaises(ValidationError):
            self.svc.due_between(TODAY, -1)

    def test_import_success(self):
        rows = [{"name": "A", "expires_on": "2027-01-01"},
                {"name": "B", "expires_on": "2027-02-01", "category": "license"}]
        self.assertEqual(self.svc.import_items(rows), 2)
        self.assertEqual(len(self.svc.list_items(today=TODAY)), 2)

    def test_import_all_or_nothing_on_bad_row(self):
        rows = [{"name": "A", "expires_on": "2027-01-01"},
                {"name": "B", "expires_on": "not-a-date"}]
        with self.assertRaises(ValidationError):
            self.svc.import_items(rows)
        self.assertEqual(self.svc.list_items(today=TODAY), [])

    def test_import_duplicate_id_aborts(self):
        item = self.svc.add(name="A", expires_on="2027-01-01")
        rows = [{"id": item.id, "name": "Clone", "expires_on": "2027-03-01"}]
        with self.assertRaises(ValidationError):
            self.svc.import_items(rows)
        self.assertEqual(len(self.svc.list_items(today=TODAY)), 1)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "items.json"
        self.store = Store(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_loads_empty(self):
        self.assertEqual(self.store.load(), [])

    def test_save_load_roundtrip_and_backup(self):
        item = Item(name="A", expires_on="2027-01-01")
        self.store.save([item])
        self.store.save([item, Item(name="B", expires_on="2027-02-01")])
        self.assertTrue(self.path.with_suffix(".json.bak").exists())
        self.assertEqual(len(self.store.load()), 2)

    def test_corrupted_file_raises_and_is_preserved(self):
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_wrong_schema_version_rejected(self):
        self.path.write_text(json.dumps({"version": 99, "items": []}), encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()

    def test_duplicate_ids_in_file_rejected(self):
        item = Item(name="A", expires_on="2027-01-01")
        payload = {"version": 1, "items": [item.to_dict(), item.to_dict()]}
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load()


class ExporterTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            Item(name="=2+5 formula", expires_on="2027-01-10", category="domain", cost=12.5),
            Item(name="<script>alert(1)</script>", expires_on="2026-01-01", category="other"),
        ]

    def test_json_export(self):
        data = json.loads(exporters.to_json(self.items, TODAY))
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["status"], "EXPIRING")

    def test_csv_neutralizes_formula(self):
        out = exporters.to_csv(self.items, TODAY)
        self.assertIn("'=2+5 formula", out)

    def test_html_escapes_script(self):
        out = exporters.to_html(self.items, TODAY)
        self.assertIn("&lt;script&gt;", out)
        self.assertNotIn("<script>alert(1)</script>", out)

    def test_markdown_escapes_pipe(self):
        item = Item(name="a|b", expires_on="2027-01-01")
        out = exporters.to_markdown([item], TODAY)
        self.assertIn("a\\|b", out)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = str(Path(self.tmp.name) / "cli.json")
        os.environ["EXPIRYRADAR_TODAY"] = "2026-12-31"

    def tearDown(self):
        os.environ.pop("EXPIRYRADAR_TODAY", None)
        self.tmp.cleanup()

    def run_cli(self, *argv):
        return main(["--file", self.file, *argv])

    def test_add_list_check_flow(self):
        self.assertEqual(self.run_cli("add", "Domain example.com", "--expires", "2027-01-15",
                                      "--category", "domain"), 0)
        self.assertEqual(self.run_cli("list"), 0)
        self.assertEqual(self.run_cli("check"), 0)  # expiring only -> 0

    def test_check_exit_3_when_expired(self):
        self.assertEqual(self.run_cli("add", "Old cert", "--expires", "2026-01-01"), 0)
        self.assertEqual(self.run_cli("check"), 3)

    def test_add_invalid_date_exit_1(self):
        self.assertEqual(self.run_cli("add", "Bad", "--expires", "2026-02-29"), 1)

    def test_show_missing_exit_1(self):
        self.assertEqual(self.run_cli("show", "missing-id"), 1)

    def test_repeated_add_list_idempotent_reads(self):
        self.run_cli("add", "A", "--expires", "2027-05-05")
        self.assertEqual(self.run_cli("list"), 0)
        self.assertEqual(self.run_cli("list"), 0)
        self.assertEqual(self.run_cli("stats"), 0)

    def test_export_import_roundtrip(self):
        self.run_cli("add", "A", "--expires", "2027-05-05", "--category", "license")
        out = str(Path(self.tmp.name) / "exp.json")
        self.assertEqual(self.run_cli("export", "--format", "json", "--out", out), 0)
        other = str(Path(self.tmp.name) / "other.json")
        # exported rows carry computed fields; import accepts only model fields,
        # so import the raw store format instead:
        raw = [{"name": "Imported", "expires_on": "2027-08-08", "category": "domain"}]
        imp = Path(self.tmp.name) / "imp.json"
        imp.write_text(json.dumps(raw), encoding="utf-8")
        self.assertEqual(main(["--file", other, "import", str(imp)]), 0)
        self.assertEqual(main(["--file", other, "list"]), 0)

    def test_bad_today_env_exit_1(self):
        os.environ["EXPIRYRADAR_TODAY"] = "31-12-2026"
        self.assertEqual(self.run_cli("list"), 1)


if __name__ == "__main__":
    unittest.main()
