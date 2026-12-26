#!/usr/bin/env python3
"""SubagentStart hook: give each specialist agent the canonical state.

Sub-agents load CLAUDE.md but NOT the SessionStart hook output, so without this a
data-analyst / domain-expert / coach would start blind to the current week, the open flags and
the standing rules. Prints state/current.md (+ state/ATTENTION.md when present) as
additionalContext. Registered in .claude/settings.json with a matcher on the agent names.
"""
import json
import os
import pathlib
import sys

root = pathlib.Path(os.environ.get("CLAUDE_PROJECT_DIR") or pathlib.Path(__file__).resolve().parents[2])
parts = ["=== COACH CURRENT STATE (canonical; injected at sub-agent start) ===",
         (root / "state" / "current.md").read_text(errors="replace")]
att = root / "state" / "ATTENTION.md"
if att.exists():
    parts.append(att.read_text(errors="replace"))
try:
    agent = json.load(sys.stdin).get("agent_type", "")
except (json.JSONDecodeError, ValueError):
    agent = ""
parts.append(f"(You are the `{agent}` specialist. Return your result to the orchestrator; "
             "you never write to Garmin, Calendar, Hevy, Gmail or Nori.)" if agent else "")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart",
                                         "additionalContext": "\n\n".join(p for p in parts if p)}}))
