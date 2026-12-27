import argparse
import json
from pathlib import Path
from .agent import investigate, retrieve
from .checks import analyze
from .flows import analyze_flow, kernel_sleep
from .model import simulate, CASES
from .telemetry import collect


def main():
    p = argparse.ArgumentParser(description="Offline SoC validation")
    action = p.add_mutually_exclusive_group(required=True)
    action.add_argument("--simulate",choices=CASES)
    action.add_argument("--collect",action="store_true")
    action.add_argument("--input",type=Path)
    action.add_argument("--kernel-log",type=Path)
    p.add_argument("--ai",action="store_true")
    p.add_argument("--save",type=Path)
    p.add_argument("--gate",action="store_true")
    args = p.parse_args()
    try:
        src = args.input or args.kernel_log
        if src and src.stat().st_size > 4_000_000:
            raise ValueError("Input exceeds 4 MB")
        if args.kernel_log:
            report = kernel_sleep(src.read_text(errors="replace"))
            if args.gate or args.ai:
                p.error("Kernel envelopes are observation only")
        else:
            data = json.loads(src.read_text()) if src else collect() if args.collect else simulate(args.simulate)
            report = analyze_flow(data) if "flow" in data else analyze(data)
            report["guidance"] = retrieve({"report":report})["notes"]
            if args.ai:
                report["ai"] = investigate(report)
        if args.save:
            with args.save.open("x") as out:
                json.dump(report if args.kernel_log else data,out,indent=2)
        print(json.dumps(report,indent=2))
        return int(args.gate and report["status"] != "PASS")
    except (ImportError, ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
