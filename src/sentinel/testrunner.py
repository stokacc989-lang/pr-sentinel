"""Test runner: runs the target repo's own test suite, sandboxed by timeout.

Prefers pytest when available, falls back to unittest discovery, and finally
to a py_compile smoke check. Never installs anything, never touches the
network. Output is parsed only to count pass/fail and to name the failing
tests — the agent diagnoses from the failure text, it does not re-run
arbitrary commands from it.
"""

import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

TIMEOUT_S = 120


@dataclass
class TestResult:
    runner: str
    passed: bool
    returncode: int
    summary: str
    failures: list[str] = field(default_factory=list)
    timed_out: bool = False
    raw_tail: str = ""


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True,
            timeout=TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return None


def _parse_pytest(out: str) -> tuple[bool, list[str]]:
    failures = []
    for line in out.splitlines():
        if line.startswith("FAILED "):
            failures.append(line[7:].strip())
    ok = "failed" not in out.splitlines()[-1].lower() if out else False
    # pytest's last summary line: "N passed" / "M failed, N passed"
    tail = out.strip().splitlines()[-1] if out.strip() else ""
    passed = ("failed" not in tail) and ("passed" in tail or "no tests ran" in tail)
    return passed, failures


def run_tests(repo: Path) -> TestResult:
    """Detect and run the repo's test suite. Returns a structured result."""
    repo = Path(repo)
    # 1) pytest if the repo has tests and pytest exists
    has_tests = list(repo.rglob("test_*.py")) or list(repo.rglob("*_test.py"))
    probe = _run([sys.executable, "-m", "pytest", "--version"], repo)
    if has_tests and probe is not None and probe.returncode == 0:
        cp = _run([sys.executable, "-m", "pytest", "-q", "--tb=line"], repo)
        if cp is None:
            return TestResult("pytest", False, -1, "timed out", timed_out=True)
        out = cp.stdout + cp.stderr
        passed, failures = _parse_pytest(out)
        tail = out.strip().splitlines()[-1] if out.strip() else ""
        return TestResult("pytest", passed, cp.returncode, tail,
                          failures=failures, raw_tail="\n".join(out.splitlines()[-15:]))
    # 2) unittest discovery
    if has_tests:
        cp = _run([sys.executable, "-m", "unittest", "discover", "-q"], repo)
        if cp is None:
            return TestResult("unittest", False, -1, "timed out", timed_out=True)
        out = cp.stdout + cp.stderr
        failures = [l for l in out.splitlines()
                    if l.startswith("FAIL:") or l.startswith("ERROR:")]
        passed = cp.returncode == 0
        tail = out.strip().splitlines()[-1] if out.strip() else ""
        return TestResult("unittest", passed, cp.returncode, tail,
                          failures=failures, raw_tail="\n".join(out.splitlines()[-15:]))
    # 3) last resort: at least prove the changed python files compile
    py_files = [p for p in repo.rglob("*.py") if ".git" not in p.parts]
    if not py_files:
        return TestResult("none", True, 0, "no python files, nothing to run")
    cp = _run([sys.executable, "-m", "py_compile"] + [str(p) for p in py_files], repo)
    if cp is None:
        return TestResult("py_compile", False, -1, "timed out", timed_out=True)
    ok = cp.returncode == 0
    return TestResult("py_compile", ok, cp.returncode,
                      "compile ok" if ok else (cp.stderr.strip().splitlines() or ["compile failed"])[-1],
                      raw_tail=cp.stderr[-2000:] if not ok else "")
