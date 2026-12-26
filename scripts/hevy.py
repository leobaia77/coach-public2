#!/usr/bin/env python3
"""Hevy REST client — the supported path since the Hevy MCP disappeared (~2026-09-11).

Uses curl, not urllib: python's TLS verification fails on this machine (TLS interception,
see memory strava-mcp-fix). Key: ~/.config/hevy_api_key (perms 600).

    python3 scripts/hevy.py workouts --since 2026-10-19            # list, local dates
    python3 scripts/hevy.py workouts --since 2026-10-19 --upsert   # merge into metrics/sessions.csv
    python3 scripts/hevy.py get /v1/routines/<id>                  # any GET, raw JSON
    python3 scripts/hevy.py put /v1/routines/<id> payload.json     # WRITE: consent-gated (CLAUDE.md §6)
    python3 scripts/hevy.py post /v1/routines payload.json         # WRITE: consent-gated

Writes are executed only by the orchestrator after the athlete's explicit OK. Remember the Hevy
quirks in the `strength-principles` skill: no DELETE for routines (move them to the archive folder), every PUT must
resend the full `exercises` array, `rpe` is not a routine-set field, routine-level notes are dropped.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys
from zoneinfo import ZoneInfo

BASE = "https://api.hevyapp.com"
KEY_FILE = pathlib.Path.home() / ".config" / "hevy_api_key"
TZ = ZoneInfo("America/Los_Angeles")
ROOT = pathlib.Path(__file__).resolve().parent.parent


def request(method: str, path: str, body: dict | None = None) -> dict:
    cmd = ["curl", "-sS", "--fail-with-body", "-X", method, "-H", f"api-key: {KEY_FILE.read_text().strip()}",
           "-H", "Content-Type: application/json", BASE + path]
    if body is not None:
        cmd += ["--data-binary", "@-"]
    r = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(f"Hevy {method} {path} failed: {r.stderr.strip()} {r.stdout[:300]}")
    return json.loads(r.stdout) if r.stdout.strip() else {}


def workouts_since(since: dt.date) -> list[dict]:
    """Workouts whose LOCAL (Pacific) start date is >= since, newest first."""
    out, page = [], 1
    while True:
        d = request("GET", f"/v1/workouts?page={page}&pageSize=10")
        for w in d.get("workouts", []):
            if local_date(w["start_time"]) < since:
                return out
            out.append(w)
        if page >= d.get("page_count", 1):
            return out
        page += 1


def local_date(iso: str) -> dt.date:
    return dt.datetime.fromisoformat(iso).astimezone(TZ).date()


def to_session(w: dict) -> dict:
    """A sessions.csv row. Deliberately no `note`: upsert would overwrite the hand-written one."""
    start = dt.datetime.fromisoformat(w["start_time"])
    end = dt.datetime.fromisoformat(w["end_time"])
    rpes = [s["rpe"] for e in w["exercises"] for s in e["sets"] if s.get("rpe") and s.get("type") != "warmup"]
    return {"date": local_date(w["start_time"]).isoformat(), "type": "strength", "title": w["title"],
            "dur_min": round((end - start).total_seconds() / 60),
            "avg_rpe": round(sum(rpes) / len(rpes), 1) if rpes else None,
            "max_rpe": max(rpes) if rpes else None}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("workouts"); w.add_argument("--since", required=True, type=dt.date.fromisoformat)
    w.add_argument("--upsert", action="store_true", help="merge into metrics/sessions.csv")
    g = sub.add_parser("get"); g.add_argument("path")
    for m in ("put", "post"):
        p = sub.add_parser(m); p.add_argument("path"); p.add_argument("payload", type=pathlib.Path)
    a = ap.parse_args(argv)

    if a.cmd == "workouts":
        rows = [to_session(x) for x in workouts_since(a.since)]
        for r in rows:
            print(f"{r['date']}  {r['title']:<28} {r['dur_min']:>3} min  RPE {r['avg_rpe']}/{r['max_rpe']}")
        if not rows:
            print(f"no Hevy workouts since {a.since}")
        if a.upsert and rows:
            sys.path.insert(0, str(ROOT))
            from coachcalc.datastore import upsert_sessions
            print(f"sessions.csv now {upsert_sessions(rows)} rows")
    elif a.cmd == "get":
        print(json.dumps(request("GET", a.path), indent=2))
    else:
        print(json.dumps(request(a.cmd.upper(), a.path, json.loads(a.payload.read_text())), indent=2))


if __name__ == "__main__":
    main()
