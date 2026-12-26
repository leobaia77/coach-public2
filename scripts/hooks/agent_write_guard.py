#!/usr/bin/env python3
"""PreToolUse hook (Bash): specialist agents may not write to external services.

The specialists need Bash (coachcalc, plotting, curl to read Hevy or PubMed), and a tools
allowlist cannot tell `hevy.py workouts` from `hevy.py put`. This hook can: inside a
data-analyst / domain-expert / coach run, any Bash command that would write to an external
service or publish the repo is denied. Writes belong to the orchestrator, after the athlete's OK
(CLAUDE.md "Consent gates"). The main session (no agent_type) is never affected.
"""
import json
import re
import sys

SPECIALISTS = {"data-analyst", "domain-expert", "coach"}
WRITES = [
    (re.compile(r"\bhevy\.py\s+(put|post)\b"), "Hevy write via scripts/hevy.py"),
    (re.compile(r"\bcurl\b[^|;&]*(-X|--request)\s*['\"]?(POST|PUT|PATCH|DELETE)", re.I), "HTTP write via curl"),
    (re.compile(r"\bcurl\b[^|;&]*\s(-d|--data|--data-binary|--data-raw|-F|--form)\b"), "HTTP body upload via curl"),
    (re.compile(r"\bgit\s+(push|commit|reset|rebase)\b"), "git history change"),
    (re.compile(r"\bsync_public\.sh\b|\bsync_repo\.sh\b"), "repo publish/sync"),
]
# Reading PubMed / Hevy / Strava uses GET; the Strava token refresh (POST to /oauth/token) is a
# credential refresh, not athlete data — allowed so plot scripts keep working.
ALLOW = [re.compile(r"strava\.com/oauth/token")]


def decide(event: dict):
    if event.get("agent_type") not in SPECIALISTS or event.get("tool_name") != "Bash":
        return None
    cmd = (event.get("tool_input") or {}).get("command", "")
    if any(a.search(cmd) for a in ALLOW):
        return None
    for pat, what in WRITES:
        if pat.search(cmd):
            return (f"{what} is not allowed inside the `{event['agent_type']}` agent. Return the payload "
                    "to the orchestrator; it pushes only after the athlete's OK (CLAUDE.md, Consent gates).")
    return None


if __name__ == "__main__":
    try:
        ev = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        sys.exit(0)
    reason = decide(ev)
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                 "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    sys.exit(0)
