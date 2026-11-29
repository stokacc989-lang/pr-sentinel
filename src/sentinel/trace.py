"""Append-only run trace: what the agent saw, decided, called and got back.

Every event is one JSON object per line, UTC timestamped. The trace is the
receipt a judge reads to verify the run was unattended and honest.
"""

import json
import time
from pathlib import Path


class Trace:
    def __init__(self, out_dir: Path, run_id: str):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.out_dir / "trace.jsonl"
        self.run_id = run_id
        self.n = 0
        self._fh = open(self.path, "a", encoding="utf-8")

    def event(self, step: str, kind: str, detail: dict):
        self.n += 1
        rec = {
            "run_id": self.run_id,
            "seq": self.n,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "step": step,
            "kind": kind,
            "detail": detail,
        }
        self._fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._fh.flush()
        return rec

    def close(self):
        self._fh.close()
