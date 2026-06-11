import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { TID } from "@/constants/testIds";

const MODES = [
  { id: "demo",   label: "Bundled demo",  testId: TID.newRunModeDemo,
    hint: "One-click: use a prebuilt registry + ontology shipped with fe-harness." },
  { id: "csv",    label: "Upload CSV",    testId: TID.newRunModeCsv,
    hint: "Single-table — bring a flat CSV/Parquet and pick the target column." },
  { id: "custom", label: "My workspace",  testId: TID.newRunModeCustom,
    hint: "Multi-table — point at a folder with your own registry.yaml + ontology.yaml + knowledge tables." },
];

export default function NewRunModal({ onClose, onCreated }) {
  const [mode, setMode] = useState("demo");
  const [templates, setTemplates] = useState([]);
  const [templateId, setTemplateId] = useState("payments");
  const [problem, setProblem] = useState("");
  const [name, setName] = useState("");
  const [csvFile, setCsvFile] = useState(null);
  const [csvPath, setCsvPath] = useState(null);
  const [csvTarget, setCsvTarget] = useState("");
  const [csvTimeCol, setCsvTimeCol] = useState("");
  const [taskType, setTaskType] = useState("classification");
  const [customRoot, setCustomRoot] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const dialogRef = useRef(null);

  useEffect(() => {
    api.templates().then((d) => {
      setTemplates(d.templates || []);
      if (d.templates?.length) setTemplateId(d.templates[0].id);
      // pre-fill problem from demo description
      if (d.templates?.[0]?.description) {
        setProblem(
          "Detect fraudulent authorizations at decision time. We have ~2 seconds " +
          "to approve or decline. Target FPR <= 0.5%.",
        );
      }
    });
  }, []);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function handleCsvSelect(e) {
    const f = e.target.files?.[0];
    if (!f) return;
    setCsvFile(f);
    setBusy(true);
    setErr(null);
    try {
      const out = await api.uploadCsv(f);
      setCsvPath(out.path);
    } catch (ex) {
      setErr(ex?.response?.data?.detail || ex.message);
    } finally {
      setBusy(false);
    }
  }

  async function submit() {
    setErr(null);
    if (!problem.trim()) { setErr("Problem statement is required."); return; }
    const body = { mode, problem_statement: problem, name: name || undefined,
                   task_type: taskType, model: "gpt-5.2" };
    if (mode === "demo") body.template_id = templateId;
    if (mode === "csv") {
      if (!csvPath) { setErr("Upload a CSV first."); return; }
      if (!csvTarget.trim()) { setErr("Target column is required."); return; }
      body.csv_path = csvPath;
      body.target_column = csvTarget.trim();
      if (csvTimeCol.trim()) body.time_column = csvTimeCol.trim();
    }
    if (mode === "custom") {
      if (!customRoot.trim()) { setErr("Workspace path is required."); return; }
      body.custom_root = customRoot.trim();
    }
    setBusy(true);
    try {
      const r = await api.newRun(body);
      await api.startRun(r.run_id, r.root);
      onCreated({ runId: r.run_id, root: r.root });
    } catch (ex) {
      setErr(ex?.response?.data?.detail || ex.message);
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        ref={dialogRef}
        className="modal-card"
        data-testid={TID.newRunModal}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Start a new run"
      >
        <div className="modal-head">
          <div className="modal-title">
            <span className="dot" /> Start a new run
          </div>
          <button
            data-testid={TID.newRunCancel}
            className="icon-btn"
            onClick={onClose}
            aria-label="close"
          >
            ✕
          </button>
        </div>

        <div className="modal-body">
          {/* mode picker */}
          <div className="mode-grid">
            {MODES.map((m) => (
              <button
                key={m.id}
                data-testid={m.testId}
                className={`mode-card ${mode === m.id ? "active" : ""}`}
                onClick={() => setMode(m.id)}
                type="button"
              >
                <div className="mode-label">{m.label}</div>
                <div className="mode-hint">{m.hint}</div>
              </button>
            ))}
          </div>

          {/* problem statement */}
          <label className="field">
            <div className="field-label">
              Problem statement <span className="dim">— what should the agents optimise for?</span>
            </div>
            <textarea
              data-testid={TID.newRunProblem}
              className="textarea"
              rows={4}
              value={problem}
              onChange={(e) => setProblem(e.target.value)}
              placeholder="e.g. Detect fraud at auth time. Cost ratio FN:FP = 50:1. Target recall@1%FPR."
            />
          </label>

          <label className="field">
            <div className="field-label">Run label <span className="dim">(optional)</span></div>
            <input
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="cnp-fraud-jan"
            />
          </label>

          {/* mode-specific fields */}
          {mode === "demo" && (
            <label className="field">
              <div className="field-label">Template</div>
              <select
                data-testid={TID.newRunTemplateSelect}
                className="select-native"
                value={templateId}
                onChange={(e) => setTemplateId(e.target.value)}
              >
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
              <div className="dim mt-2 text-xs">
                {templates.find((t) => t.id === templateId)?.description}
              </div>
            </label>
          )}

          {mode === "csv" && (
            <>
              <label className="field">
                <div className="field-label">Dataset (CSV or Parquet)</div>
                <input
                  data-testid={TID.newRunCsvFile}
                  type="file"
                  accept=".csv,.parquet"
                  onChange={handleCsvSelect}
                />
                {csvPath && (
                  <div className="dim mt-1 text-xs font-mono">{csvPath}</div>
                )}
              </label>
              <div className="grid-2">
                <label className="field">
                  <div className="field-label">Target column</div>
                  <input
                    data-testid={TID.newRunCsvTarget}
                    className="input"
                    value={csvTarget}
                    onChange={(e) => setCsvTarget(e.target.value)}
                    placeholder="is_fraud"
                  />
                </label>
                <label className="field">
                  <div className="field-label">Time column <span className="dim">(opt)</span></div>
                  <input
                    data-testid={TID.newRunCsvTimeCol}
                    className="input"
                    value={csvTimeCol}
                    onChange={(e) => setCsvTimeCol(e.target.value)}
                    placeholder="event_ts"
                  />
                </label>
              </div>
              <label className="field">
                <div className="field-label">Task type</div>
                <select className="select-native" value={taskType}
                        onChange={(e) => setTaskType(e.target.value)}>
                  <option value="classification">classification</option>
                  <option value="regression">regression</option>
                  <option value="forecasting">forecasting</option>
                </select>
              </label>
            </>
          )}

          {mode === "custom" && (
            <>
              <label className="field">
                <div className="field-label">
                  Workspace folder <span className="dim">— absolute path on this machine</span>
                </div>
                <input
                  data-testid={TID.newRunCustomRoot}
                  className="input font-mono"
                  value={customRoot}
                  onChange={(e) => setCustomRoot(e.target.value)}
                  placeholder="/home/me/projects/cc-fraud"
                />
              </label>
              <div className="callout">
                <div className="callout-title">Folder layout the harness expects</div>
                <pre>{`my-workspace/
├── registry.yaml         ← describes your tables (fact / dim / event / knowledge)
├── ontology.yaml         ← domain entities, relations, feature families,
│                            leakage rules, glossary
└── data/
    ├── auth.parquet      ← your fact table
    ├── customers.parquet ← dims
    └── mcc_lookup.csv    ← knowledge tables`}</pre>
                <div className="callout-hint">
                  See <code>README.md → &quot;Bring your own data &amp; knowledge&quot;</code>
                  &nbsp;for the exact schema.
                </div>
              </div>
            </>
          )}

          {err && (
            <div className="error" data-testid={TID.newRunError}>{err}</div>
          )}
        </div>

        <div className="modal-foot">
          <button className="btn" onClick={onClose} disabled={busy}>Cancel</button>
          <button
            data-testid={TID.newRunSubmit}
            className="btn primary"
            onClick={submit}
            disabled={busy}
          >
            {busy ? "Launching…" : "Launch run"}
          </button>
        </div>
      </div>
    </div>
  );
}
