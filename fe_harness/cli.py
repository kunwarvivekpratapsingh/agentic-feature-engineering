"""Typer CLI exposing all `/fe-*` slash commands."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.prompt import Prompt
from rich.table import Table

from .agents.orchestrator import Orchestrator
from .config import (
    CVStrategy,
    FEConfig,
    PROJECT_DIR_NAME,
    TaskType,
    ensure_project_dir,
    project_dir,
)
from .memory import FeatureLedger
from .state import Phase, StateMachine
from .trace import TraceWriter

# Load .env from project root (or whatever directory we're invoked from)
for env_path in (Path.cwd() / ".env", Path(__file__).resolve().parents[1] / ".env"):
    if env_path.exists():
        load_dotenv(env_path)
        break

app = typer.Typer(
    help="Agentic Feature Engineering Harness — Claude Code slash commands.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


def _root(path: Optional[Path]) -> Path:
    return (path or Path.cwd()).resolve()


def _ledger(root: Path) -> FeatureLedger:
    return FeatureLedger(root / PROJECT_DIR_NAME / "ledger.sqlite")


def _resolve_run_id(root: Path, run_id: Optional[str]) -> str:
    ledger = _ledger(root)
    if run_id:
        if not ledger.get_run(run_id):
            console.print(f"[red]Run {run_id} not found[/]")
            raise typer.Exit(1)
        return run_id
    run = ledger.latest_run()
    if not run:
        console.print("[red]No runs exist. Run `fe init` first.[/]")
        raise typer.Exit(1)
    return run.id


# ---------------------------------------------------------------- /fe-init
@app.command("init")
def init_cmd(
    dataset: Optional[Path] = typer.Option(None, "--dataset", "-d",
                                 help="Path to CSV/Parquet (single-table mode)"),
    target: Optional[str] = typer.Option(None, "--target", "-t",
                               help="Target column name (single-table mode)"),
    registry: Optional[Path] = typer.Option(None, "--registry", "-r",
                                 help="Path to multi-table registry.yaml"),
    problem: Optional[str] = typer.Option(None, "--problem",
                                          help="Free-text problem statement"),
    problem_file: Optional[Path] = typer.Option(None, "--problem-file"),
    ontology: Optional[str] = typer.Option(None, "--ontology",
                                           help="Ontology name (e.g. 'payments') or path"),
    task: TaskType = typer.Option(TaskType.CLASSIFICATION, "--task"),
    cv: CVStrategy = typer.Option(CVStrategy.KFOLD, "--cv"),
    time_col: Optional[str] = typer.Option(None, "--time-col"),
    folds: int = typer.Option(5, "--folds"),
    model: str = typer.Option("gpt-5.2", "--model"),
    root: Optional[Path] = typer.Option(None, "--root"),
):
    """Scaffold a new fe-harness project + register a run.

    Two modes:
      - single-table:  --dataset PATH --target COL
      - multi-table:   --registry PATH [--problem TEXT | --problem-file PATH]
    """
    r = _root(root)
    ensure_project_dir(r)

    statement = problem or ""
    if problem_file:
        statement = Path(problem_file).read_text().strip()

    dataset_path: Optional[str] = None
    ont = ontology or "default"
    if registry:
        reg_path = Path(registry).resolve()
        from .datasets import Registry as _Reg
        reg = _Reg.from_yaml(reg_path)
        if not statement:
            statement = reg.problem_statement
        ont = ontology or reg.ontology
        fact = next((d for d in reg.datasets if d.role == "fact"), None)
        if fact:
            p = Path(fact.path)
            if not p.is_absolute():
                p = reg_path.parent.parent.parent / fact.path if False else Path(fact.path)
                if not p.is_absolute():
                    p = (r / fact.path).resolve()
            dataset_path = str(p) if p.exists() else None
    elif dataset:
        dataset_path = str(Path(dataset).resolve())

    if not registry and not target:
        console.print("[red]Either --registry or both --dataset + --target are required.[/]")
        raise typer.Exit(1)

    cfg = FEConfig(
        dataset_path=dataset_path,
        target_column=target,
        task_type=task,
        cv_strategy=cv,
        time_column=time_col,
        cv_folds=folds,
        model=model,
        registry_path=str(Path(registry).resolve()) if registry else None,
        ontology=ont,
        problem_statement=statement or None,
    )
    cfg.save(r)
    led = _ledger(r)
    run = led.create_run(cfg.model_dump(mode="json"))
    console.print(f"[green]✓[/] project initialised at [cyan]{r}/.fe[/]")
    console.print(f"[green]✓[/] run id: [bold]{run.id}[/]")
    if registry:
        console.print(f"  mode: [cyan]multi-table[/] ({registry})")
        console.print(f"  next: `fe register --run {run.id}` then `fe run`")
    else:
        console.print("  mode: [cyan]single-table[/]")
        console.print(f"  next: `fe profile --run {run.id}`  (or `fe run`)")


# ---------------------------------------------------------------- /fe-register
@app.command("register")
def register_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                 root: Optional[Path] = typer.Option(None, "--root")):
    """Load the registry into the ledger and profile every table."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_register()
    console.print(f"[green]✓[/] {out.final_text}")


