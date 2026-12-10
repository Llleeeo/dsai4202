"""Repeatable end-to-end demonstration with saved, inspectable evidence."""

import json
from pathlib import Path
import tempfile
import time

from .core import Config, attendance, registration
from .crypto import attendee_id, digest, load_wallet, new_key, public_pem, save_wallet
from .network import LocalNetwork


def run_demo(directory=None):
    if directory is None:
        Path("data").mkdir(exist_ok=True)
        directory = tempfile.mkdtemp(prefix="demo-", dir="data")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError("Demo output directory must be empty (existing evidence is preserved)")
    lines, evidence = [], {}

    def say(message):
        print(message, flush=True)
        lines.append(message)

    def rejected(label, action):
        try:
            action()
        except ValueError as exc:
            say(f"  PASS: {label} rejected: {exc}")
            evidence[label] = str(exc)
        else:
            raise RuntimeError(f"Demo assertion failed: {label} was accepted")

    def mine(label):
        result = network.mine("demo-miner")
        block = result["block"]
        say(f"  {label}: block #{block['index']}, {len(block['transactions'])} records, "
            f"difficulty={block['difficulty']} bits, nonce={block['nonce']}, "
            f"mining={result['mining_seconds']:.4f}s")
        evidence.setdefault("blocks", []).append({
            "index": block["index"], "difficulty": block["difficulty"],
            "nonce": block["nonce"], "hash": block["hash"],
            "records": len(block["transactions"]), "mining_seconds": result["mining_seconds"],
            "next_difficulty": result["next_difficulty"],
        })
        return result

    say("CONFERENCECHAIN: two-person group project demonstration")
    say("[1] Create three encrypted RSA wallets (demo-only password).")
    password = "classroom-demo-only"
    keys, identities = {}, {}
    for name in ("Alice", "Bob", "Carol"):
        path = directory / "wallets" / f"{name.lower()}.pem"
        save_wallet(path, new_key(), password)
        keys[name] = load_wallet(path, password)
        identities[name] = attendee_id(public_pem(keys[name]))
        say(f"  {name}: attendee_id={identities[name]}")
    evidence["attendee_ids"] = identities
    rejected("wrong wallet password", lambda: load_wallet(path, "wrong-password"))

    network = LocalNetwork(Config(initial_difficulty=4, adjustment_interval=3,
                                  target_block_seconds=0.5), node_count=3)
    say("[2] Broadcast registrations to three in-process nodes.")
    for name, key in keys.items():
        network.broadcast(registration(key, name, f"{name.lower()}@example.edu"))
    say(f"  Pending records at each node: {[len(node.pending) for node in network.nodes]}")
    rejected("unconfirmed registration check-in",
             lambda: network.broadcast(attendance(keys["Alice"], "S1")))
    mine("Confirm registrations")

    say("[3] Sign and broadcast attendance: Alice -> S1/S2, Bob -> S1.")
    for name, session in (("Alice", "S1"), ("Alice", "S2"), ("Bob", "S1")):
        network.broadcast(attendance(keys[name], session))
    assert network.nodes[0].sessions_for(identities["Alice"]) == []
    say("  Queries exclude pending attendance until a block confirms it.")
    forged = attendance(keys["Carol"], "S1")
    forged["payload"]["session_id"] = "S2"
    forged["tx_id"] = digest({"payload": forged["payload"], "signature": forged["signature"]})
    (directory / "tampered-attendance.json").write_text(
        json.dumps(forged, indent=2), encoding="utf-8")
    rejected("tampered signature", lambda: network.broadcast(forged))
    mine("Confirm attendance")
    rejected("duplicate session check-in", lambda: network.broadcast(attendance(keys["Alice"], "S1")))

    say("[4] Run the two required organizer queries against confirmed blocks.")
    sessions = network.nodes[0].sessions_for(identities["Alice"])
    attendees = network.nodes[0].attendees_for("S1")
    assert sessions == ["S1", "S2"]
    assert sorted(person["name"] for person in attendees) == ["Alice", "Bob"]
    say(f"  Alice's sessions: {sessions}")
    say(f"  S1 attendees: {sorted(person['name'] for person in attendees)}")
    evidence["queries"] = {"alice_sessions": sessions, "S1_attendees": attendees}

    say("[5] Dynamic difficulty: finish a fast three-block window.")
    mine("Complete fast window")
    fast = network.nodes[0].difficulty_info()
    say(f"  Window actual={fast['actual_seconds']:.4f}s, expected={fast['expected_seconds']:.2f}s; "
        f"next difficulty {fast['previous']} -> {fast['next']} bits")
    if fast["next"] <= fast["previous"]:
        raise RuntimeError("Machine was too slow for the fast-window demo; rerun on an idle machine")
    say("[6] Deliberately wait 1.05s before each of the next three blocks.")
    say("  These real delays emulate slower block production; timestamps are not fabricated.")
    for _ in range(3):
        time.sleep(1.05)
        mine("Slow window")
    slow = network.nodes[0].difficulty_info()
    say(f"  Window actual={slow['actual_seconds']:.4f}s, expected={slow['expected_seconds']:.2f}s; "
        f"next difficulty {slow['previous']} -> {slow['next']} bits")
    assert slow["next"] < slow["previous"]
    mine("Apply the decreased difficulty")
    evidence["difficulty"] = {"fast_window": fast, "slow_window": slow}

    say("[7] Reject a modified block, then save and reload all three nodes.")
    corrupted = network.nodes[0].to_dict()
    corrupted["blocks"][1]["transactions"][0]["payload"]["name"] = "Mallory"
    from .core import Blockchain
    rejected("tampered blockchain", lambda: Blockchain.from_dict(corrupted))
    network.save(directory / "network.json")
    restored = LocalNetwork.load(directory / "network.json")
    assert restored.validate()
    assert restored.nodes[0].sessions_for(identities["Alice"]) == ["S1", "S2"]
    say(f"  PASS: {len(restored.nodes)} nodes validate and agree after reload.")
    evidence["final_status"] = restored.status()
    evidence["all_checks_passed"] = True
    (directory / "evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    say(f"Evidence saved to: {directory.resolve()}")
    (directory / "demo-output.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
