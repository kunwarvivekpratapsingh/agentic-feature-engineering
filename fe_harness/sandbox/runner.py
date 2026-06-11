"""Sandboxed Python execution.

Prefers Docker (ephemeral container per call). Falls back to a hardened
subprocess runner when Docker isn't available (e.g. CI / dev containers).
"""
from __future__ import annotations

import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    artifacts: list[str] = field(default_factory=list)
    timed_out: bool = False
    mode: str = "subprocess"


def _docker_available() -> bool:
    if not shutil.which("docker"):
        return False
    try:
        r = subprocess.run(
            ["docker", "info"], capture_output=True, timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


class Sandbox:
    """Executes Python code with a dataset mounted read-only.

    Code receives two env vars:
      - DATASET_PATH: read-only path to the dataset inside the sandbox
      - OUTPUT_DIR:   writable directory; new files = artifacts
    """

    def __init__(
        self,
        image: str = "fe-sandbox:latest",
        timeout_s: int = 60,
        memory_mb: int = 1024,
        network: bool = False,
    ):
        self.image = image
        self.timeout_s = timeout_s
        self.memory_mb = memory_mb
        self.network = network
        self._docker = _docker_available()

    @property
    def mode(self) -> str:
        return "docker" if self._docker else "subprocess"

    # ----------------------------------------------------------------- public
    def run(self, code: str, dataset_path: Path,
            artifacts_dir: Path) -> SandboxResult:
        dataset_path = Path(dataset_path).resolve()
        artifacts_dir = Path(artifacts_dir).resolve()
        artifacts_dir.mkdir(parents=True, exist_ok=True)

        existing = {p.name for p in artifacts_dir.iterdir() if p.is_file()}

        if self._docker:
            res = self._run_docker(code, dataset_path, artifacts_dir)
        else:
            res = self._run_subprocess(code, dataset_path, artifacts_dir)

        new_files = sorted(
            str(p) for p in artifacts_dir.iterdir()
            if p.is_file() and p.name not in existing
        )
        res.artifacts = new_files
        return res

    # ---------------------------------------------------------------- docker
    def _run_docker(self, code: str, dataset_path: Path,
                    artifacts_dir: Path) -> SandboxResult:
        with tempfile.TemporaryDirectory() as work:
            work_p = Path(work)
            (work_p / "main.py").write_text(code)
            cmd = [
                "docker", "run", "--rm",
                "--network", "none" if not self.network else "bridge",
                "--memory", f"{self.memory_mb}m",
                "--cpus", "1.0",
                "--read-only",
                "--tmpfs", "/tmp:rw,size=128m",
                "-v", f"{work_p}/main.py:/work/main.py:ro",
                "-v", f"{dataset_path}:/data/dataset:ro",
                "-v", f"{artifacts_dir}:/out:rw",
                "-e", "DATASET_PATH=/data/dataset",
                "-e", "OUTPUT_DIR=/out",
                "-w", "/work",
                self.image,
                "python", "-u", "/work/main.py",
            ]
            return self._exec(cmd, mode="docker")

    # ------------------------------------------------------------ subprocess
    def _run_subprocess(self, code: str, dataset_path: Path,
                        artifacts_dir: Path) -> SandboxResult:
        with tempfile.TemporaryDirectory() as work:
            work_p = Path(work)
            (work_p / "main.py").write_text(code)
            env = {
                "PATH": os.environ.get("PATH", ""),
                "DATASET_PATH": str(dataset_path),
                "OUTPUT_DIR": str(artifacts_dir),
                "PYTHONUNBUFFERED": "1",
                "HOME": str(work_p),
                "TMPDIR": str(work_p),
            }
            preexec = _make_preexec(self.memory_mb)
            cmd = [sys.executable, "-I", "-u", str(work_p / "main.py")]
            return self._exec(cmd, env=env, preexec=preexec, cwd=str(work_p),
                              mode="subprocess")

    # ------------------------------------------------------------------ exec
    def _exec(self, cmd: list[str], env: Optional[dict] = None,
              preexec=None, cwd: Optional[str] = None,
              mode: str = "subprocess") -> SandboxResult:
        import time

        t0 = time.perf_counter()
        timed_out = False
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
                env=env,
                preexec_fn=preexec,
                cwd=cwd,
                check=False,
            )
            rc, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as e:
            rc = 124
            out = (e.stdout or b"").decode("utf-8", "replace") if isinstance(
                e.stdout, (bytes, bytearray)) else (e.stdout or "")
            err = (e.stderr or b"").decode("utf-8", "replace") if isinstance(
                e.stderr, (bytes, bytearray)) else (e.stderr or "")
            err += f"\n[fe-sandbox] timeout after {self.timeout_s}s"
            timed_out = True

        return SandboxResult(
            returncode=rc,
            stdout=out[-20_000:],
            stderr=err[-20_000:],
            duration_s=round(time.perf_counter() - t0, 3),
            timed_out=timed_out,
            mode=mode,
        )


def _make_preexec(memory_mb: int):
    """Resource caps for subprocess fallback.

    Note: RLIMIT_AS (address space) is intentionally NOT enforced here
    because Python's shared-object imports (pyarrow, scipy, numpy, etc.)
    mmap libraries that easily push virtual memory past 1-2 GB and would
    spuriously fail. Real memory caps are enforced by Docker cgroups in
    the production path. The subprocess fallback relies on the wallclock
    timeout and CPU rlimit for safety.
    """

    def _preexec() -> None:
        # New process group so timeouts can kill children too.
        os.setsid()
        try:
            resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
        except (ValueError, OSError):
            pass
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        except (ValueError, OSError):
            pass

    return _preexec