# ---------------------------------------------------------------- /fe-kg-build
@app.command("kg-build")
def kg_build_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                 root: Optional[Path] = typer.Option(None, "--root")):
    """Build the schema graph (deterministic, no LLM)."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_kg_build()
    console.print(f"[green]✓[/] {out.final_text}")


# --------------------------------------------------------------- /fe-understand
@app.command("understand")
def understand_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                   root: Optional[Path] = typer.Option(None, "--root")):
    """Understander agent — build the structured problem space."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_understand()
    _render_phase(out.phase, out.final_text)


# --------------------------------------------------------------- /fe-hypothesise
@app.command("hypothesise")
def hypothesise_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                    root: Optional[Path] = typer.Option(None, "--root")):
    """Hypothesiser agent — top-level hypotheses grounded in data + KG."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_hypothesise()
    _render_phase(out.phase, out.final_text)


# ---------------------------------------------------------------- /fe-decompose
@app.command("decompose")
def decompose_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                  root: Optional[Path] = typer.Option(None, "--root")):
    """Decomposer agent — sub-hypotheses bound to KG feature families."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_decompose()
    _render_phase(out.phase, out.final_text)


# -------------------------------------------------------------- /fe-profile
@app.command("profile")
def profile_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                root: Optional[Path] = typer.Option(None, "--root")):
    """Profiler agent: read-only EDA."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_profile()
    _render_phase(out.phase, out.final_text)


# ----------------------------------------------------------------- /fe-plan
@app.command("plan")
def plan_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
             root: Optional[Path] = typer.Option(None, "--root")):
    """Planner agent: feature hypothesis generation."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_plan()
    _render_phase(out.phase, out.final_text)


# ------------------------------------------------------------- /fe-generate
@app.command("generate")
def generate_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                 root: Optional[Path] = typer.Option(None, "--root")):
    """Coder agent: write & run features in sandbox."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_generate()
    _render_phase(out.phase, out.final_text)
    _show_features(r, rid)


# ------------------------------------------------------------- /fe-critique
@app.command("critique")
def critique_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                 root: Optional[Path] = typer.Option(None, "--root")):
    """Critic agent: leakage + look-ahead review."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_critique()
    _render_phase(out.phase, out.final_text)


# ----------------------------------------------------------------- /fe-rank
@app.command("rank")
def rank_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
             root: Optional[Path] = typer.Option(None, "--root")):
    """Evaluator: MI / shuffle-corr / stability / redundancy ranking."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_rank()
    console.print(f"[green]✓[/] {out.final_text}")
    _show_features(r, rid)


# --------------------------------------------------------------- /fe-report
@app.command("report")
def report_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
               root: Optional[Path] = typer.Option(None, "--root")):
    """Write markdown + JSON report for the run."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    out = orch.phase_report()
    console.print(f"[green]✓[/] {out.final_text}")
    md = project_dir(r) / "runs" / rid / "report.md"
    if md.exists():
        console.print(Markdown(md.read_text()))


