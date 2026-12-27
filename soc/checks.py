"""Evidence references are one-based sample numbers."""
from math import isfinite
from statistics import mean

METRICS = ("busy_pct", "mhz", "zone_c", "watts", "request_mhz")


def validate(trace):
    if not isinstance(trace, dict) or trace.get("source") not in ("linux", "model"):
        raise ValueError("Expected linux or model trace")
    rows = trace.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10000:
        raise ValueError("Expected 1–10000 rows")
    last = -1
    for r in rows:
        if not isinstance(r, dict) or type(r.get("ms")) is not int or r["ms"] <= last:
            raise ValueError("Expected increasing millisecond timestamps")
        last = r["ms"]
        for k in METRICS:
            v = r.get(k)
            if v is None and trace["source"] == "linux":
                continue
            if type(v) not in (int, float) or abs(v) > 1e10 or not isfinite(v):
                raise ValueError("Invalid " + k)
            if (k != "zone_c" and v < 0) or (k == "busy_pct" and v > 100):
                raise ValueError("Out of range " + k)
        if trace["source"] == "model" and r.get("state") not in ("C0", "C6"):
            raise ValueError("Missing modeled idle state")
    return rows


def analyze(trace):
    rows = validate(trace)
    modeled = trace["source"] == "model"
    stats = {}
    for k in METRICS:
        values = [r[k] for r in rows if r.get(k) is not None]
        if values:
            stats[k] = dict(samples=len(values), avg=round(mean(values), 3), peak=max(values))
    rules = {"thermal": [], "dvfs": [], "idle": [], "hot_zone": []}
    duration = dict.fromkeys(rules)
    for i, r in enumerate(rows, 1):
        hot = r.get("zone_c") is not None and r["zone_c"] >= 90
        checks = {"hot_zone": (hot, 0)}
        if modeled:
            checks = {"thermal": (hot and r["mhz"] > 1600, 200),
                      "dvfs": (not hot and r["request_mhz"] > r["mhz"] + 200, 300),
                      "idle": (r["busy_pct"] < 5 and r["state"] != "C6", 300)}
        for key, (bad, delay) in checks.items():
            if not bad:
                duration[key] = None
            elif duration[key] is None:
                duration[key] = r["ms"]
            if bad and r["ms"] - duration[key] >= delay:
                rules[key].append(i)
    findings = [{"code":k, "rows":v} for k,v in rules.items() if v]
    status = ("FAIL" if findings else "PASS") if modeled else ("REVIEW" if findings else "OBSERVED")
    return dict(source=trace["source"], status=status, stats=stats, findings=findings,
                missing=[k for k in METRICS[:4] if k not in stats])
