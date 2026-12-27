"""Generate a standalone offline HTML report with no remote scripts."""
import json
from pathlib import Path
from .checks import analyze
from .flows import analyze_flow
from .agent import retrieve


def render(paths):
    reports = []
    for path in paths:
        data = json.loads(path.read_text())
        report = analyze_flow(data) if "flow" in data else analyze(data)
        report["notes"] = retrieve({"report":report})["notes"]
        reports.append([path.stem,report,data.get("events",data.get("rows"))])
    return Path(__file__).with_name("view.html").read_text().replace("REPORTDATA",json.dumps(reports).replace("<",r"\u003c"))


if __name__ == "__main__":
    import sys
    paths = list(map(Path,sys.argv[1:])) or sorted(Path("examples").glob("*.json"))
    print(render(paths))
