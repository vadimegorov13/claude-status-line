#!/usr/bin/env python3
import json
import subprocess
import sys
from datetime import datetime

# ANSI colors
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"


def get(data, *path, default=None):
    value = data
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return default if value is None else value


def sev_color(value):
    """Green / yellow / red based on a 0-100 percentage."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return DIM
    if v >= 80:
        return RED
    if v >= 50:
        return YELLOW
    return GREEN


def pct(value):
    if value is None:
        return None
    try:
        return f"{float(value):.0f}%"
    except (TypeError, ValueError):
        return None


def reset_time(epoch, weekday=False):
    """Format a Unix epoch reset time as a local clock time."""
    try:
        dt = datetime.fromtimestamp(int(epoch))
    except (TypeError, ValueError, OSError):
        return None
    fmt = "%a %-I:%M%p" if weekday else "%-I:%M%p"
    try:
        return dt.strftime(fmt).lower()
    except ValueError:
        # Fallback for platforms without %-I
        return dt.strftime("%H:%M")


def bar(value, width=12):
    """Render a [||||....] progress bar for a 0-100 percentage."""
    try:
        v = max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        v = 0.0
    filled = int(round(v / 100 * width))
    return "█" * filled + "░" * (width - filled)


def usage_window(data, key, weekday=False):
    used = get(data, "rate_limits", key, "used_percentage")
    p = pct(used)
    if p is None:
        return None
    color = sev_color(used)
    seg = f"{color}{bar(used)} {p}{RESET}"
    resets = reset_time(get(data, "rate_limits", key, "resets_at"), weekday=weekday)
    if resets:
        seg += f" {DIM}⟳{resets}{RESET}"
    return seg


def git_segment(cwd):
    if not cwd:
        return None
    try:
        subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=cwd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=1,
        )
        branch = subprocess.check_output(
            ["git", "branch", "--show-current"],
            cwd=cwd,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1,
        ).strip()
        if not branch:
            branch = subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=cwd,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=1,
            ).strip()
        status = subprocess.check_output(
            ["git", "status", "--porcelain"],
            cwd=cwd,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=1,
        )
    except Exception:
        return None

    changed = len([line for line in status.splitlines() if line])
    state = (
        f"{YELLOW}dirty:{changed}{RESET}" if changed else f"{GREEN}clean{RESET}"
    )
    return f"{CYAN}{branch}{RESET} {state}"


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return

    cwd = get(data, "workspace", "current_dir", default=get(data, "cwd", default=""))

    model = get(data, "model", "display_name", default=get(data, "model", "id", default="model?"))
    effort = get(data, "effort", "level", default="n/a")
    context_raw = get(data, "context_window", "used_percentage")
    context = pct(context_raw) or "0%"

    usage = usage_window(data, "five_hour")

    parts = []
    if usage:
        parts.append(usage)
    parts += [
        f"{MAGENTA}{model}{RESET}",
        f"{YELLOW}{effort}{RESET}",
        f"{sev_color(context_raw)}{context}{RESET}",
    ]

    git = git_segment(cwd)
    if git:
        parts.append(git)

    sep = f"{DIM} | {RESET}"
    print(sep.join(parts))


if __name__ == "__main__":
    main()
