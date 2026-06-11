import { useEffect, useMemo, useState } from "react";
import { marked } from "marked";
import { api } from "@/lib/api";
import { TID } from "@/constants/testIds";
import NewRunModal from "./NewRunModal";
import LiveRunTab from "./LiveRunTab";

const PHASE_COLOR = {
  init: "violet",
  profile: "sky",
  plan: "sky",
  generate: "amber",
  critique: "amber",
  rank: "amber",
  report: "amber",
  done: "green",
};

const STATUS_COLOR = {
  active: "amber",
  complete: "green",
  failed: "red",
  halted: "violet",
};

const PHASE_ORDER = [
  "init", "profile", "plan", "generate", "critique", "rank", "report", "done",
];

const TABS = [
  { key: "live",       label: "Live" },
  { key: "overview",   label: "Overview" },
  { key: "problem",    label: "Problem" },
  { key: "hypotheses", label: "Hypotheses" },
  { key: "datasets",   label: "Datasets" },
  { key: "kg",         label: "KG" },
  { key: "features",   label: "Features" },
  { key: "trace",      label: "Trace" },
  { key: "findings",   label: "Findings" },
  { key: "approvals",  label: "Approvals" },
  { key: "report",     label: "Report" },
];

function Badge({ color = "gray", children, testId }) {
  return (
    <span className={`badge ${color}`} data-testid={testId}>
      {children}
    </span>
  );
}

function Spinner() {
  return <span className="spinner" />;
}

function Empty({ icon = "—", children }) {
  return (
    <div className="empty">
      <div className="icon">{icon}</div>
      {children}
    </div>
  );
}

function Sidebar({ projects, projectRoot, setProjectRoot, runs, activeRun, setActiveRun, onNewRun }) {
  return (
    <aside className="sidebar">
      <div className="brand-mark mb-5" style={{ fontSize: 14, display: "flex", alignItems: "center" }}>
        <span className="dot" /> fe-harness
        <span style={{ marginLeft: "auto", color: "var(--fg-dim)", fontSize: 11 }}>
          viewer
        </span>
      </div>

      <button
        data-testid={TID.newRunBtn}
        className="btn primary w-full mb-4"
        onClick={onNewRun}
        style={{ justifyContent: "center" }}
      >
        + New run
      </button>

      {projects?.length > 1 && (
        <>
          <div className="sidebar-title">Project</div>
          <select
            data-testid={TID.projectSelect}
            className="select-native w-full mb-4"
            value={projectRoot || ""}
            onChange={(e) => setProjectRoot(e.target.value)}
          >
            {projects.map((p) => (
              <option key={p.root} value={p.root}>
                {p.name} ({p.n_runs})
              </option>
            ))}
          </select>
        </>
      )}

      <div className="sidebar-title" data-testid={TID.runsLabel}>
        Runs {runs?.length ? `· ${runs.length}` : ""}
      </div>
      {!runs && <Spinner />}
      {runs?.length === 0 && (
        <Empty icon="∅">
          <div className="text-sm">No runs yet.</div>
          <div className="text-xs mt-2">
            Run <code>fe init</code> then <code>fe run -y</code>.
          </div>
        </Empty>
      )}
      {runs?.map((r) => {
        const active = r.id === activeRun;
        return (
          <button
            key={r.id}
            data-testid={TID.runRow(r.id)}
            className={`run-row w-full text-left ${active ? "active" : ""}`}
            onClick={() => setActiveRun(r.id)}
          >
            <div className="run-id">{r.id}</div>
            <div className="run-meta flex items-center gap-2 flex-wrap mt-2">
              <Badge
                color={PHASE_COLOR[r.phase] || "gray"}
                testId={TID.runPhaseBadge(r.id)}
              >
                {r.phase}
              </Badge>
              <Badge color={STATUS_COLOR[r.status] || "gray"}>{r.status}</Badge>
              <span style={{ marginLeft: "auto", fontFamily: "var(--ff-mono, IBM Plex Mono)" }}>
                ${Number(r.total_cost_usd || 0).toFixed(4)}
              </span>
            </div>
          </button>
        );
      })}
    </aside>
  );
}

