"""Lifecycle contracts. Budgets are example lab targets in milliseconds."""
BOOT = [("firmware",1500), ("memory_ready",3000), ("bootloader",2000),
        ("kernel",1500), ("drivers_ready",4000), ("userspace_ready",5000)]
ENTRY = [("freeze",500), ("devices_suspended",1000), ("wake_armed",300)]
EXIT = [("wake",None), ("devices_resumed",1500), ("thaw",500), ("health_ok",2000)]
FLOWS = {
    "cold": [("power_on",None), ("power_good",500), ("reset_release",300)] + BOOT,
    "warm": [("reboot",None), ("shutdown_complete",3000), ("reset",500)] + BOOT,
    "s2idle": [("suspend",None)] + ENTRY + [("idle_loop",500)] + EXIT,
    "deep": [("suspend",None)] + ENTRY + [("platform_sleep",500), ("wake",None),
            ("platform_restore",1000)] + EXIT[1:],
}


def example(flow):
    events, ms = [], 0
    for name, budget in FLOWS[flow]:
        ms += budget // 3 if budget else (10000 if name == "wake" else 0)
        events.append({"stage": name, "ms": ms})
    return {"source":"synthetic", "flow":flow, "events":events}


def analyze_flow(data):
    if data.get("source") not in ("synthetic","lab"):
        raise ValueError("Specify synthetic or lab")
    flow = data["flow"]
    expected = dict(FLOWS[flow])
    events = data["events"]
    if not isinstance(events,list) or not 1 <= len(events) <= 200:
        raise ValueError("Supply one cycle, 1–200 events")
    seen, issues, timeline = {}, [], []
    previous = -1
    for index,event in enumerate(events, 1):
        name, ms = event["stage"], event["ms"]
        if name not in expected or type(ms) is not int or ms < 0 or ms > 10**12:
            raise ValueError("Invalid stage or timestamp")
        if ms < previous:
            raise ValueError("Use one continuous clock across reset and sleep")
        previous = ms
        if name in seen:
            issues.append(dict(code="duplicate", stage=name, rows=[index]))
        seen[name] = index
    missing = [k for k in expected if k not in seen]
    order = [list(expected).index(e["stage"]) for e in events]
    for j in range(1,len(events)):
        name = events[j]["stage"]
        if order[j] < order[j-1]:
            issues.append(dict(code="order", stage=name, rows=[j,j+1]))
        if order[j] != order[j-1]+1:
            continue
        elapsed = events[j]["ms"] - events[j-1]["ms"]
        limit = expected[name]
        timeline.append(dict(stage=name, delta_ms=elapsed, budget_ms=limit))
        if limit is not None and elapsed > limit:
            issues.append(dict(code="slow", stage=name, rows=[j,j+1]))
    valid = not missing and order == list(range(len(expected)))
    metrics = {}
    if valid:
        points = {e["stage"]:e["ms"] for e in events}
        if "wake" in points:
            entry = points.get("idle_loop",points.get("platform_sleep"))
            metrics = dict(entry_ms=entry-points["suspend"], sleep_window_ms=points["wake"]-entry,
                           resume_ms=points["health_ok"]-points["wake"])
            if metrics["sleep_window_ms"] < 1000:
                issues.append(dict(code="early_wake",stage="wake",rows=[seen["wake"]-1,seen["wake"]]))
        else:
            metrics["boot_ms"] = events[-1]["ms"] - events[0]["ms"]
    return dict(source=data["source"], flow=flow, status="FAIL" if issues else "INCOMPLETE" if missing else "PASS",
                missing=missing, findings=issues, timeline=timeline, metrics=metrics)


def kernel_sleep(log):
    """Extract kernel envelope only. dmesg clocks can exclude suspended time."""
    import re
    start, pairs, orphan = None, [], []
    for line_no, line in enumerate(log.splitlines(),1):
        match = re.search(r"PM: suspend entry [(](s2idle|deep|shallow)[)]",line)
        if match:
            if start:
                orphan.append(start[1])
            start = match[1], line_no
        elif "PM: suspend exit" in line:
            if start:
                pairs.append({"mode":start[0],"lines":[start[1],line_no]})
                start = None
            else:
                orphan.append(line_no)
    if start:
        orphan.append(start[1])
    return {"pairs":pairs,"unmatched_lines":orphan,"status":"REVIEW" if orphan else "OBSERVED" if pairs else "NO_DATA"}
