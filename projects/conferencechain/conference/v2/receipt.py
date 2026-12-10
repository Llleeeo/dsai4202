"""Portable receipt checks with an optional independently obtained hash anchor."""

import math

from ..crypto import attendee_id, digest
from .ledger import Ledger, block_hash, satisfies_pow, verify_proof, verify_record


def verify_receipt(receipt, trusted_block_hash=None):
    try:
        record, header = receipt["record"], receipt["header"]
        checks = {
            "receipt_version": receipt["receipt_version"] == 2,
            "network_domain": receipt["network_id"] == record["payload"]["network_id"],
            "transaction_id": record["tx_id"] == receipt["tx_id"] == digest({
                "payload": record["payload"], "signature": record["signature"]}),
            "digital_signature": verify_record(record, receipt["public_key"]),
            "merkle_inclusion": header["tx_root"] == receipt["tx_root"] and verify_proof(
                receipt["tx_id"], receipt["proof"], receipt["tx_root"]),
            "header_hash": block_hash(header) == receipt["block_hash"],
            "proof_of_work": satisfies_pow(receipt["block_hash"], header["target"]),
            "height": header["height"] == receipt["block_height"],
        }
        if "attendee_id" in record["payload"]:
            checks["signer_identity"] = attendee_id(receipt["public_key"]) == record["payload"]["attendee_id"]
        anchored = trusted_block_hash is not None and trusted_block_hash == receipt["block_hash"]
        valid = all(checks.values()) and (trusted_block_hash is None or anchored)
        return {"valid": valid, "checks": checks, "anchored": anchored,
                "anchor_supplied": trusted_block_hash is not None,
                "scope": "Checks cryptographic consistency with this header. "
                         "Trusted chain membership requires an independently obtained block hash; "
                         "physical presence and full chain consensus are not established by this receipt."}
    except (KeyError, TypeError, ValueError, AttributeError, UnicodeError):
        return {"valid": False, "checks": {"receipt_structure": False}, "anchored": False}


def verify_experiment(experiment):
    """Replay exported laboratory headers and recompute committed intervals.

    This authenticates internal PoW/retarget consistency, not a machine's claimed
    hardware speed or an external trusted chain.
    """
    try:
        if (experiment["experiment_version"] != 2 or experiment["status"] != "complete"
                or len(experiment["records"]) != 120):
            raise ValueError("Expected a complete v2 experiment with exported headers")
        counts, derived_summary = {}, []
        common_config = None
        target_seconds = experiment["target_seconds"]
        if type(target_seconds) not in (int, float) or not math.isfinite(target_seconds) or target_seconds <= 0:
            raise ValueError("Invalid experiment target interval")

        def close(actual, expected):
            return (type(actual) in (int, float) and math.isfinite(actual)
                    and math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12))

        for mode in ("fixed", "adaptive"):
            network = experiment["networks"][mode]
            if network["config"]["retarget_enabled"] != (mode == "adaptive"):
                raise ValueError("Experiment mode does not match its retarget configuration")
            comparison = {key: value for key, value in network["config"].items()
                          if key not in ("network_id", "retarget_enabled")}
            if common_config is not None and comparison != common_config:
                raise ValueError("Fixed and adaptive modes have different control parameters")
            common_config = comparison
            if (network["config"]["interval"] != experiment["interval"]
                    or not close(network["config"]["target_seconds"], target_seconds)):
                raise ValueError("Experiment labels differ from committed configuration")
            ledger = Ledger(network["config"], network["genesis"]["timestamp_ms"])
            if ledger.blocks[0] != network["genesis"]:
                raise ValueError("Experiment genesis does not match its configuration")
            rows = [row for row in experiment["records"] if row["mode"] == mode]
            if len(rows) != 60:
                raise ValueError("Expected exactly 60 blocks per mode")
            durations = []
            for row in rows:
                block = {**row["header"], "hash": row["hash"], "transactions": []}
                interval = (block["timestamp_ms"] - ledger.blocks[-1]["timestamp_ms"]) / 1000
                if row["height"] != block["height"] or row["interval_seconds"] != interval:
                    raise ValueError("Reported interval differs from committed block timestamps")
                phase = (block["height"] - 1) // 20
                if type(row["phase"]) is not int or row["phase"] != phase:
                    raise ValueError("Reported phase differs from the experiment schedule")
                durations.append(interval)
                rolling = sum(durations[-5:]) / len(durations[-5:])
                if not close(row["rolling_seconds"], rolling):
                    raise ValueError("Reported rolling mean differs from block intervals")
                bits = 256 - math.log2(int(block["target"], 16) + 1)
                if not close(row["difficulty_bits"], bits):
                    raise ValueError("Reported difficulty differs from the committed target")
                ledger.accept_block(block)
            counts[mode] = len(rows)
            for phase in range(3):
                values = durations[phase * 20:(phase + 1) * 20]
                derived_summary.append({"mode": mode, "phase": phase, "blocks": len(values),
                    "mean_seconds": sum(values) / len(values),
                    "late_mean_seconds": sum(values[-10:]) / 10,
                    "mean_abs_error_seconds": sum(abs(value - target_seconds) for value in values) / len(values)})
        if len(experiment["summary"]) != len(derived_summary):
            raise ValueError("Incomplete experiment summary")
        for actual, expected in zip(experiment["summary"], derived_summary):
            if set(actual) != set(expected) or any(
                    actual[key] != value if key in ("mode", "phase", "blocks")
                    else not close(actual[key], value) for key, value in expected.items()):
                raise ValueError("Reported summary differs from committed block measurements")
        return {"valid": True, "verified_blocks": counts,
                "scope": "Replayed PoW, header links, target adjustments, matched control parameters, "
                         "phase labels, rolling means and summary measurements. "
                         "Does not attest hardware speed, external trust or statistical superiority."}
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        return {"valid": False, "error": str(exc)}
