// test IDs for the fe-harness viewer.
export const HOME = {
  emergentLink: "emergent-link",
};

export const TID = {
  // top bar
  appTitle: "app-title",
  projectSelect: "project-select",
  runsLabel: "runs-label",

  // sidebar
  runRow: (id) => `run-row-${id}`,
  runPhaseBadge: (id) => `run-phase-${id}`,

  // overview cards
  overviewCard: (key) => `overview-card-${key}`,

  // tabs
  tabsRoot: "run-tabs",
  tabTrigger: (k) => `tab-${k}`,

  // features
  featuresTable: "features-table",
  featureRow: (name) => `feature-row-${name}`,

  // trace
  traceTable: "trace-table",
  traceRow: (turn, i) => `trace-row-${turn}-${i}`,

  // findings
  findingItem: (id) => `finding-${id}`,

  // approvals
  approvalCard: (id) => `approval-${id}`,
  approveBtn: (id) => `approve-btn-${id}`,
  rejectBtn: (id) => `reject-btn-${id}`,

  // report
  reportContent: "report-content",
  reportDownloadJson: "report-download-json",
  reportDownloadMd: "report-download-md",

  // new run modal
  newRunBtn: "new-run-btn",
  newRunModal: "new-run-modal",
  newRunModeDemo: "new-run-mode-demo",
  newRunModeCsv: "new-run-mode-csv",
  newRunModeCustom: "new-run-mode-custom",
  newRunTemplateSelect: "new-run-template",
  newRunProblem: "new-run-problem",
  newRunCsvFile: "new-run-csv-file",
  newRunCsvTarget: "new-run-csv-target",
  newRunCsvTimeCol: "new-run-csv-time-col",
  newRunCustomRoot: "new-run-custom-root",
  newRunSubmit: "new-run-submit",
  newRunCancel: "new-run-cancel",
  newRunError: "new-run-error",

  // live tab
  tabLive: "tab-live",
  liveStatus: "live-status",
  livePhaseTimeline: "live-phase-timeline",
  livePhaseChip: (p) => `live-phase-chip-${p}`,
  liveTraceLog: "live-trace-log",
  liveEvent: (i) => `live-event-${i}`,
};
