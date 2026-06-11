import { useEffect, useRef, useState } from "react";
import { api, API } from "@/lib/api";
import { TID } from "@/constants/testIds";

const ALL_PHASES = [
  "init", "register", "kg_build", "understand", "hypothesise",
  "decompose", "profile", "plan", "generate", "critique", "rank", "report", "done",
];

const SINGLE_PHASES = ["init", "profile", "plan", "generate", "critique", "rank", "report", "done"];
const MULTI_PHASES  = ["init", "register", "kg_build", "understand", "hypothesise",
                       "decompose", "generate", "critique", "rank", "report", "done"];

function eventColour(t) {
  if (t === "tool_call") return "sky";
  if (t === "tool_result") return "violet";
  if (t === "agent_message") return "amber";
  if (t === "phase_transition") return "green";
  if (t === "phase_done") return "green";
  if (t === "phase_start") return "amber";
  if (t === "error") return "red";
  return "gray";
}

export default function LiveRunTab({ runId, projectRoot, onRunFinished }) {
  const [events, setEvents] = useState([]);
  const [status, setStatus] = useState({ event: "connecting…" });
  const [currentPhase, setCurrentPhase] = useState("init");
  const [phasesDone, setPhasesDone] = useState(new Set());
  const [totals, setTotals] = useState({ tokens: 0, cost_usd: 0 });
  const [isMulti, setIsMulti] = useState(true);
  const esRef = useRef(null);
  const logEndRef = useRef(null);

  useEffect(() => {
    if (!runId || !projectRoot) return;
    setEvents([]);
    setStatus({ event: "connecting…" });
    setPhasesDone(new Set());
    setCurrentPhase("init");

    // detect mode from the run config
    api.run(runId, projectRoot).then((r) => {
      setIsMulti(!!r?.config?.registry_path);
    }).catch(() => {});

    const url = api.eventsUrl(runId, projectRoot);
    const es = new EventSource(url);
    esRef.current = es;

    es.addEventListener("status", (e) => {
      const d = JSON.parse(e.data);
      setStatus(d);
      if (d.event === "phase_start" && d.phase) {
        setCurrentPhase(d.phase);
      }
      if (d.event === "phase_done" && d.phase) {
        setPhasesDone((prev) => new Set(prev).add(d.phase));
        setTotals((t) => ({
          tokens: t.tokens + (d.tokens || 0),
          cost_usd: t.cost_usd + (d.cost_usd || 0),
        }));
      }
      if (d.event === "pipeline_complete") {
        setCurrentPhase("done");
        setPhasesDone((prev) => new Set(prev).add("done"));
        if (onRunFinished) onRunFinished();
      }
      if (d.event === "stream_close") {
        es.close();
      }
    });

    es.addEventListener("trace", (e) => {
      const d = JSON.parse(e.data);
      setEvents((prev) => {
        // keep at most 800 events to avoid memory bloat
        const next = [...prev, d];
        if (next.length > 800) next.shift();
        return next;
      });
    });

    es.onerror = () => {
      setStatus((s) => ({ ...s, event: s.event === "pipeline_complete" ? s.event : "disconnected" }));
    };

    return () => es.close();
  }, [runId, projectRoot, onRunFinished]);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [events.length]);

  const phaseList = isMulti ? MULTI_PHASES : SINGLE_PHASES;
  const currentIdx = phaseList.indexOf(currentPhase);

  return (
    <div className="fade-in">
      {/* status pill */}
      <div className="card mb-4">
        <div className="flex items-center gap-3 flex-wrap">
          <div className="card-title" style={{ margin: 0 }}>Live pipeline</div>
          <span className="badge amber" data-testid={TID.liveStatus}>
            {status.event === "pipeline_complete"
              ? "✓ complete"
              : status.event === "error"
                ? `! ${status.error || "error"}`
                : status.event}
          </span>
          <span style={{ marginLeft: "auto", color: "var(--fg-dim)", fontSize: 12 }}>
            {totals.tokens.toLocaleString()} tokens · ${totals.cost_usd.toFixed(4)}
          </span>
        </div>

        <div className="phase-track" data-testid={TID.livePhaseTimeline}>
          {phaseList.map((p, i) => {
            const isDone = phasesDone.has(p);
            const isCur = p === currentPhase && !isDone;
            const color = isDone
              ? "var(--success)"
              : isCur ? "var(--accent)" : "var(--border)";
            return (
              <div key={p}
                   data-testid={TID.livePhaseChip(p)}
                   className={`phase-chip ${isDone ? "done" : isCur ? "active" : ""}`}>
                <span className="phase-dot" style={{ background: color,
                  boxShadow: isCur ? "0 0 12px var(--accent)" : "none" }} />
                <span className="phase-name">{p}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* trace log */}
      <div className="card" style={{ padding: 0, overflow: "hidden" }}>
        <div className="trace-head">
          live trace · {events.length} events
        </div>
        <div className="trace-log" data-testid={TID.liveTraceLog}>
          {events.length === 0 && (
            <div className="dim" style={{ padding: 12 }}>waiting for first event…</div>
          )}
          {events.map((e, i) => (
            <div key={i} className="trace-line" data-testid={TID.liveEvent(i)}>
              <span className={`badge ${eventColour(e.event_type)}`}>{e.event_type}</span>
              <span className="agent-tag">{e.agent || "—"}</span>
              <span className="info">{summarise(e)}</span>
              <span className="meta">
                {e.input_tokens ? `in:${e.input_tokens}` : ""}
                {e.output_tokens ? ` out:${e.output_tokens}` : ""}
                {e.latency_ms ? ` ${e.latency_ms}ms` : ""}
                {e.cost_usd ? ` $${Number(e.cost_usd).toFixed(4)}` : ""}
              </span>
            </div>
          ))}
          <div ref={logEndRef} />
        </div>
      </div>
    </div>
  );
}

function summarise(e) {
  const p = e.payload || {};
  if (e.event_type === "tool_call") return `→ ${p.tool || ""} ${truncate(JSON.stringify(p.args || ""), 60)}`;
  if (e.event_type === "tool_result") return `← ${p.tool || ""}`;
  if (e.event_type === "phase_transition") return `phase ⇒ ${p.phase || ""}`;
  if (e.event_type === "agent_message") return `finish=${p.finish_reason || ""}`;
  if (e.event_type === "agent_start") return `tools=${(p.tools || []).join(",")}`;
  if (e.event_type === "agent_done") return `${p.stopped_reason || ""}`;
  if (e.event_type === "error") return (p.error || "").slice(0, 120);
  if (e.event_type === "report_generated") return p.markdown || "";
  return "";
}

function truncate(s, n) {
  if (!s) return "";
  return s.length > n ? s.slice(0, n) + "…" : s;
}
