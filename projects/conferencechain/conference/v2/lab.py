"""Wall-clock PoW experiment: fixed target versus adaptive target.

Hash-rate caps control the actual nonce loop. No timestamps, success outcomes,
or elapsed times are manufactured. Statistical outcomes may vary between runs.
"""

from copy import deepcopy
import json
import math
from pathlib import Path
import threading
import time
import uuid

from .ledger import Ledger, MiningCancelled


class DifficultyLab:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.lock = threading.Lock()
        self.cancel = threading.Event()
        self.result = {"status": "idle", "records": [], "progress": 0}
        # Keep the last complete run available for classroom presentation after
        # restarting the server. Interrupted runs never replace a complete file.
        for path in sorted(self.directory.glob("lab-*.json"),
                           key=lambda item: item.stat().st_mtime, reverse=True):
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                if (saved.get("status") == "complete" and saved.get("progress") == 120
                        and isinstance(saved.get("records"), list) and len(saved["records"]) == 120
                        and isinstance(saved.get("summary"), list)):
                    self.result = saved
                    break
            except (ValueError, OSError, TypeError, AttributeError):
                continue

    def snapshot(self):
        with self.lock:
            return deepcopy(self.result)

    def start(self, mode="epoch"):
        if mode not in ("epoch", "sliding"):
            raise ValueError("Experiment mode must be 'epoch' or 'sliding'")
        interval = 10 if mode == "sliding" else 5
        with self.lock:
            if self.result["status"] == "running":
                raise ValueError("An experiment is already running")
            self.cancel.clear()
            self.result = {
                "status": "running", "run_id": uuid.uuid4().hex[:12],
                "experiment_version": 2, "retarget_mode": mode, "networks": {},
                "target_seconds": 0.06, "interval": interval, "records": [], "progress": 0,
                "total_blocks": 120,
                "method": "Real SHA-256 PoW; capped hash attempts; wall-clock timestamps",
                "phases": ["steady", "4x lower hash-rate cap", "hash-rate cap restored"],
                "note": "PoW is random. One run does not establish statistical superiority.",
            }
        threading.Thread(target=self._run, args=(mode,), name="difficulty-lab", daemon=True).start()
        return self.snapshot()

    def stop(self):
        self.cancel.set()

    def _run(self, mode="epoch"):
        try:
            interval_window = 10 if mode == "sliding" else 5
            for branch in ("fixed", "adaptive"):
                config = {
                    "network_id": f"lab-{uuid.uuid4().hex}",
                    "initial_difficulty": 8,
                    "interval": interval_window,
                    "target_seconds": 0.06,
                    "min_bits": 3,
                    "max_bits": 22,
                    "retarget_enabled": branch == "adaptive",
                }
                if mode != "epoch":
                    config["retarget_mode"] = mode
                ledger = Ledger(config)
                with self.lock:
                    self.result["networks"][branch] = {
                        "config": deepcopy(ledger.config), "genesis": deepcopy(ledger.blocks[0])}
                starting_rate = 256 / 0.06
                durations = []
                started = time.perf_counter()
                for height in range(1, 61):
                    if self.cancel.is_set():
                        with self.lock:
                            self.result["status"] = "cancelled"
                        return
                    phase = (height - 1) // 20
                    rate = starting_rate / 4 if phase == 1 else starting_rate
                    previous_time = ledger.blocks[-1]["timestamp_ms"]
                    result = ledger.mine(miner=f"lab-{branch}", hash_rate=rate,
                                         cancelled=self.cancel.is_set)
                    block = result["block"]
                    interval = (block["timestamp_ms"] - previous_time) / 1000
                    durations.append(interval)
                    row = {"mode": branch, "height": height, "phase": phase,
                           "hash_rate_cap": rate, "interval_seconds": interval,
                           "rolling_seconds": sum(durations[-5:]) / len(durations[-5:]),
                           "mining_seconds": result["mining_seconds"],
                           "elapsed_seconds": time.perf_counter() - started,
                           "difficulty_bits": 256 - math.log2(int(block["target"], 16) + 1),
                           "target": block["target"], "hash": block["hash"],
                           "header": {key: deepcopy(value) for key, value in block.items()
                                      if key not in ("transactions", "hash")},
                           "nonce": block["nonce"], "hashes": result.get("hashes", block["nonce"] + 1),
                           "next_difficulty": result["next_difficulty"]}
                    with self.lock:
                        self.result["records"].append(row)
                        self.result["progress"] += 1
            with self.lock:
                self.result["status"] = "complete"
                self.result["summary"] = self._summary(self.result["records"])
                exported = deepcopy(self.result)
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / f"lab-{exported['run_id']}.json"
            path.write_text(json.dumps(exported, indent=2), encoding="utf-8")
        except MiningCancelled:
            with self.lock:
                self.result["status"] = "cancelled"
        except Exception as exc:
            with self.lock:
                self.result["status"] = "error"
                self.result["error"] = str(exc)

    @staticmethod
    def _summary(records):
        result = []
        for mode in ("fixed", "adaptive"):
            for phase in range(3):
                rows = [row for row in records if row["mode"] == mode and row["phase"] == phase]
                # Report full phase and its latter half, without cherry-picking a
                # convenient single block from a random PoW distribution.
                result.append({"mode": mode, "phase": phase, "blocks": len(rows),
                               "mean_seconds": sum(row["interval_seconds"] for row in rows) / len(rows),
                               "late_mean_seconds": sum(row["interval_seconds"] for row in rows[-10:]) / 10,
                               "mean_abs_error_seconds": sum(abs(row["interval_seconds"] - 0.06)
                                                             for row in rows) / len(rows)})
        return result
