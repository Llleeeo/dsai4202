from copy import deepcopy
import math
import tempfile
import unittest

from conference.crypto import new_key
from conference.v2.app import Studio
from conference.v2.ledger import Ledger, block_header, registration
from conference.v2.receipt import verify_experiment, verify_receipt


class ReceiptTests(unittest.TestCase):
    def test_exported_experiment_replay_and_modified_measurement(self):
        experiment = {"experiment_version": 2, "status": "complete", "networks": {}, "records": [],
                      "interval": 10, "target_seconds": 0.2, "summary": []}
        for mode in ("fixed", "adaptive"):
            ledger = Ledger({"network_id": f"test-{mode}", "initial_difficulty": 1,
                             "min_bits": 1, "max_bits": 1, "retarget_enabled": mode == "adaptive"})
            experiment["networks"][mode] = {"config": ledger.config, "genesis": ledger.blocks[0]}
            durations = []
            for _ in range(60):
                previous = ledger.blocks[-1]["timestamp_ms"]
                block = ledger.mine()["block"]
                elapsed = (block["timestamp_ms"] - previous) / 1000
                durations.append(elapsed)
                experiment["records"].append({"mode": mode, "height": block["height"],
                    "hash": block["hash"], "header": block_header(block),
                    "interval_seconds": elapsed, "phase": (block["height"] - 1) // 20,
                    "rolling_seconds": sum(durations[-5:]) / len(durations[-5:]),
                    "difficulty_bits": 256 - math.log2(int(block["target"], 16) + 1)})
            for phase in range(3):
                values = durations[phase*20:(phase+1)*20]
                experiment["summary"].append({"mode": mode, "phase": phase, "blocks": 20,
                    "mean_seconds": sum(values)/20, "late_mean_seconds": sum(values[-10:])/10,
                    "mean_abs_error_seconds": sum(abs(value-0.2) for value in values)/20})
        self.assertTrue(verify_experiment(experiment)["valid"])
        changed = deepcopy(experiment)
        changed["records"][0]["interval_seconds"] += 1
        self.assertFalse(verify_experiment(changed)["valid"])
        changed = deepcopy(experiment)
        changed["records"][0]["header"]["nonce"] += 1
        self.assertFalse(verify_experiment(changed)["valid"])
        changed = deepcopy(experiment)
        changed["records"][20]["phase"] = 0
        self.assertFalse(verify_experiment(changed)["valid"])
        changed = deepcopy(experiment)
        changed["summary"][0]["mean_seconds"] += 0.01
        self.assertFalse(verify_experiment(changed)["valid"])
        changed = deepcopy(experiment)
        changed["records"][0]["rolling_seconds"] += 0.01
        self.assertFalse(verify_experiment(changed)["valid"])
        changed = deepcopy(experiment)
        for row in changed["records"]:
            row["mode"] = "adaptive" if row["mode"] == "fixed" else "fixed"
        changed["networks"]["fixed"], changed["networks"]["adaptive"] = changed["networks"]["adaptive"], changed["networks"]["fixed"]
        self.assertFalse(verify_experiment(changed)["valid"])

    def test_receipt_consistency_anchor_and_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            studio = Studio(directory)
            record = registration(new_key(), "Alice", "alice@example.edu", studio.network_id)
            studio.submit(record)
            studio.mine()
            receipt = studio.receipt(record["tx_id"])
            result = verify_receipt(receipt)
            self.assertTrue(result["valid"])
            self.assertFalse(result["anchored"])
            self.assertTrue(verify_receipt(receipt, receipt["block_hash"])["anchored"])
            self.assertFalse(verify_receipt(receipt, "0" * 64)["valid"])
            changed = deepcopy(receipt)
            changed["record"]["payload"]["name"] = "Mallory"
            self.assertFalse(verify_receipt(changed)["valid"])
            changed = deepcopy(receipt)
            changed["network_id"] = "foreign-network"
            self.assertFalse(verify_receipt(changed)["valid"])
            self.assertFalse(verify_receipt({})["valid"])

    def test_sliding_mode_experiment_validates(self):
        experiment = {"experiment_version": 2, "status": "complete", "retarget_mode": "sliding",
                      "networks": {}, "records": [], "interval": 10, "target_seconds": 0.2, "summary": []}
        for mode in ("fixed", "adaptive"):
            ledger = Ledger({"network_id": f"sliding-{mode}", "initial_difficulty": 3,
                             "interval": 10, "min_bits": 1, "max_bits": 12,
                             "retarget_mode": "sliding", "retarget_enabled": mode == "adaptive"})
            experiment["networks"][mode] = {"config": ledger.config, "genesis": ledger.blocks[0]}
            durations = []
            for _ in range(60):
                previous = ledger.blocks[-1]["timestamp_ms"]
                block = ledger.mine()["block"]
                elapsed = (block["timestamp_ms"] - previous) / 1000
                durations.append(elapsed)
                experiment["records"].append({
                    "mode": mode, "height": block["height"],
                    "hash": block["hash"], "header": block_header(block),
                    "interval_seconds": elapsed, "phase": (block["height"] - 1) // 20,
                    "rolling_seconds": sum(durations[-5:]) / len(durations[-5:]),
                    "difficulty_bits": 256 - math.log2(int(block["target"], 16) + 1),
                })
            for phase in range(3):
                values = durations[phase * 20:(phase + 1) * 20]
                experiment["summary"].append({
                    "mode": mode, "phase": phase, "blocks": 20,
                    "mean_seconds": sum(values) / 20,
                    "late_mean_seconds": sum(values[-10:]) / 10,
                    "mean_abs_error_seconds": sum(abs(value - 0.2) for value in values) / 20,
                })
        self.assertTrue(verify_experiment(experiment)["valid"])
