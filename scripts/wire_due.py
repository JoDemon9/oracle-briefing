"""Coalesce delayed GitHub events using the last committed Wire check."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path


def parse(value):
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    return stamp.astimezone(timezone.utc) if stamp.tzinfo else None


def decision(health, now, event):
    if event == 'workflow_dispatch':
        return True, 'manual request'
    now = now.astimezone(timezone.utc)
    checked = parse(health.get('checked_at'))
    if checked is None or checked > now:
        return True, 'missing or invalid check time'
    age = (now - checked).total_seconds()
    # One automatic attempt per UTC half-hour, with protection across a boundary.
    slot = now.replace(minute=30 if now.minute >= 30 else 0, second=0, microsecond=0)
    if checked >= slot or age < 20 * 60:
        return False, 'recent attempt'
    if event == 'push':
        success = parse(health.get('last_success_at'))
        if success and success <= now and (now - success).total_seconds() < 60 * 60:
            return False, 'recent successful collection'
        return True, 'overdue at publication or maintenance'
    return True, 'scheduled check due'


def main():
    path = Path(__file__).resolve().parents[1] / 'docs/wire-health.json'
    try:
        report = json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        report = {}
    if not isinstance(report, dict):
        report = {}
    event = os.environ['GITHUB_EVENT_NAME']
    collect, reason = decision(report, datetime.now(timezone.utc), event)
    print(f'Wire {event} — {reason}. Last check {parse(report.get("checked_at"))}')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('collect=' + str(collect).lower(), file=output)


if __name__ == '__main__':
    main()
