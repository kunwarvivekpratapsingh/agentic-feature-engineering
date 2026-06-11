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
};
