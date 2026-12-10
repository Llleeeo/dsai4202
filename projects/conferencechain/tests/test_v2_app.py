"""Local HTTP and independent-peer integration checks; no full benchmark run."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from conference.crypto import new_key, public_pem
from conference.v2.app import Studio, StudioServer
from conference.v2.cluster import Cluster
from conference.v2.ledger import Ledger, attendance, registration, verify_proof, verify_record


class StudioIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alice = new_key()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary.name)
        self.studio = Studio(self.directory)
        self.server = StudioServer(("127.0.0.1", 0), self.studio)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()
        self.address = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.studio.lab.stop()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temporary.cleanup()

    def request(self, path, payload=None, admin=False, headers=None):
        request_headers = {"Content-Type": "application/json"}
        if admin:
            request_headers["Authorization"] = "Bearer " + self.studio.token
        request_headers.update(headers or {})
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(self.address + path, data=data, headers=request_headers)
        try:
            response = urlopen(request, timeout=10)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.loads(response.read())

    def register(self):
        record = registration(self.alice, "Alice", "alice@example.edu", self.studio.network_id)
        status, result = self.request("/api/tx", record)
        self.assertEqual(status, 200, result)
        status, result = self.request("/api/mine", {}, admin=True)
        self.assertEqual(status, 200, result)
        return record

    def test_http_registration_checkin_confirmed_queries_and_receipt(self):
        record = registration(self.alice, "Alice", "alice@example.edu", self.studio.network_id)
        status, result = self.request("/api/tx", record)
        self.assertEqual(status, 200, result)
        self.assertEqual(result["accepted"], [0, 1, 2])
        status, state = self.request("/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(state["view"]["attendees"], [])
        self.assertEqual([node["pending"] for node in state["nodes"]], [1, 1, 1])
        status, result = self.request("/api/mine", {"node": 1}, admin=True)
        self.assertEqual(status, 200, result)
        checkin = attendance(self.alice, "S1", self.studio.network_id)
        status, result = self.request("/api/tx", checkin)
        self.assertEqual(status, 200, result)
        _, state = self.request("/api/state")
        self.assertEqual(state["view"]["attendance"], [])
        status, result = self.request("/api/mine", {"node": 2}, admin=True)
        self.assertEqual(status, 200, result)
        _, state = self.request("/api/state")
        self.assertEqual(state["view"]["attendees"][0]["name"], "Alice")
        self.assertEqual([(row["attendee_id"], row["session_id"]) for row in state["view"]["attendance"]],
                         [(record["payload"]["attendee_id"], "S1")])
        status, receipt = self.request("/api/receipt?tx_id=" + checkin["tx_id"])
        self.assertEqual(status, 200, receipt)
        self.assertTrue(verify_record(receipt["record"], receipt["public_key"]))
        self.assertTrue(verify_proof(receipt["tx_id"], receipt["proof"], receipt["tx_root"]))
        self.assertEqual(receipt["public_key"], public_pem(self.alice))

    def test_organizer_authorization_and_signed_session_creation(self):
        before = [node.to_dict() for node in self.studio.cluster.nodes]
        for path, payload in (("/api/mine", {}), ("/api/node", {"node": 2, "online": False}),
                              ("/api/attack", {}), ("/api/lab/start", {}),
                              ("/api/session", {})):
            status, result = self.request(path, payload)
            self.assertEqual(status, 403, result)
        status, _ = self.request("/api/export")
        self.assertEqual(status, 403)
        self.assertEqual(before, [node.to_dict() for node in self.studio.cluster.nodes])
        _, state = self.request("/api/state")
        current = state["now_ms"]
        values = {"session_id": "S4", "title": "Authenticated organizers", "room": "Lab 7",
                  "opens_ms": current - 1000, "closes_ms": current + 600000}
        status, result = self.request("/api/session", values, admin=True)
        self.assertEqual(status, 200, result)
        transaction = self.studio.cluster.nodes[0].pending[0]
        self.assertTrue(verify_record(transaction, public_pem(self.studio.organizer)))
        self.assertFalse(verify_record(transaction, public_pem(self.alice)))
        status, result = self.request("/api/mine", {}, admin=True)
        self.assertEqual(status, 200, result)
        _, state = self.request("/api/state")
        self.assertIn("S4", [row["session_id"] for row in state["view"]["sessions"]])

    def test_origin_host_and_private_material_schema_rejected(self):
        status, _ = self.request("/api/mine", {}, admin=True, headers={"Origin": "https://unrelated.example"})
        self.assertEqual(status, 403)
        status, _ = self.request("/api/state", headers={"Host": "unrelated.example"})
        self.assertEqual(status, 403)
        record = registration(self.alice, "Alice", "alice@example.edu", self.studio.network_id)
        record["private_key"] = "must never be accepted"
        status, result = self.request("/api/tx", record)
        self.assertEqual(status, 400, result)
        self.assertEqual(self.studio.cluster.nodes[0].pending, [])

    def test_domain_replay_and_stale_attendance_blocked_without_ledger_changes(self):
        self.register()
        before = [node.to_dict() for node in self.studio.cluster.nodes]
        foreign = attendance(self.alice, "S1", "another-conference")
        status, result = self.request("/api/tx", foreign)
        self.assertEqual(status, 400, result)
        self.assertIn("different network", result["error"])
        stale = attendance(self.alice, "S1", self.studio.network_id, timestamp_ms=0)
        status, result = self.request("/api/tx", stale)
        self.assertEqual(status, 400, result)
        self.assertIn("two minutes", result["error"])
        self.assertEqual(before, [node.to_dict() for node in self.studio.cluster.nodes])

    def test_offline_peer_recovers_by_validation_and_rejects_bad_header(self):
        status, result = self.request("/api/node", {"node": 2, "online": False}, admin=True)
        self.assertEqual(status, 200, result)
        old_tip = self.studio.cluster.nodes[2].blocks[-1]["hash"]
        self.register()
        self.assertEqual(self.studio.cluster.nodes[2].blocks[-1]["hash"], old_tip)
        self.assertNotEqual(self.studio.cluster.nodes[0].blocks[-1]["hash"], old_tip)
        status, recovery = self.request("/api/node", {"node": 2, "online": True}, admin=True)
        self.assertEqual(status, 200, recovery)
        self.assertEqual(recovery["recovered_blocks"], 1)
        nodes = self.studio.cluster.nodes
        self.assertEqual(len({node.blocks[-1]["hash"] for node in nodes}), 1)
        self.assertIsNot(nodes[0].blocks, nodes[2].blocks)
        source = Ledger.from_dict(nodes[0].to_dict())
        invalid = source.mine()["block"]
        invalid["miner"] = "tampered after mining"
        before = nodes[2].to_dict()
        with self.assertRaisesRegex(ValueError, "hash"):
            nodes[2].accept_block(invalid)
        self.assertEqual(before, nodes[2].to_dict())
        self.assertTrue(self.studio.cluster.validate()["valid"])

    def test_attack_suite_is_isolated_and_persistence_replays(self):
        self.register()
        before = [node.to_dict() for node in self.studio.cluster.nodes]
        status, result = self.request("/api/attack", {}, admin=True)
        self.assertEqual(status, 200, result)
        self.assertTrue(result["all_blocked"])
        self.assertTrue(result["live_chain_unchanged"])
        self.assertGreaterEqual(len(result["outcomes"]), 5)
        self.assertEqual(before, [node.to_dict() for node in self.studio.cluster.nodes])
        restored = Studio(self.directory)
        self.assertEqual(restored.token, self.studio.token)
        self.assertEqual(restored.cluster.to_dict(), self.studio.cluster.to_dict())
        self.assertTrue(restored.cluster.validate()["valid"])
        status, export = self.request("/api/export", admin=True)
        self.assertEqual(status, 200, export)
        encoded = json.dumps(export)
        self.assertNotIn(self.studio.token, encoded)
        self.assertNotIn("PRIVATE KEY", encoded)
        corrupt = deepcopy(export["cluster"])
        corrupt["nodes"][0]["blocks"][1]["transactions"][0]["payload"]["title"] = "Changed"
        with self.assertRaises(ValueError):
            Cluster.from_dict(corrupt)

    def test_state_tx_summaries_and_lab_mode_endpoint(self):
        self.register()
        status, state = self.request("/api/state")
        self.assertEqual(status, 200)
        latest = state["blocks"][-1]
        self.assertEqual(len(latest["tx_summaries"]), 1)
        self.assertEqual(latest["tx_summaries"][0]["name"], "Alice")
        self.assertNotIn("PRIVATE KEY", json.dumps(state))

        status, err = self.request("/api/lab/start", {"mode": "unknown"}, admin=True)
        self.assertEqual(status, 400)
        self.assertIn("epoch", err["error"])

        status, started = self.request("/api/lab/start", {"mode": "sliding"}, admin=True)
        self.assertEqual(status, 200, started)
        self.assertEqual(started["retarget_mode"], "sliding")
        self.assertEqual(started["interval"], 10)
        self.request("/api/lab/stop", {}, admin=True)


if __name__ == "__main__":
    unittest.main()
