"""Exercise nominal operation, injected failures and a known resume regression."""
import json
from pathlib import Path
from soc.model import simulate
from soc.checks import analyze
from soc.flows import analyze_flow
from soc.baseline import compare

expected = {"nominal":[],"hot":[],"stuck-dvfs":["dvfs"],"cooling-fault":["thermal"],"idle-blocked":["idle"]}
observed = {case:[f["code"] for f in analyze(simulate(case))["findings"]] for case in expected}
flows = {name:json.loads(Path("examples",name+".json").read_text())
         for name in ("cold","warm","deep","s2idle","slow-resume")}
status = {k:analyze_flow(v)["status"] for k,v in flows.items()}
delta = compare(flows["deep"],flows["slow-resume"])[0]
print(json.dumps({"faults":observed,"cycles":status,"largest_regression":delta}))
if observed != expected or any(v != ("FAIL" if k=="slow-resume" else "PASS") for k,v in status.items()):
    raise SystemExit("Unexpected model or lifecycle verdict")
if delta["stage"] != "health_ok" or delta["delta_ms"] != 2500:
    raise SystemExit("Resume attribution changed")
