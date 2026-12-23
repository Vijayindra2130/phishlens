"""Keep scores (never URLs) and check whether live traffic has drifted."""
import math
import sqlite3
import time
from contextlib import closing

BINS = 10
MIN_FOR_DRIFT = 100


def histogram(scores) -> list[float]:
    """Share of scores in each of ten equal bins."""
    counts = [0] * BINS
    for score in scores:
        counts[min(int(score * BINS), BINS - 1)] += 1
    total = sum(counts) or 1
    return [count / total for count in counts]


def psi(expected: list[float], actual: list[float]) -> float:
    """Population Stability Index. Above 0.2 is commonly treated as drift."""
    floor = 1e-4
    return sum(
        (max(a, floor) - max(e, floor)) * math.log(max(a, floor) / max(e, floor))
        for e, a in zip(expected, actual)
    )


class Monitor:
    def __init__(self, path: str):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS predictions "
                "(at REAL, score REAL, risk TEXT, ms REAL)"
            )

    def record(self, score: float, risk: str, ms: float) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO predictions VALUES (?, ?, ?, ?)",
                (time.time(), score, risk, ms),
            )

    def stats(self, baseline: list[float]) -> dict:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                "SELECT score, risk, ms FROM predictions ORDER BY at DESC LIMIT 1000"
            ).fetchall()
        result = {
            "checked": len(rows),
            "high_risk": sum(risk == "high" for _, risk, _ in rows),
            "average_ms": round(sum(r[2] for r in rows) / len(rows), 2) if rows else 0,
            "psi": None,
            "drift": f"needs {MIN_FOR_DRIFT} checks",
        }
        if len(rows) >= MIN_FOR_DRIFT:
            value = psi(baseline, histogram(r[0] for r in rows))
            result["psi"] = round(value, 3)
            result["drift"] = "yes" if value > 0.2 else "no"
        return result