function PhaseTimeline({ phase }) {
  const idx = PHASE_ORDER.indexOf(phase);
  return (
    <div className="flex items-center gap-1 flex-wrap mt-2">
      {PHASE_ORDER.map((p, i) => {
        const isPast = i < idx;
        const isCur = i === idx;
        const color = isCur ? "var(--accent)" : isPast ? "var(--success)" : "var(--border)";
        return (
          <div key={p} className="flex items-center gap-1">
            <span
              style={{
                width: 8, height: 8, borderRadius: 4, background: color,
                boxShadow: isCur ? "0 0 10px var(--accent)" : "none",
              }}
            />
            <span
              className="font-mono"
              style={{
                fontSize: 11, color: isCur ? "var(--accent)" : "var(--fg-dim)",
                textTransform: "uppercase", letterSpacing: "0.1em",
                marginRight: 8,
              }}
            >
              {p}
            </span>
          </div>
        );
      })}
    </div>
  );
}

function Overview({ run }) {
  if (!run) return null;
  const c = run.counts || {};
  const cfg = run.config || {};
  return (
    <div className="fade-in">
      <div className="card mb-5">
        <div className="flex items-start justify-between flex-wrap gap-3">
          <div>
            <div className="card-title">Run</div>
            <div className="font-mono text-lg">{run.id}</div>
            <div className="text-sm" style={{ color: "var(--fg-muted)", marginTop: 4 }}>
              {cfg.task_type} · target=<code>{cfg.target_column}</code> · cv={cfg.cv_strategy}
              {cfg.time_column ? ` · time=${cfg.time_column}` : ""}
            </div>
          </div>
          <div className="flex gap-2 flex-wrap">
            <Badge color={PHASE_COLOR[run.phase] || "gray"}>phase: {run.phase}</Badge>
            <Badge color={STATUS_COLOR[run.status] || "gray"}>{run.status}</Badge>
            <Badge color="violet">{cfg.model || "gpt-5.2"}</Badge>
          </div>
        </div>
        <PhaseTimeline phase={run.phase} />
      </div>

      <div className="metric-grid">
        <Metric label="Features" value={c.features ?? 0} sub={`${c.implemented ?? 0} implemented`} k="features" />
        <Metric label="Ranked" value={c.ranked ?? 0} sub={`${c.rejected ?? 0} rejected`} k="ranked" />
        <Metric
          label="Tokens"
          value={(run.total_tokens || 0).toLocaleString()}
          sub="cumulative"
          k="tokens"
        />
        <Metric
          label="Cost"
          value={`$${(run.total_cost_usd || 0).toFixed(4)}`}
          sub="cumulative"
          k="cost"
        />
        <Metric
          label="Findings"
          value={c.findings ?? 0}
          sub="insights / warnings / leakage notes"
          k="findings"
        />
        <Metric
          label="Pending approvals"
          value={c.pending_approvals ?? 0}
          sub={c.pending_approvals > 0 ? "needs your decision" : "none"}
          k="approvals"
        />
      </div>
    </div>
  );
}

function Metric({ label, value, sub, k }) {
  return (
    <div className="card" data-testid={TID.overviewCard(k)}>
      <div className="card-title">{label}</div>
      <div className="card-value">{value}</div>
      <div className="card-sub">{sub}</div>
    </div>
  );
}

function FeaturesTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  const [statusFilter, setStatusFilter] = useState("");

  useEffect(() => {
    setData(null);
    api.features(runId, projectRoot, statusFilter || undefined).then(setData);
  }, [runId, projectRoot, statusFilter]);

  if (!data) return <Spinner />;
  const feats = data.features || [];
  return (
    <div className="fade-in">
      <div className="flex items-center gap-2 mb-3">
        <span style={{ color: "var(--fg-dim)", fontSize: 12 }}>filter:</span>
        {["", "implemented", "ranked", "rejected"].map((s) => (
          <button
            key={s || "all"}
            className={`btn ${statusFilter === s ? "primary" : ""}`}
            onClick={() => setStatusFilter(s)}
          >
            {s || "all"}
          </button>
        ))}
        <span style={{ marginLeft: "auto", color: "var(--fg-dim)", fontSize: 12 }}>
          {feats.length} feature{feats.length !== 1 ? "s" : ""}
        </span>
      </div>
      {feats.length === 0 ? (
        <Empty icon="∅">No features for this filter.</Empty>
      ) : (
        <div className="card" style={{ padding: 0, overflow: "hidden" }}>
          <table className="tbl" data-testid={TID.featuresTable}>
            <thead>
              <tr>
                <th>#</th><th>Name</th><th>Family</th><th>Status</th>
                <th>Dtype</th><th className="num">Composite</th>
                <th className="num">MI</th><th className="num">|corr|</th>
                <th className="num">Stab.</th><th>Retained</th>
              </tr>
            </thead>
            <tbody>
              {feats.map((f) => {
                const s = f.scores || {};
                return (
                  <tr key={f.id} data-testid={TID.featureRow(f.name)}>
                    <td className="dim">{f.rank ?? "—"}</td>
                    <td className="name">{f.name}</td>
                    <td>{f.family}</td>
                    <td>
                      <Badge
                        color={
                          f.status === "ranked" ? "green" :
                          f.status === "rejected" ? "red" :
                          f.status === "implemented" ? "sky" : "gray"
                        }
                      >
                        {f.status}
                      </Badge>
                    </td>
                    <td className="dim">{f.dtype || "—"}</td>
                    <td className="composite">{(s.composite ?? 0).toFixed(4)}</td>
                    <td className="num">{(s.mi ?? 0).toFixed(3)}</td>
                    <td className="num">{(s.abs_corr ?? 0).toFixed(3)}</td>
                    <td className="num">{(s.stability ?? 0).toFixed(3)}</td>
                    <td>{s.retained === false ? "—" : (s.retained ? "✓" : "—")}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function TraceTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    setData(null);
    api.trace(runId, projectRoot, 500).then(setData);
  }, [runId, projectRoot]);

  if (!data) return <Spinner />;
  const events = data.events || [];
  const t = data.totals || {};
  return (
    <div className="fade-in">
      <div className="metric-grid mb-4">
        <Metric label="Events" value={t.events ?? 0} sub="logged in trace" k="trace-events" />
        <Metric label="Input tokens" value={(t.input_tokens || 0).toLocaleString()} sub="" k="in-tok" />
        <Metric label="Output tokens" value={(t.output_tokens || 0).toLocaleString()} sub="" k="out-tok" />
        <Metric label="Cost" value={`$${(t.cost_usd || 0).toFixed(4)}`} sub="" k="trace-cost" />
      </div>
      <div className="card" style={{ padding: 0, overflow: "hidden" }}>
        <table className="tbl" data-testid={TID.traceTable}>
          <thead>
            <tr>
              <th className="num">turn</th><th>agent</th><th>event</th>
              <th className="num">in</th><th className="num">out</th>
              <th className="num">ms</th><th className="num">$</th>
              <th>info</th>
            </tr>
          </thead>
          <tbody>
            {events.map((e, i) => (
              <tr
                key={`${e.turn}-${i}`}
                data-testid={TID.traceRow(e.turn ?? 0, i)}
              >
                <td className="num dim">{e.turn ?? "—"}</td>
                <td className="name">{e.agent}</td>
                <td>
                  <Badge color={traceEventColor(e.event_type)}>
                    {e.event_type}
                  </Badge>
                </td>
                <td className="num">{e.input_tokens || 0}</td>
                <td className="num">{e.output_tokens || 0}</td>
                <td className="num">{e.latency_ms || 0}</td>
                <td className="num">{Number(e.cost_usd || 0).toFixed(4)}</td>
                <td style={{ fontSize: 12, color: "var(--fg-muted)" }}>
                  {summarisePayload(e)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function traceEventColor(t) {
  if (t === "tool_call") return "sky";
  if (t === "tool_result") return "violet";
  if (t === "agent_message") return "amber";
  if (t === "phase_transition") return "green";
  if (t === "error" || t === "budget_exceeded") return "red";
  return "gray";
}

function summarisePayload(e) {
  const p = e.payload || {};
  if (e.event_type === "tool_call") return `→ ${p.tool || ""}`;
  if (e.event_type === "tool_result") return `← ${p.tool || ""}`;
  if (e.event_type === "agent_message") return `finish=${p.finish_reason || ""}`;
  if (e.event_type === "phase_transition") return `phase=${p.phase || ""}`;
  if (e.event_type === "agent_start") return `tools=${(p.tools || []).join(",")}`;
  if (e.event_type === "agent_done") return `stop=${p.stopped_reason || ""}`;
  if (e.event_type === "error") return `${(p.error || "").slice(0, 80)}`;
  return "";
}

function FindingsTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    setData(null);
    api.findings(runId, projectRoot).then(setData);
  }, [runId, projectRoot]);

  if (!data) return <Spinner />;
  const items = data.findings || [];
  if (items.length === 0)
    return <Empty icon="∅">No findings logged yet.</Empty>;

  return (
    <div className="fade-in flex flex-col gap-2">
      {items.map((f) => (
        <div className="card" key={f.id} data-testid={TID.findingItem(f.id)}
             style={{ padding: 14 }}>
          <div className="flex items-center gap-2 flex-wrap mb-2">
            <Badge color="violet">{f.agent}</Badge>
            <Badge color={findingColor(f.category)}>{f.category}</Badge>
            <span className="dim" style={{ fontSize: 11, color: "var(--fg-dim)" }}>
              {f.created_at}
            </span>
          </div>
          <div className="md" style={{ whiteSpace: "pre-wrap", fontSize: 13 }}>
            {f.body}
          </div>
        </div>
      ))}
    </div>
  );
}

function findingColor(c) {
  if (c === "leakage") return "red";
  if (c === "warning") return "amber";
  if (c === "insight") return "sky";
  if (c === "rejection") return "red";
  return "gray";
}

function ApprovalsTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(null);
  const load = () => {
    setData(null);
    api.approvals(runId, projectRoot).then(setData);
  };
  useEffect(load, [runId, projectRoot]);

  const resolve = async (apId, decision) => {
    setBusy(apId);
    try {
      await api.resolveApproval(runId, apId, decision, "", projectRoot);
      load();
    } finally {
      setBusy(null);
    }
  };

  if (!data) return <Spinner />;
  const items = data.approvals || [];
  if (items.length === 0)
    return <Empty icon="∅">No approval requests for this run.</Empty>;

  return (
    <div className="fade-in flex flex-col gap-3">
      {items.map((a) => (
        <div
          className={`card approval-card`}
          key={a.id}
          data-testid={TID.approvalCard(a.id)}
        >
          <div className="flex items-center gap-2 mb-2">
            <Badge color="amber">{a.phase}</Badge>
            <Badge color={approvalColor(a.decision)}>{a.decision}</Badge>
            <span style={{ marginLeft: "auto", color: "var(--fg-dim)", fontSize: 11 }}>
              {a.created_at}
            </span>
          </div>
          <div className="md mb-3" style={{ whiteSpace: "pre-wrap", fontSize: 13 }}>
            {a.prompt}
          </div>
          {a.decision === "pending" ? (
            <div className="flex gap-2">
              <button
                className="btn primary"
                data-testid={TID.approveBtn(a.id)}
                disabled={busy === a.id}
                onClick={() => resolve(a.id, "approve")}
              >
                approve
              </button>
              <button
                className="btn danger"
                data-testid={TID.rejectBtn(a.id)}
                disabled={busy === a.id}
                onClick={() => resolve(a.id, "reject")}
              >
                reject
              </button>
            </div>
          ) : (
            <div style={{ color: "var(--fg-dim)", fontSize: 12 }}>
              resolved {a.resolved_at} {a.user_input ? `· note: ${a.user_input}` : ""}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function approvalColor(d) {
  if (d === "approve") return "green";
  if (d === "reject") return "red";
  if (d === "pending") return "amber";
  return "gray";
}

function ProblemTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    setData(null);
    api.problemSpace(runId, projectRoot).then(setData);
  }, [runId, projectRoot]);
  if (!data) return <Spinner />;
  const ps = data.problem_space;
  if (!ps) return <Empty icon="∅">No problem space recorded for this run (single-table mode?).</Empty>;
  return (
    <div className="fade-in">
      <div className="card mb-4">
        <div className="card-title">Statement</div>
        <div className="md" style={{ whiteSpace: "pre-wrap" }}>{ps.statement}</div>
      </div>
      <div className="metric-grid mb-4">
        <Metric label="Decision" value={ps.decision || "—"} sub="" k="decision" />
        <Metric label="Temporal origin" value={ps.temporal_origin || "—"} sub="" k="t-origin" />
        <Metric label="Outcome metric" value={ps.outcome_metric || "—"} sub="" k="metric" />
        <Metric label="Candidate target" value={ps.candidate_target || "—"} sub="" k="target" />
      </div>
      <div className="card mb-4">
        <div className="card-title">Entities</div>
        <div className="flex gap-2 flex-wrap">
          {(ps.entities || []).map((e) => <Badge key={e} color="sky">{e}</Badge>)}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4 mb-4" style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <div className="card">
          <div className="card-title">Forbidden tables (leakage)</div>
          <div className="flex gap-2 flex-wrap mt-1">
            {(ps.forbidden_tables || []).map((t) => <Badge key={t} color="red">{t}</Badge>)}
            {!(ps.forbidden_tables || []).length && <span className="dim">none</span>}
          </div>
        </div>
        <div className="card">
          <div className="card-title">Forbidden columns (leakage)</div>
          <div className="flex gap-2 flex-wrap mt-1">
            {(ps.forbidden_columns || []).map((t) => <Badge key={t} color="red">{t}</Badge>)}
            {!(ps.forbidden_columns || []).length && <span className="dim">none</span>}
          </div>
        </div>
      </div>
      <div className="card">
        <div className="card-title">Evidence (grounded in real data)</div>
        <pre style={{ fontSize: 11, color: "var(--fg-muted)", whiteSpace: "pre-wrap", overflowX: "auto" }}>
          {JSON.stringify(ps.evidence, null, 2)}
        </pre>
      </div>
    </div>
  );
}

function HypothesesTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    setData(null);
    api.hypotheses(runId, projectRoot).then(setData);
  }, [runId, projectRoot]);
  if (!data) return <Spinner />;
  const hyps = data.hypotheses || [];
  if (hyps.length === 0)
    return <Empty icon="∅">No hypotheses recorded yet. Run `fe hypothesise`.</Empty>;
  return (
    <div className="fade-in">
      <div className="metric-grid mb-4">
        <Metric label="Hypotheses" value={data.totals.hypotheses} sub="" k="th" />
        <Metric label="Sub-hypotheses" value={data.totals.sub_hypotheses} sub="" k="ts" />
        <Metric label="Bound features" value={data.totals.features} sub="across the tree" k="tf" />
      </div>
      <div className="flex flex-col gap-4">
        {hyps.map((h, i) => (
          <div className="card" key={h.id}>
            <div className="flex items-start gap-3 mb-2">
              <span className="badge amber">H{i + 1}</span>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 16, fontWeight: 600 }}>{h.title}</div>
                <div className="dim" style={{ fontSize: 13, marginTop: 2 }}>{h.statement}</div>
                {h.rationale && (
                  <div style={{ fontSize: 12, color: "var(--fg-muted)", marginTop: 6, fontStyle: "italic" }}>
                    {h.rationale}
                  </div>
                )}
              </div>
              <Badge color={h.status === "approved" ? "green" : "violet"}>{h.status}</Badge>
            </div>
            {(h.sub_hypotheses || []).length > 0 && (
              <div style={{ marginLeft: 12, marginTop: 10, borderLeft: "2px solid var(--border)", paddingLeft: 16 }}>
                {h.sub_hypotheses.map((s, j) => (
                  <div key={s.id} style={{ marginBottom: 12 }}>
                    <div className="flex items-center gap-2 mb-1">
                      <span className="badge sky">SH{i + 1}.{j + 1}</span>
                      <span style={{ fontWeight: 500, fontSize: 13 }}>{s.title}</span>
                      {(s.feature_families || []).map((f) =>
                        <span key={f} className="badge violet" style={{ fontSize: 9 }}>{f}</span>
                      )}
                    </div>
                    <div className="dim" style={{ fontSize: 12, color: "var(--fg-muted)" }}>{s.claim}</div>
                    {(s.features || []).length > 0 && (
                      <div style={{ marginLeft: 12, marginTop: 6 }}>
                        {s.features.map((f) => (
                          <div key={f.id} style={{ fontSize: 11, fontFamily: "var(--ff-mono, IBM Plex Mono)" }}>
                            <span style={{ color: "var(--accent-2)" }}>{f.name}</span>
                            <span className="dim" style={{ marginLeft: 8 }}>
                              [{f.status}] rank={f.rank ?? "—"} composite={(f.scores?.composite || 0).toFixed(4)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function DatasetsTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    setData(null);
    api.datasets(runId, projectRoot).then(setData);
  }, [runId, projectRoot]);
  if (!data) return <Spinner />;
  const ds = data.datasets || [];
  if (ds.length === 0)
    return <Empty icon="∅">No registered datasets (single-table mode).</Empty>;
  const roleColor = (r) =>
    r === "fact" ? "amber" : r === "label" ? "red" :
    r === "lifecycle" ? "violet" : r === "dimension" ? "sky" : "gray";
  return (
    <div className="fade-in flex flex-col gap-3">
      {ds.map((d) => (
        <div className="card" key={d.name}>
          <div className="flex items-center gap-3 mb-2 flex-wrap">
            <span className="name" style={{ fontSize: 16 }}>{d.name}</span>
            <Badge color={roleColor(d.role)}>{d.role}</Badge>
            {d.temporal_column && <Badge color="amber">⏱ {d.temporal_column}</Badge>}
            {d.arrival_lag_days && (
              <Badge color="violet">
                lag: {Array.isArray(d.arrival_lag_days) ? d.arrival_lag_days.join("-") : d.arrival_lag_days}d
              </Badge>
            )}
            <span style={{ marginLeft: "auto", color: "var(--fg-dim)", fontSize: 12 }}>
              {(d.n_rows || 0).toLocaleString()} rows · {(d.columns || []).length} cols
            </span>
          </div>
          {d.primary_key && (
            <div style={{ fontSize: 12, color: "var(--fg-muted)" }}>
              PK: <code>{d.primary_key}</code>
              {Object.keys(d.references || {}).length > 0 && (
                <span>
                  {"  ·  FKs: "}
                  {Object.entries(d.references).map(([col, tgt]) => (
                    <code key={col} style={{ marginRight: 6 }}>{col}→{tgt}</code>
                  ))}
                </span>
              )}
            </div>
          )}
          <details style={{ marginTop: 8, fontSize: 12 }}>
            <summary style={{ cursor: "pointer", color: "var(--fg-muted)" }}>
              columns ({(d.columns || []).length})
            </summary>
            <table className="tbl" style={{ marginTop: 6 }}>
              <thead><tr><th>name</th><th>dtype</th><th className="num">n_missing</th><th className="num">n_unique</th></tr></thead>
              <tbody>
                {(d.columns || []).slice(0, 60).map((c, i) => (
                  <tr key={i}>
                    <td className="name">{c.name}</td>
                    <td className="dim">{c.dtype}</td>
                    <td className="num">{c.n_missing}</td>
                    <td className="num">{c.n_unique}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </div>
      ))}
    </div>
  );
}

function KGTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    setData(null);
    api.kg(runId, projectRoot).then(setData);
  }, [runId, projectRoot]);
  if (!data) return <Spinner />;
  const nodes = data.nodes || [];
  if (nodes.length === 0)
    return <Empty icon="∅">No knowledge graph built. Run `fe kg-build`.</Empty>;
  const s = data.summary || {};
  const edges = data.edges || [];
  const tables = nodes.filter((n) => n.kind === "table");
  const entities = nodes.filter((n) => n.kind === "entity");
  const concepts = nodes.filter((n) => n.kind === "concept");
  // group columns by table
  const columnsByTable = {};
  for (const n of nodes) {
    if (n.kind === "column") {
      const t = n.props?.table;
      if (!columnsByTable[t]) columnsByTable[t] = [];
      columnsByTable[t].push(n);
    }
  }
  return (
    <div className="fade-in">
      <div className="metric-grid mb-4">
        <Metric label="Nodes" value={s.total_nodes} sub={Object.entries(s.node_kinds || {}).map(([k, v]) => `${k}:${v}`).join("  ")} k="kg-n" />
        <Metric label="Edges" value={s.total_edges} sub={Object.entries(s.edge_kinds || {}).map(([k, v]) => `${k}:${v}`).join("  ")} k="kg-e" />
        <Metric label="Tables" value={tables.length} sub={`${entities.length} entities · ${concepts.length} concepts`} k="kg-t" />
      </div>

      <div className="card mb-4">
        <div className="card-title">Entities</div>
        <div className="flex gap-2 flex-wrap mt-1">
          {entities.map((e) => (
            <div key={e.id} className="badge sky" style={{ padding: "5px 10px" }}>
              {e.label}
              {(e.props?.typical_features || []).length > 0 && (
                <span style={{ marginLeft: 8, fontWeight: 400, color: "var(--fg-dim)" }}>
                  → {(e.props.typical_features || []).slice(0, 3).join(", ")}
                </span>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="card mb-4">
        <div className="card-title">Concepts</div>
        <div className="flex gap-2 flex-wrap mt-1">
          {concepts.map((c) => (
            <div key={c.id} className="badge violet" style={{ padding: "5px 10px" }} title={c.props?.description}>
              {c.label}
            </div>
          ))}
        </div>
      </div>

      <div className="card mb-4">
        <div className="card-title">Tables (with columns)</div>
        {tables.map((t) => (
          <details key={t.id} style={{ borderTop: "1px solid var(--border)", padding: "10px 0" }}>
            <summary style={{ cursor: "pointer", display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <span className="name">{t.label}</span>
              <Badge color={t.props?.role === "fact" ? "amber" : t.props?.role === "label" ? "red" : t.props?.role === "lifecycle" ? "violet" : "sky"}>
                {t.props?.role || "?"}
              </Badge>
              {t.props?.temporal_column &&
                <span style={{ fontSize: 11, color: "var(--fg-dim)", fontFamily: "var(--ff-mono, IBM Plex Mono)" }}>
                  ⏱ {t.props.temporal_column}
                </span>}
              <span style={{ marginLeft: "auto", fontSize: 11, color: "var(--fg-dim)" }}>
                {(t.props?.n_rows || 0).toLocaleString()} rows · {(columnsByTable[t.label] || []).length} cols
              </span>
            </summary>
            <div style={{ marginTop: 8, paddingLeft: 14, display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 6 }}>
              {(columnsByTable[t.label] || []).map((c) => (
                <div key={c.id} style={{ fontSize: 11, fontFamily: "var(--ff-mono, IBM Plex Mono)" }}>
                  <span style={{ color: "var(--accent-2)" }}>{c.props?.column}</span>
                  <span className="dim" style={{ marginLeft: 6 }}>{c.props?.dtype}</span>
                </div>
              ))}
            </div>
          </details>
        ))}
      </div>

      <div className="card">
        <div className="card-title">Edges ({edges.length})</div>
        <div style={{ maxHeight: 320, overflowY: "auto" }}>
          <table className="tbl">
            <thead><tr><th>kind</th><th>src</th><th>dst</th><th>props</th></tr></thead>
            <tbody>
              {edges.slice(0, 200).map((e, i) => (
                <tr key={i}>
                  <td><Badge color={e.kind === "FK" ? "amber" : e.kind === "TEMPORAL_BEFORE" ? "red" : e.kind === "SAME_ENTITY" ? "sky" : "violet"}>{e.kind}</Badge></td>
                  <td className="name">{e.src.replace(/^col::|^table::|^entity::|^concept::/, "")}</td>
                  <td className="name">{e.dst.replace(/^col::|^table::|^entity::|^concept::/, "")}</td>
                  <td className="dim" style={{ fontSize: 11 }}>
                    {Object.entries(e.props || {}).filter(([k]) => k !== "kind").map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(" ")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function ReportTab({ runId, projectRoot }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);
  useEffect(() => {
    setData(null);
    setErr(null);
    api.report(runId, projectRoot).then(setData).catch((e) => {
      setErr(e?.response?.data?.detail || e.message);
    });
  }, [runId, projectRoot]);

  if (err) return <Empty icon="!">{err}</Empty>;
  if (!data) return <Spinner />;

  const html = data.html || marked.parse(data.markdown || "");
  const downloadMd = () => {
    const blob = new Blob([data.markdown || ""], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${runId}-report.md`;
    a.click();
    URL.revokeObjectURL(url);
  };
  const downloadJson = () => {
    const blob = new Blob([JSON.stringify(data.json, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${runId}-report.json`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="fade-in">
      <div className="flex gap-2 mb-3">
        <button className="btn" data-testid={TID.reportDownloadMd} onClick={downloadMd}>
          download .md
        </button>
        <button className="btn" data-testid={TID.reportDownloadJson} onClick={downloadJson}>
          download .json
        </button>
      </div>
      <div className="card">
        <div
          className="md"
          data-testid={TID.reportContent}
          dangerouslySetInnerHTML={{ __html: html }}
        />
      </div>
    </div>
  );
}

export default function HarnessDashboard() {
  const [projects, setProjects] = useState(null);
  const [projectRoot, setProjectRoot] = useState(null);
  const [runs, setRuns] = useState(null);
  const [activeRun, setActiveRun] = useState(null);
  const [runDetail, setRunDetail] = useState(null);
  const [tab, setTab] = useState("overview");
  const [showNewRun, setShowNewRun] = useState(false);
  const [runsRefreshKey, setRunsRefreshKey] = useState(0);

  // Poll active run details while a pipeline is running so the side-cards
  // (phase / cost / counts) stay in sync with what Live shows.
  useEffect(() => {
    if (!activeRun) return;
    let cancelled = false;
    const fetchOne = () =>
      api.run(activeRun, projectRoot).then((d) => { if (!cancelled) setRunDetail(d); });
    fetchOne();
    const id = setInterval(() => {
      if (cancelled) return;
      const phase = runDetail?.phase;
      const status = runDetail?.status;
      if (status === "complete" || status === "failed") return;
      if (phase === "done") return;
      fetchOne();
    }, 2500);
    return () => { cancelled = true; clearInterval(id); };
  }, [activeRun, projectRoot, runDetail?.phase, runDetail?.status, runsRefreshKey]);

  useEffect(() => {
    api.projects().then((d) => {
      setProjects(d.projects || []);
      if (d.projects?.length && !projectRoot) setProjectRoot(d.projects[0].root);
    });
  }, [projectRoot, runsRefreshKey]);

  useEffect(() => {
    if (!projectRoot) return;
    setRuns(null);
    api.runs(projectRoot).then((d) => {
      setRuns(d.runs || []);
      if (d.runs?.length && !activeRun) setActiveRun(d.runs[0].id);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectRoot, runsRefreshKey]);

  return (
    <div className="app-shell">
      <Sidebar
        projects={projects}
        projectRoot={projectRoot}
        setProjectRoot={setProjectRoot}
        runs={runs}
        activeRun={activeRun}
        setActiveRun={setActiveRun}
        onNewRun={() => setShowNewRun(true)}
      />

      <div>
        <div className="topbar">
          <div className="brand-mark" data-testid={TID.appTitle}>
            <span className="dot" /> agentic feature engineering harness
            <span style={{ marginLeft: 10, fontWeight: 400, color: "var(--fg-dim)" }}>
              · live
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span style={{ fontSize: 11, color: "var(--fg-dim)" }}>
              powered by <span style={{ color: "var(--accent)" }}>GPT-5.2</span>
            </span>
          </div>
        </div>

        <main className="main">
          {!activeRun && (
            <Empty icon="◇">
              <div className="text-sm">No run selected.</div>
              <div className="text-xs mt-2">
                Click <kbd>+ New run</kbd> on the left, or run <kbd>fe init</kbd> &amp; <kbd>fe run -y</kbd> in your terminal.
              </div>
            </Empty>
          )}

          {activeRun && (
            <>
              <div className="tabs-bar" data-testid={TID.tabsRoot}>
                {TABS.map((t) => (
                  <button
                    key={t.key}
                    data-testid={t.key === "live" ? TID.tabLive : TID.tabTrigger(t.key)}
                    className={`tab-btn ${tab === t.key ? "active" : ""}`}
                    onClick={() => setTab(t.key)}
                  >
                    {t.label.toLowerCase()}
                  </button>
                ))}
              </div>

              {tab === "live" && (
                <LiveRunTab
                  runId={activeRun}
                  projectRoot={projectRoot}
                  onRunFinished={() => setRunsRefreshKey((k) => k + 1)}
                />
              )}
              {tab === "overview" && (
                runDetail ? <Overview run={runDetail} /> : <Spinner />
              )}
              {tab === "problem" &&
                <ProblemTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "hypotheses" &&
                <HypothesesTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "datasets" &&
                <DatasetsTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "kg" &&
                <KGTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "features" &&
                <FeaturesTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "trace" &&
                <TraceTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "findings" &&
                <FindingsTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "approvals" &&
                <ApprovalsTab runId={activeRun} projectRoot={projectRoot} />}
              {tab === "report" &&
                <ReportTab runId={activeRun} projectRoot={projectRoot} />}
            </>
          )}
        </main>
      </div>

      {showNewRun && (
        <NewRunModal
          onClose={() => setShowNewRun(false)}
          onCreated={({ runId, root }) => {
            setShowNewRun(false);
            setProjectRoot(root);
            setActiveRun(runId);
            setTab("live");
            setRunsRefreshKey((k) => k + 1);
          }}
        />
      )}
    </div>
  );
}
