"""Turn a saved game into the few numbers staff need. Same math as the game's own report."""
from datetime import datetime

from django.utils import timezone

KINDS = [('plain', 'No punctuation'), ('punct', 'With punctuation'), ('check', 'Speed check')]


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _average(runs):
    return round(sum(run['wpm'] for run in runs) / len(runs))


def summarize(data):
    player = data.get('player') if isinstance(data, dict) else None
    if not isinstance(player, dict):
        return None
    runs = [run for run in player.get('runs') or [] if isinstance(run, dict)]
    typed = [run for run in runs if run.get('type') != 'skill' and _number(run.get('wpm')) > 0]
    speeds = []
    for kind, label in KINDS:
        same = [run for run in typed if (run.get('type') == 'check' and 'check' or run.get('kind')) == kind]
        if not same:
            continue
        # First runs against latest runs: 3 each, or smaller equal groups. Speed checks compare one each.
        size = max(1, min(1 if kind == 'check' else 3, len(same) // 2))
        speeds.append({
            'label': label,
            'runs': len(same),
            'start': _average(same[:size]),
            'now': _average(same[-size:]),
        })
    days = set()
    for run in runs:
        try:
            days.add(datetime.fromtimestamp(_number(run.get('ts')) / 1000, timezone.get_current_timezone()).date())
        except (OverflowError, OSError, ValueError):
            continue
    stars = player.get('stars')
    return {
        'nickname': str(player.get('name') or ''),
        'speeds': speeds,
        # Extra reading practice also earns stars, under ids that start with 'read-'.
        'levels_done': sum(not key.startswith('read-') for key in stars) if isinstance(stars, dict) else 0,
        'minutes': round(sum(_number(run.get('secs')) for run in runs) / 60),
        'days': len(days),
        'last_played': max(days).isoformat() if days else None,
    }
