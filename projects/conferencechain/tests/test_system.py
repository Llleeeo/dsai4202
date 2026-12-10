from copy import deepcopy
import os
from pathlib import Path
import tempfile
import unittest

from conference.core import (Blockchain, Config, attendance, block_hash,
                             registration, satisfies_pow)
from conference.crypto import (attendee_id, digest, load_wallet, new_key,
                               public_pem, save_wallet)
from conference.network import LocalNetwork


def repow(block):
    block["nonce"] = 0
    while True:
        block["hash"] = block_hash(block)
        if satisfies_pow(block["hash"], block["difficulty"]):
            return
        block["nonce"] += 1


class SystemTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alice, cls.bob = new_key(), new_key()
        cls.alice_id = attendee_id(public_pem(cls.alice))
        cls.bob_id = attendee_id(public_pem(cls.bob))

    def setUp(self):
        self.config = Config(initial_difficulty=3, adjustment_interval=3,
                             target_block_seconds=1)
        self.chain = Blockchain(self.config, genesis_timestamp=0)

    def register(self, key=None, name="Alice", email="alice@example.edu"):
        self.chain.submit(registration(key or self.alice, name, email, timestamp=0))
        self.chain.mine(timestamp=self.chain.blocks[-1]["timestamp"] + 0.01)

    def test_confirmed_queries_and_pending_exclusion(self):
        self.register()
        self.register(self.bob, "Bob", "bob@example.edu")
        for key, session in ((self.alice, "S1"), (self.alice, "S2"), (self.bob, "S1")):
            self.chain.submit(attendance(key, session, timestamp=1))
        self.assertEqual(self.chain.sessions_for(self.alice_id), [])
        self.chain.mine(timestamp=1)
        self.assertEqual(self.chain.sessions_for(self.alice_id), ["S1", "S2"])
        self.assertEqual({p["name"] for p in self.chain.attendees_for("S1")}, {"Alice", "Bob"})
        self.assertEqual(self.chain.attendees_for("unknown"), [])

    def test_unconfirmed_and_unknown_attendees_cannot_check_in(self):
        self.chain.submit(registration(self.alice, "Alice", "a@example.edu", timestamp=0))
        with self.assertRaisesRegex(ValueError, "confirmed first"):
            self.chain.submit(attendance(self.alice, "S1", timestamp=1))
        with self.assertRaises(ValueError):
            self.chain.submit(attendance(self.bob, "S1", timestamp=1))

    def test_signature_rejects_tamper_even_with_recomputed_transaction_hash(self):
        self.register()
        record = attendance(self.alice, "S1", timestamp=1)
        record["payload"]["session_id"] = "S2"
        record["tx_id"] = digest({"payload": record["payload"], "signature": record["signature"]})
        with self.assertRaisesRegex(ValueError, "signature"):
            self.chain.submit(record)
        self.assertEqual(self.chain.pending, [])

    def test_wrong_private_key_cannot_impersonate_registered_attendee(self):
        self.register()
        record = attendance(self.bob, "S1", timestamp=1)
        record["payload"]["attendee_id"] = self.alice_id
        record["tx_id"] = digest({"payload": record["payload"], "signature": record["signature"]})
        with self.assertRaisesRegex(ValueError, "signature"):
            self.chain.submit(record)

    def test_duplicate_and_replayed_attendance_rejected(self):
        self.register()
        record = attendance(self.alice, "S1", timestamp=1)
        self.chain.submit(record)
        with self.assertRaises(ValueError):
            self.chain.submit(record)
        with self.assertRaisesRegex(ValueError, "already checked"):
            self.chain.submit(attendance(self.alice, "S1", timestamp=2))
        self.chain.mine(timestamp=2)
        with self.assertRaises(ValueError):
            self.chain.submit(record)
        with self.assertRaisesRegex(ValueError, "already checked"):
            self.chain.submit(attendance(self.alice, "S1", timestamp=3))

    def test_duplicate_registration_and_identifier_rejected(self):
        self.register()
        with self.assertRaises(ValueError):
            self.chain.submit(registration(self.alice, "Alice", "new@example.edu"))
        with self.assertRaisesRegex(ValueError, "identifier already"):
            self.chain.submit(registration(self.bob, "Bob", "ALICE@example.edu"))

    def test_wallet_round_trip_password_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "alice.pem"
            save_wallet(path, self.alice, "test-passphrase")
            self.assertIn(b"ENCRYPTED PRIVATE KEY", path.read_bytes())
            self.assertEqual(attendee_id(public_pem(load_wallet(path, "test-passphrase"))), self.alice_id)
            if os.name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):
                load_wallet(path, "wrong")
            with self.assertRaises(FileExistsError):
                save_wallet(path, self.bob, "another-password")
            with self.assertRaises(ValueError):
                save_wallet(Path(directory) / "empty.pem", self.alice, "")

    def test_difficulty_increases_and_decreases_from_block_timestamps(self):
        for timestamp in (0.01, 0.02, 0.03):
            self.chain.mine(timestamp=timestamp)
        fast = self.chain.difficulty_info()
        self.assertEqual(fast["next"], 7)  # per-window change capped at four bits
        for timestamp in (10.03, 20.03, 30.03):
            result = self.chain.mine(timestamp=timestamp)
            self.assertEqual(result["block"]["difficulty"], 7)
        slow = self.chain.difficulty_info()
        self.assertEqual(slow["next"], 4)  # log2(3/30) truncates toward zero
        self.assertTrue(self.chain.validate())

    def test_difficulty_bounds_and_dead_band(self):
        config = Config(initial_difficulty=2, adjustment_interval=2, target_block_seconds=1,
                        min_difficulty=1, max_difficulty=3)
        chain = Blockchain(config, genesis_timestamp=0)
        for timestamp in (0.001, 0.002):
            chain.mine(timestamp=timestamp)
        self.assertEqual(chain.difficulty_info()["next"], 3)
        for timestamp in (100, 200):
            chain.mine(timestamp=timestamp)
        self.assertEqual(chain.difficulty_info()["next"], 1)
        chain.mine(timestamp=200.8)
        chain.mine(timestamp=201.6)
        self.assertEqual(chain.difficulty_info()["next"], 1)

    def test_pow_link_and_wrong_scheduled_difficulty(self):
        block = self.chain.mine(timestamp=1)["block"]
        self.assertTrue(satisfies_pow(block["hash"], 3))
        fresh = Blockchain(self.config, genesis_timestamp=0)
        broken = deepcopy(block)
        broken["previous_hash"] = "f" * 64
        repow(broken)
        with self.assertRaisesRegex(ValueError, "previous-hash"):
            fresh.accept_block(broken)
        broken = deepcopy(block)
        broken["difficulty"] = 1
        repow(broken)
        with self.assertRaisesRegex(ValueError, "difficulty"):
            fresh.accept_block(broken)

    def test_remined_block_with_invalid_signature_is_still_rejected(self):
        self.register()
        self.chain.submit(attendance(self.alice, "S1", timestamp=1))
        block = self.chain.mine(timestamp=1)["block"]
        restored = Blockchain.from_dict({**self.chain.to_dict(),
                                        "blocks": self.chain.blocks[:-1], "pending": []})
        record = block["transactions"][0]
        record["payload"]["session_id"] = "S2"
        record["tx_id"] = digest({"payload": record["payload"], "signature": record["signature"]})
        repow(block)
        with self.assertRaisesRegex(ValueError, "signature"):
            restored.accept_block(block)

    def test_miner_rechecks_corrupted_pending_records(self):
        self.register()
        valid = attendance(self.alice, "S1", timestamp=1)
        self.chain.pending.extend([{"unexpected": "injected"}, valid])
        result = self.chain.mine(timestamp=1)
        self.assertEqual(len(result["rejected"]), 1)
        self.assertEqual(len(result["block"]["transactions"]), 1)
        self.assertEqual(self.chain.pending, [])
        self.assertTrue(self.chain.validate())

    def test_network_broadcast_mining_and_reload(self):
        network = LocalNetwork(self.config, 3)
        network.broadcast(registration(self.alice, "Alice", "a@example.edu"))
        self.assertEqual([len(node.pending) for node in network.nodes], [1, 1, 1])
        network.mine(node_index=1)
        network.broadcast(attendance(self.alice, "S1"))
        network.mine(node_index=2)
        self.assertTrue(network.validate())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "network.json"
            network.save(path)
            restored = LocalNetwork.load(path)
            self.assertEqual(restored.nodes[0].sessions_for(self.alice_id), ["S1"])
            self.assertEqual(restored.status(), network.status())

    def test_rejected_broadcast_does_not_mutate_any_node(self):
        network = LocalNetwork(self.config, 3)
        before = [node.to_dict() for node in network.nodes]
        with self.assertRaises(ValueError):
            network.broadcast(attendance(self.alice, "S1"))
        self.assertEqual(before, [node.to_dict() for node in network.nodes])

    def test_disk_tampering_and_config_changes_detected(self):
        self.register()
        data = self.chain.to_dict()
        data["blocks"][1]["transactions"][0]["payload"]["name"] = "Mallory"
        with self.assertRaises(ValueError):
            Blockchain.from_dict(data)
        data = self.chain.to_dict()
        data["config"]["initial_difficulty"] += 1
        with self.assertRaises(ValueError):
            Blockchain.from_dict(data)

    def test_malformed_payload_and_nonfinite_timestamps_rejected(self):
        for record in (None, [], {}, {"payload": []}):
            with self.assertRaises(ValueError):
                self.chain.submit(record)
        for timestamp in (float("nan"), float("inf"), -1, True):
            with self.assertRaises(ValueError):
                self.chain.mine(timestamp=timestamp)
        for params in ({"initial_difficulty": 0}, {"adjustment_interval": 1},
                       {"target_block_seconds": float("inf")}):
            with self.assertRaises(ValueError):
                Config(**params)


if __name__ == "__main__":
    unittest.main()
