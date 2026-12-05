#!/usr/bin/env python3
"""Filing window for a Ley 14/2013 (UGE-CE) renewal.

Rule (Ministry sheet 67): file from 60 calendar days before the permit's
expiry; exceptionally up to 90 calendar days after expiry (possible
sanction proceedings). A timely filing extends the current permit until the
resolution.

Usage:
  renewal_window.py 2027-02-20
  renewal_window.py titular=20/02/2027 spouse=20/02/2027 --today 2026-12-20
  renewal_window.py 2027-02-20 --json

Dates: YYYY-MM-DD or DD/MM/YYYY. Standard library only.
Exit code: 0 if every permit can still be filed in time (before or within
the window, or in the post-expiry grace), 1 if any is beyond the grace
period, 2 on bad input.
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta

BEFORE_DAYS = 60
AFTER_DAYS = 90


def parse_date(text):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"cannot parse date {text!r}; use YYYY-MM-DD or DD/MM/YYYY")


def analyse(label, expiry, today):
    opens = expiry - timedelta(days=BEFORE_DAYS)
    on_time_until = expiry
    grace_until = expiry + timedelta(days=AFTER_DAYS)
    if today < opens:
        status = "NOT_YET_OPEN"
        msg = f"window opens in {(opens - today).days} day(s), on {opens.isoformat()}"
    elif today <= on_time_until:
        status = "OPEN"
        msg = f"window is open; {(on_time_until - today).days} day(s) left before expiry"
    elif today <= grace_until:
        status = "GRACE"
        msg = (f"permit expired {(today - expiry).days} day(s) ago; filing still "
               f"accepted until {grace_until.isoformat()} but may trigger sanction "
               "proceedings; file immediately and consider professional advice")
    else:
        status = "CLOSED"
        msg = (f"more than {AFTER_DAYS} days after expiry; this skill does not cover "
               "this situation; seek professional advice")
    # A practical target: soon after opening, but not in the past.
    target = max(opens + timedelta(days=7), today)
    if target > on_time_until:
        target = today
    return {
        "label": label,
        "expiry": expiry.isoformat(),
        "window_opens": opens.isoformat(),
        "on_time_until": on_time_until.isoformat(),
        "grace_until": grace_until.isoformat(),
        "status": status,
        "message": msg,
        "suggested_target_date": target.isoformat() if status in ("NOT_YET_OPEN", "OPEN") else None,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("expiries", nargs="+", help="DATE or LABEL=DATE (one per permit)")
    ap.add_argument("--today", help="override today's date (testing)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    try:
        today = parse_date(args.today) if args.today else date.today()
        items = []
        for i, token in enumerate(args.expiries, 1):
            if "=" in token:
                label, _, d = token.partition("=")
            else:
                label, d = f"permit{i}", token
            items.append(analyse(label, parse_date(d), today))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OverflowError:  # e.g. 9999-12-31 plus the grace period
        print("error: date out of range", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"today": today.isoformat(), "permits": items}, indent=2))
    else:
        print(f"Today: {today.isoformat()}  (window = {BEFORE_DAYS} days before .. {AFTER_DAYS} days after expiry)")
        for it in items:
            print(f"\n[{it['label']}] expiry {it['expiry']}")
            print(f"  window opens : {it['window_opens']}")
            print(f"  on time until: {it['on_time_until']}")
            print(f"  grace until  : {it['grace_until']}  (post-expiry, risk of sanction)")
            print(f"  status       : {it['status']} - {it['message']}")
            if it["suggested_target_date"]:
                print(f"  suggested filing target: {it['suggested_target_date']} "
                      "(early in the window leaves time to fix problems)")
        print("\nA timely application keeps the current permit valid until the resolution.")
    return 1 if any(it["status"] == "CLOSED" for it in items) else 0


if __name__ == "__main__":
    sys.exit(main())
