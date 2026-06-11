"""Backend tests for fe-harness live-run additions + regression."""
import os
import io
import json
import time
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    # Frontend env file is the source of truth, fall back to known external
    BASE_URL = "https://agent-engineer.preview.emergentagent.com"
API = f"{BASE_URL}/api"

REGRESSION_RUN_ID = "run_28a370d1c9dc"
REGRESSION_ROOT = "/app/demo-payments"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


# ----- templates -----
class TestTemplates:
    def test_templates_returns_payments(self, s):
        r = s.get(f"{API}/templates", timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert "templates" in data and len(data["templates"]) >= 1
        payments = next((t for t in data["templates"] if t["id"] == "payments"), None)
        assert payments is not None
        for f in ("id", "name", "description", "registry_path", "ontology"):
            assert f in payments
        assert payments["ontology"] == "payments"


# ----- projects list -----
class TestProjects:
    def test_projects_lists_known(self, s):
        r = s.get(f"{API}/projects", timeout=15)
        assert r.status_code == 200
        names = [p["name"] for p in r.json()["projects"]]
        assert "demo-payments" in names


# ----- create run (demo) -----
class TestCreateAndStartRun:
    created = {}

    def test_create_demo_run(self, s):
        body = {
            "mode": "demo",
            "template_id": "payments",
            "problem_statement": "TEST_ pytest demo run",
            "name": "TEST-pytest",
        }
        r = s.post(f"{API}/runs/new", json=body, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "run_id" in d and "root" in d
        assert d["mode"] == "demo"
        assert d["root"].startswith("/app/workspaces/")
        TestCreateAndStartRun.created = d

        # Verify root appears in /projects
        pr = s.get(f"{API}/projects", timeout=15).json()
        roots = [p["root"] for p in pr["projects"]]
        assert d["root"] in roots

    def test_start_run(self, s):
        d = TestCreateAndStartRun.created
        assert d, "create must run first"
        r = s.post(f"{API}/runs/{d['run_id']}/start",
                   params={"root": d["root"]}, timeout=30)
        assert r.status_code == 200, r.text
        body = r.json()
        assert body.get("ok") is True
        assert body.get("started") is True or body.get("already_running") is True

    def test_sse_events_emit(self, s):
        """Read SSE stream for ~25s; verify created/phase_start/phase_done/trace."""
        d = TestCreateAndStartRun.created
        assert d
        url = f"{API}/runs/{d['run_id']}/events"
        with s.get(url, params={"root": d["root"]}, stream=True, timeout=40) as resp:
            assert resp.status_code == 200
            assert resp.headers.get("content-type", "").startswith("text/event-stream")

            statuses, traces = [], []
            start = time.time()
            cur_event = None
            for raw in resp.iter_lines(decode_unicode=True):
                if time.time() - start > 30:
                    break
                if raw is None:
                    continue
                if raw.startswith("event:"):
                    cur_event = raw.split(":", 1)[1].strip()
                elif raw.startswith("data:"):
                    payload = raw.split(":", 1)[1].strip()
                    try:
                        obj = json.loads(payload)
                    except Exception:
                        continue
                    if cur_event == "status":
                        statuses.append(obj)
                    elif cur_event == "trace":
                        traces.append(obj)
                # Bail early if we have enough signal
                phase_dones = [s_ for s_ in statuses if s_.get("event") == "phase_done"]
                if statuses and len(phase_dones) >= 1 and len(traces) >= 1:
                    if any(s_.get("event") == "created" for s_ in statuses):
                        break

        events = {s_.get("event") for s_ in statuses}
        assert "created" in events, f"no `created` status; got {events}"
        assert any(s_.get("event") == "phase_start" for s_ in statuses), (
            f"no phase_start; got {events}"
        )
        # Verify at least one phase_done within window
        phase_dones = [s_ for s_ in statuses if s_.get("event") == "phase_done"]
        assert len(phase_dones) >= 1, (
            f"no phase_done events within 30s; statuses={events}"
        )
        # And at least one trace event with a real fe-harness event_type
        assert len(traces) >= 1, "no trace events emitted"
        sample = traces[0]
        assert "event_type" in sample or "ts" in sample


# ----- regression export -----
class TestRegressionExport:
    def test_export_demo_payments(self, s):
        r = s.get(f"{API}/runs/{REGRESSION_RUN_ID}/export",
                  params={"root": REGRESSION_ROOT}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.headers.get("content-type", "").startswith("text/plain")
        assert "X-Feature-Count" in r.headers
        assert int(r.headers["X-Feature-Count"]) >= 0
        assert "def " in r.text  # python module body


# ----- CSV upload -----
class TestUploadCsv:
    def test_upload_csv(self, s):
        csv_bytes = b"a,b,c\n1,2,3\n4,5,6\n"
        files = {"file": ("TEST_tiny.csv", io.BytesIO(csv_bytes), "text/csv")}
        r = s.post(f"{API}/uploads/csv", files=files, timeout=15)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "path" in d
        assert os.path.exists(d["path"]), f"uploaded path missing on disk: {d['path']}"
        assert d["size_bytes"] == len(csv_bytes)

    def test_upload_rejects_bad_ext(self, s):
        files = {"file": ("bad.txt", io.BytesIO(b"x"), "text/plain")}
        r = s.post(f"{API}/uploads/csv", files=files, timeout=15)
        assert r.status_code == 400
