"""Optional snapshots on Linux. Caller controls the test, never this module."""
import json
import time
from pathlib import Path
from .telemetry import number


def snapshot(root=Path("/sys")):
    pmc = root / "kernel/debug/pmc_core/slp_s0_residency_usec"
    cpu = root / "devices/system/cpu/cpu0/cpuidle"
    return {"boot_ms":round(time.clock_gettime(time.CLOCK_BOOTTIME)*1000),
            "s0ix_us":number(pmc),
            "cpu0_idle_us":{p.name:number(p/"time") for p in cpu.glob("state*")},
            "device_counts":{bus:len(list((root/"bus"/bus/"devices").iterdir()))
                             if (root/"bus"/bus/"devices").is_dir() else None
                             for bus in ("pci","usb","thunderbolt")}}


def compare(before,after):
    elapsed = after["boot_ms"] - before["boot_ms"]
    if elapsed <= 0:
        raise ValueError("Snapshots must be ordered within the same boot")
    a,b = before["s0ix_us"],after["s0ix_us"]
    valid = None not in (a,b) and 0 <= b-a <= elapsed*1000
    changes = {}
    for bus,n in before["device_counts"].items():
        m = after["device_counts"].get(bus)
        if n is not None and m is not None and m != n:
            changes[bus] = m-n
    return {"window_ms":elapsed,"s0ix_window_pct":round((b-a)/(elapsed*10),2) if valid else None,
            "device_count_changes":changes,
            "cpu0_idle_delta_us":{k:after["cpu0_idle_us"][k]-v for k,v in before["cpu0_idle_us"].items()
                                  if v is not None and after["cpu0_idle_us"].get(k) is not None
                                  and after["cpu0_idle_us"][k] >= v}}


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        result = snapshot()
    elif len(sys.argv) == 3:
        result = compare(*(json.loads(Path(p).read_text()) for p in sys.argv[1:]))
    else:
        raise SystemExit("Use no arguments for snapshot, or two JSON paths for comparison")
    print(json.dumps(result,indent=2))
