"""Markdown + JSON report generator."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .config import FEConfig, project_dir
from .memory import FeatureLedger


def generate_report(root: Path, run_id: str, config: FEConfig,
                    ledger: FeatureLedger) -> tuple[Path, Path]:
    out_dir = project_dir(root) / "runs" / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "report.md"
    json_path = out_dir / "report.json"

    run = ledger.get_run(run_id)
    feats = ledger.list_features(run_id)
    findings = ledger.list_findings(run_id)
    state = json.loads(run.state_json) if run else {}

    ranked = [f for f in feats if f.rank is not None]
    rejected = [f for f in feats if f.status == "rejected"]

    # ---- JSON
    json_payload = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config": json.loads(run.config_json) if run else {},
        "totals": {
            "n_features": len(feats),
            "n_ranked": len(ranked),
            "n_rejected": len(rejected),
            "tokens": run.total_tokens if run else 0,
            "cost_usd": round(run.total_cost_usd, 4) if run else 0,
        },
        "ranked": [
            {
                "rank": f.rank, "name": f.name, "family": f.family,
                "description": f.description, "rationale": f.rationale,
                "dtype": f.dtype, "scores": json.loads(f.score_json or "{}"),
                "code": f.code,
            }
            for f in ranked
        ],
        "rejected": [
            {"name": f.name, "family": f.family, "description": f.description,
             "rationale": f.rationale}
            for f in rejected
        ],
        "findings": findings,
        "summaries": {
            "profile": state.get("profile_summary", ""),
            "plan": state.get("plan_text", ""),
            "generate": state.get("generate_summary", ""),
            "critique": state.get("critique_summary", ""),
        },
    }
    json_path.write_text(json.dumps(json_payload, indent=2, default=str))

    # ---- Markdown
    md = [f"# Feature Engineering Report — `{run_id}`", ""]
    md.append(f"_Generated: {json_payload['generated_at']}_  ")
    md.append(f"_Model: `{config.model}`_  ")
    md.append(f"_Task: `{config.task_type.value}` | "
              f"CV: `{config.cv_strategy.value}` | "
              f"Target: `{config.target_column}`_")
    md.append("")
    md.append("## Run totals")
    md.append(f"- Features in ledger: **{len(feats)}**")
    md.append(f"- Retained / ranked: **{len(ranked)}**")
    md.append(f"- Rejected (critic + redundancy): **{len(rejected)}**")
    if run:
        md.append(f"- Tokens used: **{run.total_tokens:,}**")
        md.append(f"- Cost: **${run.total_cost_usd:.4f}**")
    md.append("")

    if state.get("profile_summary"):
        md.append("## Profile summary")
        md.append(_quote(state["profile_summary"]))
        md.append("")
    if state.get("plan_text"):
        md.append("## Plan")
        md.append(_quote(state["plan_text"]))
        md.append("")

    md.append("## Ranked features")
    if not ranked:
        md.append("_No features were ranked._")
    else:
        md.append("| Rank | Name | Family | Composite | MI | |corr| | Stability | Retained |")
        md.append("|---:|:---|:---|---:|---:|---:|---:|:---:|")
        for f in ranked:
            s = json.loads(f.score_json or "{}")
            retained = "✅" if s.get("retained", True) else "—"
            md.append(
                f"| {f.rank} | `{f.name}` | {f.family} | "
                f"{s.get('composite', 0):.4f} | {s.get('mi', 0):.4f} | "
                f"{s.get('abs_corr', 0):.4f} | {s.get('stability', 0):.4f} | "
                f"{retained} |"
            )
        md.append("")
        md.append("### Code & rationale")
        for f in ranked:
            md.append(f"#### {f.rank}. `{f.name}` — {f.family}")
            md.append(f"**Description:** {f.description}  ")
            if f.rationale:
                md.append(f"**Rationale:** {f.rationale}")
            md.append("")
            if f.code:
                md.append("```python")
                md.append(f.code.rstrip())
                md.append("```")
            md.append("")

    if rejected:
        md.append("## Rejected features")
        for f in rejected:
            md.append(f"- `{f.name}` ({f.family}) — {f.description}")
        md.append("")

    if findings:
        md.append("## Findings & traces")
        for fd in findings[-50:]:
            md.append(f"- _{fd['agent']}/{fd['category']}_ — {fd['body'][:300]}")
        md.append("")

    md_path.write_text("\n".join(md))
    return md_path, json_path


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" for line in (text or "").splitlines())
