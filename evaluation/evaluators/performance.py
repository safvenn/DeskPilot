"""API latency statistics (seconds)."""
from statistics import mean

def performance_metrics(rows):
    values = sorted(r["latency_seconds"] for r in rows if "latency_seconds" in r)
    def percentile(p):
        if not values:
            return None
        index = (len(values) - 1) * p
        lo = int(index)
        hi = min(lo + 1, len(values) - 1)
        return round(values[lo] + (values[hi] - values[lo]) * (index - lo), 3)
    return {"count": len(values), "mean": round(mean(values), 3) if values else None,
            "p50": percentile(.5), "p95": percentile(.95)}
