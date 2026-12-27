"""Compare two complete cycles within a flow. Positive delta means longer."""
import json
from pathlib import Path
from .flows import analyze_flow


def compare(base, current):
    a,b = map(analyze_flow,(base,current))
    if (a["flow"],a["source"]) != (b["flow"],b["source"]) or not (a["metrics"] and b["metrics"]):
        raise ValueError("Use complete ordered cycles of the same source and flow")
    differences = []
    for old,new in zip(a["timeline"],b["timeline"]):
        if new["stage"] == "wake":
            continue
        delta = new["delta_ms"] - old["delta_ms"]
        differences.append(dict(stage=new["stage"],base_ms=old["delta_ms"],
                                current_ms=new["delta_ms"],delta_ms=delta))
    return sorted(differences,key=lambda item:item["delta_ms"],reverse=True)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("Supply baseline and candidate cycle JSON paths")
    print(json.dumps(compare(*(json.loads(Path(p).read_text()) for p in sys.argv[1:])),indent=2))
