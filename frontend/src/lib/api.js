import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

const client = axios.create({ baseURL: API, timeout: 30000 });

export const api = {
  projects: () => client.get("/projects").then((r) => r.data),
  runs: (root) => client.get("/runs", { params: { root } }).then((r) => r.data),
  run: (id, root) => client.get(`/runs/${id}`, { params: { root } }).then((r) => r.data),
  features: (id, root, status) =>
    client
      .get(`/runs/${id}/features`, { params: { root, status } })
      .then((r) => r.data),
  findings: (id, root) =>
    client.get(`/runs/${id}/findings`, { params: { root } }).then((r) => r.data),
  approvals: (id, root) =>
    client.get(`/runs/${id}/approvals`, { params: { root } }).then((r) => r.data),
  problemSpace: (id, root) =>
    client.get(`/runs/${id}/problem_space`, { params: { root } }).then((r) => r.data),
  hypotheses: (id, root) =>
    client.get(`/runs/${id}/hypotheses`, { params: { root } }).then((r) => r.data),
  datasets: (id, root) =>
    client.get(`/runs/${id}/datasets`, { params: { root } }).then((r) => r.data),
  kg: (id, root) =>
    client.get(`/runs/${id}/kg`, { params: { root } }).then((r) => r.data),
  resolveApproval: (runId, apId, decision, note, root) =>
    client
      .post(`/runs/${runId}/approvals/${apId}`, { decision, user_input: note }, {
        params: { root },
      })
      .then((r) => r.data),
  trace: (id, root, tail = 300) =>
    client
      .get(`/runs/${id}/trace`, { params: { root, tail } })
      .then((r) => r.data),
  report: (id, root) =>
    client.get(`/runs/${id}/report`, { params: { root } }).then((r) => r.data),
  // ---- live / new-run additions ----
  templates: () => client.get("/templates").then((r) => r.data),
  newRun: (body) => client.post("/runs/new", body).then((r) => r.data),
  startRun: (id, root) =>
    client.post(`/runs/${id}/start`, null, { params: { root } }).then((r) => r.data),
  uploadCsv: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return client
      .post("/uploads/csv", fd, { headers: { "Content-Type": "multipart/form-data" } })
      .then((r) => r.data);
  },
  eventsUrl: (id, root) =>
    `${API}/runs/${id}/events?root=${encodeURIComponent(root || "")}`,
};
