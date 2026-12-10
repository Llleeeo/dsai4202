"""Consensus, adversarial records, timing, forks and inclusion-proof checks."""

from copy import deepcopy
import time
import unittest

from conference.crypto import attendee_id, digest, new_key, public_pem
from conference.v2.ledger import (
    Ledger, MAX_FUTURE_MS, MiningCancelled, attendance, block_hash, merkle_proof, merkle_root,
    now_ms, registration, satisfies_pow, session, sign_record, verify_proof, verify_record,
)


def solve(block):
    block["nonce"] = 0
    while True:
        block["hash"] = block_hash(block)
        if satisfies_pow(block["hash"], block["target"]):
            return block
        block["nonce"] += 1


def candidate(ledger, timestamp, records=()):
    records = deepcopy(list(records))
    return solve({"height": len(ledger.blocks), "prev": ledger.blocks[-1]["hash"],
                  "timestamp_ms": timestamp, "target": ledger.difficulty_info()["next_target"],
                  "nonce": 0, "miner": "test-miner", "transactions": records,
                  "tx_root": merkle_root([record["tx_id"] for record in records])})


class V2LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alice, cls.bob, cls.organizer = new_key(), new_key(), new_key()

    def setUp(self):
        self.config = {"network_id": "test-network", "initial_difficulty": 3,
                       "interval": 20, "target_seconds": 1,
                       "organizer_public_key": public_pem(self.organizer)}
        self.ledger = Ledger(self.config, 0)

    def registration(self, key=None, name="Alice", email="a@example.edu", timestamp=0):
        return registration(key or self.alice, name, email, "test-network", timestamp)

    def session(self, key=None, session_id="S1"):
        return session(key or self.organizer, session_id, "Security", "Room A", 0, 100000,
                       "test-network", 0)

    def attendance(self, key=None, session_id="S1", timestamp=500):
        return attendance(key or self.alice, session_id, "test-network", timestamp)

    def prepared(self):
        self.ledger.accept_block(candidate(self.ledger, 100, [self.registration(), self.session()]))
        return self.ledger

    def test_confirmed_state_queries_and_proof(self):
        ledger = self.prepared()
        record = self.attendance()
        ledger.submit(record)
        self.assertEqual(ledger.view()["attendance"], [])
        ledger.accept_block(candidate(ledger, 600, [record]))
        self.assertEqual(len(ledger.view()["attendance"]), 1)
        proof = ledger.proof_for(record["tx_id"])
        self.assertTrue(verify_proof(record["tx_id"], proof["proof"], proof["root"]))
        self.assertEqual(digest(proof["header"]), proof["block_hash"])
        self.assertEqual(ledger.pending, [])
        self.assertTrue(Ledger.from_dict(ledger.to_dict()).validate())

    def test_registration_and_session_must_be_confirmed_before_attendance(self):
        records = [self.registration(), self.session(), self.attendance()]
        self.ledger.submit(records[0])
        self.ledger.submit(records[1])
        with self.assertRaisesRegex(ValueError, "previous block"):
            self.ledger.submit(records[2])
        before = self.ledger.to_dict()
        with self.assertRaisesRegex(ValueError, "previous block"):
            self.ledger.accept_block(candidate(self.ledger, 600, records))
        self.assertEqual(before, self.ledger.to_dict())

    def test_session_authority_and_attendance_window(self):
        with self.assertRaisesRegex(ValueError, "signature"):
            self.ledger.submit(self.session(key=self.bob))
        self.prepared()
        with self.assertRaisesRegex(ValueError, "outside"):
            self.ledger.submit(self.attendance(timestamp=100001))
        with self.assertRaisesRegex(ValueError, "Session must"):
            self.ledger.submit(self.attendance(session_id="UNKNOWN"))

    def test_backdated_attendance_rejected_and_expired_pending_dropped(self):
        ledger = self.prepared()
        record = self.attendance()
        ledger.submit(record)
        with self.assertRaisesRegex(ValueError, "too old"):
            ledger.accept_block(candidate(ledger, 121000, [record]))
        self.assertEqual(len(ledger.pending), 1)
        result = ledger.mine()
        self.assertEqual(result["block"]["transactions"], [])
        self.assertIn("too old", result["rejected"][0]["reason"])
        self.assertEqual(ledger.pending, [])

    def test_wrong_network_replay_rejected(self):
        record = registration(self.alice, "Alice", "a@example.edu", "other-network", 0)
        with self.assertRaisesRegex(ValueError, "different network"):
            self.ledger.submit(record)

    def test_signature_and_hash_are_independent_checks(self):
        ledger = self.prepared()
        record = self.attendance()
        record["payload"]["timestamp_ms"] = 501
        record["tx_id"] = digest({"payload": record["payload"], "signature": record["signature"]})
        with self.assertRaisesRegex(ValueError, "signature"):
            ledger.accept_block(candidate(ledger, 600, [record]))
        self.assertEqual(len(ledger.blocks), 2)

    def test_salt32_signatures_and_wrong_signer(self):
        record = self.registration()
        self.assertTrue(verify_record(record, public_pem(self.alice)))
        self.assertFalse(verify_record(record, public_pem(self.bob)))
        self.assertEqual(record["payload"]["attendee_id"], attendee_id(public_pem(self.alice)))

    def test_conflicting_pending_removed_after_peer_block(self):
        ledger = self.prepared()
        local, remote = self.attendance(), self.attendance()
        self.assertNotEqual(local["tx_id"], remote["tx_id"])
        ledger.submit(local)
        ledger.accept_block(candidate(ledger, 600, [remote]))
        self.assertEqual(ledger.pending, [])
        self.assertIn("already checked", ledger.last_dropped[0]["reason"])
        self.assertTrue(ledger.validate())

    def test_retarget_uses_integer_ratio_and_applies_to_next_block(self):
        ledger = Ledger({**self.config, "interval": 2}, 0)
        for stamp in (800, 1600):
            ledger.accept_block(candidate(ledger, stamp))
        info = ledger.difficulty_info()
        self.assertEqual(info["actual_seconds"], 1.6)
        self.assertGreater(info["next"], 3)  # No factor-of-two dead band.
        target = int(ledger.blocks[-1]["target"], 16)
        self.assertEqual(int(info["next_target"], 16), target * 4 // 5)
        block = candidate(ledger, 1700)
        self.assertEqual(block["target"], info["next_target"])
        ledger.accept_block(block)
        self.assertFalse(ledger.difficulty_info()["window_complete"])

    def test_retarget_clamps_and_fixed_control(self):
        for enabled in (True, False):
            ledger = Ledger({**self.config, "interval": 2, "retarget_enabled": enabled}, 0)
            for stamp in (1, 2):
                ledger.accept_block(candidate(ledger, stamp))
            self.assertAlmostEqual(ledger.difficulty_info()["next"], 5 if enabled else 3)
            for stamp in (10002, 20002):
                ledger.accept_block(candidate(ledger, stamp))
            self.assertAlmostEqual(ledger.difficulty_info()["next"], 3)

    def test_self_chosen_target_and_header_tampering_rejected(self):
        good = candidate(self.ledger, 100)
        altered = deepcopy(good)
        altered["target"] = "7" + "f" * 63
        solve(altered)
        with self.assertRaisesRegex(ValueError, "target"):
            self.ledger.accept_block(altered)
        altered = deepcopy(good)
        altered["miner"] = "Mallory"
        with self.assertRaisesRegex(ValueError, "hash"):
            self.ledger.accept_block(altered)
        altered = deepcopy(good)
        altered["tx_root"] = "0" * 64
        solve(altered)
        with self.assertRaisesRegex(ValueError, "Merkle"):
            self.ledger.accept_block(altered)

    def test_mining_timestamp_covers_real_throttled_work(self):
        ledger = Ledger({**self.config, "initial_difficulty": 1})
        started = now_ms()
        result = ledger.mine(hash_rate=40)
        block = result["block"]
        self.assertGreaterEqual(block["timestamp_ms"] - started, 20)
        self.assertLessEqual(now_ms() - block["timestamp_ms"], 50)
        self.assertEqual(result["attempts"], block["nonce"] + 1)
        self.assertLessEqual(result["observed_hash_rate"], 41)
        self.assertEqual(block_hash(block), block["hash"])
        self.assertTrue(satisfies_pow(block["hash"], block["target"]))

    def test_cancellation_interrupts_throttle_wait_without_committing(self):
        ledger = Ledger(self.config)
        ledger.submit(self.registration())
        before = ledger.to_dict()
        started = time.perf_counter()

        def cancel_after_wait_starts():
            return time.perf_counter() - started >= 0.02

        # A first attempt would otherwise wait 100 seconds at this cap.
        with self.assertRaises(MiningCancelled):
            ledger.mine(hash_rate=0.01, cancelled=cancel_after_wait_starts)
        self.assertLess(time.perf_counter() - started, 1)
        self.assertEqual(ledger.to_dict(), before)
        self.assertTrue(ledger.validate())
        # The preserved pending record can still be confirmed normally.
        result = ledger.mine()
        self.assertEqual(len(result["block"]["transactions"]), 1)

    def test_pre_cancelled_mining_preserves_pending_and_tip(self):
        self.ledger.submit(self.registration())
        before = self.ledger.to_dict()
        with self.assertRaises(MiningCancelled):
            self.ledger.mine(cancelled=lambda: True)
        self.assertEqual(self.ledger.to_dict(), before)

    def test_merkle_proofs_even_odd_single_and_tampering(self):
        for size in (1, 2, 3, 5, 8):
            ids = [digest({"number": i}) for i in range(size)]
            root = merkle_root(ids)
            for index, tx_id in enumerate(ids):
                proof = merkle_proof(ids, index)
                self.assertTrue(verify_proof(tx_id, proof, root))
                self.assertFalse(verify_proof("0" * 64, proof, root))
                if proof["siblings"]:
                    proof["siblings"][0]["hash"] = "0" * 64
                    self.assertFalse(verify_proof(tx_id, proof, root))

    def test_greatest_work_chain_pinned_genesis_and_orphan_recovery(self):
        ledger = self.prepared()
        alternative = Ledger.from_dict(ledger.to_dict())
        record = self.attendance()
        ledger.accept_block(candidate(ledger, 600, [record]))
        alternative.accept_block(candidate(alternative, 600))
        self.assertFalse(ledger.replace_chain(alternative.blocks))  # Equal work retains local branch.
        alternative.accept_block(candidate(alternative, 700))
        self.assertTrue(ledger.replace_chain(alternative.blocks))
        self.assertEqual(ledger.view()["attendance"], [])
        self.assertEqual([tx["tx_id"] for tx in ledger.pending], [record["tx_id"]])
        stranger = Ledger(self.config, 1)
        with self.assertRaisesRegex(ValueError, "genesis"):
            ledger.replace_chain(stranger.blocks)
        self.assertTrue(ledger.validate())

    def test_full_replay_rejects_tamper_and_bad_config(self):
        ledger = self.prepared()
        saved = ledger.to_dict()
        saved["blocks"][1]["transactions"][0]["payload"]["name"] = "Mallory"
        with self.assertRaises(ValueError):
            Ledger.from_dict(saved)
        saved = ledger.to_dict()
        saved["config"]["retarget_enabled"] = False
        with self.assertRaisesRegex(ValueError, "genesis"):
            Ledger.from_dict(saved)
        with self.assertRaises(ValueError):
            Ledger({"retarget_enabled": 1})
        with self.assertRaises(ValueError):
            Ledger({"unknown": 1})
        with self.assertRaises(ValueError):
            Ledger.from_dict({"format_version": 1})

    def test_invalid_timestamp_and_duplicate_registration(self):
        ledger = self.prepared()
        with self.assertRaisesRegex(ValueError, "identifier"):
            ledger.submit(self.registration(self.bob, "Bob", " A@EXAMPLE.EDU "))
        record = self.attendance(timestamp=True)
        with self.assertRaisesRegex(ValueError, "timestamp"):
            ledger.submit(record)
        block = candidate(ledger, now_ms() + 180000)
        with self.assertRaisesRegex(ValueError, "future"):
            ledger.accept_block(block)

    def test_fast_mining_template_matches_canonical_hash_with_unicode_miner(self):
        ledger = self.prepared()
        ledger.submit(self.attendance())
        result = ledger.mine(miner='矿工-"node-0"')
        block = result["block"]
        self.assertEqual(block["hash"], block_hash(block))
        self.assertTrue(satisfies_pow(block["hash"], block["target"]))
        self.assertTrue(Ledger.from_dict(ledger.to_dict()).validate())

    def test_mid_mining_expired_attendance_dropped_gracefully(self):
        ledger = Ledger({**self.config, "initial_difficulty": 1}, 0)
        old_ts = now_ms() - MAX_FUTURE_MS + 60
        live_session = session(
            self.organizer, "S_NOW", "Live", "Room A",
            old_ts - 10_000, old_ts + MAX_FUTURE_MS + 60_000, "test-network", 0,
        )
        ledger.accept_block(candidate(ledger, 100, [self.registration(), live_session]))
        stale = attendance(self.alice, "S_NOW", "test-network", old_ts)
        ledger.submit(stale)
        result = ledger.mine(hash_rate=5)
        self.assertEqual(result["block"]["transactions"], [])
        self.assertTrue(any("too old" in item["reason"] for item in result["rejected"]))
        self.assertEqual(ledger.pending, [])
        self.assertTrue(ledger.validate())

    def test_sliding_work_rate_retarget_adapts_and_clamps_outliers(self):
        with self.assertRaisesRegex(ValueError, "Retarget mode"):
            Ledger({**self.config, "retarget_mode": "unknown"})
        ledger = Ledger({**self.config, "interval": 5, "target_seconds": 1, "retarget_mode": "sliding"}, 0)
        self.assertEqual(ledger.difficulty_info()["mode"], "sliding")
        ledger.accept_block(candidate(ledger, 50))
        self.assertFalse(ledger.difficulty_info()["adjusted"])  # Needs at least 2 blocks
        ledger.accept_block(candidate(ledger, 100))
        fast_info = ledger.difficulty_info()
        self.assertTrue(fast_info["adjusted"])
        self.assertGreater(fast_info["next"], fast_info["previous"])
        # Huge 1000s stall is clamped by 6x target span & 1.5x per-block limit
        ledger.accept_block(candidate(ledger, 1_000_100))
        slow_info = ledger.difficulty_info()
        self.assertLess(slow_info["next"], fast_info["next"])
        prev_target = int(ledger.blocks[-1]["target"], 16)
        next_target = int(slow_info["next_target"], 16)
        self.assertLessEqual(next_target, prev_target * 3 // 2)
        wrong = candidate(ledger, 1_000_200)
        wrong["target"] = ledger.blocks[-1]["target"]
        solve(wrong)
        with self.assertRaisesRegex(ValueError, "target"):
            ledger.accept_block(wrong)
        self.assertTrue(Ledger.from_dict(ledger.to_dict()).validate())

        fixed = Ledger({**self.config, "interval": 5, "target_seconds": 1,
                        "retarget_mode": "sliding", "retarget_enabled": False}, 0)
        fixed.accept_block(candidate(fixed, 10))
        fixed.accept_block(candidate(fixed, 20))
        self.assertAlmostEqual(fixed.difficulty_info()["next"], 3)


if __name__ == "__main__":
    unittest.main()