# -------------------------------------------------------------- /fe-approve
@app.command("approve")
def approve_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
                approve_all: bool = typer.Option(False, "--all"),
                root: Optional[Path] = typer.Option(None, "--root")):
    """Resolve pending approvals interactively."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    led = _ledger(r)
    pending = led.pending_approvals(rid)
    if not pending:
        console.print("[yellow]No pending approvals.[/]")
        return
    for ap in pending:
        console.print(f"\n[bold]Approval[/] {ap.id} — phase=[cyan]{ap.phase}[/]")
        console.print(Markdown(ap.prompt))
        if approve_all:
            choice = "approve"
            note = ""
        else:
            choice = Prompt.ask(
                "decision", choices=["approve", "reject", "edit"],
                default="approve",
            )
            note = (Prompt.ask("note (optional)", default="")
                    if choice != "approve" else "")
        led.resolve_approval(ap.id, choice, note)
        console.print(f"[green]✓[/] recorded: {choice}")


# ------------------------------------------------------------------ /fe-run
@app.command("run")
def run_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
            yes: bool = typer.Option(False, "-y", "--yes",
                                     help="Auto-approve every gate"),
            root: Optional[Path] = typer.Option(None, "--root")):
    """Run the full pipeline with approval gates between phases."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    sm = orch.state
    is_multi = bool(orch.config.registry_path)
    if is_multi:
        sequence = [
            (Phase.REGISTER,    orch.phase_register),
            (Phase.KG_BUILD,    orch.phase_kg_build),
            (Phase.UNDERSTAND,  orch.phase_understand),
            (Phase.HYPOTHESISE, orch.phase_hypothesise),
            (Phase.DECOMPOSE,   orch.phase_decompose),
            (Phase.GENERATE,    orch.phase_generate),
            (Phase.CRITIQUE,    orch.phase_critique),
            (Phase.RANK,        orch.phase_rank),
            (Phase.REPORT,      orch.phase_report),
        ]
    else:
        sequence = [
            (Phase.PROFILE,  orch.phase_profile),
            (Phase.PLAN,     orch.phase_plan),
            (Phase.GENERATE, orch.phase_generate),
            (Phase.CRITIQUE, orch.phase_critique),
            (Phase.RANK,     orch.phase_rank),
            (Phase.REPORT,   orch.phase_report),
        ]
    for phase, fn in sequence:
        if Phase(orch.ledger.get_run(rid).phase).value >= phase.value and \
                orch.ledger.get_run(rid).phase == phase.value:
            pass
        console.rule(f"[bold cyan]{phase.value.upper()}[/]")
        out = fn()
        _render_phase(out.phase, out.final_text)
        if sm.needs_approval(phase):
            if yes:
                console.print("[dim]auto-approve (--yes)[/]")
                continue
            choice = Prompt.ask(
                f"approve to continue past {phase.value}?",
                choices=["yes", "no"], default="yes",
            )
            if choice == "no":
                console.print(
                    "[yellow]Halted. Resume later with `fe resume`.[/]")
                return
    console.print("[bold green]✓ full pipeline complete.[/]")


