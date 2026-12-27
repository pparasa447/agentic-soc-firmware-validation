"""Read-only, best-effort Linux sampling. Never change host power policy."""
import time
from pathlib import Path


def number(path):
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def ticks(root):
    fields = (root / "proc/stat").read_text().splitlines()[0].split()
    if fields[0] != "cpu" or len(fields) < 6:
        raise ValueError("No aggregate CPU counters")
    values = list(map(int, fields[1:9]))
    return sum(values), values[3] + values[4]


def delta_power(before, after, maximum, seconds):
    if None in (before, after) or seconds <= 0:
        return None
    delta = after - before
    if delta < 0:
        if not maximum or max(before, after) > maximum:
            return None
        delta += maximum
    return round(delta / 1e6 / seconds, 3)


def collect(count=6, interval=0.25, root=Path("/")):
    if not 1 <= count <= 120 or not 0.05 <= interval <= 5:
        raise ValueError("Use 1–120 samples and intervals of 0.05–5 seconds")
    sys = root / "sys"
    cpu = sys / "devices/system/cpu/cpu0"
    rapl = sys / "class/powercap/intel-rapl:0"
    ceiling = number(rapl / "max_energy_range_uj")
    rows = []
    start = prev = time.monotonic()
    total, idle = ticks(root)
    energy = number(rapl / "energy_uj")
    for _ in range(count):
        time.sleep(interval)
        now = time.monotonic()
        t, i = ticks(root)
        e = number(rapl / "energy_uj")
        freq = number(cpu / "cpufreq/scaling_cur_freq")
        temps = [number(p) for p in (sys / "class/thermal").glob("thermal_zone*/temp")]
        temp = max((v for v in temps if v is not None and -40000 <= v <= 180000), default=None)
        busy = round(100 * (1 - (i-idle)/(t-total)), 2) if 0 <= i-idle <= t-total and t > total else None
        rows.append(dict(ms=round(1000*(now-start)), busy_pct=busy,
                         mhz=None if freq is None else freq/1000,
                         zone_c=None if temp is None else temp/1000,
                         watts=delta_power(energy, e, ceiling, now-prev)))
        prev, total, idle, energy = now, t, i, e
    return {"source": "linux", "rows": rows}
