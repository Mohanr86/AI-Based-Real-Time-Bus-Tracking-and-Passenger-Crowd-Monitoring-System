"""Schedule via cron in the API environment. Never auto-promote."""

from backend.app.models import Session
from ai_engine.learning import fit

if __name__ == "__main__":
    with Session() as session:
        for kind in ("eta", "crowd", "15min", "30min"):
            print(kind, fit(session, kind))
