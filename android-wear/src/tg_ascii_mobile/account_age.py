"""When someone joined Telegram, for the contact card (4.0). No I/O at import time.

Telegram itself sends the registration month (``PeerSettings.registration_month``, "MM.YYYY")
only when someone contacts you for the first time. For everyone else the month is estimated
from the user ID: IDs grow over time, though not strictly in order, so the estimate is a linear
interpolation between known (ID, date) points, as wjclub/telegram-bot-getids does, and every
interface marks it as approximate.

The known points are wjclub/telegram-bot-getids' ``src/ages.json``, used under its licence:

    MIT License

    Copyright (c) 2019 Jonas Zohren

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.
"""
from bisect import bisect_right
from datetime import datetime, timezone

# User ID -> account creation time in milliseconds, exactly as in ages.json (newest point: 25/09/2025).
_AGES = {
    2768409: 1383264000000, 7679610: 1388448000000, 11538514: 1391212000000, 15835244: 1392940000000,
    23646077: 1393459000000, 38015510: 1393632000000, 44634663: 1399334000000, 46145305: 1400198000000,
    54845238: 1411257000000, 63263518: 1414454000000, 101260938: 1425600000000, 101323197: 1426204000000,
    111220210: 1429574000000, 103258382: 1432771000000, 103151531: 1433376000000, 116812045: 1437696000000,
    122600695: 1437782000000, 109393468: 1439078000000, 112594714: 1439683000000, 124872445: 1439856000000,
    130029930: 1441324000000, 125828524: 1444003000000, 133909606: 1444176000000, 157242073: 1446768000000,
    143445125: 1448928000000, 148670295: 1452211000000, 152079341: 1453420000000, 171295414: 1457481000000,
    181783990: 1460246000000, 222021233: 1465344000000, 225034354: 1466208000000, 278941742: 1473465000000,
    285253072: 1476835000000, 294851037: 1479600000000, 297621225: 1481846000000, 328594461: 1482969000000,
    337808429: 1487707000000, 341546272: 1487782000000, 352940995: 1487894000000, 369669043: 1490918000000,
    400169472: 1501459000000, 805158066: 1563208000000, 1974255900: 1634000000000, 5795034000: 1662076800000,
    6227468000: 1679270400000, 7583599300: 1739664000000, 7947063900: 1754092800000, 8235679900: 1758758400000,
}
# Sorted by ID, as the project's lookup reads them (JavaScript orders integer keys that way).
_POINTS = tuple(sorted((ident, milliseconds / 1000) for ident, milliseconds in _AGES.items()))
_IDS = tuple(ident for ident, _ in _POINTS)


def _month(seconds, approx, after=False):
    moment = datetime.fromtimestamp(seconds, timezone.utc)
    return {'year': moment.year, 'month': moment.month, 'approx': approx, 'after': after}


def registration_month(value):
    """Telegram's "MM.YYYY" as (year, month); None when missing or malformed."""
    if not isinstance(value, str):
        return None
    month, _, year = value.strip().partition('.')
    if not (month.isdigit() and year.isdigit()):
        return None
    month, year = int(month), int(year)
    return (year, month) if 1 <= month <= 12 and 2013 <= year <= 2100 else None


def joined(registration, user_id):
    """When a person joined Telegram, for the contact card, or None.

    ``{'year', 'month', 'approx', 'after'}``: the month Telegram sent (``approx`` false), else an
    estimate from ``user_id``. Past the newest known point it says only "after" that month."""
    exact = registration_month(registration)
    if exact:
        return {'year': exact[0], 'month': exact[1], 'approx': False, 'after': False}
    if type(user_id) is not int or user_id <= 0:
        return None
    if user_id >= _IDS[-1]:
        return _month(_POINTS[-1][1], True, user_id > _IDS[-1])
    if user_id <= _IDS[0]:
        return _month(_POINTS[0][1], True)
    upper = bisect_right(_IDS, user_id)
    (low_id, low_time), (high_id, high_time) = _POINTS[upper - 1], _POINTS[upper]
    return _month(low_time + (user_id - low_id) / (high_id - low_id) * (high_time - low_time), True)
