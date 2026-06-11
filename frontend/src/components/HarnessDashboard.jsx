import { useEffect, useMemo, useState } from "react";
import { marked } from "marked";
import { api } from "@/lib/api";
import { TID } from "@/constants/testIds";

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
  { key: "overview",  label: "Overview" },
  { key: "features",  label: "Features" },
  { key: "trace",     label: "Trace" },
  { key: "findings",  label: "Findings" },
  { key: "approvals", label: "Approvals" },
  { key: "report",    label: "Report" },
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

function Sidebar({ projects, projectRoot, setProjectRoot, runs, activeRun, setActiveRun }) {
  return (
    <aside className="sidebar">
      <div className="brand-mark mb-5" style={{ fontSize: 14, display: "flex", alignItems: "center" }}>
        <span className="dot" /> fe-harness
        <span style={{ marginLeft: "auto", color: "var(--fg-dim)", fontSize: 11 }}>
          viewer
        </span>
      </div>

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

  useEffect(() => {
    api.projects().then((d) => {
      setProjects(d.projects || []);
      if (d.projects?.length && !projectRoot) setProjectRoot(d.projects[0].root);
    });
  }, [projectRoot]);

  useEffect(() => {
    if (!projectRoot) return;
    setRuns(null);
    setActiveRun(null);
    api.runs(projectRoot).then((d) => {
      setRuns(d.runs || []);
      if (d.runs?.length) setActiveRun(d.runs[0].id);
    });
  }, [projectRoot]);

  useEffect(() => {
    if (!activeRun) return;
    setRunDetail(null);
    api.run(activeRun, projectRoot).then(setRunDetail);
  }, [activeRun, projectRoot]);

  return (
    <div className="app-shell">
      <Sidebar
        projects={projects}
        projectRoot={projectRoot}
        setProjectRoot={setProjectRoot}
        runs={runs}
        activeRun={activeRun}
        setActiveRun={setActiveRun}
      />

      <div>
        <div className="topbar">
          <div className="brand-mark" data-testid={TID.appTitle}>
            <span className="dot" /> agentic feature engineering harness
            <span style={{ marginLeft: 10, fontWeight: 400, color: "var(--fg-dim)" }}>
              · viewer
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
              <div className="text-sm">Select a run from the left to begin.</div>
              <div className="text-xs mt-2">
                Don&apos;t have one? Run <kbd>fe init</kbd> then <kbd>fe run -y</kbd> in your terminal.
              </div>
            </Empty>
          )}

          {activeRun && (
            <>
              <div className="tabs-bar" data-testid={TID.tabsRoot}>
                {TABS.map((t) => (
                  <button
                    key={t.key}
                    data-testid={TID.tabTrigger(t.key)}
                    className={`tab-btn ${tab === t.key ? "active" : ""}`}
                    onClick={() => setTab(t.key)}
                  >
                    {t.label.toLowerCase()}
                  </button>
                ))}
              </div>

              {tab === "overview" && (
                runDetail ? <Overview run={runDetail} /> : <Spinner />
              )}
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
    </div>
  );
}
