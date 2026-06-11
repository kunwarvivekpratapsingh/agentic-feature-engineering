"""Smoke tests for the fe-harness (no LLM calls)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fe_harness.config import CVStrategy, FEConfig, TaskType, ensure_project_dir
from fe_harness.evals.scoring import rank_all, score_feature
from fe_harness.memory import FeatureLedger
from fe_harness.report import generate_report
from fe_harness.sandbox import Sandbox
from fe_harness.state import Phase, StateMachine
from fe_harness.trace import TraceWriter
from fe_harness.tools.builtins import ToolContext


@pytest.fixture
def project(tmp_path: Path) -> dict:
    ds = tmp_path / "dataset.csv"
    pd.DataFrame({
        "a": list(range(40)),
        "b": [i % 7 for i in range(40)],
        "target": [(i % 2) for i in range(40)],
    }).to_csv(ds, index=False)
    ensure_project_dir(tmp_path)
    cfg = FEConfig(
        dataset_path=str(ds),
        target_column="target",
        task_type=TaskType.CLASSIFICATION,
        cv_strategy=CVStrategy.KFOLD,
    )
    cfg.save(tmp_path)
    led = FeatureLedger(tmp_path / ".fe" / "ledger.sqlite")
    run = led.create_run(cfg.model_dump(mode="json"))
    return {"root": tmp_path, "cfg": cfg, "ledger": led, "run_id": run.id}


def test_ledger_crud(project):
    led: FeatureLedger = project["ledger"]
    rid = project["run_id"]
    f = led.add_feature(rid, "a_plus_b", "interaction", "test", code="save(df['a']+df['b'])")
    assert f.id
    assert led.get_feature_by_name(rid, "a_plus_b").name == "a_plus_b"
    led.update_feature(f.id, status="implemented", dtype="int64")
    assert led.list_features(rid, status="implemented")[0].name == "a_plus_b"


def test_state_machine(project):
    sm = StateMachine(project["ledger"], project["run_id"])
    assert sm.current == Phase.INIT
    sm.set_phase(Phase.PROFILE)
    assert sm.current == Phase.PROFILE
    assert sm.needs_approval(Phase.UNDERSTAND) is True
    assert sm.needs_approval(Phase.HYPOTHESISE) is True
    assert sm.needs_approval(Phase.GENERATE) is False


def test_trace_writer(tmp_path):
    p = tmp_path / "trace.jsonl"
    tw = TraceWriter(p, run_id="r1")
    tw.next_turn()
    tw.write("agent_message", "profiler", {"content": "hi"},
             input_tokens=10, output_tokens=2, cost_usd=0.001)
    events = TraceWriter.read(p)
    assert events and events[0]["agent"] == "profiler"
    assert events[0]["input_tokens"] == 10


def test_scoring_and_ranking(project):
    df = pd.read_csv(project["cfg"].dataset_path)
    y = df["target"]
    feats = {
        "a_mod_2":   (df["a"] % 2).astype(float),  # perfect match
        "b_const":   pd.Series([1.0] * len(df)),    # constant
        "a_plus_b":  (df["a"] + df["b"]).astype(float),
        "a_mod_2_v2": (df["a"] % 2).astype(float),  # redundant
    }
    sc = score_feature("a_mod_2", feats["a_mod_2"], y, task_type="classification")
    assert sc["abs_corr"] > 0.9
    ranked = rank_all(features=feats, y=y, task_type="classification", cv_folds=4)
    names = [r["name"] for r in ranked]
    # the perfectly-correlated one should be top
    assert names[0] == "a_mod_2"
    # redundant copy should be flagged not retained
    assert any(r["name"] == "a_mod_2_v2" and not r["scores"]["retained"]
               for r in ranked)


def test_sandbox_subprocess_runs(project, tmp_path):
    sb = Sandbox(timeout_s=20, memory_mb=2048)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = """
import os, json
import pandas as pd
df = pd.read_csv(os.environ['DATASET_PATH'])
print(json.dumps({"shape": list(df.shape)}))
"""
    r = sb.run(code, project["cfg"].dataset_path, out_dir)
    assert r.returncode == 0, r.stderr
    assert "shape" in r.stdout


def test_tool_write_feature_end_to_end(project):
    sb = Sandbox(timeout_s=20, memory_mb=2048)
    tw = TraceWriter(project["root"] / ".fe" / "traces" / "t.jsonl",
                     run_id=project["run_id"])
    ctx = ToolContext(
        root=project["root"], config=project["cfg"],
        run_id=project["run_id"], ledger=project["ledger"],
        sandbox=sb, trace=tw,
    )
    res = ctx.write_feature({
        "name": "a_plus_b",
        "family": "interaction",
        "description": "sum of a and b",
        "rationale": "test",
        "code": "save(df['a'] + df['b'])",
    })
    assert res["status"] == "implemented", res
    assert res["dtype"] in {"int64", "Int64", "float64"}
    rec = project["ledger"].get_feature_by_name(project["run_id"], "a_plus_b")
    assert rec.status == "implemented"
    assert rec.artifact_path and Path(rec.artifact_path).exists()


def test_report_generation(project):
    sb = Sandbox(timeout_s=20, memory_mb=2048)
    tw = TraceWriter(project["root"] / ".fe" / "traces" / "t.jsonl",
                     run_id=project["run_id"])
    ctx = ToolContext(
        root=project["root"], config=project["cfg"],
        run_id=project["run_id"], ledger=project["ledger"],
        sandbox=sb, trace=tw,
    )
    ctx.write_feature({"name": "a_plus_b", "family": "interaction",
                       "description": "sum", "rationale": "x",
                       "code": "save(df['a'] + df['b'])"})
    # rank pass
    from fe_harness.agents.evaluator import EvaluatorAgent
    EvaluatorAgent().run(config=project["cfg"], run_id=project["run_id"],
                         ledger=project["ledger"], trace=tw)
    md_path, json_path = generate_report(
        project["root"], project["run_id"], project["cfg"], project["ledger"])
    assert md_path.exists() and json_path.exists()
    payload = json.loads(json_path.read_text())
    assert payload["totals"]["n_features"] >= 1
