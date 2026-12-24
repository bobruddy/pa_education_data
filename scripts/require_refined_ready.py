"""Gate a site publish on a stable pde-refined production snapshot.

Jenkins publish from http://192.168.10.116:8094 can overlap a production
refresh. status.json ``ok`` and ``check.ok`` stay true while parquet is
rewritten, and ``refined.tables`` stays put until a finished file is
replaced. This script requires a completed check that is at least as new
as refine and personnel, then a 15-minute idle wait, then the same
snapshot after the parquet copy.

``--daily`` adds the timer rule: that check finished on the current
calendar day after 07:00 in the Jenkins controller timezone.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, time as dt_time, timezone
from pathlib import Path

STATUS_URL = os.environ.get(
    "PDE_REFINED_STATUS_URL",
    "http://192.168.10.116:8094/status.json",
)
REFINED_URL = os.environ.get(
    "PDE_REFINED_URL",
    "http://192.168.10.116:8094/refined",
).rstrip("/")
SNAPSHOT_PATH = Path(os.environ.get("PDE_REFINED_SNAPSHOT", ".refined-snapshot.json"))
IDLE_SECONDS = int(os.environ.get("PDE_REFINED_IDLE_SECONDS", "900"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--idle-wait", action="store_true", help="Require a stable snapshot across the idle wait")
    mode.add_argument("--after-copy", action="store_true", help="Require the snapshot saved by --idle-wait")
    parser.add_argument("--daily", action="store_true", help="Also require today's production check after 07:00")
    args = parser.parse_args(argv)

    if args.idle_wait:
        first = _ready_snapshot(daily=args.daily)
        _confirm_listing()
        if IDLE_SECONDS > 0:
            print(f"waiting {IDLE_SECONDS}s for a stable production inventory")
            time.sleep(IDLE_SECONDS)
        second = _ready_snapshot(daily=args.daily)
        if second != first:
            raise SystemExit("production refined snapshot changed during the idle wait")
        SNAPSHOT_PATH.write_text(json.dumps(second, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"production snapshot is stable ({len(second['tables'])} tables)")
        return 0

    saved = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    current = _ready_snapshot(daily=args.daily)
    if current != saved:
        raise SystemExit("production refined snapshot changed during the parquet copy")
    print("production snapshot still matches after the parquet copy")
    return 0


def _ready_snapshot(*, daily: bool) -> dict:
    status = _get_json(STATUS_URL)
    if not status.get("ok"):
        raise SystemExit(f"{STATUS_URL} ok is not true")
    check = status.get("check") or {}
    refine = status.get("refine") or {}
    personnel = status.get("personnel") or {}
    if not check.get("ok"):
        raise SystemExit(f"{STATUS_URL} check.ok is not true")
    check_at = _parse_time(check.get("finished_at"), "check.finished_at")
    refine_at = _parse_time(refine.get("finished_at"), "refine.finished_at")
    personnel_at = _parse_time(personnel.get("finished_at"), "personnel.finished_at")
    if check_at < refine_at or check_at < personnel_at:
        raise SystemExit(
            "check.finished_at is older than refine.finished_at or personnel.finished_at"
        )
    if daily:
        local = check_at.astimezone()
        today = datetime.now().astimezone().date()
        if local.date() != today:
            raise SystemExit("today's production check has not finished")
        if local.timetz().replace(tzinfo=None) <= dt_time(7, 0):
            raise SystemExit("today's production check finished at or before 07:00")
    tables = ((status.get("refined") or {}).get("tables")) or []
    snapshot_tables = []
    for item in tables:
        snapshot_tables.append({
            "file": item["file"],
            "rows": item["rows"],
            "bytes": item["bytes"],
        })
    snapshot_tables.sort(key=lambda item: item["file"])
    return {
        "check.finished_at": check.get("finished_at"),
        "refine.finished_at": refine.get("finished_at"),
        "personnel.finished_at": personnel.get("finished_at"),
        "tables": snapshot_tables,
    }


def _confirm_listing() -> None:
    listing = _get_json(f"{REFINED_URL}/")
    names = listing.get("tables")
    if not isinstance(names, list) or not names:
        raise SystemExit(f"{REFINED_URL}/ did not list refined tables")


def _get_json(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise SystemExit(f"cannot read {url}: {error}") from error
    if not isinstance(payload, dict):
        raise SystemExit(f"{url} did not return a JSON object")
    return payload


def _parse_time(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise SystemExit(f"{field} is missing")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


if __name__ == "__main__":
    sys.exit(main())
