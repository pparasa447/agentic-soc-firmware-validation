"""Local retrieval and optional Ollama inference. No model controls test results."""
import json
import re
import urllib.request
from typing import TypedDict

NOTES = {
    "thermal":"Compare the modeled cap with delivered frequency. Check enforcement delay and hysteresis.",
    "hot_zone":"Identify the thermal zone and its actual trip points. A hot zone may be unrelated to the CPU.",
    "dvfs":"Compare requested and delivered performance, workload, thermal limits and package power.",
    "idle":"Look for wake timers, IRQ activity, latency constraints and busy devices.",
    "slow":"Inspect the two bounding markers. Compare identical hardware and firmware configurations.",
    "early_wake":"Check armed wake sources, timer deadline and the first interrupt after sleep entry.",
    "order":"Check marker definitions, cycle boundaries and clock synchronization.",
    "duplicate":"Check for mixed cycles or duplicate log sources.",
}


class State(TypedDict, total=False):
    report: dict
    evidence: list
    notes: list
    result: dict


def retrieve(state):
    report = state["report"]
    evidence = report["findings"][:10]
    notes = [NOTES[f["code"]] for f in evidence]
    if report["missing"]:
        notes.append("Collect missing evidence before drawing a conclusion.")
    return {"evidence":evidence, "notes":notes}


def ollama(prompt):
    payload = json.dumps({"model":"qwen2.5:3b","prompt":prompt,"stream":False,
                          "options":{"temperature":0,"num_predict":250}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate",payload,
                                 {"Content-Type":"application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=60) as r:
        return json.loads(r.read(1000000))["response"]


def investigate(report, model=ollama):
    from langgraph.graph import StateGraph, START, END

    def infer(s):
        refs = {n for f in s["evidence"] for n in f["rows"]}
        if not refs:
            return {"result":{"status":"no finding to explain"}}
        prompt = "Suggest a diagnostic check, cite [row N]. Never assert a cause. " + json.dumps(
            {"source":report["source"],"findings":s["evidence"],"notes":s["notes"]})
        answer = model(prompt)
        cited = {int(n) for n in re.findall(r"\[row (\d{1,8})\]",answer)}
        return {"result":{"hypothesis":answer,"verified_cause":False,
                          "references_match":bool(cited) and cited <= refs}}

    graph = StateGraph(State)
    graph.add_node("retrieve",retrieve)
    graph.add_node("explain",infer)
    graph.add_edge(START,"retrieve")
    graph.add_edge("retrieve","explain")
    graph.add_edge("explain",END)
    return graph.compile().invoke({"report":report})["result"]
