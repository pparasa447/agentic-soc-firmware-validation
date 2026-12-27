import json
from pathlib import Path
from soc.model import CASES,simulate
from soc.flows import FLOWS,example


def save(name, data):
    Path("examples",name+".json").write_text(json.dumps(data,indent=2)+"\n")


for case in CASES:
    save(case, simulate(case))
for flow in FLOWS:
    save(flow,example(flow))
slow = example("deep")
slow["events"][-1]["ms"] += 2500
save("slow-resume",slow)
partial = example("cold")
partial["events"].pop(4)
save("missing-memory",partial)
