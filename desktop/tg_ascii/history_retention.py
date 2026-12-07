"""3.5.1: how long the notification and download histories keep their entries.

One setting for both histories (``history_retention_days``): a number of days, or 0 for
«Unlimited». Entries are removed only for their age, never for their number, so an
unlimited history really keeps everything until the user deletes it."""
DAY = 86400
CHOICES = (1, 7, 30, 90, 365, 0)  # days; 0 = unlimited
DEFAULT = 90
LABELS = {1: '1 day', 7: '7 days', 30: '30 days', 90: '90 days', 365: '1 year', 0: 'Unlimited'}


def retention_days(values):
    value = values.get('history_retention_days', DEFAULT) if isinstance(values, dict) else DEFAULT
    return value if type(value) is int and value in CHOICES else DEFAULT


def retention_seconds(values):
    """Seconds an entry is kept, or None to keep it until the user deletes it."""
    days = retention_days(values)
    return None if days == 0 else days * DAY


# 3.5.1: «Delete by period» in both histories (like a browser's «Clear history»).
PERIODS = (('hour', 3600, 'Last hour'), ('day', DAY, 'Last 24 hours'), ('week', 7 * DAY, 'Last 7 days'),
           ('month', 28 * DAY, 'Last 4 weeks'), ('all', None, 'All time'))


def period_range(period, now):
    """(start, end) in seconds for a preset period; start None means from the beginning."""
    for key, span, _ in PERIODS:
        if key == period:
            return (None if span is None else now - span, now)
    raise ValueError('period')


def day_range(first, last, timezone=None):
    """Whole local days from ``first`` to ``last`` (dates, both included) as (start, end)."""
    from datetime import datetime, time as clock, timedelta
    if last < first:
        first, last = last, first
    start = datetime.combine(first, clock.min, timezone)
    end = datetime.combine(last + timedelta(days=1), clock.min, timezone)
    return start.timestamp(), end.timestamp()


def in_range(stamp, start, end):
    return (start is None or stamp >= start) and stamp <= end
