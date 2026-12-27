import json
import subprocess
import sys
from pathlib import Path
import pytest
from soc.checks import analyze
from soc.model import simulate, CASES
from soc.flows import analyze_flow, kernel_sleep, example, FLOWS
from soc.telemetry import delta_power, collect
from soc.residency import compare
from soc.agent import investigate
from soc.dashboard import render
from soc.server import check_lifecycle, check_samples


@pytest.mark.parametrize("case,expected",list(zip(CASES,[[],["dvfs"],[],["thermal"],["idle"]])))
def test_model(case,expected):
    data = simulate(case)
    assert json.loads(Path(f"examples/{case}.json").read_text()) == data
    report = analyze(data)
    assert [f["code"] for f in report["findings"]] == expected
    assert report["status"] == ("FAIL" if expected else "PASS")


@pytest.mark.parametrize("mode",FLOWS)
def test_cycle(mode):
    data = example(mode)
    assert analyze_flow(data)["status"] == "PASS"
    data["events"].pop(2)
    report = analyze_flow(data)
    assert report["status"] == "INCOMPLETE" and not report["metrics"]


@pytest.mark.parametrize("mode",FLOWS)
def test_bad_order(mode):
    data = example(mode)
    a,b = data["events"][:2]
    a["stage"], b["stage"] = b["stage"], a["stage"]
    assert "order" in [f["code"] for f in analyze_flow(data)["findings"]]


@pytest.mark.parametrize("mode",FLOWS)
def test_duplicate(mode):
    data = example(mode)
    data["events"].append(data["events"][-1])
    assert analyze_flow(data)["findings"][0]["code"] == "duplicate"


def test_sleep_accounting():
    report = analyze_flow(json.loads(Path("examples/slow-resume.json").read_text()))
    assert report["metrics"] == dict(entry_ms=765,sleep_window_ms=10000,resume_ms=4165)
    assert report["findings"][0]["stage"] == "health_ok"


def test_wake():
    data = example("s2idle")
    for event in data["events"][5:]:
        event["ms"] -= 9800
    assert analyze_flow(data)["findings"][0]["code"] == "early_wake"


def test_bad_clock():
    data = example("warm")
    data["events"][-1]["ms"] = 0
    with pytest.raises(ValueError):
        analyze_flow(data)


def test_kernel():
    log = "PM: suspend entry (s2idle)\nPM: suspend exit\nPM: suspend entry (deep)"
    r = kernel_sleep(log)
    assert r["pairs"] == [{"mode":"s2idle","lines":[1,2]}]
    assert r["unmatched_lines"] == [3]


@pytest.mark.parametrize("val",[-1,101,None,True,float("nan"),float("inf")])
def test_invalid(val):
    data = simulate("nominal")
    data["rows"][0]["busy_pct"] = val
    with pytest.raises(ValueError):
        analyze(data)


def test_rapl():
    assert delta_power(900000,100000,1000000,.1) == 2
    assert delta_power(900000,100000,None,.1) is None
    assert delta_power(0,1000000,None,1) == 1


def test_linux(tmp_path):
    (tmp_path/"proc").mkdir()
    (tmp_path/"proc/stat").write_text("cpu  1 2 3 4 5 6 7 8")
    data = collect(1,.05,tmp_path)
    assert analyze(data)["missing"] == ["busy_pct","mhz","zone_c","watts"]


def test_zone_warning():
    r = analyze({"source":"linux","rows":[{"ms":0,"zone_c":94}]})
    assert r["status"] == "REVIEW" and r["findings"][0]["code"] == "hot_zone"


def test_residency():
    a = dict(boot_ms=0,s0ix_us=200,cpu0_idle_us={"state1":30},device_counts={"pci":2})
    b = dict(boot_ms=100,s0ix_us=80200,cpu0_idle_us={"state1":90},device_counts={"pci":1})
    result = compare(a,b)
    assert result == dict(window_ms=100,s0ix_window_pct=80,cpu0_idle_delta_us={"state1":60},
                          device_count_changes={"pci":-1})
    assert compare(a,dict(b,s0ix_us=0))["s0ix_window_pct"] is None


@pytest.mark.parametrize("text,ok",[("review [row 9]",True),("check [row 1]",False),("guess",False)])
def test_graph(text,ok):
    report = analyze(simulate("stuck-dvfs"))
    assert investigate(report,lambda p:text)["references_match"] == ok


def test_mcp():
    assert check_samples(simulate("hot"))["status"] == "PASS"
    assert check_lifecycle(example("cold"))["status"] == "PASS"


def test_html():
    page = render(sorted(Path("examples").glob("*.json")))
    assert "slow-resume" in page and "REPORTDATA" not in page


@pytest.mark.parametrize("case,code",[("nominal",0),("idle-blocked",1),("bogus",2)])
def test_exit(case,code):
    assert subprocess.run([sys.executable,"-m","soc","--simulate",case,"--gate"]).returncode == code


def test_baseline():
    from soc.baseline import compare as diff
    current = json.loads(Path("examples/slow-resume.json").read_text())
    report = diff(example("deep"), current)
    assert report[0]["stage"] == "health_ok" and report[0]["delta_ms"] == 2500
    assert "wake" not in [r["stage"] for r in report]
    with pytest.raises(ValueError):
        diff(example("s2idle"),current)
