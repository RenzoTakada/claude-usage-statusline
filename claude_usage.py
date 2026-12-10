#!/usr/bin/env python3
"""
Claude Code status line — session & weekly usage.

Reads the JSON that Claude Code pipes to the status line command on stdin and
renders the `rate_limits` block (five_hour / seven_day) it carries. No network,
no Keychain, no third-party packages.

Output: Session: 32% ███░░░░░ resets in 4h 8m  Weekly: 12% █░░░░░░░ resets in 5d 17h
"""

import json
import sys
from datetime import datetime, timezone

# Set to a path to save the raw stdin JSON once per run (debugging only).
DEBUG_DUMP = None


def read_stdin():
    try:
        raw = sys.stdin.read()
    except Exception:
        return {}
    if DEBUG_DUMP:
        try:
            with open(DEBUG_DUMP, "w") as f:
                f.write(raw)
        except Exception:
            pass
    try:
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {}


def parse_resets_at(value):
    """Accept epoch seconds, epoch milliseconds or an ISO 8601 string."""
    if value is None or value == "":
        return None
    try:
        if isinstance(value, (int, float)):
            secs = float(value)
            if secs > 1e12:  # milliseconds
                secs /= 1000
            return datetime.fromtimestamp(secs, tz=timezone.utc)
        text = str(value).strip()
        if text.isdigit():
            return parse_resets_at(int(text))
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def fmt_countdown(value):
    """Return '4h 43m' or '5d 17h'."""
    dt = parse_resets_at(value)
    if dt is None:
        return "?"
    total_secs = int((dt - datetime.now(timezone.utc)).total_seconds())
    if total_secs <= 0:
        return "soon"
    days = total_secs // 86400
    hours = (total_secs % 86400) // 3600
    mins = (total_secs % 3600) // 60
    if days > 0:
        return f"{days}d {hours}h"
    return f"{hours}h {mins}m"


def bar(pct, width=8):
    pct = max(0, min(100, pct))
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


def pct_of(window):
    value = window.get("utilization")
    if value is None:
        value = window.get("used_percentage", window.get("percent", 0))
    try:
        return float(value or 0)
    except Exception:
        return 0.0


def render_window(label, window):
    pct = pct_of(window)
    countdown = fmt_countdown(window.get("resets_at"))
    resets = "resets soon" if countdown == "soon" else f"resets in {countdown}"
    return f"{label}: {pct:.0f}% {bar(pct)} {resets}"


def render(data):
    limits = data.get("rate_limits") or {}
    parts = []
    if limits.get("five_hour"):
        parts.append(render_window("Session", limits["five_hour"]))
    if limits.get("seven_day"):
        parts.append(render_window("Weekly", limits["seven_day"]))
    if parts:
        return "  ".join(parts)

    # No usage data yet (first request of the session, or an older Claude Code):
    # show the context window instead of leaving the line blank.
    ctx = data.get("context_window") or {}
    used = ctx.get("used_percentage")
    if used is not None:
        return f"Context: {float(used):.0f}% {bar(float(used))}  Usage: waiting for first response"
    return "Usage: waiting for first response"


def main():
    try:
        print(render(read_stdin()))
    except Exception:
        print("")


if __name__ == "__main__":
    main()
