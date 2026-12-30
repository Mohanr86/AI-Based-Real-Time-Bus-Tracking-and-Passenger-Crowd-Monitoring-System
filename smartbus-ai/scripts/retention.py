"""Preview or apply an operator-approved retention window to raw GPS and inbox data."""

import argparse
from backend.app.models import Session, GPS, Trip, Notice, now


def prune(s, days, apply=False):
    if days < 1:
        raise ValueError("Use a positive retention period")
    cutoff = now() - days * 86400
    completed = s.query(Trip.id).filter(Trip.end < cutoff)
    queries = {
        "gps": s.query(GPS).filter(GPS.trip.in_(completed), GPS.ts < cutoff),
        "read_notifications": s.query(Notice).filter(
            Notice.seen.is_(True), Notice.ts < cutoff
        ),
    }
    sizes = {k: q.count() for k, q in queries.items()}
    if apply:
        for q in queries.values():
            q.delete(synchronize_session=False)
        s.commit()
    return sizes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with Session() as s:
        print(
            "Removed" if args.apply else "Would remove", prune(s, args.days, args.apply)
        )