# --------------------------------------------------------------- /fe-resume
@app.command("resume")
def resume_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
               yes: bool = typer.Option(False, "-y", "--yes"),
               root: Optional[Path] = typer.Option(None, "--root")):
    """Resume a prior run from its saved phase."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    orch = Orchestrator(r, rid)
    run = orch.ledger.get_run(rid)
    cur = Phase(run.phase)
    console.print(f"resuming run [bold]{rid}[/] from phase [cyan]{cur.value}[/]")
    remaining = {
        Phase.INIT: ["profile", "plan", "generate", "critique", "rank", "report"],
        Phase.PROFILE: ["plan", "generate", "critique", "rank", "report"],
        Phase.PLAN: ["generate", "critique", "rank", "report"],
        Phase.GENERATE: ["critique", "rank", "report"],
        Phase.CRITIQUE: ["rank", "report"],
        Phase.RANK: ["report"],
        Phase.REPORT: [],
        Phase.DONE: [],
    }[cur]
    fmap = {
        "profile": orch.phase_profile, "plan": orch.phase_plan,
        "generate": orch.phase_generate, "critique": orch.phase_critique,
        "rank": orch.phase_rank, "report": orch.phase_report,
    }
    for name in remaining:
        console.rule(f"[bold cyan]{name.upper()}[/]")
        out = fmap[name]()
        _render_phase(out.phase, out.final_text)
        if out.phase in {Phase.PROFILE, Phase.PLAN, Phase.CRITIQUE} and not yes:
            ch = Prompt.ask(f"approve past {name}?",
                            choices=["yes", "no"], default="yes")
            if ch == "no":
                console.print("[yellow]Halted.[/]")
                return
    console.print("[bold green]✓ resumed run complete.[/]")


# ---------------------------------------------------------------- /fe-trace
@app.command("trace")
def trace_cmd(run_id: Optional[str] = typer.Option(None, "--run"),
              tail: int = typer.Option(50, "--tail"),
              root: Optional[Path] = typer.Option(None, "--root")):
    """View token usage, tool calls, agent transitions, costs."""
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    path = project_dir(r) / "traces" / f"{rid}.jsonl"
    events = TraceWriter.read(path)[-tail:]
    led = _ledger(r)
    run = led.get_run(rid)

    table = Table(title=f"trace — {rid}  (tail={tail})", show_lines=False)
    table.add_column("turn", justify="right")
    table.add_column("agent")
    table.add_column("event")
    table.add_column("in", justify="right")
    table.add_column("out", justify="right")
    table.add_column("ms", justify="right")
    table.add_column("$", justify="right")
    table.add_column("info")
    for e in events:
        info = ""
        p = e.get("payload", {})
        if e["event_type"] == "tool_call":
            info = f"→ {p.get('tool')}"
        elif e["event_type"] == "tool_result":
            info = f"← {p.get('tool')}"
        elif e["event_type"] == "agent_message":
            info = f"finish={p.get('finish_reason')}"
        elif e["event_type"] == "phase_transition":
            info = f"phase={p.get('phase')}"
        elif e["event_type"] == "error":
            info = f"[red]{str(p.get('error'))[:80]}[/]"
        table.add_row(
            str(e.get("turn", "")), e.get("agent", ""), e["event_type"],
            str(e.get("input_tokens", 0)), str(e.get("output_tokens", 0)),
            str(e.get("latency_ms", 0)), f"{e.get('cost_usd', 0):.4f}", info,
        )
    console.print(table)
    if run:
        console.print(
            f"[bold]totals[/] tokens={run.total_tokens:,} "
            f"cost=${run.total_cost_usd:.4f} phase={run.phase} "
            f"status={run.status}"
        )


# ----------------------------------------------------------------- /fe-runs
@app.command("export")
def export_cmd(
    run_id: Optional[str] = typer.Option(None, "--run"),
    out: Path = typer.Option(Path("features.py"), "--out", "-o",
                              help="Output path for the generated module"),
    include_rejected: bool = typer.Option(False, "--all",
                                          help="Include rejected/non-retained features too"),
    root: Optional[Path] = typer.Option(None, "--root"),
):
    """Emit a stand-alone `features.py` module from the ranked feature set.

    The generated file is drop-in: `from features import compute_all_features`.
    """
    from .config import FEConfig
    from .export import export_module
    r = _root(root)
    rid = _resolve_run_id(r, run_id)
    led = _ledger(r)
    run = led.get_run(rid)
    cfg = FEConfig(**json.loads(run.config_json))
    info = export_module(run_id=rid, ledger=led, config=cfg,
                         out_path=Path(out).expanduser().resolve(),
                         include_rejected=include_rejected)
    console.print(f"[green]✓[/] wrote [bold]{info['n_features']}[/] features → "
                  f"[cyan]{info['path']}[/]")
    if info.get("names"):
        for n in info["names"][:10]:
            console.print(f"   · {n}")
        if len(info["names"]) > 10:
            console.print(f"   … +{len(info['names']) - 10} more")


# ----------------------------------------------------------------- /fe-runs
@app.command("runs")
def runs_cmd(root: Optional[Path] = typer.Option(None, "--root")):
    """List all runs in the project."""
    r = _root(root)
    led = _ledger(r)
    runs = led.list_runs()
    if not runs:
        console.print("[yellow]No runs yet.[/]")
        return
    table = Table(title="runs")
    for c in ["id", "created", "phase", "status", "tokens", "cost ($)"]:
        table.add_column(c)
    for run in runs:
        table.add_row(run.id, run.created_at[:19], run.phase, run.status,
                      f"{run.total_tokens:,}", f"{run.total_cost_usd:.4f}")
    console.print(table)


# -------------------------------------------------------- helper renderers
def _render_phase(phase: Phase, text: str) -> None:
    if text:
        console.print(Markdown(text))
    console.print(f"[green]✓ phase {phase.value} complete[/]")


def _show_features(root: Path, run_id: str) -> None:
    led = _ledger(root)
    feats = led.list_features(run_id)
    if not feats:
        return
    table = Table(title="features")
    for c in ["rank", "name", "family", "status", "dtype", "composite"]:
        table.add_column(c)
    for f in feats:
        s = json.loads(f.score_json or "{}")
        table.add_row(
            str(f.rank or "-"), f.name, f.family, f.status,
            f.dtype or "-", f"{s.get('composite', 0):.4f}" if s else "-",
        )
    console.print(table)


if __name__ == "__main__":
    app()
