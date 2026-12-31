# ExpiryRadar

![ExpiryRadar demo](assets/demo.svg)

**Never miss a renewal deadline again.** ExpiryRadar is a local-first command-line
tracker for everything that expires: documents, TLS certificates, domains, software
licenses, warranties, subscriptions and contracts. It tells you what already expired,
what is about to expire, and what it all costs — from one JSON file on your own
machine. No account, no cloud, no telemetry, zero dependencies.

Version **1.0.0** · Python 3.10+ · MIT License · Author: Marcelo Sampaio Rego

## Why

Expired certificates take sites down. Lapsed domains get sniped. Forgotten warranties
turn a free repair into a paid one. Spreadsheets rot and calendar reminders get
dismissed. ExpiryRadar gives one honest list, sorted by urgency, that a cron job can
check every morning: `expiryradar check` exits with code **3** when anything is
already EXPIRED, so scripts and CI can fail loudly instead of silently.

## Features

- **Track anything with a date** — 8 categories: `document`, `certificate`, `domain`,
  `license`, `warranty`, `subscription`, `contract`, `other`; per-item reminder
  window (0–365 days), owner, notes, renewal cost and auto-renew flag.
- **Three honest states** — `EXPIRED`, `EXPIRING` (inside the item's reminder
  window), `OK`, always computed against a single "today" you can pin with
  `EXPIRYRADAR_TODAY` for demos, cron reports and reproducible tests.
- **Alerts for automation** — `check` prints only what needs attention and uses
  exit code 3 when something is expired (0 = fine / only expiring, 1 = error,
  2 = usage error).
- **Statistics** — totals by status and category, items expiring in the next
  30/90 days, and total tracked renewal cost, as JSON.
- **Safe storage** — atomic writes (temp file + rename + fsync), a `.bak` backup of
  the previous state on every save, and a corruption guard that refuses to load a
  broken file **without overwriting it**, so you can recover it by hand.
- **Safe exports** — JSON, CSV (spreadsheet formula injection neutralized),
  Markdown (pipe-escaped) and HTML (fully escaped).
- **All-or-nothing import** — a single invalid row aborts the whole import;
  duplicate ids are rejected; nothing is half-imported.
- **Strict validation** — real calendar dates only (2026-02-29 is rejected,
  2028-02-29 is accepted), no negative costs, no unknown fields.

## Install

```bash
pip install .
# or, for development:
pip install -e .
```

No third-party dependencies — Python standard library only.

## Quick start

```bash
expiryradar add "Domain example.com" --expires 2027-01-15 --category domain \
  --remind-days 45 --cost 14.99 --auto-renew
expiryradar add "TLS certificate api.example.com" --expires 2027-01-05 \
  --category certificate --owner ops
expiryradar list
expiryradar check          # alerts; exit 3 if anything is EXPIRED
expiryradar stats
```

Real output (demo data from `examples/sample-items.json`, with
`EXPIRYRADAR_TODAY=2026-12-31`; full capture in `docs/demo-output.txt`):

```text
$ expiryradar list
209c18efeed2  2026-12-10  EXPIRED    -21d  warranty     Laptop warranty
53e779bc659b  2027-01-05  EXPIRING     5d  certificate  TLS certificate api.example.com
d969ed937184  2027-01-15  EXPIRING    15d  domain       Domain example.com
62d68de3437c  2027-02-01  OK          32d  subscription Antivirus subscription
cabdc0544017  2028-03-20  OK         445d  document     Passport
```

## Commands

| Command | What it does |
|---|---|
| `add NAME --expires DATE [--category C] [--owner O] [--notes N] [--remind-days D] [--cost X] [--auto-renew]` | Add an item |
| `list [--category C] [--status S] [--all]` | List active items sorted by expiry date |
| `show ID` | Full JSON detail of one item, with computed `days_left` and `status` |
| `update ID [--name ...] [--expires ...] ...` | Update fields (validated before saving) |
| `remove ID` | Delete an item |
| `archive ID` / `unarchive ID` | Hide / restore an item without deleting it |
| `search QUERY [--all]` | Search name, category, owner and notes (case-insensitive) |
| `check` | Print alerts only; exit 3 when anything is EXPIRED |
| `stats` | JSON statistics |
| `export [--format json\|csv\|md\|html] [--out FILE] [--all]` | Export items |
| `import FILE` | Import a JSON list of items, all-or-nothing |

Global options: `--file PATH` chooses the data file; `--version` prints the version.

## Configuration

| Variable | Meaning |
|---|---|
| `EXPIRYRADAR_FILE` | Data file path (default `~/.expiryradar/items.json`) |
| `EXPIRYRADAR_TODAY` | Pin "today" as `YYYY-MM-DD` (demos, cron, tests) |

See `examples/config.example.env`.

## Cron example

```cron
# Every day at 08:00 — mail yourself only when something is expired
0 8 * * * expiryradar check || true
```

In a script: `expiryradar check; [ $? -eq 3 ] && echo "EXPIRED ITEMS" >&2`.

## Project structure

```text
expiryradar/
  models.py     Item dataclass + strict validation
  storage.py    Atomic JSON store, .bak backup, corruption guard
  service.py    CRUD, search, alerts, statistics, all-or-nothing import
  exporters.py  JSON / CSV / Markdown / HTML exporters (injection-safe)
  cli.py        argparse CLI, documented exit codes
  errors.py     Domain exception hierarchy
tests/
  test_expiryradar.py   52 tests (unittest, stdlib only)
examples/               Sample data + config example
docs/demo-output.txt    Real captured demo run
assets/demo.svg         Terminal-style banner rendered from the real demo
TESTES.md               Full test matrix (id, expected, procedure, evidence, status)
```

## Tests

```bash
python3 -m unittest discover -s tests
# Ran 52 tests — OK
```

The full matrix is in [TESTES.md](TESTES.md). Known limitations: single-user store
(no multi-process file locking) and statuses are computed per calendar day, not
per hour.

## Contributing

Issues and pull requests are welcome. Please keep the zero-dependency rule, add a
test for every behavior change, and update `TESTES.md` when you add a test.

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Marcelo Sampaio Rego.

---

**Em português:** veja [README.pt-BR.md](README.pt-BR.md).
