"""Behavioral test double. All timings, operating points and limits are illustrative."""
CASES = ("nominal", "stuck-dvfs", "hot", "cooling-fault", "idle-blocked")


def simulate(case):
    if case not in CASES:
        raise ValueError("Unknown scenario")
    rows = []
    freq, temp, idle = 800, 45.0, 0
    for tick in range(40):
        busy = 95 if 5 <= tick < 25 else 2
        request = 3200 if busy > 50 else 800
        if tick == 12 and case in ("hot", "cooling-fault"):
            temp = 99.0
        limited = temp >= 90
        target = min(1600, request) if limited and case != "cooling-fault" else request
        if case != "stuck-dvfs":
            freq += max(-800, min(800, target - freq))
        idle = idle + 1 if busy < 5 else 0
        state = "C6" if idle >= 3 and case != "idle-blocked" else "C0"
        voltage = 0.7 + freq / 8000
        watts = 0.4 if state == "C6" else 3 + 0.006 * freq * voltage**2 * busy/100
        rows.append(dict(ms=tick*100, busy_pct=busy, request_mhz=request, mhz=freq,
                         zone_c=round(temp, 2), watts=round(watts, 2), state=state))
        temp += (watts - (temp-35)*0.6) * 0.03
    return {"source":"model", "case":case, "rows":rows}
